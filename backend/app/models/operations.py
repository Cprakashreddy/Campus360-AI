"""Phase 5 operational ORM models: departments, routing rules, SLA policies, notes, and escalations."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Campus360Base, TimestampMixin, utc_now
from app.models.enums import ComplaintPriority


def _enum_values(enum_cls: type) -> list[str]:
    return [member.value for member in enum_cls]


class Department(TimestampMixin, Campus360Base):
    """Organizational maintenance/administrative unit managed by authorized Management."""

    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    department_name: Mapped[str] = mapped_column(
        String(120), unique=True, index=True, nullable=False
    )
    department_code: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="1", index=True, nullable=False
    )

    category_mappings = relationship(
        "CategoryDepartmentMapping", back_populates="department"
    )
    complaints = relationship("Complaint", back_populates="department_ref")


class CategoryDepartmentMapping(TimestampMixin, Campus360Base):
    """Deterministic rule-based mapping between complaint categories and departments."""

    __tablename__ = "category_department_mappings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    rule_notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="1", nullable=False
    )

    department = relationship("Department", back_populates="category_mappings")


class SLAPolicy(TimestampMixin, Campus360Base):
    """Configurable demonstration SLA targets (elapsed hours) and escalation intervals."""

    __tablename__ = "sla_policies"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    priority: Mapped[ComplaintPriority] = mapped_column(
        Enum(ComplaintPriority, native_enum=False, length=24, values_callable=_enum_values),
        unique=True,
        index=True,
        nullable=False,
    )
    target_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    escalation_step_hours: Mapped[int] = mapped_column(
        Integer, default=12, server_default="12", nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="1", nullable=False
    )
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)


class ComplaintProgressNote(Campus360Base):
    """Management progress updates separated into internal vs student-visible notes."""

    __tablename__ = "complaint_progress_notes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    author_management_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    author_display: Mapped[str] = mapped_column(String(160), nullable=False)
    is_internal: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0", index=True, nullable=False
    )
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    complaint = relationship("Complaint", back_populates="progress_notes")
    author_management = relationship("ManagementUser")


class ComplaintEscalation(Campus360Base):
    """Idempotent record of deterministic SLA escalations per complaint SLA cycle."""

    __tablename__ = "complaint_escalations"
    __table_args__ = (
        UniqueConstraint(
            "complaint_id",
            "sla_cycle",
            "escalation_level",
            name="uq_complaint_escalations_cycle_level",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sla_cycle: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1", nullable=False
    )
    escalation_level: Mapped[int] = mapped_column(Integer, nullable=False)
    trigger_source: Mapped[str] = mapped_column(String(40), nullable=False)
    triggered_by_management_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    escalated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    complaint = relationship("Complaint", back_populates="escalations")
    triggered_by_management = relationship("ManagementUser")
