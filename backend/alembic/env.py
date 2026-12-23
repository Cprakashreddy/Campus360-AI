"""Alembic environment supporting SQLite (batch mode) and PostgreSQL migrations."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import make_url

import app.models  # noqa: F401 - register ORM models for autogenerate/metadata
from app.core.config import get_settings
from app.db.base import Campus360Base
from app.db.session import prepare_database_url

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Campus360Base.metadata


def get_resolved_database_url() -> str:
    """Resolve database URL from Alembic attributes, sqlalchemy.url, or app settings."""
    attr_url = config.attributes.get("sqlalchemy_url")
    if attr_url:
        return prepare_database_url(str(attr_url))
    configured_url = config.get_main_option("sqlalchemy.url")
    if configured_url:
        return prepare_database_url(configured_url)
    return prepare_database_url(get_settings().DATABASE_URL)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = get_resolved_database_url()
    is_sqlite = make_url(url).drivername.startswith("sqlite")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=is_sqlite,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    url = get_resolved_database_url()
    is_sqlite = make_url(url).drivername.startswith("sqlite")

    connectable = create_engine(
        url,
        poolclass=pool.NullPool,
        connect_args={"check_same_thread": False} if is_sqlite else {},
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=is_sqlite,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
