"""Transactional SQLite-to-PostgreSQL data migration and verification utility.

Supports:
- --dry-run inspection of all ORM tables in FK topological order
- Atomic single-transaction load into an Alembic-migrated PostgreSQL schema
- Per-table row-count parity checks and PostgreSQL SERIAL sequence resets
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import sys
from typing import Any

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine, make_url

from app.core.config import Settings
from app.db.base import Campus360Base
from app.db.session import prepare_database_url
import app.models  # noqa: F401 - register all ORM tables cleanly


def collect_table_plan(source_engine: Engine) -> list[dict[str, Any]]:
    """Inspect source tables in FK-safe sorted_tables order without mutating state."""
    insp = inspect(source_engine)
    existing_source_tables = set(insp.get_table_names())
    plan: list[dict[str, Any]] = []

    with source_engine.connect() as conn:
        for table in Campus360Base.metadata.sorted_tables:
            exists = table.name in existing_source_tables
            count = 0
            if exists:
                count = int(conn.execute(text(f'SELECT COUNT(*) FROM "{table.name}"')).scalar_one())
            plan.append(
                {
                    "table": table.name,
                    "exists_in_source": exists,
                    "source_rows": count,
                    "columns": [c.name for c in table.columns],
                }
            )
    return plan


def _coerce_row_values(table: Any, row_mapping: dict[str, Any]) -> dict[str, Any]:
    """Normalize SQLite scalar encodings safely for PostgreSQL strict column types."""
    cleaned: dict[str, Any] = {}
    col_map = {col.name: col for col in table.columns}
    for key, val in row_mapping.items():
        if val is None:
            cleaned[key] = None
            continue
        col = col_map.get(key)
        col_type_name = type(col.type).__name__.lower() if col is not None else ""
        if "datetime" in col_type_name and isinstance(val, str):
            iso = val.replace("Z", "+00:00")
            dt = datetime.fromisoformat(iso)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            cleaned[key] = dt
        elif "boolean" in col_type_name and isinstance(val, int):
            cleaned[key] = bool(val)
        else:
            cleaned[key] = val
    return cleaned


def run_migration(
    *,
    source_sqlite_url: str,
    target_postgres_url: str | None = None,
    dry_run: bool = True,
    truncate_target: bool = False,
    confirm_truncate: bool = False,
) -> dict[str, Any]:
    """Execute dry-run inspection or atomic SQLite -> PostgreSQL transfer."""
    resolved_src = prepare_database_url(source_sqlite_url)
    if not make_url(resolved_src).drivername.startswith("sqlite"):
        raise ValueError("Source database URL must be an initialized SQLite database.")

    src_engine = create_engine(resolved_src, future=True)
    try:
        plan = collect_table_plan(src_engine)
        total_rows = sum(item["source_rows"] for item in plan)

        if dry_run:
            target_tables: list[str] = []
            if target_postgres_url:
                resolved_target = prepare_database_url(target_postgres_url)
                tgt_url = make_url(resolved_target)
                if not tgt_url.drivername.startswith("postgresql"):
                    raise ValueError("Target URL must use postgresql dialect (e.g. postgresql+psycopg://).")
                tgt_engine = create_engine(resolved_target, future=True)
                try:
                    target_tables = inspect(tgt_engine).get_table_names()
                finally:
                    tgt_engine.dispose()
            return {
                "mode": "dry_run",
                "source_url_masked": make_url(resolved_src).render_as_string(hide_password=True),
                "tables": plan,
                "total_source_rows": total_rows,
                "target_tables_detected": len(target_tables),
            }

        if not target_postgres_url:
            raise ValueError("--target-postgres is required when not running in --dry-run mode.")
        resolved_target = prepare_database_url(target_postgres_url)
        tgt_url = make_url(resolved_target)
        if not tgt_url.drivername.startswith("postgresql"):
            raise ValueError("Target URL must use postgresql dialect (e.g. postgresql+psycopg://).")
        if truncate_target and not confirm_truncate:
            raise ValueError("Refusing to truncate PostgreSQL tables without --confirm-truncate.")

        tgt_engine = create_engine(resolved_target, future=True)
        try:
            tgt_tables = set(inspect(tgt_engine).get_table_names())
            missing = [t.name for t in Campus360Base.metadata.sorted_tables if t.name not in tgt_tables]
            if missing:
                raise RuntimeError(
                    "Target PostgreSQL database is missing Alembic-migrated tables: "
                    + ", ".join(missing)
                    + ". Run Alembic upgrade head against PostgreSQL before migrating data."
                )

            migrated_counts: list[dict[str, Any]] = []
            with src_engine.connect() as src_conn:
                with tgt_engine.begin() as tgt_conn:
                    if truncate_target:
                        for table in reversed(Campus360Base.metadata.sorted_tables):
                            tgt_conn.execute(text(f'TRUNCATE TABLE "{table.name}" RESTART IDENTITY CASCADE'))

                    for table in Campus360Base.metadata.sorted_tables:
                        rows = src_conn.execute(table.select()).mappings().all()
                        payload = [_coerce_row_values(table, dict(r)) for r in rows]
                        if payload:
                            tgt_conn.execute(table.insert(), payload)

                        tgt_count = int(
                            tgt_conn.execute(text(f'SELECT COUNT(*) FROM "{table.name}"')).scalar_one()
                        )
                        if tgt_count != len(payload) and not truncate_target:
                            # If target was already empty, tgt_count must equal payload size cleanly.
                            raise RuntimeError(
                                f"Row parity mismatch on {table.name}: source={len(payload)}, target={tgt_count}"
                            )
                        if "id" in table.c:
                            tgt_conn.execute(
                                text(
                                    "SELECT setval(pg_get_serial_sequence(:tbl, 'id'), "
                                    "COALESCE((SELECT MAX(id) FROM " + f'"{table.name}"' + "), 1), "
                                    "(SELECT COUNT(*) > 0 FROM " + f'"{table.name}"' + "))"
                                ),
                                {"tbl": table.name},
                            )
                        migrated_counts.append(
                            {"table": table.name, "migrated_rows": len(payload), "target_rows": tgt_count}
                        )

            return {
                "mode": "committed",
                "target_url_masked": tgt_url.render_as_string(hide_password=True),
                "total_source_rows": total_rows,
                "tables": migrated_counts,
            }
        finally:
            tgt_engine.dispose()
    finally:
        src_engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate Campus360 AI SQLite data to PostgreSQL.")
    parser.add_argument(
        "--source-sqlite",
        default=Settings().DATABASE_URL,
        help="Source SQLite SQLAlchemy URL (defaults to active Settings().DATABASE_URL).",
    )
    parser.add_argument(
        "--target-postgres",
        default=None,
        help="Target PostgreSQL SQLAlchemy URL (e.g. postgresql+psycopg://user:pass@host:5432/campus360).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Inspect source row counts and target schema readiness without writing data.",
    )
    parser.add_argument(
        "--truncate-target",
        action="store_true",
        help="Truncate target tables before inserting (requires --confirm-truncate).",
    )
    parser.add_argument(
        "--confirm-truncate",
        action="store_true",
        help="Explicit safeguard confirmation to truncate target PostgreSQL tables.",
    )
    args = parser.parse_args()

    result = run_migration(
        source_sqlite_url=args.source_sqlite,
        target_postgres_url=args.target_postgres,
        dry_run=args.dry_run or not bool(args.target_postgres),
        truncate_target=args.truncate_target,
        confirm_truncate=args.confirm_truncate,
    )
    import json

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
