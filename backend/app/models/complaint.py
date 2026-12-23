"""Complaint, evidence attachment, audit log, and student feedback ORM models."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Campus360Base, TimestampMixin, utc_now
from app.models.enums import (
    AuditEventType,
    ComplaintPriority,
    ComplaintStatus,
    EvidenceStage,
)


def _enum_values(enum_cls: type) -> list[str]:
    return [member.value for member in enum_cls]


class Complaint(TimestampMixin, Campus360Base):
    """Core campus complaint ticket linked to a QR facility and verified student."""

    __tablename__ = "complaints"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "idempotency_key",
            name="uq_complaints_student_id_idempotency_key",
        ),
        Index("ix_complaints_created_status", "created_at", "status"),
        Index("ix_complaints_facility_status", "facility_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    ticket_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(
        String(64),
        index=True,
        default="Other",
        server_default="Other",
        nullable=False,
    )
    is_sensitive: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="0",
        index=True,
        nullable=False,
    )
    requires_immediate_attention: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="0",
        index=True,
        nullable=False,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False,
    )

    __mapper_args__ = {"version_id_col": version}

    # Immutable location snapshot captured at complaint submission time.
    facility_code_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)
    facility_name_snapshot: Mapped[str] = mapped_column(String(150), nullable=False)
    block_name_snapshot: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    floor_label_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)
    room_number_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)
    facility_type_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)

    # Legacy column kept nullable for schema compatibility; Phases 4+ use complaint_attachments.
    evidence_image_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # Local AI triage fields (reserved for Phase 6; kept null in Phase 5).
    ai_category: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    ai_recommended_priority: Mapped[ComplaintPriority | None] = mapped_column(
        Enum(ComplaintPriority, native_enum=False, length=24, values_callable=_enum_values),
        nullable=True,
    )
    ai_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    ai_routing_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    duplicate_of_complaint_id: Mapped[int | None] = mapped_column(
        ForeignKey("complaints.id", ondelete="SET NULL"),
        nullable=True,
    )

    assigned_department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    assigned_department: Mapped[str | None] = mapped_column(String(100), index=True, nullable=True)
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ComplaintStatus] = mapped_column(
        Enum(ComplaintStatus, native_enum=False, length=24, values_callable=_enum_values),
        default=ComplaintStatus.SUBMITTED,
        index=True,
        nullable=False,
    )
    priority: Mapped[ComplaintPriority] = mapped_column(
        Enum(ComplaintPriority, native_enum=False, length=24, values_callable=_enum_values),
        default=ComplaintPriority.MEDIUM,
        index=True,
        nullable=False,
    )

    # SLA & escalation tracking (Phase 5)
    sla_cycle: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1", nullable=False
    )
    original_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    deadline_adjustment_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    escalation_level: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", index=True, nullable=False
    )
    last_escalated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    student_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reopened_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    reopen_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejected_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_admin_closed: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0", nullable=False
    )
    admin_closed_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    facility = relationship("Facility", back_populates="complaints")
    student = relationship("StudentRecord", back_populates="complaints")
    department_ref = relationship("Department", back_populates="complaints")
    attachments = relationship(
        "ComplaintAttachment",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintAttachment.id.asc()",
    )
    status_logs = relationship(
        "ComplaintStatusLog",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintStatusLog.created_at.asc(), ComplaintStatusLog.id.asc()",
    )
    progress_notes = relationship(
        "ComplaintProgressNote",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintProgressNote.created_at.asc(), ComplaintProgressNote.id.asc()",
    )
    escalations = relationship(
        "ComplaintEscalation",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="ComplaintEscalation.escalated_at.asc(), ComplaintEscalation.id.asc()",
    )
    feedback = relationship(
        "ComplaintFeedback",
        back_populates="complaint",
        uselist=False,
        cascade="all, delete-orphan",
    )
    ai_analysis = relationship(
        "ComplaintAIAnalysis",
        back_populates="complaint",
        uselist=False,
        cascade="all, delete-orphan",
    )
    ai_feedback_entries = relationship(
        "AIReviewFeedback",
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="AIReviewFeedback.created_at.desc()",
    )


class ComplaintAttachment(Campus360Base):
    """Protected photo evidence uploaded by an owning student or management resolver."""

    __tablename__ = "complaint_attachments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    stored_filename: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence_stage: Mapped[str] = mapped_column(
        String(32),
        default=EvidenceStage.COMPLAINT.value,
        server_default=EvidenceStage.COMPLAINT.value,
        index=True,
        nullable=False,
    )
    uploader_role: Mapped[str] = mapped_column(
        String(24),
        default="student",
        server_default="student",
        nullable=False,
    )
    uploaded_by_student_id: Mapped[int | None] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    uploaded_by_management_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    complaint = relationship("Complaint", back_populates="attachments")
    uploaded_by_student = relationship("StudentRecord", back_populates="uploaded_attachments")
    uploaded_by_management = relationship("ManagementUser")


class ComplaintStatusLog(Campus360Base):
    """Immutable audit trail of complaint lifecycle transitions and administrative updates."""

    __tablename__ = "complaint_status_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(
        String(40),
        default=AuditEventType.STATUS_CHANGE.value,
        server_default=AuditEventType.STATUS_CHANGE.value,
        nullable=False,
    )
    actor_role: Mapped[str] = mapped_column(
        String(24),
        default="system",
        server_default="system",
        nullable=False,
    )
    actor_display: Mapped[str | None] = mapped_column(String(160), nullable=True)
    changed_by_student_id: Mapped[int | None] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"),
        nullable=True,
    )
    changed_by_management_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    from_status: Mapped[ComplaintStatus | None] = mapped_column(
        Enum(ComplaintStatus, native_enum=False, length=24, values_callable=_enum_values),
        nullable=True,
    )
    to_status: Mapped[ComplaintStatus] = mapped_column(
        Enum(ComplaintStatus, native_enum=False, length=24, values_callable=_enum_values),
        nullable=False,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    complaint = relationship("Complaint", back_populates="status_logs")
    changed_by_student = relationship("StudentRecord", foreign_keys=[changed_by_student_id])
    changed_by_management = relationship("ManagementUser", back_populates="status_updates")


class ComplaintFeedback(Campus360Base):
    """Student resolution rating and comments submitted upon closing a resolved complaint."""

    __tablename__ = "complaint_feedback"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    complaint = relationship("Complaint", back_populates="feedback")
    student = relationship("StudentRecord", back_populates="feedback_entries")
