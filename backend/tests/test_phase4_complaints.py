"""Phase 4 comprehensive tests for complaints, evidence uploads, tracking, and inbox."""

import io
from pathlib import Path
import time

from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from alembic import command
from alembic.config import Config
from app.api.deps import get_settings
from app.core.config import BACKEND_DIR, Settings
from app.db.migrate import run_migrations
from app.db.seed import seed_development_data
from app.db.session import get_db
from app.main import app
from app.models.complaint import Complaint
from app.models.enums import ComplaintCategory, ComplaintStatus
from app.models.facility import Facility
from app.models.user import StudentRecord
from app.schemas.complaint import ComplaintCreateValidated
from app.services.complaint_service import create_complaint
from app.services.evidence_service import validate_and_sanitize_image


def _make_image_bytes(
    fmt: str = "JPEG",
    size: tuple[int, int] = (120, 90),
    color: tuple[int, int, int] = (20, 75, 160),
    with_exif: bool = False,
) -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    if fmt == "JPEG" and with_exif:
        exif = Image.Exif()
        exif[0x010F] = "DemoCameraMaker"
        exif[0x0110] = "DemoModelX"
        img.save(buf, format="JPEG", exif=exif.tobytes())
    else:
        img.save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture()
def phase4_env(test_db_session: Session, tmp_path: Path):
    """Seed isolated test DB + redirect complaint uploads to temporary tmp_path."""
    upload_dir = tmp_path / "complaints_uploads"
    settings = Settings(
        AUTH_MODE="demo",
        DEMO_AUTH_ENABLED=True,
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-characters-long",
        PUBLIC_APP_BASE_URL="http://192.168.1.100:3000",
        COMPLAINT_UPLOAD_DIR=str(upload_dir),
        SEED_DEV_MANAGEMENT_EMAIL="admin.dev@demo.campus360.edu",
        SEED_DEV_MANAGEMENT_USERNAME="campus_admin",
        SEED_DEV_MANAGEMENT_PASSWORD="DevAdminTestPassword#2026",
        SEED_DEV_STUDENT_DEFAULT_PIN="246810",
    )
    seed_development_data(test_db_session, settings)

    def _override_get_db():
        yield test_db_session

    def _override_get_settings():
        return settings

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = _override_get_settings
    with TestClient(app) as test_client:
        yield test_client, test_db_session, settings, upload_dir
    app.dependency_overrides.clear()


def _login_student(client: TestClient, roll_number: str = "23AD001", pin: str = "246810") -> str:
    resp = client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": roll_number, "pin": pin},
    )
    assert resp.status_code == 200
    csrf_token = resp.json()["csrf_token"]
    assert csrf_token
    return csrf_token


def _login_management(client: TestClient) -> str:
    resp = client.post(
        "/api/v1/auth/management/login",
        json={
            "identifier": "campus_admin",
            "password": "DevAdminTestPassword#2026",
        },
    )
    assert resp.status_code == 200
    csrf_token = resp.json()["csrf_token"]
    assert csrf_token
    return csrf_token


def test_student_complaint_submission_snapshot_and_uniqueness(phase4_env) -> None:
    client, db, _, _ = phase4_env
    csrf = _login_student(client, "23AD001")

    res1 = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "IT and Internet",
            "title": "Lab router disconnects intermittently",
            "description": "Wi-Fi and Ethernet ports in Row 3 lose packet connectivity every ten minutes.",
            "idempotency_key": "req-key-101",
        },
    )
    assert res1.status_code == 201
    body1 = res1.json()
    assert body1["idempotent_replay"] is False
    c1 = body1["complaint"]
    ref1 = c1["complaint_reference"]
    assert ref1.startswith("C360-")
    assert c1["status"] == "submitted"
    assert c1["category"] == "IT and Internet"
    assert c1["student"]["roll_number"] == "23AD001"
    assert c1["location"]["facility_code"] == "FAC-B204AD9X"
    original_facility_name = c1["location"]["facility_name"]

    # Idempotent replay must return 200 with same complaint reference and zero extra rows.
    replay = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "IT and Internet",
            "title": "Lab router disconnects intermittently",
            "description": "Wi-Fi and Ethernet ports in Row 3 lose packet connectivity every ten minutes.",
            "idempotency_key": "req-key-101",
        },
    )
    assert replay.status_code == 200
    assert replay.json()["idempotent_replay"] is True
    assert replay.json()["complaint"]["complaint_reference"] == ref1

    # Second distinct complaint gets a unique monotonic ticket code.
    res2 = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Electrical",
            "title": "Projector power socket sparks",
            "description": "Wall outlet near the front podium triggers breaker trip when projector turns on.",
            "idempotency_key": "req-key-102",
        },
    )
    assert res2.status_code == 201
    ref2 = res2.json()["complaint"]["complaint_reference"]
    assert ref2 != ref1

    # Mutate underlying Facility display details and confirm complaint snapshot stays preserved.
    fac = db.query(Facility).filter(Facility.facility_code == "FAC-B204AD9X").first()
    assert fac is not None
    fac.facility_name = "Renamed Innovation Wing"
    fac.room_number = "999"
    db.commit()

    fetched = client.get(f"/api/v1/student/complaints/{ref1}")
    assert fetched.status_code == 200
    assert fetched.json()["location"]["facility_name"] == original_facility_name
    assert fetched.json()["location"]["room_number"] != "999"


def test_validation_and_facility_student_guards(phase4_env) -> None:
    client, db, settings, _ = phase4_env
    csrf = _login_student(client, "23AD001")

    # Unknown facility
    r_unknown = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf},
        data={
            "facility_code": "FAC-DOESNOTEXIST",
            "category": "Electrical",
            "title": "Light flickers in hallway",
            "description": "Overhead LED panel flickers constantly during afternoon classes.",
        },
    )
    assert r_unknown.status_code == 404

    # Inactive facility (seeded FAC-A099IN3M)
    r_inactive_fac = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf},
        data={
            "facility_code": "FAC-A099IN3M",
            "category": "Infrastructure",
            "title": "Ceiling plaster peeling off",
            "description": "Old wing plaster has started flaking above the rear seating row.",
        },
    )
    assert r_inactive_fac.status_code == 403

    # Invalid category
    r_bad_cat = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Imaginary Category",
            "title": "Broken air conditioner fan",
            "description": "Air conditioning vents blow warm air inside the laboratory room.",
        },
    )
    assert r_bad_cat.status_code == 422

    # Short title & short description
    r_short_title = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Electrical",
            "title": "Bad",
            "description": "Short title test description that is long enough.",
        },
    )
    assert r_short_title.status_code == 422

    r_short_desc = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Electrical",
            "title": "Valid complaint title",
            "description": "Too short",
        },
    )
    assert r_short_desc.status_code == 422

    # Inactive student rejected directly by service guard even if called internally
    inactive_student = db.query(StudentRecord).filter(StudentRecord.roll_number == "21CS004").first()
    assert inactive_student is not None and not inactive_student.is_active
    with pytest.raises(Exception) as exc_info:
        create_complaint(
            db,
            student=inactive_student,
            payload=ComplaintCreateValidated(
                facility_code="FAC-B204AD9X",
                category=ComplaintCategory.ELECTRICAL,
                title="Valid title here",
                description="Detailed valid description for service check.",
            ),
            prepared_files=[],
            settings=settings,
        )
    assert "Inactive student" in str(exc_info.value)


def test_evidence_upload_exif_stripping_rejections_and_ownership(phase4_env) -> None:
    client, _, settings, upload_dir = phase4_env
    csrf1 = _login_student(client, "23AD001")

    jpeg_with_exif = _make_image_bytes("JPEG", size=(160, 120), with_exif=True)
    png_bytes = _make_image_bytes("PNG", size=(100, 100))

    res = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf1},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Cleanliness and Sanitation",
            "title": "Water spill near server cabinet",
            "description": "Leaking overhead condensation pipe dripping beside workstation racks.",
        },
        files=[
            ("files", ("../../evil/path/photo1.jpg", jpeg_with_exif, "image/jpeg")),
            ("files", ("photo2.png", png_bytes, "image/png")),
        ],
    )
    assert res.status_code == 201
    complaint = res.json()["complaint"]
    ref = complaint["complaint_reference"]
    attachments = complaint["attachments"]
    assert len(attachments) == 2
    assert attachments[0]["original_filename"] == "photo1.jpg"
    assert str(upload_dir) not in str(complaint)

    # Confirm private stored JPEG has zero EXIF metadata
    att_resp = client.get(attachments[0]["download_url"])
    assert att_resp.status_code == 200
    assert att_resp.headers["x-content-type-options"] == "nosniff"
    served_img = Image.open(io.BytesIO(att_resp.content))
    assert len(served_img.getexif()) == 0

    # Reject SVG spoofed as .jpg
    r_svg = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf1},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Other",
            "title": "SVG spoof rejection test",
            "description": "Testing that fake SVG files cannot be uploaded as JPEG images.",
        },
        files=[("files", ("malicious.jpg", b"<svg onload='alert(1)'></svg>", "image/jpeg"))],
    )
    assert r_svg.status_code == 400

    # Reject oversized image (> 5 MB)
    oversized_bytes = b"\xff\xd8\xff\xe0" + (b"0" * (settings.MAX_EVIDENCE_IMAGE_BYTES + 128))
    r_oversize = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf1},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Other",
            "title": "Oversized image rejection",
            "description": "Testing server-side file size cap enforcement above 5 MB.",
        },
        files=[("files", ("huge.jpg", oversized_bytes, "image/jpeg"))],
    )
    assert r_oversize.status_code == 413

    # Reject > 3 images
    r_four = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf1},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Other",
            "title": "Too many photos test",
            "description": "Testing maximum three images per complaint submission.",
        },
        files=[("files", (f"p{i}.png", png_bytes, "image/png")) for i in range(4)],
    )
    assert r_four.status_code == 400

    # Reject high-dimension decompression guard cleanly
    strict_dim_settings = Settings(MAX_EVIDENCE_IMAGE_DIMENSION=256, COMPLAINT_UPLOAD_DIR=str(upload_dir))
    oversized_dim_png = _make_image_bytes("PNG", size=(300, 300))
    with pytest.raises(Exception) as dim_exc:
        validate_and_sanitize_image(
            raw_bytes=oversized_dim_png,
            original_filename="too_wide.png",
            settings=strict_dim_settings,
        )
    assert "exceed safety limits" in str(dim_exc.value)

    # Another student cannot view complaint or download attachment (404, no existence leak)
    _login_student(client, "23AD002")
    assert client.get(f"/api/v1/student/complaints/{ref}").status_code == 404
    assert client.get(attachments[0]["download_url"]).status_code == 404

    # Unauthenticated download blocked
    client.cookies.clear()
    assert client.get(attachments[0]["download_url"]).status_code == 401


def test_management_inbox_review_category_sensitive_privacy_and_csrf(phase4_env) -> None:
    client, _, _, _ = phase4_env
    csrf_stu = _login_student(client, "23AD001")

    # Normal complaint + Sensitive Safety & Security complaint
    r_norm = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Classroom Furniture",
            "title": "Damaged workbench chair wheel",
            "description": "Workstation chair #14 caster wheel snapped off and leans dangerously.",
        },
    )
    assert r_norm.status_code == 201
    norm_ref = r_norm.json()["complaint"]["complaint_reference"]

    r_sens = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Safety and Security",
            "title": "Exposed electrical panel latch near corridor",
            "description": "Safety hazard reported privately regarding unlocked corridor junction box.",
        },
    )
    assert r_sens.status_code == 201
    sens_ref = r_sens.json()["complaint"]["complaint_reference"]

    # Student CSRF enforcement on POST
    assert (
        client.post(
            "/api/v1/student/complaints",
            data={
                "facility_code": "FAC-B204AD9X",
                "category": "Other",
                "title": "Missing CSRF header check",
                "description": "CSRF validation must reject missing header on student mutations.",
            },
        ).status_code
        == 403
    )

    # Cross-role access rejection: student hitting management inbox
    assert client.get("/api/v1/management/complaints").status_code == 403

    # Management session
    csrf_mgr = _login_management(client)
    # Management hitting student complaint endpoint rejected
    assert client.get("/api/v1/student/complaints").status_code == 403

    # Overview stats reflect accurate counts while excluding sensitive complaint from general recent table
    mgr_stats = client.get("/api/v1/management/complaints/stats")
    assert mgr_stats.status_code == 200
    stats_body = mgr_stats.json()
    assert stats_body["total_complaints"] == 2
    assert stats_body["submitted_count"] == 2
    recent_refs = [row["complaint_reference"] for row in stats_body["recent_complaints"]]
    assert norm_ref in recent_refs
    assert sens_ref not in recent_refs

    # Inbox list shows both with filters
    inbox = client.get("/api/v1/management/complaints", params={"search": norm_ref})
    assert inbox.status_code == 200
    assert inbox.json()["total"] == 1
    assert inbox.json()["items"][0]["student"]["roll_number"] == "23AD001"

    # Management CSRF check
    assert (
        client.patch(
            f"/api/v1/management/complaints/{norm_ref}/review",
            json={"target_status": "under_review", "comment": "No CSRF"},
        ).status_code
        == 403
    )

    # Invalid transition SUBMITTED -> RESOLVED rejected in Phase 4
    r_bad_trans = client.patch(
        f"/api/v1/management/complaints/{norm_ref}/review",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"target_status": "resolved", "comment": "Skipping lifecycle"},
    )
    assert r_bad_trans.status_code == 400

    # Valid transition SUBMITTED -> UNDER_REVIEW creates status history
    r_review = client.patch(
        f"/api/v1/management/complaints/{norm_ref}/review",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"target_status": "under_review", "comment": "Verified with lab technician."},
    )
    assert r_review.status_code == 200
    assert r_review.json()["status"] == "under_review"
    assert len(r_review.json()["status_history"]) == 2
    assert r_review.json()["status_history"][-1]["to_status"] == "under_review"
    assert r_review.json()["status_history"][-1]["comment"] == "Verified with lab technician."

    # Duplicate review transition UNDER_REVIEW -> UNDER_REVIEW rejected
    r_dup_review = client.patch(
        f"/api/v1/management/complaints/{norm_ref}/review",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"target_status": "under_review"},
    )
    assert r_dup_review.status_code == 400

    # Management corrects category cleanly
    r_cat = client.patch(
        f"/api/v1/management/complaints/{norm_ref}/category",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"category": "Laboratory Equipment", "comment": "Specialized lab stool fixture."},
    )
    assert r_cat.status_code == 200
    assert r_cat.json()["category"] == "Laboratory Equipment"

    # Log back in as student and confirm updated status, history & accurate student stats
    _login_student(client, "23AD001")
    stu_stats = client.get("/api/v1/student/complaints/stats").json()
    assert stu_stats["total_complaints"] == 2
    assert stu_stats["pending_complaints"] == 2
    stu_history = client.get(f"/api/v1/student/complaints/{norm_ref}/history")
    assert stu_history.status_code == 200
    assert any(entry["to_status"] == "under_review" for entry in stu_history.json())


def test_upload_cleanup_after_db_failure_and_migration_preservation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1) Verify Alembic 0003 -> 0004 migration preserves pre-existing students and facilities
    db_path = tmp_path / "mig_preserve.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    alembic_cfg = Config(str(Path(BACKEND_DIR) / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(Path(BACKEND_DIR) / "alembic"))
    alembic_cfg.attributes["sqlalchemy_url"] = db_url
    command.upgrade(alembic_cfg, "0003_phase3")
    eng = create_engine(db_url)
    with eng.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO students (roll_number, full_name, department, academic_year, section, is_active, is_demo_record, created_at, updated_at) "
                "VALUES ('99TS001', 'Migration Test Student', 'CSE', 2, 'A', 1, 1, '2026-01-01', '2026-01-01')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO facilities (facility_code, qr_token, facility_name, block_name, floor_label, room_number, location_key, facility_type, is_active, created_at, updated_at) "
                "VALUES ('FAC-MIG1234', 'tok123', 'Migration Room', 'Block X', 'Floor 1', '101', 'block x|floor 1|101', 'Classroom', 1, '2026-01-01', '2026-01-01')"
            )
        )
    eng.dispose()

    mig_engine = create_engine(db_url)
    try:
        tables = run_migrations(target_engine=mig_engine, database_url=db_url)
        assert "complaint_attachments" in tables
    finally:
        mig_engine.dispose()
    eng2 = create_engine(db_url)
    try:
        with eng2.connect() as conn:
            stu_count = conn.execute(text("SELECT COUNT(*) FROM students WHERE roll_number = '99TS001'")).scalar_one()
            fac_count = conn.execute(text("SELECT COUNT(*) FROM facilities WHERE facility_code = 'FAC-MIG1234'")).scalar_one()
            assert stu_count == 1
            assert fac_count == 1
            cols = {c["name"] for c in inspect(eng2).get_columns("complaints")}
            assert {"category", "is_sensitive", "facility_code_snapshot", "idempotency_key"} <= cols
    finally:
        eng2.dispose()

    # 2) Verify failed DB commit deletes already-written uploaded image files cleanly
    from sqlalchemy.orm import sessionmaker

    fail_db_url = f"sqlite:///{(tmp_path / 'fail_cleanup.db').as_posix()}"
    fail_engine = create_engine(fail_db_url)
    run_migrations(target_engine=fail_engine, database_url=fail_db_url)
    SessionLocal = sessionmaker(bind=fail_engine)
    db_sess = SessionLocal()
    try:
        upload_dir = tmp_path / "cleanup_uploads"
        settings = Settings(
            AUTH_MODE="demo",
            DEMO_AUTH_ENABLED=True,
            JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-characters-long",
            PUBLIC_APP_BASE_URL="http://192.168.1.100:3000",
            COMPLAINT_UPLOAD_DIR=str(upload_dir),
            SEED_DEV_MANAGEMENT_EMAIL="admin.dev@demo.campus360.edu",
            SEED_DEV_MANAGEMENT_USERNAME="campus_admin",
            SEED_DEV_MANAGEMENT_PASSWORD="DevAdminTestPassword#2026",
            SEED_DEV_STUDENT_DEFAULT_PIN="246810",
        )
        seed_development_data(db_sess, settings)
        student = db_sess.query(StudentRecord).filter(StudentRecord.roll_number == "23AD001").first()
        assert student is not None

        prepared = [
            validate_and_sanitize_image(
                raw_bytes=_make_image_bytes("PNG"),
                original_filename="evidence.png",
                settings=settings,
            )
        ]

        def _boom():
            raise RuntimeError("Simulated DB commit outage")

        monkeypatch.setattr(db_sess, "commit", _boom)
        with pytest.raises(RuntimeError, match="Simulated DB commit outage"):
            create_complaint(
                db_sess,
                student=student,
                payload=ComplaintCreateValidated(
                    facility_code="FAC-B204AD9X",
                    category=ComplaintCategory.ELECTRICAL,
                    title="Cleanup failure simulation",
                    description="Verifying uploaded files are removed when DB commit fails.",
                ),
                prepared_files=prepared,
                settings=settings,
            )

        assert list(upload_dir.glob("*")) == []
        assert db_sess.query(Complaint).count() == 0
    finally:
        db_sess.close()
        fail_engine.dispose()
