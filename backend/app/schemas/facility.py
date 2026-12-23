"""Pydantic schemas for Campus Facility Registry, bulk imports, and QR endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import FacilityType
from app.schemas.student import ImportRowError

SUPPORTED_FACILITY_TYPES: tuple[str, ...] = tuple(ft.value for ft in FacilityType)
_FACILITY_TYPE_LOOKUP: dict[str, FacilityType] = {
    ft.value.lower(): ft for ft in FacilityType
}


def collapse_whitespace(value: str) -> str:
    """Normalize internal and outer whitespace cleanly."""
    return " ".join(value.strip().split())


def clean_optional_text(value: object) -> str | None:
    """Convert blank optional text fields to None."""
    if value is None:
        return None
    cleaned = collapse_whitespace(str(value))
    return cleaned or None


def build_location_key(block_name: str, floor_label: str, room_number: str) -> str:
    """Compute canonical lowercase physical location key preventing duplicates."""
    return "|".join(
        [
            collapse_whitespace(block_name).lower(),
            collapse_whitespace(floor_label).lower(),
            collapse_whitespace(room_number).lower(),
        ]
    )


def parse_facility_type(value: object) -> FacilityType:
    """Validate and normalize supported campus facility types case-insensitively."""
    if value is None:
        raise ValueError("Facility type is required.")
    cleaned = collapse_whitespace(str(value))
    match = _FACILITY_TYPE_LOOKUP.get(cleaned.lower())
    if match is None:
        allowed = ", ".join(SUPPORTED_FACILITY_TYPES)
        raise ValueError(f"Unsupported facility type '{cleaned}'. Allowed: {allowed}")
    return match


class FacilityCreateRequest(BaseModel):
    """Create campus location payload (facility_code is generated server-side)."""

    facility_name: str = Field(min_length=2, max_length=150)
    block_name: str = Field(min_length=1, max_length=120)
    floor_label: str = Field(min_length=1, max_length=64)
    room_number: str = Field(min_length=1, max_length=64)
    facility_type: FacilityType
    department: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True

    @field_validator("facility_name", "block_name", "floor_label", "room_number")
    @classmethod
    def sanitize_required_text(cls, value: str) -> str:
        cleaned = collapse_whitespace(value)
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("facility_type", mode="before")
    @classmethod
    def validate_type(cls, value: object) -> FacilityType:
        return parse_facility_type(value)

    @field_validator("department", "description", mode="before")
    @classmethod
    def sanitize_optional(cls, value: object) -> str | None:
        return clean_optional_text(value)


class FacilityUpdateRequest(BaseModel):
    """Update campus location details (facility_code is intentionally immutable)."""

    facility_name: str | None = Field(default=None, min_length=2, max_length=150)
    block_name: str | None = Field(default=None, min_length=1, max_length=120)
    floor_label: str | None = Field(default=None, min_length=1, max_length=64)
    room_number: str | None = Field(default=None, min_length=1, max_length=64)
    facility_type: FacilityType | None = None
    department: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None

    @field_validator("facility_name", "block_name", "floor_label", "room_number")
    @classmethod
    def sanitize_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = collapse_whitespace(value)
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("facility_type", mode="before")
    @classmethod
    def validate_type(cls, value: object) -> FacilityType | None:
        if value is None:
            return None
        return parse_facility_type(value)

    @field_validator("department", "description", mode="before")
    @classmethod
    def sanitize_optional(cls, value: object) -> str | None:
        return clean_optional_text(value)


class FacilityStatusUpdateRequest(BaseModel):
    """Activate or deactivate a campus location without deleting historical references."""

    is_active: bool


class FacilityOut(BaseModel):
    """Management-facing campus facility record."""

    id: int
    facility_code: str
    facility_name: str
    block_name: str
    floor_label: str
    room_number: str
    facility_type: str
    department: str | None
    description: str | None
    is_active: bool
    qr_target_url: str | None
    created_at: datetime
    updated_at: datetime


class FacilityListResponse(BaseModel):
    """Paginated campus facility directory."""

    items: list[FacilityOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    blocks: list[str]
    facility_types: list[str]


class FacilityTypeStat(BaseModel):
    """Facility count grouped by type."""

    facility_type: str
    total: int
    active: int
    inactive: int


class FacilityStatsResponse(BaseModel):
    """Real database statistics for campus locations."""

    total_facilities: int
    active_facilities: int
    inactive_facilities: int
    total_buildings: int
    classrooms_count: int
    laboratories_count: int
    type_breakdown: list[FacilityTypeStat]


class BulkQrRequest(BaseModel):
    """Selected facility IDs for bulk QR download or A4 label print sheet."""

    facility_ids: list[int] = Field(min_length=1, max_length=200)
    format: Literal["png", "svg"] = "png"


class PrintLabelItem(BaseModel):
    """Structured printable label data for browser A4 layout."""

    facility: FacilityOut
    target_url: str
    svg_markup: str


class PrintSheetResponse(BaseModel):
    """Collection of printable labels generated on demand."""

    items: list[PrintLabelItem]


class StudentFacilityOut(BaseModel):
    """Read-only verified location details displayed to authenticated students after QR scan."""

    facility_code: str
    facility_name: str
    block_name: str
    floor_label: str
    room_number: str
    facility_type: str
    department: str | None
    description: str | None
    is_active: bool


class FacilityImportPreviewRow(BaseModel):
    """Pre-import validation preview entry for CSV/XLSX facility uploads."""

    row_number: int
    facility_name: str
    block_name: str
    floor_label: str
    room_number: str
    facility_type: str
    department: str | None
    description: str | None
    is_active: bool
    status: Literal["valid", "duplicate", "error"]
    error_message: str | None = None


class FacilityImportSummary(BaseModel):
    """Result summary for dry-run validation or committed facility CSV/XLSX import."""

    dry_run: bool
    file_type: Literal["csv", "xlsx"]
    total_rows: int
    valid_rows: int
    imported_count: int
    skipped_count: int
    error_count: int
    errors: list[ImportRowError]
    preview_rows: list[FacilityImportPreviewRow]
