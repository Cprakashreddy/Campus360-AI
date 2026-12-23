"""Pydantic schemas for management student records, stats, and bulk import."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.security import is_valid_roll_number, normalize_roll_number

CANONICAL_DEPARTMENTS: tuple[str, ...] = (
    "AI & DS",
    "CSE",
    "ECE",
    "EEE",
    "MECH",
    "CIVIL",
)

_DEPARTMENT_ALIASES: dict[str, str] = {
    "ai & ds": "AI & DS",
    "ai&ds": "AI & DS",
    "aids": "AI & DS",
    "ai and ds": "AI & DS",
    "artificial intelligence and data science": "AI & DS",
    "cse": "CSE",
    "computer science": "CSE",
    "ece": "ECE",
    "eee": "EEE",
    "mech": "MECH",
    "mechanical": "MECH",
    "civil": "CIVIL",
}


def normalize_department(raw_value: str) -> str:
    """Normalize known department aliases cleanly while preserving custom names."""
    cleaned = " ".join(raw_value.strip().split())
    alias_match = _DEPARTMENT_ALIASES.get(cleaned.lower())
    if alias_match:
        return alias_match
    return cleaned


def _clean_optional_email(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    return text or None


class StudentCreateRequest(BaseModel):
    """Create student payload (intentionally excludes passwords and PINs)."""

    roll_number: str = Field(min_length=4, max_length=32)
    full_name: str = Field(min_length=2, max_length=150)
    department: str = Field(min_length=2, max_length=100)
    academic_year: int = Field(ge=1, le=6)
    section: str = Field(min_length=1, max_length=20)
    institutional_email: EmailStr | None = None
    is_active: bool = True

    @field_validator("roll_number")
    @classmethod
    def validate_roll(cls, value: str) -> str:
        normalized = normalize_roll_number(value)
        if not is_valid_roll_number(normalized):
            raise ValueError("Roll number must be 4-32 alphanumeric or hyphen characters.")
        return normalized

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("department")
    @classmethod
    def validate_department(cls, value: str) -> str:
        cleaned = normalize_department(value)
        if len(cleaned) < 2:
            raise ValueError("Department must be at least 2 characters.")
        return cleaned

    @field_validator("section")
    @classmethod
    def validate_section(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned or len(cleaned) > 20:
            raise ValueError("Section must be 1-20 characters.")
        return cleaned

    @field_validator("institutional_email", mode="before")
    @classmethod
    def preprocess_email(cls, value: object) -> str | None:
        return _clean_optional_email(value)


class StudentUpdateRequest(BaseModel):
    """Partial update payload for student details."""

    roll_number: str | None = Field(default=None, min_length=4, max_length=32)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    department: str | None = Field(default=None, min_length=2, max_length=100)
    academic_year: int | None = Field(default=None, ge=1, le=6)
    section: str | None = Field(default=None, min_length=1, max_length=20)
    institutional_email: EmailStr | None = None
    is_active: bool | None = None

    @field_validator("roll_number")
    @classmethod
    def validate_roll(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = normalize_roll_number(value)
        if not is_valid_roll_number(normalized):
            raise ValueError("Roll number must be 4-32 alphanumeric or hyphen characters.")
        return normalized

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("department")
    @classmethod
    def validate_department(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_department(value)

    @field_validator("section")
    @classmethod
    def validate_section(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("Section cannot be blank.")
        return cleaned

    @field_validator("institutional_email", mode="before")
    @classmethod
    def preprocess_email(cls, value: object) -> str | None:
        return _clean_optional_email(value)


class StudentStatusUpdateRequest(BaseModel):
    """Activate or deactivate a student record without permanent deletion."""

    is_active: bool


class DemoPinProvisionRequest(BaseModel):
    """Separate demo-mode PIN provisioning payload."""

    pin: str = Field(min_length=4, max_length=32)

    @field_validator("pin")
    @classmethod
    def validate_pin(cls, value: str) -> str:
        if any(ch.isspace() for ch in value):
            raise ValueError("PIN must not contain spaces.")
        return value


class StudentOut(BaseModel):
    """Publicly safe student directory view (never includes verification hashes)."""

    id: int
    roll_number: str
    full_name: str
    department: str
    academic_year: int
    section: str
    institutional_email: str | None
    is_active: bool
    is_demo_record: bool
    has_demo_pin: bool
    created_at: datetime
    updated_at: datetime


class StudentListResponse(BaseModel):
    """Paginated student directory listing."""

    items: list[StudentOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    departments: list[str]


class DepartmentStat(BaseModel):
    """Per-department counts for management overview."""

    department: str
    total: int
    active: int
    inactive: int


class ManagementStatsResponse(BaseModel):
    """Real database statistics for Management Dashboard."""

    total_students: int
    active_students: int
    inactive_students: int
    total_departments: int
    department_breakdown: list[DepartmentStat]


class ImportRowError(BaseModel):
    """Validation or conflict error detected on a single import row."""

    row_number: int
    roll_number: str | None = None
    field: str
    message: str


class ImportPreviewRow(BaseModel):
    """Preview representation for pre-import validation."""

    row_number: int
    roll_number: str
    full_name: str
    department: str
    academic_year: int | None
    section: str
    institutional_email: str | None
    is_active: bool
    status: Literal["valid", "duplicate", "error"]
    error_message: str | None = None


class StudentImportSummary(BaseModel):
    """Result summary for dry-run validation or committed CSV/XLSX bulk import."""

    dry_run: bool
    file_type: Literal["csv", "xlsx"]
    total_rows: int
    valid_rows: int
    imported_count: int
    skipped_count: int
    error_count: int
    errors: list[ImportRowError]
    preview_rows: list[ImportPreviewRow]
