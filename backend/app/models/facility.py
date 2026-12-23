"""Campus facility and QR registry ORM model."""

from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Campus360Base, TimestampMixin


class Facility(TimestampMixin, Campus360Base):
    """Represents a physical classroom, laboratory, or campus space mapped to a QR code."""

    __tablename__ = "facilities"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    facility_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    qr_token: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    facility_name: Mapped[str] = mapped_column(
        String(150),
        index=True,
        default="Campus Facility",
        server_default="Campus Facility",
        nullable=False,
    )
    block_name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    floor_label: Mapped[str] = mapped_column(String(64), nullable=False)
    room_number: Mapped[str] = mapped_column(String(64), nullable=False)
    # Normalized "block|floor|room" key preventing accidental duplicate physical locations.
    location_key: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    facility_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    default_department: Mapped[str | None] = mapped_column(String(80), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    complaints = relationship("Complaint", back_populates="facility", lazy="selectin")
