"""Phase 3 facility extensions: facility_name, description, location_key, optional department.

Revision ID: 0003_phase3
Revises: 0002_phase2
Create Date: 2026-12-17 12:45:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_phase3"
down_revision: str | Sequence[str] | None = "0002_phase2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("facilities", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "facility_name",
                sa.String(length=150),
                server_default="Campus Facility",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("description", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("location_key", sa.String(length=255), nullable=True))
        batch_op.alter_column(
            "default_department",
            existing_type=sa.String(length=80),
            nullable=True,
        )

    op.execute(
        sa.text(
            "UPDATE facilities "
            "SET location_key = lower(trim(block_name)) || '|' || lower(trim(floor_label)) || '|' || lower(trim(room_number)) "
            "WHERE location_key IS NULL"
        )
    )

    with op.batch_alter_table("facilities", schema=None) as batch_op:
        batch_op.alter_column(
            "location_key",
            existing_type=sa.String(length=255),
            nullable=False,
        )
        batch_op.create_index("ix_facilities_facility_name", ["facility_name"], unique=False)
        batch_op.create_index("ix_facilities_facility_type", ["facility_type"], unique=False)
        batch_op.create_index("ix_facilities_is_active", ["is_active"], unique=False)
        batch_op.create_index("ix_facilities_location_key", ["location_key"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("facilities", schema=None) as batch_op:
        batch_op.drop_index("ix_facilities_location_key")
        batch_op.drop_index("ix_facilities_is_active")
        batch_op.drop_index("ix_facilities_facility_type")
        batch_op.drop_index("ix_facilities_facility_name")
        batch_op.drop_column("location_key")
        batch_op.drop_column("description")
        batch_op.drop_column("facility_name")
        batch_op.alter_column(
            "default_department",
            existing_type=sa.String(length=80),
            nullable=False,
        )
