"""Phase 7-8 ORM models: persistent notifications, optional email delivery log, settings, and report audit."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Enum, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Campus360Base, utc_now
from app.models.enums import UserRole

_enum_values = lambda enum_cls: [member.value for member in enum_cls]


class Notification(Campus360Base):
    """Persistent role- & recipient-scoped in-app notifications with deduplication key."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index(
            "ix_notifications_student_unread_created",
            "recipient_student_id",
            "is_read",
            "created_at",
        ),
        Index(
            "ix_notifications_mgmt_unread_created",
            "recipient_management_id",
            "is_read",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recipient_role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, length=24, values_callable=_enum_values),
        index=True,
        nullable=False,
    )
    recipient_student_id: Mapped[int | None] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    recipient_management_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    notification_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)

    complaint_id: Mapped[int | None] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    complaint_reference: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_sensitive_complaint: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0", nullable=False
    )

    is_read: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0", index=True, nullable=False
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Guarantees idempotent creation across repeated status/SLA/escalation evaluations.
    event_dedupe_key: Mapped[str] = mapped_column(
        String(180), unique=True, index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )


class EmailDeliveryLog(Campus360Base):
    """Persistent outbox & delivery audit log for optional SMTP email alerts (safe without raw PII)."""

    __tablename__ = "email_delivery_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recipient_role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, length=24, values_callable=_enum_values),
        nullable=False,
    )
    recipient_student_id: Mapped[int | None] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"),
        nullable=True,
    )
    recipient_management_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    recipient_email_masked: Mapped[str] = mapped_column(String(160), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body_preview: Mapped[str] = mapped_column(Text, nullable=False)
    complaint_reference: Mapped[str | None] = mapped_column(String(32), nullable=True)

    delivery_mode: Mapped[str] = mapped_column(
        String(24), default="simulated_dev", server_default="simulated_dev", nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(24), default="queued", server_default="queued", index=True, nullable=False
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, server_default="3", nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(300), nullable=True)
    dedupe_key: Mapped[str] = mapped_column(String(180), unique=True, index=True, nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )


class PlatformSettings(Campus360Base):
    """Institution display, academic period, notification preference, and AI threshold configuration."""

    __tablename__ = "platform_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    institution_name: Mapped[str] = mapped_column(
        String(120),
        default="Campus360 AI Institution",
        server_default="Campus360 AI Institution",
        nullable=False,
    )
    institution_short_code: Mapped[str] = mapped_column(
        String(24), default="C360", server_default="C360", nullable=False
    )
    institution_logo_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    academic_period_label: Mapped[str] = mapped_column(
        String(80),
        default="2026-2027 Academic Session",
        server_default="2026-2027 Academic Session",
        nullable=False,
    )
    academic_period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    academic_period_end: Mapped[date | None] = mapped_column(Date, nullable=True)

    enable_in_app_notifications: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="1", nullable=False
    )
    enable_email_notifications: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0", nullable=False
    )
    sla_warning_hours_before: Mapped[int] = mapped_column(
        Integer, default=2, server_default="2", nullable=False
    )

    ai_confidence_threshold: Mapped[float] = mapped_column(
        Float, default=0.55, server_default="0.55", nullable=False
    )
    ai_duplicate_threshold: Mapped[float] = mapped_column(
        Float, default=0.60, server_default="0.60", nullable=False
    )
    ai_fallback_duplicate_threshold: Mapped[float] = mapped_column(
        Float, default=0.28, server_default="0.28", nullable=False
    )

    updated_by_management_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    updated_by: Mapped["ManagementUser | None"] = relationship("ManagementUser")  # type: ignore[name-defined]


class SettingsAuditLog(Campus360Base):
    """Immutable audit log of management platform setting changes."""

    __tablename__ = "settings_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    management_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_display: Mapped[str] = mapped_column(String(160), nullable=False)
    changed_fields_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )


class ReportAuditLog(Campus360Base):
    """Audit record for every generated CSV, Excel, or PDF management report."""

    __tablename__ = "report_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    management_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_display: Mapped[str] = mapped_column(String(160), nullable=False)
    report_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    export_format: Mapped[str] = mapped_column(String(16), nullable=False)
    filters_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    row_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    filename: Mapped[str] = mapped_column(String(180), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )
