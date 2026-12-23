"""Phase 2 schema extensions for Student section/optional email and auth hardening.

Revision ID: 0002_phase2
Revises: 0001_phase1
Create Date: 2026-12-17 12:15:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_phase2"
down_revision: str | Sequence[str] | None = "0001_phase1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("students", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("section", sa.String(length=20), server_default="A", nullable=False)
        )
        batch_op.add_column(
            sa.Column("token_version", sa.Integer(), server_default="1", nullable=False)
        )
        batch_op.add_column(
            sa.Column("failed_login_attempts", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.add_column(
            sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.alter_column(
            "institutional_email",
            existing_type=sa.String(length=255),
            nullable=True,
        )
        batch_op.alter_column(
            "verification_hash",
            existing_type=sa.String(length=255),
            nullable=True,
        )
        batch_op.create_index("ix_students_department", ["department"], unique=False)
        batch_op.create_index("ix_students_academic_year", ["academic_year"], unique=False)
        batch_op.create_index("ix_students_is_active", ["is_active"], unique=False)

    with op.batch_alter_table("management_users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("username", sa.String(length=64), nullable=True)
        )
        batch_op.add_column(
            sa.Column("token_version", sa.Integer(), server_default="1", nullable=False)
        )
        batch_op.add_column(
            sa.Column("failed_login_attempts", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.add_column(
            sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.create_index("ix_management_users_username", ["username"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("management_users", schema=None) as batch_op:
        batch_op.drop_index("ix_management_users_username")
        batch_op.drop_column("locked_until")
        batch_op.drop_column("failed_login_attempts")
        batch_op.drop_column("token_version")
        batch_op.drop_column("username")

    with op.batch_alter_table("students", schema=None) as batch_op:
        batch_op.drop_index("ix_students_is_active")
        batch_op.drop_index("ix_students_academic_year")
        batch_op.drop_index("ix_students_department")
        batch_op.alter_column(
            "verification_hash",
            existing_type=sa.String(length=255),
            nullable=False,
        )
        batch_op.alter_column(
            "institutional_email",
            existing_type=sa.String(length=255),
            nullable=False,
        )
        batch_op.drop_column("locked_until")
        batch_op.drop_column("failed_login_attempts")
        batch_op.drop_column("token_version")
        batch_op.drop_column("section")
