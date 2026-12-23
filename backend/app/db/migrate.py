"""Idempotent Alembic migration runner that preserves existing Phase 1 databases.

Usage:
    python -m app.db.migrate
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect

from app.core.config import BACKEND_DIR
from app.db.session import engine as default_engine
from app.db.session import prepare_database_url


def run_migrations(target_engine: Engine | None = None, database_url: str | None = None) -> list[str]:
    """Upgrade database schema to head, stamping Phase 1 baseline if already initialized."""
    bind_engine = target_engine or default_engine
    resolved_url = prepare_database_url(database_url or str(bind_engine.url))

    alembic_cfg = Config(str(Path(BACKEND_DIR) / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(Path(BACKEND_DIR) / "alembic"))
    alembic_cfg.attributes["sqlalchemy_url"] = resolved_url

    inspector = inspect(bind_engine)
    existing_tables = set(inspector.get_table_names())

    # If Phase 1 tables exist without Alembic tracking, stamp 0001_phase1 without deleting data.
    if "students" in existing_tables and "alembic_version" not in existing_tables:
        command.stamp(alembic_cfg, "0001_phase1")

    command.upgrade(alembic_cfg, "head")
    return sorted(inspect(bind_engine).get_table_names())


if __name__ == "__main__":
    tables = run_migrations()
    print(f"Migrations applied cleanly. Tables ({len(tables)}): {', '.join(tables)}")
