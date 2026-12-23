"""Phase 1 baseline schema (6 foundational tables).

Revision ID: 0001_phase1
Revises:
Create Date: 2026-12-17 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_phase1"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "facilities",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("facility_code", sa.String(length=64), nullable=False),
        sa.Column("qr_token", sa.String(length=64), nullable=False),
        sa.Column("block_name", sa.String(length=120), nullable=False),
        sa.Column("floor_label", sa.String(length=64), nullable=False),
        sa.Column("room_number", sa.String(length=64), nullable=False),
        sa.Column("facility_type", sa.String(length=64), nullable=False),
        sa.Column("default_department", sa.String(length=80), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_facilities")),
    )
    op.create_index(op.f("ix_facilities_block_name"), "facilities", ["block_name"], unique=False)
    op.create_index(op.f("ix_facilities_facility_code"), "facilities", ["facility_code"], unique=True)
    op.create_index(op.f("ix_facilities_qr_token"), "facilities", ["qr_token"], unique=True)

    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("roll_number", sa.String(length=40), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("institutional_email", sa.String(length=255), nullable=False),
        sa.Column("department", sa.String(length=100), nullable=False),
        sa.Column("academic_year", sa.Integer(), nullable=False),
        sa.Column("verification_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_demo_record", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_students")),
    )
    op.create_index(op.f("ix_students_institutional_email"), "students", ["institutional_email"], unique=True)
    op.create_index(op.f("ix_students_roll_number"), "students", ["roll_number"], unique=True)

    op.create_table(
        "management_users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("staff_id", sa.String(length=40), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("department", sa.String(length=100), nullable=False),
        sa.Column("role_title", sa.String(length=100), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_demo_record", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_management_users")),
    )
    op.create_index(op.f("ix_management_users_email"), "management_users", ["email"], unique=True)
    op.create_index(op.f("ix_management_users_staff_id"), "management_users", ["staff_id"], unique=True)

    op.create_table(
        "complaints",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ticket_code", sa.String(length=40), nullable=False),
        sa.Column("facility_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("evidence_image_path", sa.String(length=512), nullable=True),
        sa.Column("ai_category", sa.String(length=80), nullable=True),
        sa.Column("ai_recommended_priority", sa.Enum("low", "medium", "high", "critical", name="complaintpriority", native_enum=False, length=24), nullable=True),
        sa.Column("ai_confidence", sa.Float(), nullable=True),
        sa.Column("ai_routing_metadata", sa.JSON(), nullable=True),
        sa.Column("duplicate_of_complaint_id", sa.Integer(), nullable=True),
        sa.Column("assigned_department", sa.String(length=100), nullable=False),
        sa.Column("status", sa.Enum("submitted", "triaged", "in_progress", "resolved", "closed", "rejected", name="complaintstatus", native_enum=False, length=24), nullable=False),
        sa.Column("priority", sa.Enum("low", "medium", "high", "critical", name="complaintpriority", native_enum=False, length=24), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["duplicate_of_complaint_id"], ["complaints.id"], name=op.f("fk_complaints_duplicate_of_complaint_id_complaints"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], name=op.f("fk_complaints_facility_id_facilities"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], name=op.f("fk_complaints_student_id_students"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaints")),
    )
    op.create_index(op.f("ix_complaints_ai_category"), "complaints", ["ai_category"], unique=False)
    op.create_index(op.f("ix_complaints_assigned_department"), "complaints", ["assigned_department"], unique=False)
    op.create_index(op.f("ix_complaints_facility_id"), "complaints", ["facility_id"], unique=False)
    op.create_index(op.f("ix_complaints_priority"), "complaints", ["priority"], unique=False)
    op.create_index(op.f("ix_complaints_status"), "complaints", ["status"], unique=False)
    op.create_index(op.f("ix_complaints_student_id"), "complaints", ["student_id"], unique=False)
    op.create_index(op.f("ix_complaints_ticket_code"), "complaints", ["ticket_code"], unique=True)

    op.create_table(
        "complaint_status_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("changed_by_management_id", sa.Integer(), nullable=True),
        sa.Column("from_status", sa.Enum("submitted", "triaged", "in_progress", "resolved", "closed", "rejected", name="complaintstatus", native_enum=False, length=24), nullable=True),
        sa.Column("to_status", sa.Enum("submitted", "triaged", "in_progress", "resolved", "closed", "rejected", name="complaintstatus", native_enum=False, length=24), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["changed_by_management_id"], ["management_users.id"], name=op.f("fk_complaint_status_logs_changed_by_management_id_management_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], name=op.f("fk_complaint_status_logs_complaint_id_complaints"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaint_status_logs")),
    )
    op.create_index(op.f("ix_complaint_status_logs_complaint_id"), "complaint_status_logs", ["complaint_id"], unique=False)

    op.create_table(
        "complaint_feedback",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], name=op.f("fk_complaint_feedback_complaint_id_complaints"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], name=op.f("fk_complaint_feedback_student_id_students"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaint_feedback")),
        sa.UniqueConstraint("complaint_id", name=op.f("uq_complaint_feedback_complaint_id")),
    )
    op.create_index(op.f("ix_complaint_feedback_student_id"), "complaint_feedback", ["student_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_complaint_feedback_student_id"), table_name="complaint_feedback")
    op.drop_table("complaint_feedback")
    op.drop_index(op.f("ix_complaint_status_logs_complaint_id"), table_name="complaint_status_logs")
    op.drop_table("complaint_status_logs")
    op.drop_index(op.f("ix_complaints_ticket_code"), table_name="complaints")
    op.drop_index(op.f("ix_complaints_student_id"), table_name="complaints")
    op.drop_index(op.f("ix_complaints_status"), table_name="complaints")
    op.drop_index(op.f("ix_complaints_priority"), table_name="complaints")
    op.drop_index(op.f("ix_complaints_facility_id"), table_name="complaints")
    op.drop_index(op.f("ix_complaints_assigned_department"), table_name="complaints")
    op.drop_index(op.f("ix_complaints_ai_category"), table_name="complaints")
    op.drop_table("complaints")
    op.drop_index(op.f("ix_management_users_staff_id"), table_name="management_users")
    op.drop_index(op.f("ix_management_users_email"), table_name="management_users")
    op.drop_table("management_users")
    op.drop_index(op.f("ix_students_roll_number"), table_name="students")
    op.drop_index(op.f("ix_students_institutional_email"), table_name="students")
    op.drop_table("students")
    op.drop_index(op.f("ix_facilities_qr_token"), table_name="facilities")
    op.drop_index(op.f("ix_facilities_facility_code"), table_name="facilities")
    op.drop_index(op.f("ix_facilities_block_name"), table_name="facilities")
    op.drop_table("facilities")
