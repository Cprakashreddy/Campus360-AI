"""Phase 1 tests for health API, DB initialization, CORS, and config guardrails."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.init_db import init_db
from app.db.session import create_db_engine, get_db, prepare_database_url
from app.main import app


def test_init_db_creates_expected_tables(tmp_path: Path) -> None:
    db_file = tmp_path / "schema_check.db"
    test_engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    try:
        tables = init_db(test_engine)
        assert set(tables) == {
            "ai_review_feedback",
            "category_department_mappings",
            "complaint_ai_analyses",
            "complaint_attachments",
            "complaint_duplicate_links",
            "complaint_escalations",
            "complaint_feedback",
            "complaint_progress_notes",
            "complaint_status_logs",
            "complaints",
            "departments",
            "email_delivery_logs",
            "facilities",
            "management_users",
            "notifications",
            "platform_settings",
            "report_audit_logs",
            "settings_audit_logs",
            "sla_policies",
            "students",
        }
    finally:
        test_engine.dispose()


def test_sqlite_foreign_keys_enabled(test_db_session: Session) -> None:
    fk_state = test_db_session.execute(text("PRAGMA foreign_keys")).scalar_one()
    assert fk_state == 1


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "Campus360 AI"
    assert data["tagline"] == "Scan. Report. Resolve."
    assert data["health_url"] == "/api/v1/health"


def test_health_v1_endpoint_returns_healthy_db_and_posture(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "healthy"
    assert data["service"] == "Campus360 AI"
    assert data["tagline"] == "Scan. Report. Resolve."
    assert data["database"]["status"] == "connected"
    assert data["database"]["dialect"] == "sqlite"
    assert data["database"]["tables_count"] == 20
    assert data["security"]["supported_roles"] == ["student", "management"]
    assert data["security"]["roll_number_only_login_allowed"] is False


def test_root_health_alias(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_cors_allows_configured_frontend_origin(client: TestClient) -> None:
    response = client.get(
        "/api/v1/health",
        headers={"Origin": "http://localhost:3000"},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_health_returns_503_when_database_fails() -> None:
    class BrokenSession:
        def get_bind(self):
            return None

        def execute(self, _stmt):
            raise RuntimeError("Simulated database outage")

    def _broken_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = _broken_db
    try:
        with TestClient(app) as broken_client:
            response = broken_client.get("/api/v1/health")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "degraded"
        assert data["database"]["status"] == "error"
    finally:
        app.dependency_overrides.clear()


def test_production_rejects_demo_auth() -> None:
    with pytest.raises(ValidationError, match="Demo authentication cannot be enabled"):
        Settings(
            APP_ENV="production",
            AUTH_MODE="demo",
            DEMO_AUTH_ENABLED=True,
            JWT_SECRET_KEY="a" * 32,
            PUBLIC_APP_BASE_URL="https://campus360.example.edu",
        )


def test_production_rejects_localhost_qr_url() -> None:
    with pytest.raises(ValidationError, match="not localhost"):
        Settings(
            APP_ENV="production",
            AUTH_MODE="production",
            DEMO_AUTH_ENABLED=False,
            JWT_SECRET_KEY="a" * 32,
            PUBLIC_APP_BASE_URL="http://localhost:3000",
        )


def test_qr_mobile_ready_flag_rejects_loopback() -> None:
    localhost_cfg = Settings(PUBLIC_APP_BASE_URL="http://127.0.0.1:3000")
    lan_cfg = Settings(PUBLIC_APP_BASE_URL="http://192.168.1.50:3000")

    assert localhost_cfg.is_qr_base_url_mobile_ready is False
    assert lan_cfg.is_qr_base_url_mobile_ready is True


def test_prepare_database_url_normalizes_cloud_postgres_drivers() -> None:
    assert prepare_database_url("postgres://u:p@db.example:5432/campus360").startswith(
        "postgresql+psycopg://"
    )
    assert prepare_database_url("postgresql://u:p@db.example:5432/campus360").startswith(
        "postgresql+psycopg://"
    )
    assert prepare_database_url("postgresql+psycopg://u:p@db.example:5432/campus360").startswith(
        "postgresql+psycopg://"
    )
