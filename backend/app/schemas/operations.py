"""Pydantic schemas for Departments, category routing rules, SLA policies, and escalations."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.enums import ComplaintCategory, ComplaintPriority
from app.schemas.complaint import parse_complaint_category
from app.schemas.facility import clean_optional_text, collapse_whitespace


class DepartmentCreateRequest(BaseModel):
    department_name: str = Field(min_length=2, max_length=120)
    department_code: str = Field(min_length=2, max_length=32)
    description: str | None = Field(default=None, max_length=1000)
    contact_name: str | None = Field(default=None, max_length=120)
    contact_email: str | None = Field(default=None, max_length=255)
    is_active: bool = True

    @field_validator("department_name")
    @classmethod
    def sanitize_name(cls, value: str) -> str:
        cleaned = collapse_whitespace(value)
        if len(cleaned) < 2:
            raise ValueError("Department name must be at least 2 characters.")
        return cleaned

    @field_validator("department_code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        cleaned = collapse_whitespace(value).upper().replace(" ", "-")
        if len(cleaned) < 2:
            raise ValueError("Department code must be at least 2 characters.")
        return cleaned

    @field_validator("description", "contact_name", "contact_email", mode="before")
    @classmethod
    def sanitize_optional(cls, value: object) -> str | None:
        return clean_optional_text(value)


class DepartmentUpdateRequest(BaseModel):
    department_name: str | None = Field(default=None, min_length=2, max_length=120)
    department_code: str | None = Field(default=None, min_length=2, max_length=32)
    description: str | None = Field(default=None, max_length=1000)
    contact_name: str | None = Field(default=None, max_length=120)
    contact_email: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None

    @field_validator("department_name")
    @classmethod
    def sanitize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = collapse_whitespace(value)
        if len(cleaned) < 2:
            raise ValueError("Department name must be at least 2 characters.")
        return cleaned

    @field_validator("department_code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = collapse_whitespace(value).upper().replace(" ", "-")
        if len(cleaned) < 2:
            raise ValueError("Department code must be at least 2 characters.")
        return cleaned

    @field_validator("description", "contact_name", "contact_email", mode="before")
    @classmethod
    def sanitize_optional(cls, value: object) -> str | None:
        return clean_optional_text(value)


class DepartmentStatusUpdateRequest(BaseModel):
    is_active: bool


class DepartmentOut(BaseModel):
    id: int
    department_name: str
    department_code: str
    description: str | None
    contact_name: str | None
    contact_email: str | None
    is_active: bool
    assigned_complaints_count: int
    active_complaints_count: int
    created_at: datetime
    updated_at: datetime


class CategoryMappingOut(BaseModel):
    id: int
    category: str
    department_id: int
    department_name: str
    department_code: str
    department_is_active: bool
    rule_notes: str | None
    is_active: bool
    updated_at: datetime


class CategoryMappingUpdateRequest(BaseModel):
    department_id: int = Field(ge=1)
    rule_notes: str | None = Field(default=None, max_length=255)
    is_active: bool = True

    @field_validator("rule_notes", mode="before")
    @classmethod
    def clean_notes(cls, value: object) -> str | None:
        return clean_optional_text(value)


class CategoryMappingCreateOrSetRequest(BaseModel):
    category: ComplaintCategory
    department_id: int = Field(ge=1)
    rule_notes: str | None = Field(default=None, max_length=255)
    is_active: bool = True

    @field_validator("category", mode="before")
    @classmethod
    def validate_cat(cls, value: object) -> ComplaintCategory:
        return parse_complaint_category(value)


class DepartmentListResponse(BaseModel):
    items: list[DepartmentOut]
    total: int
    mappings: list[CategoryMappingOut]


class SLAPolicyOut(BaseModel):
    id: int
    priority: ComplaintPriority
    priority_label: str
    target_hours: int
    escalation_step_hours: int
    is_active: bool
    notes: str | None
    updated_at: datetime


class SLAPolicyUpdateRequest(BaseModel):
    target_hours: int = Field(ge=1, le=720)
    escalation_step_hours: int = Field(ge=1, le=240)
    is_active: bool = True
    notes: str | None = Field(default=None, max_length=255)

    @field_validator("notes", mode="before")
    @classmethod
    def clean_notes(cls, value: object) -> str | None:
        return clean_optional_text(value)


class EscalationRecordOut(BaseModel):
    id: int
    sla_cycle: int
    escalation_level: int
    trigger_source: str
    reason: str
    escalated_at: datetime


class EscalationCheckResultOut(BaseModel):
    checked_complaints: int
    newly_escalated_count: int
    level1_triggered: int
    level2_triggered: int
    level3_triggered: int
    checked_at: datetime
