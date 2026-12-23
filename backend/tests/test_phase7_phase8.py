"""Phase 7 & 8 tests: Analytics, Infrastructure Intelligence, Notifications, Reports, Settings, Security, OIDC & Migration."""

from contextlib import nullcontext
from datetime import date, datetime, timedelta, timezone
import io
from pathlib import Path
import smtplib
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from openpyxl import load_workbook
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_settings
from app.core.config import Settings
from app.core.oidc import InstitutionalOIDCProvider
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.security import hash_secret
from app.db.seed import seed_development_data
from app.db.session import get_db
from app.jobs.process_notifications import main as notif_job_main
from app.jobs.retry_ai_analyses import main as ai_retry_job_main
from app.main import app
from app.models.complaint import Complaint, ComplaintFeedback
from app.models.enums import (
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
    UserRole,
)
from app.models.platform import EmailDeliveryLog, Notification, ReportAuditLog, SettingsAuditLog
from app.models.user import ManagementUser, StudentRecord
from app.services.notification_service import (
    notify_management_event,
    notify_student_event,
    retry_pending_email_outbox,
)
from scripts.migrate_sqlite_to_postgres import run_migration


@pytest.fixture()
def phase78_env(test_db_session: Session, tmp_path: Path):
    upload_dir = tmp_path / "phase78_uploads"
    settings = Settings(
        APP_ENV="development",
        AUTH_MODE="demo",
        DEMO_AUTH_ENABLED=True,
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-characters-long",
        PUBLIC_APP_BASE_URL="http://192.168.1.100:3000",
        COMPLAINT_UPLOAD_DIR=str(upload_dir),
        AI_ARTIFACTS_DIR="./ml/artifacts",
        AI_EVALUATION_DIR="./ml/evaluation",
        AI_DUPLICATE_SIMILARITY_THRESHOLD=0.60,
        AI_FALLBACK_DUPLICATE_THRESHOLD=0.28,
        SEED_DEV_MANAGEMENT_EMAIL="admin.dev@demo.campus360.edu",
        SEED_DEV_MANAGEMENT_USERNAME="campus_admin",
        SEED_DEV_MANAGEMENT_PASSWORD="DevAdminTestPassword#2026",
        SEED_DEV_STUDENT_DEFAULT_PIN="246810",
    )
    seed_development_data(test_db_session, settings)

    ordinary_mgr = ManagementUser(
        staff_id="MGMT-ORD-702",
        username="ops_junior_p7",
        email="junior.p7@demo.campus360.edu",
        full_name="Junior Operations Officer",
        department="General Operations",
        role_title="Operations Officer",
        password_hash=hash_secret("JuniorOpsPass#2026"),
        is_active=True,
        is_demo_record=True,
        can_handle_sensitive=False,
    )
    test_db_session.add(ordinary_mgr)
    test_db_session.commit()

    def _override_get_db():
        yield test_db_session

    def _override_get_settings():
        return settings

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = _override_get_settings
    with TestClient(app) as client:
        yield client, test_db_session, settings
    app.dependency_overrides.clear()


def _login_student(client: TestClient, roll_number: str = "23AD001") -> str:
    res = client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": roll_number, "pin": "246810"},
    )
    assert res.status_code == 200, res.text
    return res.cookies["campus360_csrf"]


def _login_management(
    client: TestClient,
    identifier: str = "campus_admin",
    password: str = "DevAdminTestPassword#2026",
) -> str:
    res = client.post(
        "/api/v1/auth/management/login",
        json={"identifier": identifier, "password": password},
    )
    assert res.status_code == 200, res.text
    return res.cookies["campus360_csrf"]


def _submit_sample_complaint(
    client: TestClient,
    csrf_stu: str,
    *,
    facility_code: str = "FAC-B204AD9X",
    category: str = "Electrical",
    title: str = "Laboratory power distribution board flickering",
    description: str = "Electrical wall circuit breaker drops power intermittently during sessions.",
) -> dict:
    res = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": facility_code,
            "category": category,
            "title": title,
            "description": description,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["complaint"]


def test_analytics_empty_state_and_filters_with_privacy_and_completion_math(
    phase78_env,
) -> None:
    client, db, _ = phase78_env

    # Empty state: no complaints yet
    _login_management(client, identifier="campus_admin")
    empty_res = client.get("/api/v1/management/analytics?range_preset=30d")
    assert empty_res.status_code == 200
    empty_body = empty_res.json()
    assert empty_body["empty_data"] is True
    assert empty_body["kpis"]["total_complaints"] == 0
    assert empty_body["kpis"]["avg_resolution_hours"] is None
    assert empty_body["kpis"]["median_resolution_hours"] is None
    assert empty_body["kpis"]["resolution_rate_percent"] is None

    # Create student complaints: normal (to be resolved + student closed), normal (open), sensitive harassment
    csrf_stu = _login_student(client, "23AD001")
    c_normal_close = _submit_sample_complaint(
        client,
        csrf_stu,
        facility_code="FAC-B204AD9X",
        category="Electrical",
        title="=CMD('calc') dangerous spreadsheet title test",
        description="Classroom fan regulator sparks slightly on speed setting four.",
    )
    c_open = _submit_sample_complaint(
        client,
        csrf_stu,
        facility_code="FAC-B204AD9X",
        category="IT and Internet",
        title="Projector HDMI output disconnects intermittently",
        description="Projector display flickers when connected via podium HDMI cable.",
    )
    c_sensitive = _submit_sample_complaint(
        client,
        csrf_stu,
        facility_code="FAC-C201SH3W",
        category="Safety and Security",
        title="Student harassment concern near evening corridor",
        description="Repeated verbal harassment and intimidation near seminar corridor exit.",
    )

    # Cleared admin resolves and closes first complaint with 4-star student feedback
    csrf_mgr = _login_management(client, identifier="campus_admin")
    ref_close = c_normal_close["complaint_reference"]
    assert client.patch(
        f"/api/v1/management/complaints/{ref_close}/review",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"note": "Acknowledged electrical fault"},
    ).status_code == 200
    # Resolve via assigning Electrical dept
    depts = client.get("/api/v1/management/departments").json()["items"]
    elec_dept = next(d for d in depts if "Electrical" in d["department_name"])
    assert client.patch(
        f"/api/v1/management/complaints/{ref_close}/assign",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"department_id": elec_dept["id"], "note": "Dispatched electrician"},
    ).status_code == 200
    assert client.patch(
        f"/api/v1/management/complaints/{ref_close}/start",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"note": "Testing circuit"},
    ).status_code == 200
    assert client.post(
        f"/api/v1/management/complaints/{ref_close}/resolve",
        headers={"X-CSRF-Token": csrf_mgr},
        data={"resolution_notes": "Replaced fan regulator and verified circuit load."},
    ).status_code == 200

    # Student confirms and submits 4-star feedback
    csrf_stu = _login_student(client, "23AD001")
    assert client.post(
        f"/api/v1/student/complaints/{ref_close}/confirm",
        headers={"X-CSRF-Token": csrf_stu},
        json={"rating": 4, "comments": "Resolved cleanly."},
    ).status_code == 200

    # Adjust timestamps so completed duration is strictly measurable (~6.0 hours), open stays open
    comp_row = db.scalar(select(Complaint).where(Complaint.ticket_code == ref_close))
    assert comp_row is not None
    comp_row.created_at = comp_row.resolved_at - timedelta(hours=6)
    db.add(comp_row)
    db.commit()

    # Non-cleared manager views analytics: MUST see 2 non-sensitive complaints (NOT the sensitive one)
    _login_management(
        client, identifier="ops_junior_p7", password="JuniorOpsPass#2026"
    )
    jr_analytics = client.get("/api/v1/management/analytics?range_preset=90d")
    assert jr_analytics.status_code == 200
    jr_body = jr_analytics.json()
    assert jr_body["empty_data"] is False
    assert jr_body["kpis"]["total_complaints"] == 2
    assert jr_body["kpis"]["closed_complaints"] == 1
    assert jr_body["kpis"]["student_confirmed_closures"] == 1
    assert jr_body["kpis"]["administrative_closures"] == 0
    assert jr_body["kpis"]["open_complaints"] == 1
    assert jr_body["kpis"]["avg_resolution_hours"] == pytest.approx(6.0, abs=0.2)
    assert jr_body["kpis"]["median_resolution_hours"] == pytest.approx(6.0, abs=0.2)
    assert jr_body["kpis"]["avg_satisfaction_rating"] == pytest.approx(4.0, abs=0.01)
    assert "health_formula_explanation" in jr_body["infrastructure"]
    assert len(jr_body["infrastructure"]["top_reported_locations"]) >= 1

    # Category filter updates KPIs cleanly
    filtered = client.get("/api/v1/management/analytics?range_preset=90d&category=Electrical")
    assert filtered.status_code == 200
    assert filtered.json()["kpis"]["total_complaints"] == 1

    # Sensitive-cleared admin sees all 3 complaints
    _login_management(client, identifier="campus_admin")
    sr_analytics = client.get("/api/v1/management/analytics?range_preset=90d")
    assert sr_analytics.status_code == 200
    assert sr_analytics.json()["kpis"]["total_complaints"] == 3
    assert c_open["complaint_reference"] != c_sensitive["complaint_reference"]

    # Student blocked from analytics
    _login_student(client, "23AD001")
    assert client.get("/api/v1/management/analytics").status_code == 403


def test_notifications_scoping_dedupe_sensitive_isolation_and_email_delivery(
    phase78_env,
) -> None:
    client, db, settings = phase78_env

    # Submit a normal complaint and a sensitive complaint
    csrf_stu_a = _login_student(client, "23AD001")
    c_normal = _submit_sample_complaint(client, csrf_stu_a)
    c_sensitive = _submit_sample_complaint(
        client,
        csrf_stu_a,
        category="Safety and Security",
        title="Harassment report near library exit",
        description="Urgent personal safety and harassment concern reported by student.",
    )

    # Deduplication guard: repeating the same student event dedupe suffix does not duplicate row
    stu_a = db.scalar(select(StudentRecord).where(StudentRecord.roll_number == "23AD001"))
    comp_norm = db.scalar(
        select(Complaint).where(Complaint.ticket_code == c_normal["complaint_reference"])
    )
    assert stu_a is not None and comp_norm is not None

    before_notif = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.recipient_student_id == stu_a.id
        )
    )
    notify_student_event(
        db,
        complaint=comp_norm,
        student=stu_a,
        event_type="complaint_submitted",
        title="Duplicate check",
        message="Should dedupe cleanly.",
        dedupe_suffix="v1",
    )
    db.commit()
    after_notif = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.recipient_student_id == stu_a.id
        )
    )
    assert after_notif == before_notif

    # Student A reads notifications & marks one read (requires CSRF on POST)
    stu_list = client.get("/api/v1/student/notifications")
    assert stu_list.status_code == 200
    assert stu_list.json()["unread_count"] >= 2
    first_stu_notif = stu_list.json()["items"][0]

    assert client.post(
        f"/api/v1/student/notifications/{first_stu_notif['id']}/read"
    ).status_code == 403  # CSRF missing
    assert (
        client.post(
            f"/api/v1/student/notifications/{first_stu_notif['id']}/read",
            headers={"X-CSRF-Token": csrf_stu_a},
        ).status_code
        == 200
    )

    # Student B CANNOT see or mark Student A's notifications (IDOR 404/403)
    other_stu = db.scalar(
        select(StudentRecord).where(
            StudentRecord.is_active.is_(True),
            StudentRecord.roll_number != "23AD001",
        )
    )
    assert other_stu is not None
    csrf_stu_b = _login_student(client, other_stu.roll_number)
    stu_b_list = client.get("/api/v1/student/notifications")
    assert stu_b_list.status_code == 200
    assert stu_b_list.json()["total"] == 0
    idor_mark = client.post(
        f"/api/v1/student/notifications/{first_stu_notif['id']}/read",
        headers={"X-CSRF-Token": csrf_stu_b},
    )
    assert idor_mark.status_code in {403, 404}

    # Sensitive management notification visible ONLY to can_handle_sensitive=True admin
    _login_management(client, identifier="campus_admin")
    sr_notifs = client.get("/api/v1/management/notifications").json()["items"]
    sens_item = next(
        (n for n in sr_notifs if n["complaint_reference"] == c_sensitive["complaint_reference"]),
        None,
    )
    assert sens_item is not None

    csrf_jr = _login_management(
        client, identifier="ops_junior_p7", password="JuniorOpsPass#2026"
    )
    jr_notifs = client.get("/api/v1/management/notifications").json()["items"]
    assert all(
        n["complaint_reference"] != c_sensitive["complaint_reference"] for n in jr_notifs
    )
    assert (
        client.post(
            f"/api/v1/management/notifications/{sens_item['id']}/read",
            headers={"X-CSRF-Token": csrf_jr},
        ).status_code
        in {403, 404}
    )

    # Email simulated dev mode + mocked SMTP failure/retry pipeline
    dev_settings = settings.model_copy(
        update={
            "SMTP_ENABLED": False,
            "SMTP_ALLOW_REAL_DELIVERY": False,
        }
    )
    # Turn email toggle ON via DB setting / PlatformSettings update
    csrf_sr = _login_management(client, identifier="campus_admin")
    settings_res = client.patch(
        "/api/v1/management/settings",
        headers={"X-CSRF-Token": csrf_sr},
        json={
            "institution_name": "Campus360 Demo College",
            "institution_short_code": "C360D",
            "academic_period_label": "2026-2027 Demo",
            "enable_in_app_notifications": True,
            "enable_email_notifications": True,
            "sla_warning_hours_before": 2,
            "ai_confidence_threshold": 0.55,
            "ai_duplicate_threshold": 0.60,
            "ai_fallback_duplicate_threshold": 0.28,
        },
    )
    assert settings_res.status_code == 200

    notify_student_event(
        db,
        complaint=comp_norm,
        student=stu_a,
        event_type="complaint_resolved",
        title="Complaint Resolved",
        message="Check portal.",
        dedupe_suffix="sim-email-check",
        settings=dev_settings,
        send_email=True,
    )
    db.commit()
    sim_log = db.scalar(
        select(EmailDeliveryLog).where(EmailDeliveryLog.complaint_reference == comp_norm.ticket_code)
    )
    assert sim_log is not None
    assert sim_log.delivery_mode == "simulated_dev"
    assert sim_log.status == "simulated"
    # Privacy: never leak complaint description into simulated or sent email body preview
    assert "drops power intermittently" not in sim_log.body_preview

    # Real production SMTP failure -> graceful retry queue (without exposing SMTP password)
    prod_smtp_settings = settings.model_copy(
        update={
            "APP_ENV": "production",
            "SMTP_ENABLED": True,
            "SMTP_ALLOW_REAL_DELIVERY": True,
            "SMTP_HOST": "smtp.campus360.invalid",
            "SMTP_PORT": 587,
            "SMTP_USERNAME": "noreply@campus360.edu",
            "SMTP_PASSWORD": "TopSecretSmtpPassword!999",
            "SMTP_FROM_EMAIL": "noreply@campus360.edu",
        }
    )
    # Mark non-demo on student temporarily in memory session for production check
    stu_a.is_demo_record = False
    db.add(stu_a)
    db.commit()
    with patch("smtplib.SMTP", side_effect=smtplib.SMTPException("Auth TopSecretSmtpPassword!999 fail")):
        notify_student_event(
            db,
            complaint=comp_norm,
            student=stu_a,
            event_type="complaint_closed",
            title="Complaint Closed",
            message="Portal link.",
            dedupe_suffix="smtp-fail-retry",
            settings=prod_smtp_settings,
            send_email=True,
        )
        db.commit()

    failed_log = db.scalar(
        select(EmailDeliveryLog).where(EmailDeliveryLog.status == "failed")
    )
    assert failed_log is not None
    assert "TopSecretSmtpPassword" not in (failed_log.last_error or "")

    # Next retry succeeds cleanly when SMTP becomes reachable
    failed_log.next_retry_at = datetime.now(timezone.utc) - timedelta(seconds=10)
    db.add(failed_log)
    db.commit()

    mock_smtp = MagicMock()
    with patch("smtplib.SMTP") as smtp_cls:
        smtp_cls.return_value.__enter__.return_value = mock_smtp
        retry_res = retry_pending_email_outbox(db, settings=prod_smtp_settings)
        assert retry_res["sent"] == 1


def test_reports_csv_xlsx_pdf_formula_sanitization_privacy_and_audit(
    phase78_env,
) -> None:
    client, db, _ = phase78_env

    # Submit formula-injection payload & sensitive harassment complaint
    csrf_stu = _login_student(client, "23AD001")
    _submit_sample_complaint(
        client,
        csrf_stu,
        facility_code="FAC-B204AD9X",
        category="Electrical",
        title="=HYPERLINK(\"http://evil\",\"=CMD('calc')\") Fan Sparking",
        description="Formula injection payload test in fan socket report.",
    )
    _submit_sample_complaint(
        client,
        csrf_stu,
        facility_code="FAC-C201SH3W",
        category="Safety and Security",
        title="Sensitive stalking report SECRET_TOKEN_TEXT",
        description="Sensitive harassment threat in corridor.",
    )

    # Student forbidden
    assert (
        client.get(
            "/api/v1/management/reports/export?report_type=complete_summary&export_format=csv"
        ).status_code
        == 403
    )

    _login_management(client, identifier="campus_admin")

    # CSV: formula escaped, ZERO student roll numbers, ZERO sensitive complaints!
    csv_res = client.get(
        "/api/v1/management/reports/export?report_type=complete_summary&export_format=csv&range_preset=90d"
    )
    assert csv_res.status_code == 200
    csv_text = csv_res.content.decode("utf-8")
    assert "'=HYPERLINK" in csv_text
    assert "23AD001" not in csv_text
    assert "SECRET_TOKEN_TEXT" not in csv_text

    # XLSX across openpyxl validation
    xlsx_res = client.get(
        "/api/v1/management/reports/export?report_type=department_performance&export_format=xlsx&range_preset=90d"
    )
    assert xlsx_res.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx_res.content))
    assert len(wb.sheetnames) >= 1

    # PDF across ReportLab signature for ALL remaining report types
    for rpt in (
        "building_facility",
        "sla_compliance",
        "overdue_complaints",
        "student_satisfaction",
        "monthly_management",
        "ai_performance",
    ):
        pdf_res = client.get(
            f"/api/v1/management/reports/export?report_type={rpt}&export_format=pdf&range_preset=90d"
        )
        assert pdf_res.status_code == 200, f"PDF export failed for {rpt}"
        assert pdf_res.content.startswith(b"%PDF-")

    audits = list(db.scalars(select(ReportAuditLog)).all())
    assert len(audits) == 8


def test_management_settings_validation_audit_and_security_headers(phase78_env) -> None:
    client, db, _ = phase78_env
    csrf_mgr = _login_management(client, identifier="campus_admin")

    # Verify security headers on API responses (no HSTS on HTTP dev)
    health_res = client.get("/api/v1/health")
    assert health_res.status_code == 200
    assert health_res.headers.get("X-Content-Type-Options") == "nosniff"
    assert health_res.headers.get("X-Frame-Options") == "DENY"
    assert "default-src 'self'" in (health_res.headers.get("Content-Security-Policy") or "")
    assert "Strict-Transport-Security" not in health_res.headers

    # Settings GET exposes zero secrets
    get_res = client.get("/api/v1/management/settings")
    assert get_res.status_code == 200
    raw_text = get_res.text
    assert "DevAdminTestPassword" not in raw_text
    assert "test-jwt-secret" not in raw_text
    assert "oidc_configured" in get_res.json()

    # Unsafe javascript: logo scheme rejected (422)
    bad_logo = client.patch(
        "/api/v1/management/settings",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "institution_name": "Campus360 Institute",
            "institution_short_code": "C360",
            "institution_logo_url": "javascript:alert(1)",
            "academic_period_label": "2026-2027",
        },
    )
    assert bad_logo.status_code == 422

    # Valid update creates SettingsAuditLog
    ok_patch = client.patch(
        "/api/v1/management/settings",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "institution_name": "Campus360 AI Test Campus",
            "institution_short_code": "C360T",
            "institution_logo_url": "/logo-mark.svg",
            "academic_period_label": "Fall 2026 Semester",
            "academic_period_start": "2026-07-01",
            "academic_period_end": "2026-12-31",
            "enable_in_app_notifications": True,
            "enable_email_notifications": False,
            "sla_warning_hours_before": 4,
            "ai_confidence_threshold": 0.58,
            "ai_duplicate_threshold": 0.62,
            "ai_fallback_duplicate_threshold": 0.30,
        },
    )
    assert ok_patch.status_code == 200
    assert ok_patch.json()["institution_name"] == "Campus360 AI Test Campus"
    audit_count = db.scalar(select(func.count(SettingsAuditLog.id)))
    assert audit_count == 1

    # OIDC status & production fail-closed guard
    sso_res = client.get("/api/v1/auth/sso/status")
    assert sso_res.status_code == 200
    assert sso_res.json()["provider_configured"] is False
    assert sso_res.json()["fail_closed_in_production"] is True

    oidc = InstitutionalOIDCProvider(Settings(PRODUCTION_AUTH_PROVIDER_CONFIGURED=False))
    with pytest.raises(Exception) as exc_info:
        oidc.verify_id_token(
            id_token="fake.jwt.token",
            expected_nonce="n1",
            expected_state="s1",
            received_state="s1",
        )
    assert "503" in str(exc_info.value.status_code)


def test_hsts_header_production_https_and_redis_rate_limiter_fallback_and_fail_closed(
    test_db_session: Session,
) -> None:
    prod_settings = Settings(
        APP_ENV="production",
        AUTH_MODE="production",
        DEMO_AUTH_ENABLED=False,
        PRODUCTION_AUTH_PROVIDER_CONFIGURED=False,
        JWT_SECRET_KEY="prod-jwt-secret-key-at-least-32-characters-long",
        CSRF_SECRET_KEY="prod-csrf-secret-key-at-least-32-characters-long",
        PUBLIC_APP_BASE_URL="https://campus360.example.edu",
        CORS_ORIGINS="https://campus360.example.edu",
        COOKIE_SECURE=True,
        ENABLE_HSTS=True,
    )
    app.dependency_overrides[get_settings] = lambda: prod_settings
    try:
        with TestClient(app) as prod_client:
            r = prod_client.get(
                "/api/v1/health",
                headers={"X-Forwarded-Proto": "https"},
            )
            assert r.status_code == 200
            assert "max-age=31536000" in (r.headers.get("Strict-Transport-Security") or "")
    finally:
        app.dependency_overrides.clear()

    # Redis rate limiter: mocked enforced 429 vs dev fallback vs prod fail-closed 503
    limiter = SlidingWindowRateLimiter()
    mock_redis = MagicMock()
    pipe = MagicMock()
    pipe.execute.return_value = [0, 5]  # threshold reached!
    mock_redis.pipeline.return_value = pipe
    mock_redis.zrange.return_value = [("entry", 100.0)]

    with patch.object(limiter, "_get_redis_client", return_value=mock_redis):
        redis_dev_settings = Settings(RATE_LIMIT_BACKEND="redis", REDIS_URL="redis://localhost:6379/0")
        with pytest.raises(Exception) as exc:
            limiter.check_and_record("test:k", 5, 60, settings=redis_dev_settings)
        assert exc.value.status_code == 429

    # Redis connection error in dev falls back gracefully to in-memory limiter
    with patch.object(limiter, "_get_redis_client", side_effect=ConnectionError("Redis offline")):
        dev_settings = Settings(
            APP_ENV="development", RATE_LIMIT_BACKEND="redis", REDIS_URL="redis://localhost:6379/0"
        )
        limiter.check_and_record("test:fallback", 3, 60, settings=dev_settings)

        # Redis connection error in production fails closed (503)
        prod_rl_settings = Settings(
            APP_ENV="production",
            AUTH_MODE="production",
            DEMO_AUTH_ENABLED=False,
            JWT_SECRET_KEY="prod-jwt-secret-key-at-least-32-characters-long",
            CSRF_SECRET_KEY="prod-csrf-secret-key-at-least-32-characters-long",
            PUBLIC_APP_BASE_URL="https://campus360.example.edu",
            CORS_ORIGINS="https://campus360.example.edu",
            COOKIE_SECURE=True,
            RATE_LIMIT_BACKEND="redis",
            REDIS_URL="redis://localhost:6379/0",
            RATE_LIMIT_FAIL_CLOSED_ON_REDIS_ERROR=True,
        )
        with pytest.raises(Exception) as prod_exc:
            limiter.check_and_record("test:prod", 3, 60, settings=prod_rl_settings)
        assert prod_exc.value.status_code == 503


def test_sqlite_to_postgres_migration_dry_run_and_background_jobs(
    test_db_session: Session, tmp_path: Path
) -> None:
    db_file = tmp_path / "source_pg_dryrun.db"
    from app.db.migrate import run_migrations

    sqlite_url = f"sqlite:///{db_file.as_posix()}"
    run_migrations(database_url=sqlite_url)

    dry = run_migration(source_sqlite_url=sqlite_url, dry_run=True)
    assert dry["mode"] == "dry_run"
    assert len(dry["tables"]) == 20

    # Background helper routines run cleanly without crashing on empty/test DB
    with (
        patch("app.jobs.process_notifications.SessionLocal", return_value=nullcontext(test_db_session)),
        patch("app.jobs.retry_ai_analyses.SessionLocal", return_value=nullcontext(test_db_session)),
    ):
        assert notif_job_main() == 0
        assert ai_retry_job_main() == 0


def test_reset_demo_credentials_guardrails_and_rotation(tmp_path: Path) -> None:
    from scripts.reset_demo_credentials import reset_demo_credentials
    from app.db.migrate import run_migrations
    from app.db.session import create_db_engine
    from sqlalchemy.orm import sessionmaker

    db_file = tmp_path / "reset_demo_test.db"
    sqlite_url = f"sqlite:///{db_file.as_posix()}"
    run_migrations(database_url=sqlite_url)

    dev_settings = Settings(
        APP_ENV="development",
        AUTH_MODE="demo",
        DEMO_AUTH_ENABLED=True,
        DATABASE_URL=sqlite_url,
        SEED_DEV_MANAGEMENT_EMAIL="admin.dev@demo.campus360.edu",
        SEED_DEV_MANAGEMENT_USERNAME="campus_admin",
        SEED_DEV_MANAGEMENT_PASSWORD="InitialAdminPass#2026",
        SEED_DEV_STUDENT_DEFAULT_PIN="246810",
    )
    engine = create_db_engine(sqlite_url)
    TestingLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    try:
        with TestingLocal() as db:
            seed_development_data(db, dev_settings)
            stu = db.scalar(select(StudentRecord).where(StudentRecord.roll_number == "23AD001"))
            assert stu is not None
            stu.failed_login_attempts = 5
            db.add(stu)
            db.commit()
    finally:
        engine.dispose()

    rotated_settings = dev_settings.model_copy(
        update={
            "SEED_DEV_MANAGEMENT_PASSWORD": "RotatedAdminPass#2026",
            "SEED_DEV_STUDENT_DEFAULT_PIN": "654321",
        }
    )
    res = reset_demo_credentials(rotated_settings)
    assert res["demo_management_updated"] == 1
    assert res["demo_students_updated"] == 24

    engine2 = create_db_engine(sqlite_url)
    TestingLocal2 = sessionmaker(autocommit=False, autoflush=False, bind=engine2)
    try:
        with TestingLocal2() as db:
            mgr = db.scalar(select(ManagementUser).where(ManagementUser.username == "campus_admin"))
            stu = db.scalar(select(StudentRecord).where(StudentRecord.roll_number == "23AD001"))
            assert mgr is not None and stu is not None
            from app.core.security import verify_secret

            assert verify_secret("RotatedAdminPass#2026", mgr.password_hash)
            assert verify_secret("654321", stu.verification_hash)
            assert stu.failed_login_attempts == 0
            assert stu.token_version >= 2
    finally:
        engine2.dispose()

    # Refuses production execution
    prod_settings = Settings(
        APP_ENV="production",
        AUTH_MODE="production",
        DEMO_AUTH_ENABLED=False,
        JWT_SECRET_KEY="prod-jwt-secret-key-at-least-32-characters-long",
        CSRF_SECRET_KEY="prod-csrf-secret-key-at-least-32-characters-long",
        PUBLIC_APP_BASE_URL="https://campus360.example.edu",
        CORS_ORIGINS="https://campus360.example.edu",
        COOKIE_SECURE=True,
    )
    with pytest.raises(RuntimeError):
        reset_demo_credentials(prod_settings)


def test_student_qr_photo_decode_endpoint(phase78_env) -> None:
    from io import BytesIO
    from PIL import Image
    import qrcode

    from app.services.qr_service import generate_qr_png_bytes

    client, _db, _ = phase78_env

    valid_qr = generate_qr_png_bytes("http://10.56.239.98:3000/report/FAC-A101K9M2")

    # Unauthenticated request rejected cleanly
    assert (
        client.post(
            "/api/v1/student/qr/decode",
            files={"file": ("qr.png", valid_qr, "image/png")},
        ).status_code
        == 401
    )

    csrf_stu = _login_student(client, "23AD001")

    # Missing CSRF rejected
    assert (
        client.post(
            "/api/v1/student/qr/decode",
            files={"file": ("qr.png", valid_qr, "image/png")},
        ).status_code
        == 403
    )

    # Valid facility QR PNG resolves active registered location
    ok_res = client.post(
        "/api/v1/student/qr/decode",
        headers={"X-CSRF-Token": csrf_stu},
        files={"file": ("qr.png", valid_qr, "image/png")},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["facility_code"] == "FAC-A101K9M2"

    # Arbitrary non-Campus360 QR payload rejected cleanly
    evil_qr_obj = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=4)
    evil_qr_obj.add_data("https://evil.example.com/phishing")
    evil_qr_obj.make(fit=True)
    evil_buf = BytesIO()
    evil_qr_obj.make_image(fill_color="black", back_color="white").save(evil_buf, format="PNG")
    evil_res = client.post(
        "/api/v1/student/qr/decode",
        headers={"X-CSRF-Token": csrf_stu},
        files={"file": ("evil.png", evil_buf.getvalue(), "image/png")},
    )
    assert evil_res.status_code == 400
    assert "not a valid Campus360 AI facility label" in evil_res.json()["detail"]

    # Blank non-QR image fails gracefully
    blank = BytesIO()
    Image.new("RGB", (200, 200), (240, 240, 240)).save(blank, format="PNG")
    blank_res = client.post(
        "/api/v1/student/qr/decode",
        headers={"X-CSRF-Token": csrf_stu},
        files={"file": ("blank.png", blank.getvalue(), "image/png")},
    )
    assert blank_res.status_code == 400
    assert "Could not detect a clear QR code" in blank_res.json()["detail"]

    # Non-image payload rejected securely
    bad_file = client.post(
        "/api/v1/student/qr/decode",
        headers={"X-CSRF-Token": csrf_stu},
        files={"file": ("bad.svg", b"<svg></svg>", "image/svg+xml")},
    )
    assert bad_file.status_code == 400
