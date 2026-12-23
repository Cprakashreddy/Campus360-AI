"""Pytest fixtures providing an isolated SQLite database and FastAPI TestClient."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.rate_limit import auth_rate_limiter, complaint_rate_limiter
from app.db.init_db import init_db
from app.db.session import create_db_engine, get_db
from app.main import app


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> Generator[None, None, None]:
    """Ensure sliding-window rate limits do not leak across test cases."""
    auth_rate_limiter.reset()
    complaint_rate_limiter.reset()
    yield
    auth_rate_limiter.reset()
    complaint_rate_limiter.reset()


@pytest.fixture()
def test_db_session(tmp_path: Path) -> Generator[Session, None, None]:
    """Create an isolated temporary SQLite DB with initialized Campus360 schema."""
    db_file = tmp_path / "test_campus360.db"
    test_engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    init_db(test_engine)

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        test_engine.dispose()


@pytest.fixture()
def client(test_db_session: Session) -> Generator[TestClient, None, None]:
    """Provide FastAPI TestClient wired to the isolated SQLite test DB."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield test_db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def dev_settings() -> Settings:
    """Return baseline non-env-mutated development settings."""
    return Settings()
