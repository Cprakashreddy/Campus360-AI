"""Phase 6 tests: NLP preprocessing, ML classification, safety overrides, duplicates, routing, and security."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.ai.classifier import predict_category
from app.ai.explainability import extract_top_contributing_features
from app.ai.model_registry import get_ai_artifacts, reset_ai_model_cache
from app.ai.orchestrator import DepartmentCandidateInfo, run_complaint_ai_workflow
from app.ai.preprocessing import preprocess_complaint_text
from app.ai.priority_predictor import predict_priority
from app.ai.safety_rules import evaluate_deterministic_safety
from app.ai.summarizer import generate_extractive_summary
from app.api.deps import get_settings
from app.core.config import BACKEND_DIR, Settings
from app.core.security import hash_secret
from app.db.migrate import run_migrations
from app.db.seed import seed_development_data
from app.db.session import get_db
from app.main import app
from app.models.ai import AIReviewFeedback, ComplaintAIAnalysis, ComplaintDuplicateLink
from app.models.complaint import Complaint
from app.models.enums import ComplaintPriority, ComplaintStatus
from app.models.operations import CategoryDepartmentMapping, Department
from app.models.user import ManagementUser
from app.services.ai_service import _resolve_intelligent_department


@pytest.fixture(autouse=True)
def _reset_ai_cache_between_tests() -> None:
    reset_ai_model_cache()
    yield
    reset_ai_model_cache()


@pytest.fixture()
def phase6_env(test_db_session: Session, tmp_path: Path):
    upload_dir = tmp_path / "phase6_uploads"
    settings = Settings(
        AUTH_MODE="demo",
        DEMO_AUTH_ENABLED=True,
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-characters-long",
        PUBLIC_APP_BASE_URL="http://192.168.1.100:3000",
        COMPLAINT_UPLOAD_DIR=str(upload_dir),
        AI_ARTIFACTS_DIR="./ml/artifacts",
        AI_EVALUATION_DIR="./ml/evaluation",
        AI_FALLBACK_DUPLICATE_THRESHOLD=0.28,
        SEED_DEV_MANAGEMENT_EMAIL="admin.dev@demo.campus360.edu",
        SEED_DEV_MANAGEMENT_USERNAME="campus_admin",
        SEED_DEV_MANAGEMENT_PASSWORD="DevAdminTestPassword#2026",
        SEED_DEV_STUDENT_DEFAULT_PIN="246810",
    )
    seed_development_data(test_db_session, settings)

    ordinary_mgr = ManagementUser(
        staff_id="MGMT-ORD-602",
        username="ops_junior_p6",
        email="junior.p6@demo.campus360.edu",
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
    with TestClient(app) as test_client:
        yield test_client, test_db_session, settings
    app.dependency_overrides.clear()


def _login_student(client: TestClient, roll_number: str = "23AD001") -> str:
    r = client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": roll_number, "pin": "246810"},
    )
    assert r.status_code == 200, r.text
    return r.cookies["campus360_csrf"]


def _login_management(
    client: TestClient,
    identifier: str = "campus_admin",
    password: str = "DevAdminTestPassword#2026",
) -> str:
    r = client.post(
        "/api/v1/auth/management/login",
        json={"identifier": identifier, "password": password},
    )
    assert r.status_code == 200, r.text
    return r.cookies["campus360_csrf"]


def test_multilingual_preprocessing_preserves_telugu_and_negations() -> None:
    english = preprocess_complaint_text("Projector isn't working & ceiling wires spark!")
    assert "is not" in english
    assert "spark" in english

    telugu_script = preprocess_complaint_text("ల్యాబ్ లో వైఫై పనిచేయడం లేదు")
    assert "ల్యాబ్" in telugu_script
    assert "లేదు" in telugu_script

    mixed = preprocess_complaint_text("Lab lo internet work avvatledu and AC cooling not working")
    assert "avvatledu" in mixed
    assert "not" in mixed


def test_trained_model_artifacts_predict_categories_and_real_explainability() -> None:
    settings = Settings()
    artifacts = get_ai_artifacts(settings)
    assert artifacts.category_ready is True
    assert artifacts.priority_ready is True
    assert artifacts.duplicate_tfidf_ready is True

    assert len(list(artifacts.category_pipeline.classes_)) == 12

    samples = [
        ("Lab switch down", "Campus WiFi and LAN router in CSE lab not working since morning"),
        ("Fan tripping breaker", "Ceiling fan regulator sparking and tube light flickering in lecture hall"),
        ("Drinking water tap leaking", "Drinking water purifier tap pipe leaking badly near second floor"),
        ("Hostel bed bug issue", "Boys hostel room 204 drinking water cooler and mess food poor"),
    ]
    for title, desc in samples:
        pred = predict_category(title=title, description=desc, artifacts=artifacts)
        assert pred.available is True
        assert pred.predicted_category is not None
        assert pred.confidence is not None and 0.0 <= pred.confidence <= 1.0
        assert len(pred.alternatives) == 3

        features = extract_top_contributing_features(
            pipeline=artifacts.category_pipeline,
            title=title,
            description=desc,
            target_class=pred.predicted_category,
            max_features=5,
        )
        assert len(features) > 0
        assert all(isinstance(item.weight, float) for item in features)


def test_missing_model_artifacts_fallback_never_blocks_complaint_registration(
    test_db_session: Session,
    tmp_path: Path,
) -> None:
    empty_artifacts = tmp_path / "missing_artifacts"
    settings = Settings(
        AUTH_MODE="demo",
        DEMO_AUTH_ENABLED=True,
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-characters-long",
        PUBLIC_APP_BASE_URL="http://192.168.1.100:3000",
        COMPLAINT_UPLOAD_DIR=str(tmp_path / "uploads"),
        AI_ARTIFACTS_DIR=str(empty_artifacts),
        SEED_DEV_MANAGEMENT_EMAIL="admin.dev@demo.campus360.edu",
        SEED_DEV_MANAGEMENT_USERNAME="campus_admin",
        SEED_DEV_MANAGEMENT_PASSWORD="DevAdminTestPassword#2026",
        SEED_DEV_STUDENT_DEFAULT_PIN="246810",
    )
    seed_development_data(test_db_session, settings)

    def _override_db():
        yield test_db_session

    def _override_settings():
        return settings

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = _override_settings
    try:
        with TestClient(app) as client:
            csrf_stu = _login_student(client, "23AD001")
            sugg = client.post(
                "/api/v1/student/ai/suggest-category",
                headers={"X-CSRF-Token": csrf_stu},
                json={
                    "title": "Projector power socket broken",
                    "description": "Lecture hall projector outlet does not power on.",
                },
            )
            assert sugg.status_code == 200
            assert sugg.json()["available"] is False

            sub = client.post(
                "/api/v1/student/complaints",
                headers={"X-CSRF-Token": csrf_stu},
                data={
                    "facility_code": "FAC-B204AD9X",
                    "category": "Electrical",
                    "title": "Switchboard broken in lab corner",
                    "description": "Power switch near back desk does not latch when pressed.",
                },
            )
            assert sub.status_code == 201
            payload = sub.json()["complaint"]
            assert payload["status"] == "submitted"

            csrf_mgr = _login_management(client)
            r_ai = client.get(
                f"/api/v1/management/complaints/{payload['complaint_reference']}/ai-analysis"
            )
            assert r_ai.status_code == 200
            assert r_ai.json()["analysis_status"] == "fallback"
            assert r_ai.json()["is_low_confidence"] is True
    finally:
        app.dependency_overrides.clear()


def test_deterministic_safety_rules_never_downgraded_by_ml() -> None:
    settings = Settings()
    artifacts = get_ai_artifacts(settings)

    safety = evaluate_deterministic_safety(
        category="Electrical",
        title="Minor switch issue",
        description="Live wire spark and smoke smell near classroom board with electric shock risk.",
    )
    assert safety.requires_immediate_attention is True
    assert safety.minimum_priority == ComplaintPriority.CRITICAL

    prio = predict_priority(
        title="Minor switch issue",
        description="Live wire spark and smoke smell near classroom board with electric shock risk.",
        facility_type="Classroom",
        safety_result=safety,
        artifacts=artifacts,
    )
    assert prio.recommended_priority == ComplaintPriority.CRITICAL

    harass = evaluate_deterministic_safety(
        category="Other",
        title="Evening walk complaint",
        description="Stalking and harassment threat near hostel gate at night.",
    )
    assert harass.is_sensitive is True
    assert harass.requires_immediate_attention is True
    assert harass.minimum_priority == ComplaintPriority.CRITICAL


def test_duplicate_detection_same_facility_and_non_destructive_linking(
    phase6_env,
) -> None:
    client, db, _ = phase6_env
    csrf_stu = _login_student(client, "23AD001")

    # Submit two paraphrased complaints at FAC-B204AD9X and one at a DIFFERENT facility FAC-C201SH3W
    r1 = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "IT and Internet",
            "title": "Ceiling projector HDMI cable not displaying screen in AI lab",
            "description": "The overhead ceiling projector in AI DS Lab B-204 shows no HDMI signal on podium.",
        },
    )
    assert r1.status_code == 201
    ref1 = r1.json()["complaint"]["complaint_reference"]

    r_other_fac = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-C201SH3W",
            "category": "IT and Internet",
            "title": "Ceiling projector HDMI cable not displaying screen in seminar hall",
            "description": "The overhead ceiling projector shows no HDMI signal on podium.",
        },
    )
    assert r_other_fac.status_code == 201
    ref_other = r_other_fac.json()["complaint"]["complaint_reference"]

    r2 = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "IT and Internet",
            "title": "AI lab overhead projector HDMI signal not displaying screen",
            "description": "Ceiling projector in AI DS Lab B-204 fails to display podium HDMI output.",
        },
    )
    assert r2.status_code == 201
    ref2 = r2.json()["complaint"]["complaint_reference"]

    _login_management(client)
    csrf_mgr = client.cookies["campus360_csrf"]

    r_dup = client.get(f"/api/v1/management/complaints/{ref2}/duplicates")
    assert r_dup.status_code == 200
    dup_body = r_dup.json()
    cand_refs = [c["complaint_reference"] for c in dup_body["candidates"]]
    assert ref1 in cand_refs
    assert ref_other not in cand_refs  # strict same-facility scoping

    # Confirm link ref2 -> ref1 (non-destructive)
    r_conf = client.post(
        f"/api/v1/management/complaints/{ref2}/duplicates",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "related_complaint_reference": ref1,
            "action": "confirm",
            "notes": "Confirmed same projector fault in B-204.",
        },
    )
    assert r_conf.status_code == 200
    assert any(
        link["relationship_status"] == "confirmed" for link in r_conf.json()["links"]
    )

    # Self-linking rejected
    r_self = client.post(
        f"/api/v1/management/complaints/{ref2}/duplicates",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"related_complaint_reference": ref2, "action": "confirm"},
    )
    assert r_self.status_code == 400

    # Reverse cycle rejected
    r_cycle = client.post(
        f"/api/v1/management/complaints/{ref1}/duplicates",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"related_complaint_reference": ref2, "action": "confirm"},
    )
    assert r_cycle.status_code == 400

    # Non-destructive check: both complaints still exist and remain submitted
    c1 = db.query(Complaint).filter(Complaint.ticket_code == ref1).one()
    c2 = db.query(Complaint).filter(Complaint.ticket_code == ref2).one()
    assert c1.status == ComplaintStatus.SUBMITTED
    assert c2.status == ComplaintStatus.SUBMITTED

    # Reject / unlink check
    r_unlink = client.post(
        f"/api/v1/management/complaints/{ref2}/duplicates",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "related_complaint_reference": ref1,
            "action": "unlink",
            "notes": "Checked separately by technician.",
        },
    )
    assert r_unlink.status_code == 200
    assert r_unlink.json()["links"][0]["relationship_status"] == "unlinked"


def test_intelligent_routing_inactive_dept_safety_and_summary_negation(phase6_env) -> None:
    _, db, _ = phase6_env

    # Deactivate Electrical Maintenance and test routing fallback
    elec_dept = db.query(Department).filter(Department.department_code == "DEPT-ELEC").one()
    elec_dept.is_active = False
    db.commit()

    fake_complaint = db.query(Complaint).first()
    if fake_complaint is None:
        # Create minimal dummy row only in memory
        from app.models.facility import Facility

        fac = db.query(Facility).first()
        fake_complaint = Complaint(
            ticket_code="C360-TEST-999",
            facility_id=fac.id,
            student_id=1,
            title="Wall fan not spinning",
            description="Wall fan is not spinning in lecture room.",
            category="Electrical",
            is_sensitive=False,
            facility_code_snapshot=fac.facility_code,
            facility_name_snapshot=fac.facility_name,
            block_name_snapshot=fac.block_name,
            floor_label_snapshot=fac.floor_label,
            room_number_snapshot=fac.room_number,
            facility_type_snapshot=fac.facility_type,
        )
        fake_complaint.facility = fac

    non_elec = _resolve_intelligent_department(
        db,
        complaint=fake_complaint,
        predicted_category="Electrical",
        is_sensitive=False,
    )
    assert non_elec.department_id != elec_dept.id
    assert non_elec.department_code != "DEPT-ELEC"

    sens_route = _resolve_intelligent_department(
        db,
        complaint=fake_complaint,
        predicted_category="Electrical",
        is_sensitive=True,
    )
    assert sens_route.department_code == "DEPT-SAFETY"

    # Extractive summary preserves negations without hallucination
    summary = generate_extractive_summary(
        title="Classroom fan not working",
        description=(
            "Students reported that two ceiling fans near window row are not spinning at all. "
            "Power indicator LED is off. No technician has checked yet."
        ),
        max_chars=160,
    )
    assert "not" in summary.summary.lower()
    assert "resolved" not in summary.summary.lower()


def test_management_ai_review_override_feedback_and_anonymized_export(
    phase6_env,
) -> None:
    client, db, _ = phase6_env
    csrf_stu = _login_student(client, "23AD001")

    r_sub = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Other",
            "title": "Water dispenser leaking near lab entrance",
            "description": "Cold water purifier pipe is leaking continuously onto floor tiles.",
        },
    )
    assert r_sub.status_code == 201
    c_ref = r_sub.json()["complaint"]["complaint_reference"]
    c_version = r_sub.json()["complaint"]["version"]

    # Also register a sensitive complaint to verify export excludes it
    r_sens = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Safety and Security",
            "title": "Late night harassment outside lab corridor",
            "description": "Serious intimidation and harassment incident near entrance stairs.",
        },
    )
    assert r_sens.status_code == 201
    sens_ref = r_sens.json()["complaint"]["complaint_reference"]

    csrf_mgr = _login_management(client)

    # Override without reason -> 422
    r_no_reason = client.post(
        f"/api/v1/management/complaints/{c_ref}/ai-analysis/review",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "override_category": "Water Supply",
            "override_priority": "high",
            "apply_to_complaint": True,
            "expected_version": c_version,
        },
    )
    assert r_no_reason.status_code == 422

    # Valid override with reason
    r_rev = client.post(
        f"/api/v1/management/complaints/{c_ref}/ai-analysis/review",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "override_category": "Water Supply",
            "override_priority": "high",
            "apply_to_complaint": True,
            "correction_reason": "Slippery water spill near electrical corridor warrants high priority plumbing review.",
            "expected_version": c_version,
        },
    )
    assert r_rev.status_code == 200
    assert r_rev.json()["human_reviewed"] is True
    assert r_rev.json()["human_decision"] in {"overridden", "partial_override"}

    # Review sensitive complaint too
    client.post(
        f"/api/v1/management/complaints/{sens_ref}/ai-analysis/review",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "accept_category": True,
            "accept_priority": True,
            "accept_department": True,
            "apply_to_complaint": True,
            "expected_version": r_sens.json()["complaint"]["version"],
        },
    )

    # Operational stats + models + metrics + anonymized export
    r_models = client.get("/api/v1/management/ai/models")
    assert r_models.status_code == 200
    assert r_models.json()["category_ready"] is True

    r_metrics = client.get("/api/v1/management/ai/metrics")
    assert r_metrics.status_code == 200
    assert r_metrics.json()["report_available"] is True
    assert r_metrics.json()["report"]["dataset_sizes"]["train"] >= 2700

    r_stats = client.get("/api/v1/management/ai/stats")
    assert r_stats.status_code == 200
    assert r_stats.json()["total_analyzed"] >= 2
    assert r_stats.json()["human_reviewed_count"] >= 2

    r_export = client.get("/api/v1/management/ai/feedback-export")
    assert r_export.status_code == 200
    exported_titles = [item["title"] for item in r_export.json()["records"]]
    assert "Water dispenser leaking near lab entrance" in exported_titles
    assert "Late night harassment outside lab corridor" not in exported_titles
    for item in r_export.json()["records"]:
        assert "roll_number" not in item
        assert "student_id" not in item


def test_security_cross_role_sensitive_csrf_and_suggest_rate_limit(
    phase6_env,
) -> None:
    client, _, _ = phase6_env

    # Unauthenticated rejection
    assert client.get("/api/v1/management/ai/models").status_code == 401

    csrf_stu = _login_student(client, "23AD001")

    # Missing CSRF on student AI suggest -> 403
    assert (
        client.post(
            "/api/v1/student/ai/suggest-category",
            json={"title": "Fan broken", "description": "Ceiling fan stopped."},
        ).status_code
        == 403
    )

    # Cross-role access blocked -> 403
    assert client.get("/api/v1/management/ai/models").status_code == 403
    assert client.get("/api/v1/management/ai/metrics").status_code == 403
    assert client.get("/api/v1/management/ai/stats").status_code == 403

    # Register sensitive complaint as student
    r_sens = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Safety and Security",
            "title": "Threat and intimidation incident",
            "description": "Student facing harassment and verbal threat near corridor.",
        },
    )
    assert r_sens.status_code == 201
    sens_ref = r_sens.json()["complaint"]["complaint_reference"]

    # Rate limit check on student suggest-category (30 reqs/min allowed, 31st -> 429)
    for idx in range(30):
        resp = client.post(
            "/api/v1/student/ai/suggest-category",
            headers={"X-CSRF-Token": csrf_stu},
            json={
                "title": f"Room fan issue #{idx}",
                "description": "Ceiling fan speed regulator is not functioning.",
            },
        )
        assert resp.status_code == 200
    over_limit = client.post(
        "/api/v1/student/ai/suggest-category",
        headers={"X-CSRF-Token": csrf_stu},
        json={"title": "Extra check", "description": "Another ceiling fan test"},
    )
    assert over_limit.status_code == 429
    assert "Retry-After" in over_limit.headers

    # Ordinary manager without sensitive clearance blocked from sensitive AI analysis & duplicates
    csrf_jun = _login_management(client, "ops_junior_p6", "JuniorOpsPass#2026")
    assert (
        client.get(f"/api/v1/management/complaints/{sens_ref}/ai-analysis").status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/management/complaints/{sens_ref}/ai-analysis/run",
            headers={"X-CSRF-Token": csrf_jun},
        ).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/management/complaints/{sens_ref}/duplicates").status_code
        == 403
    )

    # Full-clearance admin CAN view sensitive AI analysis, and duplicate search explicitly excludes it
    _login_management(client)
    r_dup_sens = client.get(f"/api/v1/management/complaints/{sens_ref}/duplicates")
    assert r_dup_sens.status_code == 200
    assert r_dup_sens.json()["is_sensitive_excluded"] is True
    assert r_dup_sens.json()["candidates"] == []


def test_orchestrator_10_nodes_and_graceful_module_failure() -> None:
    settings = Settings()
    artifacts = get_ai_artifacts(settings)

    def _failing_dept_resolver(predicted_category: str, is_sensitive: bool) -> DepartmentCandidateInfo:
        raise RuntimeError("Simulated department lookup error")

    res = run_complaint_ai_workflow(
        title="Classroom AC leaking water",
        description="Split AC unit in Lecture Hall is dripping water onto front desks and switches.",
        submitted_category="Electrical",
        facility_type="Classroom",
        is_sensitive_complaint=False,
        eligible_duplicate_pool=[],
        resolve_department_fn=_failing_dept_resolver,
        artifacts=artifacts,
        settings=settings,
    )
    assert len(res.execution_trace) == 10
    assert res.analysis_status == "partial"
    assert res.error_message is not None and "Simulated department lookup error" in res.error_message
    assert any(
        step["node"] == "department_recommendation" and step["status"] == "failed"
        for step in res.execution_trace
    )
    assert res.predicted_category is not None


def test_phase6_migration_preserves_phase5_records(tmp_path: Path) -> None:
    db_path = tmp_path / "phase5_to_6.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    cfg = Config(str(Path(BACKEND_DIR) / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(BACKEND_DIR) / "alembic"))
    cfg.attributes["sqlalchemy_url"] = db_url
    command.upgrade(cfg, "0005_phase5")

    eng = create_engine(db_url)
    with eng.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO students (roll_number, full_name, department, academic_year, section, is_active, is_demo_record, created_at, updated_at) "
                "VALUES ('99P6001', 'Phase5 Preserved Student', 'CSE', 2, 'A', 1, 1, '2026-01-01', '2026-01-01')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO facilities (facility_code, qr_token, facility_name, block_name, floor_label, room_number, location_key, facility_type, is_active, created_at, updated_at) "
                "VALUES ('FAC-P6PRESV', 'tok_p6', 'Preserved Room P6', 'Block Y', 'Floor 1', '105', 'block y|floor 1|105', 'Classroom', 1, '2026-01-01', '2026-01-01')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO complaints (ticket_code, facility_id, student_id, title, description, category, is_sensitive, "
                "facility_code_snapshot, facility_name_snapshot, block_name_snapshot, floor_label_snapshot, room_number_snapshot, facility_type_snapshot, "
                "status, priority, created_at, updated_at) "
                "VALUES ('C360-2026-00055', 1, 1, 'Preserved Phase 5 ticket', 'Existing Phase 5 complaint preserved cleanly.', 'IT and Internet', 0, "
                "'FAC-P6PRESV', 'Preserved Room P6', 'Block Y', 'Floor 1', '105', 'Classroom', 'under_review', 'high', '2026-01-01', '2026-01-01')"
            )
        )
    eng.dispose()

    upgrade_eng = create_engine(db_url)
    try:
        tables = run_migrations(target_engine=upgrade_eng, database_url=db_url)
        assert {
            "complaint_ai_analyses",
            "complaint_duplicate_links",
            "ai_review_feedback",
        } <= set(tables)
        with upgrade_eng.connect() as conn:
            count = conn.execute(
                text("SELECT COUNT(*) FROM complaints WHERE ticket_code = 'C360-2026-00055'")
            ).scalar_one()
            assert count == 1
        cols = {c["name"] for c in inspect(upgrade_eng).get_columns("complaint_ai_analyses")}
        assert {"predicted_category", "category_confidence", "duplicate_candidates_json", "human_decision"} <= cols
    finally:
        upgrade_eng.dispose()
