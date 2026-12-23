"""Phase 2 comprehensive tests: auth, RBAC, CSRF, rate limiting, migrations, and student management."""

from collections.abc import Generator
from datetime import timedelta
from io import BytesIO
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, Settings, get_settings
from app.core.security import create_session_token, hash_secret
from app.db.migrate import run_migrations
from app.db.seed import seed_development_data
from app.db.session import create_db_engine, get_db
from app.main import app
from app.models.enums import UserRole
from app.models.user import ManagementUser, StudentRecord


def _test_demo_settings(**overrides) -> Settings:
    defaults = dict(
        APP_ENV="development",
        AUTH_MODE="demo",
        DEMO_AUTH_ENABLED=True,
        PRODUCTION_AUTH_PROVIDER_CONFIGURED=False,
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-characters-long",
        ACCESS_TOKEN_EXPIRE_MINUTES=30,
        AUTH_RATE_LIMIT_MAX_ATTEMPTS=8,
        AUTH_RATE_LIMIT_WINDOW_SECONDS=60,
        AUTH_LOCKOUT_THRESHOLD=5,
        SEED_DEV_MANAGEMENT_EMAIL="admin.test@demo.campus360.edu",
        SEED_DEV_MANAGEMENT_USERNAME="test_admin",
        SEED_DEV_MANAGEMENT_PASSWORD="TestAdminPassword!1",
        SEED_DEV_STUDENT_DEFAULT_PIN="246810",
    )
    defaults.update(overrides)
    return Settings(**defaults)


@pytest.fixture()
def seeded_client(test_db_session: Session) -> Generator[tuple[TestClient, Settings, Session], None, None]:
    """Provide TestClient backed by seeded synthetic students & dev management user."""
    cfg = _test_demo_settings()
    seed_development_data(test_db_session, cfg)

    def _override_get_db() -> Generator[Session, None, None]:
        yield test_db_session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = lambda: cfg
    with TestClient(app) as test_client:
        yield test_client, cfg, test_db_session
    app.dependency_overrides.clear()


def _login_management(test_client: TestClient, identifier: str = "admin.test@demo.campus360.edu") -> str:
    res = test_client.post(
        "/api/v1/auth/management/login",
        json={"identifier": identifier, "password": "TestAdminPassword!1"},
    )
    assert res.status_code == 200
    return res.cookies["campus360_csrf"]


def _login_student(test_client: TestClient, roll: str = "23AD001", pin: str = "246810") -> str:
    res = test_client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": roll, "pin": pin},
    )
    assert res.status_code == 200
    return res.cookies["campus360_csrf"]


def test_seed_is_idempotent_with_24_students_across_6_departments(test_db_session: Session) -> None:
    cfg = _test_demo_settings()
    first = seed_development_data(test_db_session, cfg)
    second = seed_development_data(test_db_session, cfg)

    assert first["management_created"] == 1
    assert first["students_created"] == 24
    assert second["management_created"] == 0
    assert second["students_created"] == 0

    students = test_db_session.query(StudentRecord).all()
    assert len(students) == 24
    depts = {s.department for s in students}
    assert depts == {"AI & DS", "CSE", "ECE", "EEE", "MECH", "CIVIL"}
    assert any(s.is_active for s in students)
    assert any(not s.is_active for s in students)


def test_alembic_migration_preserves_existing_phase1_records(tmp_path: Path) -> None:
    db_file = tmp_path / "phase1_upgrade.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    alembic_cfg = Config(str(Path(BACKEND_DIR) / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(Path(BACKEND_DIR) / "alembic"))
    alembic_cfg.attributes["sqlalchemy_url"] = db_url
    command.upgrade(alembic_cfg, "0001_phase1")

    eng = create_db_engine(db_url)
    try:
        with eng.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO students (roll_number, full_name, institutional_email, department, academic_year, verification_hash, is_active, is_demo_record, created_at, updated_at) "
                    "VALUES ('22CS999', 'Legacy Phase1 Student', 'legacy@demo.local', 'CSE', 3, 'hash', 1, 1, '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
                )
            )
        run_migrations(eng, db_url)

        with eng.connect() as conn:
            row = conn.execute(
                text("SELECT roll_number, section, token_version FROM students WHERE roll_number='22CS999'")
            ).fetchone()
        assert row is not None
        assert row[0] == "22CS999"
        assert row[1] == "A"
        assert row[2] == 1
    finally:
        eng.dispose()


def test_valid_student_authentication_and_overview(seeded_client) -> None:
    client, _cfg, _db = seeded_client
    res = client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": " 23ad001 ", "pin": "246810"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["authenticated"] is True
    assert body["role"] == "student"
    assert body["student"]["roll_number"] == "23AD001"
    assert body["student"]["department"] == "AI & DS"
    assert "verification_hash" not in body["student"]
    assert "campus360_session" in res.cookies
    assert "campus360_csrf" in res.cookies

    set_cookie_header = "; ".join(res.headers.get_list("set-cookie"))
    assert "HttpOnly" in set_cookie_header

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["student"]["roll_number"] == "23AD001"

    overview = client.get("/api/v1/student/overview")
    assert overview.status_code == 200
    assert overview.json()["student"]["roll_number"] == "23AD001"
    assert overview.json()["upcoming_modules"] == []
    assert "unread_notifications_count" in overview.json()


def test_student_invalid_roll_and_incorrect_pin_generic_errors(seeded_client) -> None:
    client, _cfg, _db = seeded_client

    bad_roll = client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": "99ZZ999", "pin": "246810"},
    )
    bad_pin = client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": "23AD001", "pin": "000000"},
    )
    assert bad_roll.status_code == 401
    assert bad_pin.status_code == 401
    # Generic failure message prevents student enumeration.
    assert bad_roll.json()["detail"] == bad_pin.json()["detail"]
    assert "campus360_session" not in bad_roll.cookies
    assert "campus360_session" not in bad_pin.cookies


def test_inactive_student_rejected_even_with_valid_pin(seeded_client) -> None:
    client, _cfg, _db = seeded_client
    res = client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": "21CS004", "pin": "246810"},
    )
    assert res.status_code == 401
    assert "campus360_session" not in res.cookies


def test_management_login_by_email_and_username_and_wrong_password(seeded_client) -> None:
    client, _cfg, _db = seeded_client

    wrong = client.post(
        "/api/v1/auth/management/login",
        json={"identifier": "admin.test@demo.campus360.edu", "password": "WrongPassword!9"},
    )
    assert wrong.status_code == 401

    ok_email = client.post(
        "/api/v1/auth/management/login",
        json={"identifier": "ADMIN.TEST@demo.campus360.edu", "password": "TestAdminPassword!1"},
    )
    assert ok_email.status_code == 200
    assert ok_email.json()["role"] == "management"
    assert ok_email.json()["management"]["username"] == "test_admin"

    client.cookies.clear()
    ok_username = client.post(
        "/api/v1/auth/management/login",
        json={"identifier": "test_admin", "password": "TestAdminPassword!1"},
    )
    assert ok_username.status_code == 200
    assert ok_username.json()["management"]["email"] == "admin.test@demo.campus360.edu"


def test_unauthorized_and_cross_role_access_blocked(seeded_client) -> None:
    client, _cfg, _db = seeded_client

    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/student/overview").status_code == 401
    assert client.get("/api/v1/management/stats").status_code == 401
    assert client.get("/api/v1/management/students").status_code == 401

    _login_student(client)
    assert client.get("/api/v1/management/stats").status_code == 403
    assert client.get("/api/v1/management/students").status_code == 403
    assert client.post(
        "/api/v1/management/students",
        json={
            "roll_number": "25CS888",
            "full_name": "Unauthorized Attempt",
            "department": "CSE",
            "academic_year": 1,
            "section": "A",
        },
        headers={"X-CSRF-Token": client.cookies["campus360_csrf"]},
    ).status_code == 403

    client.cookies.clear()
    _login_management(client)
    assert client.get("/api/v1/student/overview").status_code == 403


def test_csrf_required_on_mutating_endpoints(seeded_client) -> None:
    client, _cfg, _db = seeded_client
    _login_management(client)

    missing_csrf = client.post(
        "/api/v1/management/students",
        json={
            "roll_number": "25CS777",
            "full_name": "No CSRF Student",
            "department": "CSE",
            "academic_year": 1,
            "section": "A",
        },
    )
    assert missing_csrf.status_code == 403


def test_management_student_crud_duplicate_and_deactivation_revokes_session(seeded_client) -> None:
    client, _cfg, _db = seeded_client
    csrf = _login_management(client)

    stats_res = client.get("/api/v1/management/stats")
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_students"] == 24
    assert stats["active_students"] == 21
    assert stats["inactive_students"] == 3
    assert stats["total_departments"] == 6

    created = client.post(
        "/api/v1/management/students",
        json={
            "roll_number": "25ad201",
            "full_name": "  Nandini  Rao ",
            "department": "ai&ds",
            "academic_year": 1,
            "section": "c",
            "institutional_email": "",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert created.status_code == 201
    student = created.json()
    assert student["roll_number"] == "25AD201"
    assert student["department"] == "AI & DS"
    assert student["section"] == "C"
    assert student["institutional_email"] is None
    assert student["has_demo_pin"] is False

    # Duplicate roll number conflict
    dup = client.post(
        "/api/v1/management/students",
        json={
            "roll_number": "25AD201",
            "full_name": "Duplicate Student",
            "department": "CSE",
            "academic_year": 1,
            "section": "A",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert dup.status_code == 409

    # Edit student
    edited = client.patch(
        f"/api/v1/management/students/{student['id']}",
        json={"section": "D", "academic_year": 2},
        headers={"X-CSRF-Token": csrf},
    )
    assert edited.status_code == 200
    assert edited.json()["section"] == "D"
    assert edited.json()["academic_year"] == 2

    # Provision demo PIN separately and verify student can sign in
    pin_res = client.post(
        f"/api/v1/management/students/{student['id']}/provision-demo-pin",
        json={"pin": "789012"},
        headers={"X-CSRF-Token": csrf},
    )
    assert pin_res.status_code == 200
    assert pin_res.json()["has_demo_pin"] is True

    # Student logs in using separate client cookie jar simulation
    stu_login = client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": "25AD201", "pin": "789012"},
    )
    assert stu_login.status_code == 200
    student_cookie = stu_login.cookies["campus360_session"]

    # Management logs back in and deactivates student 25AD201
    csrf2 = _login_management(client)
    deact = client.patch(
        f"/api/v1/management/students/{student['id']}/status",
        json={"is_active": False},
        headers={"X-CSRF-Token": csrf2},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    # Deactivated student's previously issued session cookie is rejected immediately
    client.cookies.clear()
    client.cookies.set("campus360_session", student_cookie)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_csv_and_xlsx_template_validation_and_import(seeded_client) -> None:
    client, _cfg, _db = seeded_client
    csrf = _login_management(client)

    csv_tpl = client.get("/api/v1/management/students/import-template?format=csv")
    assert csv_tpl.status_code == 200
    header_line = csv_tpl.text.splitlines()[0].lower()
    assert "pin" not in header_line and "password" not in header_line

    xlsx_tpl = client.get("/api/v1/management/students/import-template?format=xlsx")
    assert xlsx_tpl.status_code == 200
    wb_check = load_workbook(BytesIO(xlsx_tpl.content))
    xlsx_headers = [str(c).lower() for c in next(wb_check.active.iter_rows(values_only=True))]
    wb_check.close()
    assert "pin" not in xlsx_headers and "password" not in xlsx_headers

    # Reject secret column in import
    bad_csv = b"roll_number,full_name,department,academic_year,section,pin\n25CS501,Test User,CSE,1,A,1234\n"
    rejected = client.post(
        "/api/v1/management/students/import",
        files={"file": ("students.csv", bad_csv, "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert rejected.status_code == 400

    # Dry-run CSV validation with 1 valid row, 1 DB duplicate, 1 in-file duplicate, 1 bad year
    csv_payload = (
        "roll_number,full_name,department,academic_year,section,college_email,status\n"
        "25CS501,Kiran Joshi,CSE,1,A,25cs501@demo.campus360.edu,active\n"
        "23AD001,Already Exists,AI & DS,2,A,,active\n"
        "25CS501,In File Dup,CSE,1,B,,active\n"
        "25EE502,Invalid Year,EEE,9,A,,active\n"
    ).encode("utf-8")

    dry = client.post(
        "/api/v1/management/students/import?dry_run=true",
        files={"file": ("batch.csv", csv_payload, "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert dry.status_code == 200
    dry_json = dry.json()
    assert dry_json["dry_run"] is True
    assert dry_json["total_rows"] == 4
    assert dry_json["valid_rows"] == 1
    assert dry_json["imported_count"] == 0
    assert dry_json["error_count"] == 3

    # Commit valid CSV row
    committed = client.post(
        "/api/v1/management/students/import?dry_run=false",
        files={"file": ("batch.csv", csv_payload, "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert committed.status_code == 200
    assert committed.json()["imported_count"] == 1
    assert committed.json()["errors"][0]["field"] == "roll_number"

    # Now test valid .xlsx import
    wb = Workbook()
    ws = wb.active
    ws.append(["roll_number", "full_name", "department", "academic_year", "section", "college_email", "status"])
    ws.append(["25ME601", "Surya Prakash", "MECH", 1, "A", "", "active"])
    ws.append(["25CE602", "Lakshmi Nair", "CIVIL", 2, "B", "25ce602@demo.campus360.edu", "inactive"])
    xlsx_buf = BytesIO()
    wb.save(xlsx_buf)
    wb.close()

    xlsx_res = client.post(
        "/api/v1/management/students/import?dry_run=false",
        files={
            "file": (
                "batch.xlsx",
                xlsx_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert xlsx_res.status_code == 200
    xlsx_data = xlsx_res.json()
    assert xlsx_data["file_type"] == "xlsx"
    assert xlsx_data["imported_count"] == 2, xlsx_data
    assert xlsx_data["error_count"] == 0


def test_session_expiration_and_logout_revocation(seeded_client) -> None:
    client, cfg, db = seeded_client
    csrf = _login_student(client)
    old_session = client.cookies["campus360_session"]

    logout_res = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf},
    )
    assert logout_res.status_code == 200

    # Replaying logged-out session cookie must fail because token_version incremented
    client.cookies.set("campus360_session", old_session)
    assert client.get("/api/v1/auth/me").status_code == 401

    # Expired JWT must fail with 401
    student = db.query(StudentRecord).filter(StudentRecord.roll_number == "23AD001").one()
    expired_jwt, _ = create_session_token(
        subject_id=student.id,
        role=UserRole.STUDENT,
        token_version=student.token_version,
        csrf_token="csrf-check",
        settings=cfg,
        expires_delta=timedelta(seconds=-10),
    )
    client.cookies.clear()
    client.cookies.set("campus360_session", expired_jwt)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_auth_rate_limiting_blocks_brute_force(seeded_client) -> None:
    client, cfg, _db = seeded_client
    for _ in range(cfg.AUTH_RATE_LIMIT_MAX_ATTEMPTS):
        res = client.post(
            "/api/v1/auth/student/login",
            json={"roll_number": "23AD001", "pin": "111111"},
        )
        assert res.status_code in (401, 429)

    blocked = client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": "23AD001", "pin": "246810"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_production_mode_fails_closed_for_demo_auth(test_db_session: Session) -> None:
    prod_cfg = Settings(
        APP_ENV="production",
        AUTH_MODE="production",
        DEMO_AUTH_ENABLED=False,
        PRODUCTION_AUTH_PROVIDER_CONFIGURED=False,
        JWT_SECRET_KEY="production-strong-random-jwt-secret-key-at-least-32-chars",
        PUBLIC_APP_BASE_URL="https://campus360.example.edu",
    )

    test_db_session.add(
        StudentRecord(
            roll_number="23AD999",
            full_name="Prod Blocked Student",
            department="AI & DS",
            academic_year=2,
            section="A",
            verification_hash=hash_secret("246810"),
            is_active=True,
            is_demo_record=True,
        )
    )
    test_db_session.add(
        ManagementUser(
            staff_id="MGMT-PROD-TEST",
            username="prod_test",
            email="prod.test@campus360.example.edu",
            full_name="Prod Test Admin",
            department="IT",
            role_title="Admin",
            password_hash=hash_secret("ProdPassword!123"),
            is_active=True,
            is_demo_record=True,
        )
    )
    test_db_session.commit()

    def _override_get_db() -> Generator[Session, None, None]:
        yield test_db_session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = lambda: prod_cfg
    try:
        with TestClient(app) as prod_client:
            stu_res = prod_client.post(
                "/api/v1/auth/student/login",
                json={"roll_number": "23AD999", "pin": "246810"},
            )
            mgmt_res = prod_client.post(
                "/api/v1/auth/management/login",
                json={"identifier": "prod_test", "password": "ProdPassword!123"},
            )
            assert stu_res.status_code == 503
            assert mgmt_res.status_code == 503
    finally:
        app.dependency_overrides.clear()
