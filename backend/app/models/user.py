"""Student and Management user ORM models (no Faculty portal/model)."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Campus360Base, TimestampMixin


class StudentRecord(TimestampMixin, Campus360Base):
    """Verified student directory entry (synthetic records in development)."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    roll_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    institutional_email: Mapped[str | None] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=True,
    )
    department: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    academic_year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    section: Mapped[str] = mapped_column(
        String(20),
        default="A",
        server_default="A",
        nullable=False,
    )
    # Roll number alone never grants access; requires Argon2id PIN hash provisioned separately.
    verification_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    is_demo_record: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    token_version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False,
    )
    failed_login_attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    complaints = relationship("Complaint", back_populates="student", lazy="selectin")
    uploaded_attachments = relationship("ComplaintAttachment", back_populates="uploaded_by_student")
    feedback_entries = relationship("ComplaintFeedback", back_populates="student", lazy="selectin")


class ManagementUser(TimestampMixin, Campus360Base):
    """College management staff account for reviewing and resolving complaints."""

    __tablename__ = "management_users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    staff_id: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False)
    role_title: Mapped[str] = mapped_column(String(100), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo_record: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Restricted permission for sensitive safety/harassment complaints without creating a third role.
    can_handle_sensitive: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="0",
        nullable=False,
    )
    token_version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False,
    )
    failed_login_attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    status_updates = relationship("ComplaintStatusLog", back_populates="changed_by_management", lazy="selectin")
