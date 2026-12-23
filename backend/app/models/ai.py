"""Phase 6 AI analysis persistence, non-destructive duplicate linking, and review feedback models."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Campus360Base, TimestampMixin, utc_now
from app.models.enums import ComplaintPriority


def _enum_values(enum_cls: type) -> list[str]:
    return [member.value for member in enum_cls]


class ComplaintAIAnalysis(TimestampMixin, Campus360Base):
    """Stores AI predictions, explainability, summary, and human approval status per complaint."""

    __tablename__ = "complaint_ai_analyses"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    predicted_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    category_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    alternative_categories: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON, nullable=True
    )
    recommended_priority: Mapped[ComplaintPriority | None] = mapped_column(
        Enum(ComplaintPriority, native_enum=False, length=24, values_callable=_enum_values),
        nullable=True,
    )
    priority_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    recommended_department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
    )
    recommended_department_name: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    extractive_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    safety_flags_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    duplicate_candidates_json: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON, nullable=True
    )
    is_low_confidence: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0", index=True, nullable=False
    )
    model_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    duplicate_engine: Mapped[str] = mapped_column(
        String(40), default="tfidf_fallback", server_default="tfidf_fallback", nullable=False
    )
    analysis_status: Mapped[str] = mapped_column(
        String(32), default="completed", server_default="completed", index=True, nullable=False
    )
    error_message: Mapped[str | None] = mapped_column(String(300), nullable=True)
    inference_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)

    human_reviewed: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0", index=True, nullable=False
    )
    human_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reviewed_by_management_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    analyzed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    complaint = relationship("Complaint", back_populates="ai_analysis")
    recommended_department = relationship("Department")
    reviewed_by_management = relationship("ManagementUser")


class ComplaintDuplicateLink(TimestampMixin, Campus360Base):
    """Non-destructive relationship linking two complaints without merging or deleting records."""

    __tablename__ = "complaint_duplicate_links"
    __table_args__ = (
        UniqueConstraint(
            "primary_complaint_id",
            "related_complaint_id",
            name="uq_complaint_duplicate_links_pair",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    primary_complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    related_complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    relationship_status: Mapped[str] = mapped_column(
        String(24), default="suggested", server_default="suggested", index=True, nullable=False
    )
    decision_notes: Mapped[str | None] = mapped_column(String(300), nullable=True)
    confirmed_by_management_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        nullable=True,
    )

    primary_complaint = relationship(
        "Complaint", foreign_keys=[primary_complaint_id]
    )
    related_complaint = relationship(
        "Complaint", foreign_keys=[related_complaint_id]
    )
    confirmed_by_management = relationship("ManagementUser")


class AIReviewFeedback(Campus360Base):
    """Captures management approvals/corrections for offline evaluation and retraining."""

    __tablename__ = "ai_review_feedback"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    complaint_id: Mapped[int] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    ai_analysis_id: Mapped[int | None] = mapped_column(
        ForeignKey("complaint_ai_analyses.id", ondelete="SET NULL"),
        nullable=True,
    )
    predicted_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    predicted_priority: Mapped[str | None] = mapped_column(String(24), nullable=True)
    recommended_department: Mapped[str | None] = mapped_column(String(120), nullable=True)
    final_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    final_priority: Mapped[str | None] = mapped_column(String(24), nullable=True)
    final_department: Mapped[str | None] = mapped_column(String(120), nullable=True)
    accepted_category: Mapped[bool] = mapped_column(Boolean, nullable=False)
    accepted_priority: Mapped[bool] = mapped_column(Boolean, nullable=False)
    accepted_department: Mapped[bool] = mapped_column(Boolean, nullable=False)
    correction_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reviewed_by_management_id: Mapped[int | None] = mapped_column(
        ForeignKey("management_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    complaint = relationship("Complaint", back_populates="ai_feedback_entries")
    ai_analysis = relationship("ComplaintAIAnalysis")
    reviewed_by_management = relationship("ManagementUser")
