"""Phase 5 departments, rule-based routing, SLA policies, notes, and escalations.

Revision ID: 0005_phase5
Revises: 0004_phase4
Create Date: 2026-12-17 17:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_phase5"
down_revision: str | Sequence[str] | None = "0004_phase4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PRIORITY_ENUM = sa.Enum(
    "low",
    "medium",
    "high",
    "critical",
    name="complaintpriority",
    native_enum=False,
    length=24,
)


def upgrade() -> None:
    op.create_table(
        "departments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("department_name", sa.String(length=120), nullable=False),
        sa.Column("department_code", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("contact_name", sa.String(length=120), nullable=True),
        sa.Column("contact_email", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_departments")),
    )
    op.create_index(
        op.f("ix_departments_department_name"),
        "departments",
        ["department_name"],
        unique=True,
    )
    op.create_index(
        op.f("ix_departments_department_code"),
        "departments",
        ["department_code"],
        unique=True,
    )
    op.create_index(
        op.f("ix_departments_is_active"),
        "departments",
        ["is_active"],
        unique=False,
    )

    op.create_table(
        "category_department_mappings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=False),
        sa.Column("rule_notes", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name=op.f("fk_category_department_mappings_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_category_department_mappings")),
    )
    op.create_index(
        op.f("ix_category_department_mappings_category"),
        "category_department_mappings",
        ["category"],
        unique=True,
    )
    op.create_index(
        op.f("ix_category_department_mappings_department_id"),
        "category_department_mappings",
        ["department_id"],
        unique=False,
    )

    op.create_table(
        "sla_policies",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("priority", _PRIORITY_ENUM, nullable=False),
        sa.Column("target_hours", sa.Integer(), nullable=False),
        sa.Column(
            "escalation_step_hours", sa.Integer(), server_default="12", nullable=False
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sla_policies")),
    )
    op.create_index(
        op.f("ix_sla_policies_priority"),
        "sla_policies",
        ["priority"],
        unique=True,
    )

    op.create_table(
        "complaint_progress_notes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("author_management_id", sa.Integer(), nullable=True),
        sa.Column("author_display", sa.String(length=160), nullable=False),
        sa.Column("is_internal", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["author_management_id"],
            ["management_users.id"],
            name=op.f("fk_complaint_progress_notes_author_management_id_management_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            ["complaints.id"],
            name=op.f("fk_complaint_progress_notes_complaint_id_complaints"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaint_progress_notes")),
    )
    op.create_index(
        op.f("ix_complaint_progress_notes_complaint_id"),
        "complaint_progress_notes",
        ["complaint_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_complaint_progress_notes_is_internal"),
        "complaint_progress_notes",
        ["is_internal"],
        unique=False,
    )

    op.create_table(
        "complaint_escalations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("sla_cycle", sa.Integer(), server_default="1", nullable=False),
        sa.Column("escalation_level", sa.Integer(), nullable=False),
        sa.Column("trigger_source", sa.String(length=40), nullable=False),
        sa.Column("triggered_by_management_id", sa.Integer(), nullable=True),
        sa.Column("reason", sa.String(length=300), nullable=False),
        sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            ["complaints.id"],
            name=op.f("fk_complaint_escalations_complaint_id_complaints"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["triggered_by_management_id"],
            ["management_users.id"],
            name=op.f("fk_complaint_escalations_triggered_by_management_id_management_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaint_escalations")),
        sa.UniqueConstraint(
            "complaint_id",
            "sla_cycle",
            "escalation_level",
            name="uq_complaint_escalations_cycle_level",
        ),
    )
    op.create_index(
        op.f("ix_complaint_escalations_complaint_id"),
        "complaint_escalations",
        ["complaint_id"],
        unique=False,
    )

    with op.batch_alter_table("management_users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "can_handle_sensitive",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            )
        )

    op.execute(
        sa.text(
            "UPDATE management_users SET can_handle_sensitive = 1 "
            "WHERE staff_id = 'MGMT-DEV-001'"
        )
    )

    with op.batch_alter_table("complaints", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "requires_immediate_attention",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("version", sa.Integer(), server_default="1", nullable=False)
        )
        batch_op.add_column(
            sa.Column("assigned_department_id", sa.Integer(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("sla_cycle", sa.Integer(), server_default="1", nullable=False)
        )
        batch_op.add_column(
            sa.Column("original_due_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("deadline_adjustment_reason", sa.String(length=300), nullable=True)
        )
        batch_op.add_column(
            sa.Column("escalation_level", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.add_column(
            sa.Column("last_escalated_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("student_confirmed_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("reopened_count", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.add_column(sa.Column("reopen_reason", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("rejected_reason", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("is_admin_closed", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
        batch_op.add_column(sa.Column("admin_closed_reason", sa.Text(), nullable=True))
        batch_op.create_foreign_key(
            "fk_complaints_assigned_department_id_departments",
            "departments",
            ["assigned_department_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            "ix_complaints_requires_immediate_attention",
            ["requires_immediate_attention"],
            unique=False,
        )
        batch_op.create_index(
            "ix_complaints_assigned_department_id",
            ["assigned_department_id"],
            unique=False,
        )
        batch_op.create_index("ix_complaints_due_at", ["due_at"], unique=False)
        batch_op.create_index(
            "ix_complaints_escalation_level", ["escalation_level"], unique=False
        )

    with op.batch_alter_table("complaint_attachments", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "evidence_stage",
                sa.String(length=32),
                server_default="complaint",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "uploader_role",
                sa.String(length=24),
                server_default="student",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("uploaded_by_management_id", sa.Integer(), nullable=True)
        )
        batch_op.alter_column(
            "uploaded_by_student_id",
            existing_type=sa.Integer(),
            nullable=True,
        )
        batch_op.create_foreign_key(
            "fk_complaint_attachments_uploaded_by_management_id_management_users",
            "management_users",
            ["uploaded_by_management_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            "ix_complaint_attachments_evidence_stage",
            ["evidence_stage"],
            unique=False,
        )
        batch_op.create_index(
            "ix_complaint_attachments_uploaded_by_management_id",
            ["uploaded_by_management_id"],
            unique=False,
        )

    with op.batch_alter_table("complaint_status_logs", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "event_type",
                sa.String(length=40),
                server_default="status_change",
                nullable=False,
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("complaint_status_logs", schema=None) as batch_op:
        batch_op.drop_column("event_type")

    with op.batch_alter_table("complaint_attachments", schema=None) as batch_op:
        batch_op.drop_index("ix_complaint_attachments_uploaded_by_management_id")
        batch_op.drop_index("ix_complaint_attachments_evidence_stage")
        batch_op.drop_constraint(
            "fk_complaint_attachments_uploaded_by_management_id_management_users",
            type_="foreignkey",
        )
        batch_op.alter_column(
            "uploaded_by_student_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
        batch_op.drop_column("uploaded_by_management_id")
        batch_op.drop_column("uploader_role")
        batch_op.drop_column("evidence_stage")

    with op.batch_alter_table("complaints", schema=None) as batch_op:
        batch_op.drop_index("ix_complaints_escalation_level")
        batch_op.drop_index("ix_complaints_due_at")
        batch_op.drop_index("ix_complaints_assigned_department_id")
        batch_op.drop_index("ix_complaints_requires_immediate_attention")
        batch_op.drop_constraint(
            "fk_complaints_assigned_department_id_departments",
            type_="foreignkey",
        )
        batch_op.drop_column("admin_closed_reason")
        batch_op.drop_column("is_admin_closed")
        batch_op.drop_column("rejected_reason")
        batch_op.drop_column("reopen_reason")
        batch_op.drop_column("reopened_count")
        batch_op.drop_column("student_confirmed_at")
        batch_op.drop_column("last_escalated_at")
        batch_op.drop_column("escalation_level")
        batch_op.drop_column("deadline_adjustment_reason")
        batch_op.drop_column("due_at")
        batch_op.drop_column("original_due_at")
        batch_op.drop_column("sla_cycle")
        batch_op.drop_column("started_at")
        batch_op.drop_column("assigned_at")
        batch_op.drop_column("assigned_department_id")
        batch_op.drop_column("version")
        batch_op.drop_column("requires_immediate_attention")

    with op.batch_alter_table("management_users", schema=None) as batch_op:
        batch_op.drop_column("can_handle_sensitive")

    op.drop_index(op.f("ix_complaint_escalations_complaint_id"), table_name="complaint_escalations")
    op.drop_table("complaint_escalations")

    op.drop_index(op.f("ix_complaint_progress_notes_is_internal"), table_name="complaint_progress_notes")
    op.drop_index(op.f("ix_complaint_progress_notes_complaint_id"), table_name="complaint_progress_notes")
    op.drop_table("complaint_progress_notes")

    op.drop_index(op.f("ix_sla_policies_priority"), table_name="sla_policies")
    op.drop_table("sla_policies")

    op.drop_index(op.f("ix_category_department_mappings_department_id"), table_name="category_department_mappings")
    op.drop_index(op.f("ix_category_department_mappings_category"), table_name="category_department_mappings")
    op.drop_table("category_department_mappings")

    op.drop_index(op.f("ix_departments_is_active"), table_name="departments")
    op.drop_index(op.f("ix_departments_department_code"), table_name="departments")
    op.drop_index(op.f("ix_departments_department_name"), table_name="departments")
    op.drop_table("departments")
