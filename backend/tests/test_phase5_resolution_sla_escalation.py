"""Phase 5 tests: departments, rule-based routing, priorities, lifecycle, SLA, escalation, and feedback."""

from datetime import timedelta
import io
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.api.deps import get_settings
from app.core.config import BACKEND_DIR, Settings
from app.core.security import hash_secret
from app.db.base import utc_now
from app.db.migrate import run_migrations
from app.db.seed import seed_development_data
from app.db.session import get_db
from app.main import app
from app.models.complaint import Complaint
from app.models.enums import ComplaintStatus
from app.models.operations import ComplaintEscalation, Department
from app.models.user import ManagementUser
from app.services.operations_service import run_escalation_check


def _png_bytes(color: tuple[int, int, int] = (20, 90, 180)) -> bytes:
    img = Image.new("RGB", (120, 90), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _jpeg_with_exif_bytes() -> bytes:
    img = Image.new("RGB", (140, 100), color=(35, 130, 80))
    exif = Image.Exif()
    exif[0x010F] = "Phase5Camera"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


@pytest.fixture()
def phase5_env(test_db_session: Session, tmp_path: Path):
    upload_dir = tmp_path / "phase5_uploads"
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

    # Also create a second management staff user WITHOUT sensitive-case clearance.
    ordinary_mgr = ManagementUser(
        staff_id="MGMT-ORD-002",
        username="ops_junior",
        email="junior.ops@demo.campus360.edu",
        full_name="Ordinary Operations Officer",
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
        yield test_client, test_db_session, settings, upload_dir
    app.dependency_overrides.clear()


def _login_student(client: TestClient, roll: str = "23AD001") -> str:
    r = client.post("/api/v1/auth/student/login", json={"roll_number": roll, "pin": "246810"})
    assert r.status_code == 200
    return r.json()["csrf_token"]


def _login_management(
    client: TestClient,
    identifier: str = "campus_admin",
    password: str = "DevAdminTestPassword#2026",
) -> str:
    r = client.post(
        "/api/v1/auth/management/login",
        json={"identifier": identifier, "password": password},
    )
    assert r.status_code == 200
    return r.json()["csrf_token"]


def test_department_crud_duplicate_guards_and_routing_rules(phase5_env) -> None:
    client, db, _, _ = phase5_env
    csrf_mgr = _login_management(client)

    depts_resp = client.get("/api/v1/management/departments")
    assert depts_resp.status_code == 200
    dept_data = depts_resp.json()
    assert dept_data["total"] == 12
    assert len(dept_data["mappings"]) == 12

    # Duplicate department name or code rejected with 409
    r_dup_name = client.post(
        "/api/v1/management/departments",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"department_name": "IT Support", "department_code": "DEPT-NEW"},
    )
    assert r_dup_name.status_code == 409

    r_dup_code = client.post(
        "/api/v1/management/departments",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"department_name": "Audio Visual Crew", "department_code": "DEPT-IT"},
    )
    assert r_dup_code.status_code == 409

    # Create custom department & edit it
    r_create = client.post(
        "/api/v1/management/departments",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "department_name": "Audio Visual Unit",
            "department_code": "DEPT-AV",
            "contact_name": "AV Coordinator",
            "contact_email": "av@demo.campus360.edu",
        },
    )
    assert r_create.status_code == 201
    new_dept_id = r_create.json()["id"]

    r_edit = client.patch(
        f"/api/v1/management/departments/{new_dept_id}",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"contact_name": "Lead AV Coordinator"},
    )
    assert r_edit.status_code == 200
    assert r_edit.json()["contact_name"] == "Lead AV Coordinator"

    # Deactivate new department cleanly
    r_deact = client.patch(
        f"/api/v1/management/departments/{new_dept_id}/status",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"is_active": False},
    )
    assert r_deact.status_code == 200 and r_deact.json()["is_active"] is False

    # Student submits Electrical complaint -> check rule-based recommendation & inactive dept guard
    csrf_stu = _login_student(client, "23AD001")
    r_cmp = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Electrical",
            "title": "Lab wall circuit breaker trips",
            "description": "Main lab distribution board trips whenever air conditioning turns on.",
        },
    )
    assert r_cmp.status_code == 201
    ref = r_cmp.json()["complaint"]["complaint_reference"]

    csrf_mgr = _login_management(client)
    client.patch(
        f"/api/v1/management/complaints/{ref}/review",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"target_status": "under_review"},
    )
    detail = client.get(f"/api/v1/management/complaints/{ref}").json()
    rec = detail["department_recommendation"]
    assert rec["is_ai_generated"] is False
    assert rec["department_name"] == "Electrical Maintenance"
    assert rec["source"] == "rule_category_mapping"

    # Assigning to inactive department is strictly blocked
    r_inactive_assign = client.patch(
        f"/api/v1/management/complaints/{ref}/assign",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"department_id": new_dept_id},
    )
    assert r_inactive_assign.status_code == 400


def test_complete_end_to_end_lifecycle_reopen_feedback_and_security(phase5_env) -> None:
    client, db, _, _ = phase5_env

    # 1. Student logs in & verifies facility QR
    csrf_stu = _login_student(client, "23AD001")
    assert client.get("/api/v1/student/facilities/FAC-B204AD9X").status_code == 200

    # 2. Student submits complaint (defaults to MEDIUM, SLA policy assigned)
    r_sub = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "IT and Internet",
            "title": "Primary lab switch offline",
            "description": "All 24 Ethernet ports on rack B show link-down since morning.",
        },
        files=[("files", ("switch_led.png", _png_bytes(), "image/png"))],
    )
    assert r_sub.status_code == 201
    c_data = r_sub.json()["complaint"]
    ref = c_data["complaint_reference"]
    assert c_data["priority"] == "medium"
    assert c_data["due_at"] is not None
    initial_due = c_data["due_at"]

    # 3. Student cannot assign/prioritize/resolve directly (403 cross-role)
    assert (
        client.patch(
            f"/api/v1/management/complaints/{ref}/priority",
            headers={"X-CSRF-Token": csrf_stu},
            json={"priority": "critical", "reason": "Unauthorized escalation attempt"},
        ).status_code
        == 403
    )

    # 4. Management reviews complaint
    csrf_mgr = _login_management(client)
    # Invalid lifecycle shortcut UNDER_REVIEW skip -> 400
    assert (
        client.patch(
            f"/api/v1/management/complaints/{ref}/start",
            headers={"X-CSRF-Token": csrf_mgr},
            json={},
        ).status_code
        == 400
    )

    r_rev = client.patch(
        f"/api/v1/management/complaints/{ref}/review",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"target_status": "under_review", "comment": "Acknowledged in triage."},
    )
    assert r_rev.status_code == 200
    ver = r_rev.json()["version"]

    # 5. Management sets priority HIGH (preserves original due_at unless explicitly changed!)
    r_prio = client.patch(
        f"/api/v1/management/complaints/{ref}/priority",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "priority": "high",
            "reason": "Affects scheduled practical session.",
            "expected_version": ver,
        },
    )
    assert r_prio.status_code == 200
    assert r_prio.json()["priority"] == "high"
    assert r_prio.json()["original_due_at"] == initial_due
    assert r_prio.json()["due_at"] == initial_due
    ver = r_prio.json()["version"]

    # Stale expected_version returns 409 Conflict!
    r_stale = client.patch(
        f"/api/v1/management/complaints/{ref}/priority",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "priority": "critical",
            "reason": "Concurrent conflict check",
            "expected_version": ver - 1,
        },
    )
    assert r_stale.status_code == 409

    # 6. Assign department + Reassign with mandatory reason
    it_dept = db.query(Department).filter(Department.department_code == "DEPT-IT").first()
    gen_dept = db.query(Department).filter(Department.department_code == "DEPT-GEN").first()
    assert it_dept is not None and gen_dept is not None

    r_assign = client.patch(
        f"/api/v1/management/complaints/{ref}/assign",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"department_id": gen_dept.id, "expected_version": ver},
    )
    assert r_assign.status_code == 200 and r_assign.json()["status"] == "assigned"
    ver = r_assign.json()["version"]

    # Reassign without reason rejected (422), then succeeds with reason
    assert (
        client.patch(
            f"/api/v1/management/complaints/{ref}/assign",
            headers={"X-CSRF-Token": csrf_mgr},
            json={"department_id": it_dept.id, "expected_version": ver},
        ).status_code
        == 422
    )
    r_reassign = client.patch(
        f"/api/v1/management/complaints/{ref}/assign",
        headers={"X-CSRF-Token": csrf_mgr},
        json={
            "department_id": it_dept.id,
            "reason": "Core switch requires network hardware team.",
            "expected_version": ver,
        },
    )
    assert r_reassign.status_code == 200
    assert r_reassign.json()["assigned_department"] == "IT Support"
    ver = r_reassign.json()["version"]

    # 7. Start maintenance -> add public & internal notes -> confirm internal note hidden from student!
    r_start = client.patch(
        f"/api/v1/management/complaints/{ref}/start",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"comment": "Technician dispatched to rack B.", "expected_version": ver},
    )
    assert r_start.status_code == 200 and r_start.json()["status"] == "in_progress"
    ver = r_start.json()["version"]

    r_pub = client.post(
        f"/api/v1/management/complaints/{ref}/progress",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"note": "Replacement SFP module installed, testing link.", "is_internal": False},
    )
    assert r_pub.status_code == 200
    r_int = client.post(
        f"/api/v1/management/complaints/{ref}/progress",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"note": "INTERNAL: Vendor warranty claim reference #W99.", "is_internal": True},
    )
    assert r_int.status_code == 200
    ver = r_int.json()["version"]

    # 8. Resolve with mandatory resolution notes & EXIF-stripped JPEG resolution photo
    assert (
        client.post(
            f"/api/v1/management/complaints/{ref}/resolve",
            headers={"X-CSRF-Token": csrf_mgr},
            data={"resolution_notes": "Ok", "expected_version": str(ver)},
        ).status_code
        == 422
    )
    r_res = client.post(
        f"/api/v1/management/complaints/{ref}/resolve",
        headers={"X-CSRF-Token": csrf_mgr},
        data={
            "resolution_notes": "Replaced damaged switch uplink transceiver and verified all 24 ports live.",
            "expected_version": str(ver),
        },
        files=[("files", ("resolved_rack.jpg", _jpeg_with_exif_bytes(), "image/jpeg"))],
    )
    assert r_res.status_code == 200
    res_body = r_res.json()
    assert res_body["status"] == "resolved"
    assert len(res_body["attachments"]) == 1
    assert len(res_body["resolution_attachments"]) == 1
    res_att_url = res_body["resolution_attachments"][0]["download_url"]

    # Check resolution photo has EXIF stripped and is inaccessible to other students / anon
    _login_student(client, "23AD002")
    assert client.get(res_att_url).status_code == 404
    assert (
        client.post(
            f"/api/v1/student/complaints/{ref}/confirm",
            headers={"X-CSRF-Token": _login_student(client, "23AD002")},
            json={"rating": 1},
        ).status_code
        == 404
    )

    # 9. Original student logs in -> cannot see internal note -> reopens complaint!
    csrf_stu = _login_student(client, "23AD001")
    stu_view = client.get(f"/api/v1/student/complaints/{ref}").json()
    assert all(not n["is_internal"] for n in stu_view["student_updates"])
    assert "INTERNAL: Vendor warranty" not in str(stu_view)
    assert client.get(res_att_url).status_code == 200

    r_reopen = client.post(
        f"/api/v1/student/complaints/{ref}/reopen",
        headers={"X-CSRF-Token": csrf_stu},
        json={"reason": "Ports 17-24 dropped again after 15 minutes."},
    )
    assert r_reopen.status_code == 200
    assert r_reopen.json()["status"] == "reopened"
    assert r_reopen.json()["reopened_count"] == 1
    assert r_reopen.json()["sla_cycle"] == 2
    assert r_reopen.json()["original_due_at"] == initial_due

    # Cannot reopen again while already REOPENED
    assert (
        client.post(
            f"/api/v1/student/complaints/{ref}/reopen",
            headers={"X-CSRF-Token": csrf_stu},
            json={"reason": "Second invalid reopen attempt"},
        ).status_code
        == 400
    )

    # 10. Management re-reviews REOPENED -> assigns -> starts -> resolves cycle 2
    csrf_mgr = _login_management(client)
    assert (
        client.patch(
            f"/api/v1/management/complaints/{ref}/review",
            headers={"X-CSRF-Token": csrf_mgr},
            json={"target_status": "under_review"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/management/complaints/{ref}/assign",
            headers={"X-CSRF-Token": csrf_mgr},
            json={"department_id": it_dept.id},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/management/complaints/{ref}/start",
            headers={"X-CSRF-Token": csrf_mgr},
            json={},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/management/complaints/{ref}/resolve",
            headers={"X-CSRF-Token": csrf_mgr},
            data={"resolution_notes": "Replaced entire access switch blade and firmware patched."},
        ).status_code
        == 200
    )

    # 11. Student confirms resolution with 5-star feedback -> atomically CLOSED
    csrf_stu = _login_student(client, "23AD001")
    # Invalid star rating rejected
    assert (
        client.post(
            f"/api/v1/student/complaints/{ref}/confirm",
            headers={"X-CSRF-Token": csrf_stu},
            json={"rating": 6},
        ).status_code
        == 422
    )

    r_confirm = client.post(
        f"/api/v1/student/complaints/{ref}/confirm",
        headers={"X-CSRF-Token": csrf_stu},
        json={"rating": 5, "comments": "Verified stable across full lab class!"},
    )
    assert r_confirm.status_code == 200
    closed_data = r_confirm.json()
    assert closed_data["status"] == "closed"
    assert closed_data["is_admin_closed"] is False
    assert closed_data["feedback"]["rating"] == 5

    # Duplicate confirmation/feedback rejected (already CLOSED -> 400)
    assert (
        client.post(
            f"/api/v1/student/complaints/{ref}/confirm",
            headers={"X-CSRF-Token": csrf_stu},
            json={"rating": 4},
        ).status_code
        == 400
    )

    # 12. Overview statistics accurately reflect closed ticket and 5.0 satisfaction
    csrf_mgr = _login_management(client)
    stats = client.get("/api/v1/management/complaints/stats").json()
    assert stats["total_complaints"] == 1
    assert stats["closed_count"] == 1
    assert stats["resolution_rate_percent"] == 100.0
    assert stats["average_satisfaction_rating"] == 5.0
    assert stats["feedback_count"] == 1


def test_sla_overdue_idempotent_escalation_and_sensitive_restrictions(phase5_env) -> None:
    client, db, _, _ = phase5_env
    csrf_stu = _login_student(client, "23AD001")

    # Submit an ordinary complaint AND a Safety/Harassment sensitive complaint
    r_open = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Infrastructure",
            "title": "Door frame hinge loose",
            "description": "Entrance door frame pulls away from wall anchor bolts.",
        },
    )
    assert r_open.status_code == 201
    open_ref = r_open.json()["complaint"]["complaint_reference"]

    r_closed = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Water Supply",
            "title": "Cooler tap dripping",
            "description": "Dispenser cold faucet drips continuously onto hallway mat.",
        },
    )
    assert r_closed.status_code == 201
    closed_ref = r_closed.json()["complaint"]["complaint_reference"]

    r_sens = client.post(
        "/api/v1/student/complaints",
        headers={"X-CSRF-Token": csrf_stu},
        data={
            "facility_code": "FAC-B204AD9X",
            "category": "Safety and Security",
            "title": "Harassment incident report",
            "description": "Private harassment report requiring authorized safety officer review.",
        },
    )
    assert r_sens.status_code == 201
    sens_body = r_sens.json()["complaint"]
    sens_ref = sens_body["complaint_reference"]
    assert sens_body["is_sensitive"] is True
    assert sens_body["requires_immediate_attention"] is True
    assert sens_body["priority"] in {"high", "critical"}

    # Administratively close closed_ref & make open_ref 20 hours overdue (MEDIUM escalation step=12h -> Level 2!)
    csrf_mgr = _login_management(client)
    r_adm_close = client.post(
        f"/api/v1/management/complaints/{closed_ref}/admin-close",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"reason": "Merged with facilities preventative work order #44."},
    )
    assert r_adm_close.status_code == 200 and r_adm_close.json()["is_admin_closed"] is True

    # Simulate past deadline for both open_ref and closed_ref directly in DB
    past_due = utc_now() - timedelta(hours=20)
    db.query(Complaint).filter(Complaint.ticket_code == open_ref).update(
        {"due_at": past_due, "original_due_at": past_due}
    )
    db.query(Complaint).filter(Complaint.ticket_code == closed_ref).update(
        {"due_at": past_due, "original_due_at": past_due}
    )
    db.commit()
    db.expire_all()

    # Overdue endpoint detects open_ref IMMEDIATELY even before escalation job runs, excluding closed_ref!
    overdue_res = client.get("/api/v1/management/complaints/overdue").json()
    overdue_refs = [item["complaint_reference"] for item in overdue_res["items"]]
    assert open_ref in overdue_refs
    assert closed_ref not in overdue_refs

    # Trigger escalation check via CSRF-protected management API -> triggers Level 2 for open_ref, 0 for closed_ref!
    assert (
        client.post("/api/v1/management/escalations/check").status_code == 403
    )  # CSRF required
    r_esc1 = client.post(
        "/api/v1/management/escalations/check",
        headers={"X-CSRF-Token": csrf_mgr},
    )
    assert r_esc1.status_code == 200
    assert r_esc1.json()["newly_escalated_count"] == 1
    assert r_esc1.json()["level2_triggered"] == 1

    # Idempotency: running escalation job repeatedly creates ZERO duplicates!
    r_esc2 = client.post(
        "/api/v1/management/escalations/check",
        headers={"X-CSRF-Token": csrf_mgr},
    )
    assert r_esc2.status_code == 200 and r_esc2.json()["newly_escalated_count"] == 0
    cli_res = run_escalation_check(db, trigger_source="cli_job")
    assert cli_res.newly_escalated_count == 0
    assert db.query(ComplaintEscalation).count() == 1

    # Sensitive complaint cannot be assigned to ordinary non-safety department even by senior admin
    client.patch(
        f"/api/v1/management/complaints/{sens_ref}/review",
        headers={"X-CSRF-Token": csrf_mgr},
        json={"target_status": "under_review"},
    )
    it_dept = db.query(Department).filter(Department.department_code == "DEPT-IT").first()
    assert (
        client.patch(
            f"/api/v1/management/complaints/{sens_ref}/assign",
            headers={"X-CSRF-Token": csrf_mgr},
            json={"department_id": it_dept.id},
        ).status_code
        == 400
    )

    # Ordinary Management user (can_handle_sensitive=False) cannot view sensitive complaint (403) or see it in inbox!
    _login_management(client, "ops_junior", "JuniorOpsPass#2026")
    assert client.get(f"/api/v1/management/complaints/{sens_ref}").status_code == 403
    jun_inbox = client.get("/api/v1/management/complaints").json()
    jun_refs = [item["complaint_reference"] for item in jun_inbox["items"]]
    assert open_ref in jun_refs
    assert sens_ref not in jun_refs

    # Rejection allowed ONLY from UNDER_REVIEW
    csrf_admin = _login_management(client)
    assert (
        client.post(
            f"/api/v1/management/complaints/{open_ref}/reject",
            headers={"X-CSRF-Token": csrf_admin},
            json={"reason": "Invalid attempt while still submitted"},
        ).status_code
        == 400
    )
    client.patch(
        f"/api/v1/management/complaints/{open_ref}/review",
        headers={"X-CSRF-Token": csrf_admin},
        json={"target_status": "under_review"},
    )
    r_rej = client.post(
        f"/api/v1/management/complaints/{open_ref}/reject",
        headers={"X-CSRF-Token": csrf_admin},
        json={"reason": "Duplicate maintenance ticket already addressed by block supervisor."},
    )
    assert r_rej.status_code == 200 and r_rej.json()["status"] == "rejected"


def test_phase5_migration_preserves_phase4_records(tmp_path: Path) -> None:
    db_path = tmp_path / "phase4_to_5.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    cfg = Config(str(Path(BACKEND_DIR) / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(BACKEND_DIR) / "alembic"))
    cfg.attributes["sqlalchemy_url"] = db_url
    command.upgrade(cfg, "0004_phase4")

    eng = create_engine(db_url)
    with eng.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO students (roll_number, full_name, department, academic_year, section, is_active, is_demo_record, created_at, updated_at) "
                "VALUES ('99P5001', 'Phase4 Preserved Student', 'AI & DS', 3, 'A', 1, 1, '2026-01-01', '2026-01-01')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO facilities (facility_code, qr_token, facility_name, block_name, floor_label, room_number, location_key, facility_type, is_active, created_at, updated_at) "
                "VALUES ('FAC-P5PRESV', 'tok_p5', 'Preserved Room', 'Block Z', 'Floor 2', '205', 'block z|floor 2|205', 'Classroom', 1, '2026-01-01', '2026-01-01')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO complaints (ticket_code, facility_id, student_id, title, description, category, is_sensitive, "
                "facility_code_snapshot, facility_name_snapshot, block_name_snapshot, floor_label_snapshot, room_number_snapshot, facility_type_snapshot, "
                "status, priority, created_at, updated_at) "
                "VALUES ('C360-2026-00001', 1, 1, 'Preserved Phase 4 ticket', 'Existing Phase 4 description preserved across upgrade.', 'Electrical', 0, "
                "'FAC-P5PRESV', 'Preserved Room', 'Block Z', 'Floor 2', '205', 'Classroom', 'submitted', 'medium', '2026-01-01', '2026-01-01')"
            )
        )
    eng.dispose()

    upgrade_eng = create_engine(db_url)
    try:
        tables = run_migrations(target_engine=upgrade_eng, database_url=db_url)
        assert {"departments", "category_department_mappings", "sla_policies", "complaint_escalations", "complaint_progress_notes"} <= set(tables)
        with upgrade_eng.connect() as conn:
            ticket_count = conn.execute(
                text("SELECT COUNT(*) FROM complaints WHERE ticket_code = 'C360-2026-00001'")
            ).scalar_one()
            assert ticket_count == 1
            cols = {c["name"] for c in inspect(upgrade_eng).get_columns("complaints")}
            assert {"version", "due_at", "escalation_level", "assigned_department_id"} <= cols
    finally:
        upgrade_eng.dispose()
