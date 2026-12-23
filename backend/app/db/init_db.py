"""Database schema initialization helper.

Creates foundational tables in development SQLite (or target PostgreSQL DB)
and validates connectivity. Run directly via:
    python -m app.db.init_db
"""

from sqlalchemy import Engine, inspect

import app.models  # noqa: F401 - ensures all ORM models register with Campus360Base.metadata
from app.db.base import Campus360Base
from app.db.session import engine as default_engine


def init_db(target_engine: Engine | None = None) -> list[str]:
    """Create database tables idempotently and return discovered table names."""
    bind_engine = target_engine or default_engine
    Campus360Base.metadata.create_all(bind=bind_engine)
    return sorted(inspect(bind_engine).get_table_names())


if __name__ == "__main__":
    tables = init_db()
    print(f"Database initialized successfully. Tables ({len(tables)}): {', '.join(tables)}")
