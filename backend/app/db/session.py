"""SQLAlchemy engine, session factory, and connection health helpers."""

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import BACKEND_DIR, get_settings


def prepare_database_url(raw_url: str) -> str:
    """Resolve relative SQLite paths and normalize cloud Postgres schemes for psycopg3."""
    normalized = raw_url.strip()
    if normalized.startswith("postgres://"):
        normalized = "postgresql+psycopg://" + normalized[len("postgres://") :]
    elif normalized.startswith("postgresql://"):
        normalized = "postgresql+psycopg://" + normalized[len("postgresql://") :]

    url = make_url(normalized)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername.startswith("sqlite") and url.database and url.database != ":memory:":
        db_path = Path(url.database)
        if not db_path.is_absolute():
            db_path = (BACKEND_DIR / db_path).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        url = url.set(database=db_path.as_posix())
    return url.render_as_string(hide_password=False)


def create_db_engine(raw_url: str) -> Engine:
    """Create a SQLAlchemy engine tuned for SQLite (dev) or PostgreSQL (prod)."""
    resolved_url = prepare_database_url(raw_url)
    is_sqlite = make_url(resolved_url).drivername.startswith("sqlite")

    if is_sqlite:
        db_engine = create_engine(
            resolved_url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(db_engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return db_engine

    return create_engine(
        resolved_url,
        pool_pre_ping=True,
        future=True,
    )


settings = get_settings()
engine = create_db_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield a managed SQLAlchemy session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_health(db: Session) -> tuple[bool, str, int]:
    """Verify database connectivity with SELECT 1 and return (ok, dialect, table_count)."""
    bind = db.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "unknown"
    try:
        db.execute(text("SELECT 1"))
        table_count = len(inspect(bind).get_table_names()) if bind is not None else 0
        return True, dialect_name, table_count
    except Exception:
        return False, dialect_name, 0
