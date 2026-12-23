"""Phase 4 complaint snapshots, status lifecycle, and evidence attachments.

Revision ID: 0004_phase4
Revises: 0003_phase3
Create Date: 2026-12-17 17:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_phase4"
down_revision: str | Sequence[str] | None = "0003_phase3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PHASE4_STATUS_ENUM = sa.Enum(
    "submitted",
    "under_review",
    "assigned",
    "in_progress",
    "resolved",
    "reopened",
    "closed",
    "rejected",
    name="complaintstatus",
    native_enum=False,
    length=24,
)

_PHASE1_STATUS_ENUM = sa.Enum(
    "submitted",
    "triaged",
    "in_progress",
    "resolved",
    "closed",
    "rejected",
    name="complaintstatus",
    native_enum=False,
    length=24,
)


def upgrade() -> None:
    op.execute(sa.text("UPDATE complaints SET status = 'under_review' WHERE status = 'triaged'"))
    op.execute(sa.text("UPDATE complaint_status_logs SET from_status = 'under_review' WHERE from_status = 'triaged'"))
    op.execute(sa.text("UPDATE complaint_status_logs SET to_status = 'under_review' WHERE to_status = 'triaged'"))

    with op.batch_alter_table("complaints", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "category",
                sa.String(length=64),
                server_default="Other",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "is_sensitive",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("idempotency_key", sa.String(length=128), nullable=True))
        batch_op.add_column(
            sa.Column("facility_code_snapshot", sa.String(length=64), server_default="", nullable=False)
        )
        batch_op.add_column(
            sa.Column("facility_name_snapshot", sa.String(length=150), server_default="", nullable=False)
        )
        batch_op.add_column(
            sa.Column("block_name_snapshot", sa.String(length=120), server_default="", nullable=False)
        )
        batch_op.add_column(
            sa.Column("floor_label_snapshot", sa.String(length=64), server_default="", nullable=False)
        )
        batch_op.add_column(
            sa.Column("room_number_snapshot", sa.String(length=64), server_default="", nullable=False)
        )
        batch_op.add_column(
            sa.Column("facility_type_snapshot", sa.String(length=64), server_default="", nullable=False)
        )
        batch_op.add_column(sa.Column("resolution_notes", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.alter_column(
            "assigned_department",
            existing_type=sa.String(length=100),
            nullable=True,
        )
        batch_op.alter_column(
            "status",
            existing_type=_PHASE1_STATUS_ENUM,
            type_=_PHASE4_STATUS_ENUM,
            nullable=False,
        )
        batch_op.create_unique_constraint(
            "uq_complaints_student_id_idempotency_key",
            ["student_id", "idempotency_key"],
        )
        batch_op.create_index("ix_complaints_category", ["category"], unique=False)
        batch_op.create_index("ix_complaints_is_sensitive", ["is_sensitive"], unique=False)
        batch_op.create_index("ix_complaints_block_name_snapshot", ["block_name_snapshot"], unique=False)

    op.execute(
        sa.text(
            "UPDATE complaints SET "
            "facility_code_snapshot = COALESCE((SELECT f.facility_code FROM facilities f WHERE f.id = complaints.facility_id), ''), "
            "facility_name_snapshot = COALESCE((SELECT f.facility_name FROM facilities f WHERE f.id = complaints.facility_id), ''), "
            "block_name_snapshot = COALESCE((SELECT f.block_name FROM facilities f WHERE f.id = complaints.facility_id), ''), "
            "floor_label_snapshot = COALESCE((SELECT f.floor_label FROM facilities f WHERE f.id = complaints.facility_id), ''), "
            "room_number_snapshot = COALESCE((SELECT f.room_number FROM facilities f WHERE f.id = complaints.facility_id), ''), "
            "facility_type_snapshot = COALESCE((SELECT f.facility_type FROM facilities f WHERE f.id = complaints.facility_id), '') "
            "WHERE facility_code_snapshot = ''"
        )
    )

    with op.batch_alter_table("complaint_status_logs", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("actor_role", sa.String(length=24), server_default="system", nullable=False)
        )
        batch_op.add_column(sa.Column("actor_display", sa.String(length=160), nullable=True))
        batch_op.add_column(sa.Column("changed_by_student_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_complaint_status_logs_changed_by_student_id_students",
            "students",
            ["changed_by_student_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.alter_column(
            "from_status",
            existing_type=_PHASE1_STATUS_ENUM,
            type_=_PHASE4_STATUS_ENUM,
            nullable=True,
        )
        batch_op.alter_column(
            "to_status",
            existing_type=_PHASE1_STATUS_ENUM,
            type_=_PHASE4_STATUS_ENUM,
            nullable=False,
        )

    op.create_table(
        "complaint_attachments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("stored_filename", sa.String(length=128), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("uploaded_by_student_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            ["complaints.id"],
            name=op.f("fk_complaint_attachments_complaint_id_complaints"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_student_id"],
            ["students.id"],
            name=op.f("fk_complaint_attachments_uploaded_by_student_id_students"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaint_attachments")),
        sa.UniqueConstraint("stored_filename", name=op.f("uq_complaint_attachments_stored_filename")),
    )
    op.create_index(
        op.f("ix_complaint_attachments_complaint_id"),
        "complaint_attachments",
        ["complaint_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_complaint_attachments_uploaded_by_student_id"),
        "complaint_attachments",
        ["uploaded_by_student_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_complaint_attachments_uploaded_by_student_id"), table_name="complaint_attachments")
    op.drop_index(op.f("ix_complaint_attachments_complaint_id"), table_name="complaint_attachments")
    op.drop_table("complaint_attachments")

    with op.batch_alter_table("complaint_status_logs", schema=None) as batch_op:
        batch_op.alter_column(
            "to_status",
            existing_type=_PHASE4_STATUS_ENUM,
            type_=_PHASE1_STATUS_ENUM,
            nullable=False,
        )
        batch_op.alter_column(
            "from_status",
            existing_type=_PHASE4_STATUS_ENUM,
            type_=_PHASE1_STATUS_ENUM,
            nullable=True,
        )
        batch_op.drop_constraint(
            "fk_complaint_status_logs_changed_by_student_id_students",
            type_="foreignkey",
        )
        batch_op.drop_column("changed_by_student_id")
        batch_op.drop_column("actor_display")
        batch_op.drop_column("actor_role")

    with op.batch_alter_table("complaints", schema=None) as batch_op:
        batch_op.drop_index("ix_complaints_block_name_snapshot")
        batch_op.drop_index("ix_complaints_is_sensitive")
        batch_op.drop_index("ix_complaints_category")
        batch_op.drop_constraint("uq_complaints_student_id_idempotency_key", type_="unique")
        batch_op.alter_column(
            "status",
            existing_type=_PHASE4_STATUS_ENUM,
            type_=_PHASE1_STATUS_ENUM,
            nullable=False,
        )
        batch_op.alter_column(
            "assigned_department",
            existing_type=sa.String(length=100),
            nullable=False,
        )
        batch_op.drop_column("closed_at")
        batch_op.drop_column("resolution_notes")
        batch_op.drop_column("facility_type_snapshot")
        batch_op.drop_column("room_number_snapshot")
        batch_op.drop_column("floor_label_snapshot")
        batch_op.drop_column("block_name_snapshot")
        batch_op.drop_column("facility_name_snapshot")
        batch_op.drop_column("facility_code_snapshot")
        batch_op.drop_column("idempotency_key")
        batch_op.drop_column("is_sensitive")
        batch_op.drop_column("category")
