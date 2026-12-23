"""Phase 3 tests: campus facilities, bulk CSV/XLSX imports, QR generation/decoding, and RBAC."""

from collections.abc import Generator
from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from alembic import command
from alembic.config import Config
import cv2
from fastapi.testclient import TestClient
import numpy as np
from openpyxl import Workbook, load_workbook
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, Settings, get_settings
from app.db.migrate import run_migrations
from app.db.seed import seed_development_data, seed_facilities_data
from app.db.session import create_db_engine, get_db
from app.main import app
from app.models.facility import Facility
from app.models.user import StudentRecord


def _phase3_demo_settings(**overrides) -> Settings:
    defaults = dict(
        APP_ENV="development",
        AUTH_MODE="demo",
        DEMO_AUTH_ENABLED=True,
        PRODUCTION_AUTH_PROVIDER_CONFIGURED=False,
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-characters-long",
        PUBLIC_APP_BASE_URL="http://192.168.1.100:3000",
        SEED_DEV_MANAGEMENT_EMAIL="admin.test@demo.campus360.edu",
        SEED_DEV_MANAGEMENT_USERNAME="test_admin",
        SEED_DEV_MANAGEMENT_PASSWORD="TestAdminPassword!1",
        SEED_DEV_STUDENT_DEFAULT_PIN="246810",
    )
    defaults.update(overrides)
    return Settings(**defaults)


@pytest.fixture()
def phase3_client(test_db_session: Session) -> Generator[tuple[TestClient, Settings, Session], None, None]:
    cfg = _phase3_demo_settings()
    seed_development_data(test_db_session, cfg)

    def _override_get_db() -> Generator[Session, None, None]:
        yield test_db_session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = lambda: cfg
    with TestClient(app) as test_client:
        yield test_client, cfg, test_db_session
    app.dependency_overrides.clear()


def _login_management(test_client: TestClient) -> str:
    res = test_client.post(
        "/api/v1/auth/management/login",
        json={"identifier": "test_admin", "password": "TestAdminPassword!1"},
    )
    assert res.status_code == 200
    return res.cookies["campus360_csrf"]


def _login_student(test_client: TestClient, roll: str = "23AD001") -> str:
    res = test_client.post(
        "/api/v1/auth/student/login",
        json={"roll_number": roll, "pin": "246810"},
    )
    assert res.status_code == 200
    return res.cookies["campus360_csrf"]


def _decode_qr_png(png_bytes: bytes) -> str:
    arr = np.frombuffer(png_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    assert img is not None
    detector = cv2.QRCodeDetector()
    decoded, _points, _straight = detector.detectAndDecode(img)
    return decoded


def test_seed_facilities_is_idempotent_and_preserves_students(test_db_session: Session) -> None:
    cfg = _phase3_demo_settings()
    # Seed students & management first
    seed_development_data(test_db_session, cfg)
    student = test_db_session.query(StudentRecord).filter(StudentRecord.roll_number == "23AD001").one()
    student.full_name = "Custom Preserved Name"
    test_db_session.add(student)
    test_db_session.commit()

    # Re-run facilities seed standalone twice
    first = seed_facilities_data(test_db_session, cfg)
    second = seed_facilities_data(test_db_session, cfg)
    assert first["facilities_created"] == 0  # already seeded in seed_development_data
    assert second["facilities_created"] == 0

    all_facilities = test_db_session.query(Facility).all()
    assert len(all_facilities) == 18
    assert any(not f.is_active for f in all_facilities)
    assert any(f.facility_type == "Computer Laboratory" for f in all_facilities)
    assert any(f.facility_type == "Library" for f in all_facilities)
    assert any(f.facility_type == "Canteen" for f in all_facilities)
    assert any(f.facility_type == "Drinking Water Facility" for f in all_facilities)

    preserved = test_db_session.query(StudentRecord).filter(StudentRecord.roll_number == "23AD001").one()
    assert preserved.full_name == "Custom Preserved Name"


def test_phase3_migration_preserves_existing_facilities(tmp_path: Path) -> None:
    db_file = tmp_path / "phase2_upgrade.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    alembic_cfg = Config(str(Path(BACKEND_DIR) / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(Path(BACKEND_DIR) / "alembic"))
    alembic_cfg.attributes["sqlalchemy_url"] = db_url
    command.upgrade(alembic_cfg, "0002_phase2")

    eng = create_db_engine(db_url)
    try:
        with eng.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO facilities (facility_code, qr_token, block_name, floor_label, room_number, facility_type, default_department, is_active, created_at, updated_at) "
                    "VALUES ('FAC-LEGACY01', 'tok-legacy01', 'Block Z', '1st Floor', 'Z-101', 'Classroom', 'CSE', 1, '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
                )
            )

        run_migrations(eng, db_url)
        with eng.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT facility_code, facility_name, location_key "
                    "FROM facilities WHERE facility_code='FAC-LEGACY01'"
                )
            ).fetchone()
        assert row is not None
        assert row[0] == "FAC-LEGACY01"
        assert row[1] == "Campus Facility"
        assert row[2] == "block z|1st floor|z-101"
    finally:
        eng.dispose()


def test_facility_crud_duplicate_prevention_immutable_code_and_filtering(phase3_client) -> None:
    client, _cfg, _db = phase3_client
    csrf = _login_management(client)

    # Stats check on 18 seeded facilities
    stats_res = client.get("/api/v1/management/facilities/stats")
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_facilities"] == 18
    assert stats["active_facilities"] == 17
    assert stats["inactive_facilities"] == 1
    assert stats["total_buildings"] >= 5
    assert stats["classrooms_count"] == 3
    assert stats["laboratories_count"] == 5

    # Create new facility
    create_res = client.post(
        "/api/v1/management/facilities",
        json={
            "facility_name": "Cyber Security Research Lab",
            "block_name": "Innovation Annex",
            "floor_label": "4th Floor",
            "room_number": "401",
            "facility_type": "Computer Laboratory",
            "department": "CSE",
            "description": "Dedicated security & forensics workstation lab",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert create_res.status_code == 201
    created = create_res.json()
    original_code = created["facility_code"]
    assert original_code.startswith("FAC-")
    assert created["qr_target_url"] == f"http://192.168.1.100:3000/report/{original_code}"

    # Duplicate physical location (case/whitespace variation) rejected with 409
    dup_res = client.post(
        "/api/v1/management/facilities",
        json={
            "facility_name": "Duplicate Attempt Lab",
            "block_name": "  innovation  annex ",
            "floor_label": "4TH FLOOR",
            "room_number": " 401 ",
            "facility_type": "Classroom",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert dup_res.status_code == 409

    # Edit display name & description -> facility_code must remain immutable
    edit_res = client.patch(
        f"/api/v1/management/facilities/{created['id']}",
        json={
            "facility_name": "Cyber Defense & SOC Lab",
            "description": "Updated lab name and purpose",
            "facility_code": "FAC-TAMPERED",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert edit_res.status_code == 200
    edited = edit_res.json()
    assert edited["facility_name"] == "Cyber Defense & SOC Lab"
    assert edited["facility_code"] == original_code

    # Detail lookup
    detail_res = client.get(f"/api/v1/management/facilities/{created['id']}")
    assert detail_res.status_code == 200
    assert detail_res.json()["facility_code"] == original_code

    # Search & filter
    search_res = client.get("/api/v1/management/facilities?search=Cyber+Defense")
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1

    filter_res = client.get(
        "/api/v1/management/facilities?facility_type=Computer+Laboratory&status=active"
    )
    assert filter_res.status_code == 200
    assert filter_res.json()["total"] == 3

    # Deactivate & reactivate facility
    deact = client.patch(
        f"/api/v1/management/facilities/{created['id']}/status",
        json={"is_active": False},
        headers={"X-CSRF-Token": csrf},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    react = client.patch(
        f"/api/v1/management/facilities/{created['id']}/status",
        json={"is_active": True},
        headers={"X-CSRF-Token": csrf},
    )
    assert react.status_code == 200
    assert react.json()["is_active"] is True


def test_facility_csv_and_xlsx_templates_and_bulk_import(phase3_client) -> None:
    client, _cfg, _db = phase3_client
    csrf = _login_management(client)

    csv_tpl = client.get("/api/v1/management/facilities/import-template?format=csv")
    assert csv_tpl.status_code == 200
    csv_header = csv_tpl.text.splitlines()[0].lower()
    assert csv_header == "facility_name,building,floor,room_number,facility_type,department,description"

    xlsx_tpl = client.get("/api/v1/management/facilities/import-template?format=xlsx")
    assert xlsx_tpl.status_code == 200
    wb_tpl = load_workbook(BytesIO(xlsx_tpl.content))
    headers = [str(c) for c in next(wb_tpl.active.iter_rows(values_only=True))]
    wb_tpl.close()
    assert headers == [
        "facility_name",
        "building",
        "floor",
        "room_number",
        "facility_type",
        "department",
        "description",
    ]

    # CSV dry-run: 1 valid row, 1 DB duplicate, 1 in-file duplicate, 1 invalid type, 1 formula injection
    csv_payload = (
        "facility_name,building,floor,room_number,facility_type,department,description\n"
        "Robotics Studio,Innovation Block,2nd Floor,210,Engineering Laboratory,MECH,Robotic arms\n"
        "Dup DB Room,Academic Block A,1st Floor,101,Classroom,CSE,Collides with seeded 101\n"
        "Dup In File,Innovation Block,2nd Floor,210,Engineering Laboratory,MECH,Collides with row 2\n"
        "Unknown Room,Innovation Block,2nd Floor,211,Space Observatory,CSE,Invalid facility type\n"
        "=CMD|' /C calc'!A0,Innovation Block,2nd Floor,212,Classroom,CSE,Formula injection\n"
    ).encode("utf-8")

    dry = client.post(
        "/api/v1/management/facilities/import?dry_run=true",
        files={"file": ("locations.csv", csv_payload, "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert dry.status_code == 200
    dry_json = dry.json()
    assert dry_json["dry_run"] is True
    assert dry_json["total_rows"] == 5
    assert dry_json["valid_rows"] == 1
    assert dry_json["imported_count"] == 0
    assert dry_json["error_count"] == 4

    committed = client.post(
        "/api/v1/management/facilities/import?dry_run=false",
        files={"file": ("locations.csv", csv_payload, "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert committed.status_code == 200
    assert committed.json()["imported_count"] == 1

    # Excel (.xlsx) import with 2 valid rows
    wb = Workbook()
    ws = wb.active
    ws.append(["facility_name", "building", "floor", "room_number", "facility_type", "department", "description"])
    ws.append(["Outdoor Basketball Court", "Sports Complex", "Ground Floor", "CRT-01", "Sports Facility", "", "Floodlit court"])
    ws.append(["First Aid & Wellness Bay", "Student Amenities Block", "1st Floor", "MED-101", "Other", "", "Campus wellness room"])
    buf = BytesIO()
    wb.save(buf)
    wb.close()

    xlsx_res = client.post(
        "/api/v1/management/facilities/import?dry_run=false",
        files={
            "file": (
                "locations.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert xlsx_res.status_code == 200
    xlsx_data = xlsx_res.json()
    assert xlsx_data["file_type"] == "xlsx"
    assert xlsx_data["imported_count"] == 2
    assert xlsx_data["error_count"] == 0

    # Verify newly imported facilities received distinct opaque facility codes
    list_res = client.get("/api/v1/management/facilities?page_size=50")
    codes = [item["facility_code"] for item in list_res.json()["items"]]
    assert len(codes) == len(set(codes)) == 21


def test_qr_generation_decoding_downloads_and_localhost_guard(phase3_client) -> None:
    client, _cfg, db = phase3_client
    csrf = _login_management(client)

    facilities = db.query(Facility).filter(Facility.is_active.is_(True)).limit(3).all()
    first = facilities[0]

    # Single PNG download + pixel QR decode verification
    png_res = client.get(f"/api/v1/management/facilities/{first.id}/qr?format=png")
    assert png_res.status_code == 200
    assert png_res.headers["content-type"] == "image/png"
    assert f"campus360-qr-{first.facility_code}.png" in png_res.headers["content-disposition"]

    decoded_url = _decode_qr_png(png_res.content)
    expected_url = f"http://192.168.1.100:3000/report/{first.facility_code}"
    assert decoded_url == expected_url
    assert "localhost" not in decoded_url
    assert "127.0.0.1" not in decoded_url
    assert "pin" not in decoded_url.lower()

    # Single SVG download + valid XML verification
    svg_res = client.get(f"/api/v1/management/facilities/{first.id}/qr?format=svg")
    assert svg_res.status_code == 200
    assert "image/svg+xml" in svg_res.headers["content-type"]
    root = ET.fromstring(svg_res.content)
    assert root.tag.endswith("svg")

    # Bulk ZIP download containing all selected decoded QR PNGs
    selected_ids = [f.id for f in facilities]
    zip_res = client.post(
        "/api/v1/management/facilities/qr/bulk",
        json={"facility_ids": selected_ids, "format": "png"},
        headers={"X-CSRF-Token": csrf},
    )
    assert zip_res.status_code == 200
    assert zip_res.headers["content-type"] == "application/zip"

    with zipfile.ZipFile(BytesIO(zip_res.content), "r") as zf:
        names = zf.namelist()
        assert len(names) == 3
        decoded_urls = {_decode_qr_png(zf.read(name)) for name in names}
        assert decoded_urls == {
            f"http://192.168.1.100:3000/report/{f.facility_code}" for f in facilities
        }

    # Print sheet endpoint
    sheet_res = client.post(
        "/api/v1/management/facilities/qr/print-sheet",
        json={"facility_ids": selected_ids, "format": "svg"},
        headers={"X-CSRF-Token": csrf},
    )
    assert sheet_res.status_code == 200
    assert len(sheet_res.json()["items"]) == 3

    # Reject localhost PUBLIC_APP_BASE_URL for QR generation
    localhost_cfg = _phase3_demo_settings(PUBLIC_APP_BASE_URL="http://localhost:3000")
    app.dependency_overrides[get_settings] = lambda: localhost_cfg
    blocked_qr = client.get(f"/api/v1/management/facilities/{first.id}/qr?format=png")
    assert blocked_qr.status_code == 400
    assert "localhost" in blocked_qr.json()["detail"].lower()


def test_student_facility_lookup_rbac_and_csrf(phase3_client) -> None:
    client, _cfg, db = phase3_client
    active_facility = db.query(Facility).filter(Facility.is_active.is_(True)).first()
    inactive_facility = db.query(Facility).filter(Facility.is_active.is_(False)).first()
    assert active_facility is not None
    assert inactive_facility is not None

    # Unauthenticated rejections
    assert client.get("/api/v1/management/facilities").status_code == 401
    assert client.get("/api/v1/management/facilities/stats").status_code == 401
    assert client.get(f"/api/v1/management/facilities/{active_facility.id}/qr").status_code == 401
    assert client.get(f"/api/v1/student/facilities/{active_facility.facility_code}").status_code == 401

    # Student authenticated
    stu_csrf = _login_student(client)
    ok_res = client.get(f"/api/v1/student/facilities/{active_facility.facility_code.lower()}")
    assert ok_res.status_code == 200
    data = ok_res.json()
    assert data["facility_code"] == active_facility.facility_code
    assert data["facility_name"] == active_facility.facility_name
    assert data["block_name"] == active_facility.block_name
    assert data["floor_label"] == active_facility.floor_label
    assert data["room_number"] == active_facility.room_number
    assert data["facility_type"] == active_facility.facility_type

    # Invalid / unknown / inactive facility rejections
    assert client.get("/api/v1/student/facilities/FAC-UNKNOWN99").status_code == 404
    assert client.get("/api/v1/student/facilities/invalid!code").status_code == 400
    inactive_res = client.get(f"/api/v1/student/facilities/{inactive_facility.facility_code}")
    assert inactive_res.status_code == 403

    # Cross-role: student blocked from management facility endpoints
    assert client.get("/api/v1/management/facilities").status_code == 403
    assert client.get(f"/api/v1/management/facilities/{active_facility.id}/qr").status_code == 403
    assert (
        client.post(
            "/api/v1/management/facilities",
            json={
                "facility_name": "Blocked Student Attempt",
                "block_name": "Block A",
                "floor_label": "1st Floor",
                "room_number": "999",
                "facility_type": "Classroom",
            },
            headers={"X-CSRF-Token": stu_csrf},
        ).status_code
        == 403
    )

    # Cross-role & CSRF checks for management
    client.cookies.clear()
    _login_management(client)
    assert client.get(f"/api/v1/student/facilities/{active_facility.facility_code}").status_code == 403
    assert (
        client.post(
            "/api/v1/management/facilities",
            json={
                "facility_name": "No CSRF Facility",
                "block_name": "Block A",
                "floor_label": "1st Floor",
                "room_number": "998",
                "facility_type": "Classroom",
            },
        ).status_code
        == 403
    )
