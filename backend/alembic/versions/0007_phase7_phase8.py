"""Phase 7-8 schema: notifications, email delivery outbox, settings, report/settings audits, and analytics indexes.

Revision ID: 0007_phase7_phase8
Revises: 0006_phase6
Create Date: 2026-12-17 18:20:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_phase7_phase8"
down_revision: str | Sequence[str] | None = "0006_phase6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_ENUM = sa.Enum(
    "student",
    "management",
    name="userrole",
    native_enum=False,
    length=24,
)


def upgrade() -> None:
    op.create_index(
        "ix_complaints_created_status",
        "complaints",
        ["created_at", "status"],
        unique=False,
    )
    op.create_index(
        "ix_complaints_facility_status",
        "complaints",
        ["facility_id", "status"],
        unique=False,
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("recipient_role", _ROLE_ENUM, nullable=False),
        sa.Column("recipient_student_id", sa.Integer(), nullable=True),
        sa.Column("recipient_management_id", sa.Integer(), nullable=True),
        sa.Column("notification_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=True),
        sa.Column("complaint_reference", sa.String(length=32), nullable=True),
        sa.Column(
            "is_sensitive_complaint",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column("is_read", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("event_dedupe_key", sa.String(length=180), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            ["complaints.id"],
            name=op.f("fk_notifications_complaint_id_complaints"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recipient_management_id"],
            ["management_users.id"],
            name=op.f("fk_notifications_recipient_management_id_management_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recipient_student_id"],
            ["students.id"],
            name=op.f("fk_notifications_recipient_student_id_students"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
    )
    op.create_index(op.f("ix_notifications_recipient_role"), "notifications", ["recipient_role"], unique=False)
    op.create_index(op.f("ix_notifications_recipient_student_id"), "notifications", ["recipient_student_id"], unique=False)
    op.create_index(op.f("ix_notifications_recipient_management_id"), "notifications", ["recipient_management_id"], unique=False)
    op.create_index(op.f("ix_notifications_notification_type"), "notifications", ["notification_type"], unique=False)
    op.create_index(op.f("ix_notifications_complaint_id"), "notifications", ["complaint_id"], unique=False)
    op.create_index(op.f("ix_notifications_is_read"), "notifications", ["is_read"], unique=False)
    op.create_index(op.f("ix_notifications_created_at"), "notifications", ["created_at"], unique=False)
    op.create_index(op.f("ix_notifications_event_dedupe_key"), "notifications", ["event_dedupe_key"], unique=True)
    op.create_index(
        "ix_notifications_student_unread_created",
        "notifications",
        ["recipient_student_id", "is_read", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_notifications_mgmt_unread_created",
        "notifications",
        ["recipient_management_id", "is_read", "created_at"],
        unique=False,
    )

    op.create_table(
        "email_delivery_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("recipient_role", _ROLE_ENUM, nullable=False),
        sa.Column("recipient_student_id", sa.Integer(), nullable=True),
        sa.Column("recipient_management_id", sa.Integer(), nullable=True),
        sa.Column("recipient_email_masked", sa.String(length=160), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("body_preview", sa.Text(), nullable=False),
        sa.Column("complaint_reference", sa.String(length=32), nullable=True),
        sa.Column("delivery_mode", sa.String(length=24), server_default="simulated_dev", nullable=False),
        sa.Column("status", sa.String(length=24), server_default="queued", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="3", nullable=False),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=300), nullable=True),
        sa.Column("dedupe_key", sa.String(length=180), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["recipient_management_id"],
            ["management_users.id"],
            name=op.f("fk_email_delivery_logs_recipient_management_id_management_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["recipient_student_id"],
            ["students.id"],
            name=op.f("fk_email_delivery_logs_recipient_student_id_students"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_email_delivery_logs")),
    )
    op.create_index(op.f("ix_email_delivery_logs_event_type"), "email_delivery_logs", ["event_type"], unique=False)
    op.create_index(op.f("ix_email_delivery_logs_status"), "email_delivery_logs", ["status"], unique=False)
    op.create_index(op.f("ix_email_delivery_logs_dedupe_key"), "email_delivery_logs", ["dedupe_key"], unique=True)
    op.create_index(op.f("ix_email_delivery_logs_created_at"), "email_delivery_logs", ["created_at"], unique=False)

    op.create_table(
        "platform_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("institution_name", sa.String(length=120), server_default="Campus360 AI Institution", nullable=False),
        sa.Column("institution_short_code", sa.String(length=24), server_default="C360", nullable=False),
        sa.Column("institution_logo_url", sa.String(length=255), nullable=True),
        sa.Column("academic_period_label", sa.String(length=80), server_default="2026-2027 Academic Session", nullable=False),
        sa.Column("academic_period_start", sa.Date(), nullable=True),
        sa.Column("academic_period_end", sa.Date(), nullable=True),
        sa.Column("enable_in_app_notifications", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("enable_email_notifications", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("sla_warning_hours_before", sa.Integer(), server_default="2", nullable=False),
        sa.Column("ai_confidence_threshold", sa.Float(), server_default="0.55", nullable=False),
        sa.Column("ai_duplicate_threshold", sa.Float(), server_default="0.60", nullable=False),
        sa.Column("ai_fallback_duplicate_threshold", sa.Float(), server_default="0.28", nullable=False),
        sa.Column("updated_by_management_id", sa.Integer(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["updated_by_management_id"],
            ["management_users.id"],
            name=op.f("fk_platform_settings_updated_by_management_id_management_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_platform_settings")),
    )

    op.create_table(
        "settings_audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("management_user_id", sa.Integer(), nullable=True),
        sa.Column("actor_display", sa.String(length=160), nullable=False),
        sa.Column("changed_fields_json", sa.JSON(), nullable=True),
        sa.Column("summary", sa.String(length=300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["management_user_id"],
            ["management_users.id"],
            name=op.f("fk_settings_audit_logs_management_user_id_management_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_settings_audit_logs")),
    )
    op.create_index(op.f("ix_settings_audit_logs_created_at"), "settings_audit_logs", ["created_at"], unique=False)

    op.create_table(
        "report_audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("management_user_id", sa.Integer(), nullable=True),
        sa.Column("actor_display", sa.String(length=160), nullable=False),
        sa.Column("report_type", sa.String(length=64), nullable=False),
        sa.Column("export_format", sa.String(length=16), nullable=False),
        sa.Column("filters_json", sa.JSON(), nullable=True),
        sa.Column("row_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("filename", sa.String(length=180), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["management_user_id"],
            ["management_users.id"],
            name=op.f("fk_report_audit_logs_management_user_id_management_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_audit_logs")),
    )
    op.create_index(op.f("ix_report_audit_logs_report_type"), "report_audit_logs", ["report_type"], unique=False)
    op.create_index(op.f("ix_report_audit_logs_created_at"), "report_audit_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_report_audit_logs_created_at"), table_name="report_audit_logs")
    op.drop_index(op.f("ix_report_audit_logs_report_type"), table_name="report_audit_logs")
    op.drop_table("report_audit_logs")

    op.drop_index(op.f("ix_settings_audit_logs_created_at"), table_name="settings_audit_logs")
    op.drop_table("settings_audit_logs")

    op.drop_table("platform_settings")

    op.drop_index(op.f("ix_email_delivery_logs_created_at"), table_name="email_delivery_logs")
    op.drop_index(op.f("ix_email_delivery_logs_dedupe_key"), table_name="email_delivery_logs")
    op.drop_index(op.f("ix_email_delivery_logs_status"), table_name="email_delivery_logs")
    op.drop_index(op.f("ix_email_delivery_logs_event_type"), table_name="email_delivery_logs")
    op.drop_table("email_delivery_logs")

    op.drop_index("ix_notifications_mgmt_unread_created", table_name="notifications")
    op.drop_index("ix_notifications_student_unread_created", table_name="notifications")
    op.drop_index(op.f("ix_notifications_event_dedupe_key"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_created_at"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_is_read"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_complaint_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_notification_type"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_recipient_management_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_recipient_student_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_recipient_role"), table_name="notifications")
    op.drop_table("notifications")

    op.drop_index("ix_complaints_facility_status", table_name="complaints")
    op.drop_index("ix_complaints_created_status", table_name="complaints")
