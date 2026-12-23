"""Pydantic schemas for Phase 7-8 analytics, infrastructure health, notifications, reports, and settings."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import ComplaintPriority, ComplaintStatus
from app.schemas.facility import clean_optional_text

RangePreset = Literal[
    "today",
    "7d",
    "30d",
    "90d",
    "academic_period",
    "custom",
    "all",
]

ReportTypeLiteral = Literal[
    "complete_summary",
    "department_performance",
    "building_facility",
    "sla_compliance",
    "overdue_complaints",
    "student_satisfaction",
    "monthly_management",
    "ai_performance",
]

ReportFormatLiteral = Literal["csv", "xlsx", "pdf"]


class AnalyticsKPIOut(BaseModel):
    total_complaints: int
    open_complaints: int
    new_complaints: int
    under_review_complaints: int
    in_progress_complaints: int
    resolved_complaints: int
    closed_complaints: int
    student_confirmed_closures: int
    administrative_closures: int
    reopened_complaints: int
    rejected_complaints: int
    overdue_complaints: int
    critical_complaints: int
    resolution_rate_percent: float | None
    avg_resolution_hours: float | None
    median_resolution_hours: float | None
    sla_compliance_rate_percent: float | None
    avg_satisfaction_rating: float | None
    feedback_count: int


class TrendPointOut(BaseModel):
    bucket_label: str
    reported: int
    resolved: int


class LabelCountPointOut(BaseModel):
    label: str
    count: int


class DepartmentPerfPointOut(BaseModel):
    department: str
    assigned: int
    resolved: int
    pending: int
    overdue: int


class SlaComplianceBreakdownOut(BaseModel):
    resolved_within_sla: int
    resolved_after_sla: int
    open_within_sla: int
    open_overdue: int
    no_sla_policy: int


class ResolutionBucketOut(BaseModel):
    bucket: str
    count: int


class StarRatingPointOut(BaseModel):
    stars: int
    label: str
    count: int


class ReopenBreakdownPointOut(BaseModel):
    category: str
    reopened_tickets: int
    total_reopen_events: int


class FacilityHealthItemOut(BaseModel):
    facility_id: int
    facility_code: str
    facility_name: str
    block_name: str
    floor_label: str
    room_number: str
    facility_type: str
    total_complaints: int
    open_complaints: int
    overdue_complaints: int
    critical_open: int
    electrical_issues: int
    internet_issues: int
    lab_equipment_issues: int
    avg_resolution_hours: float | None
    health_status: Literal["good", "attention_required", "high_maintenance_workload"]
    health_label: str


class BuildingIntensityItemOut(BaseModel):
    block_name: str
    total_complaints: int
    open_complaints: int
    overdue_complaints: int
    electrical_issues: int
    internet_issues: int
    lab_equipment_issues: int
    health_status: Literal["good", "attention_required", "high_maintenance_workload"]


class CampusInfrastructureIntelligenceOut(BaseModel):
    health_formula_explanation: str
    top_reported_locations: list[FacilityHealthItemOut]
    buildings: list[BuildingIntensityItemOut]
    recurring_electrical_locations: list[FacilityHealthItemOut]
    recurring_internet_locations: list[FacilityHealthItemOut]
    recurring_lab_equipment_locations: list[FacilityHealthItemOut]
    repeated_complaint_facilities: list[FacilityHealthItemOut]
    locations_needing_attention: list[FacilityHealthItemOut]


class AnalyticsFilterOptionsOut(BaseModel):
    buildings: list[str]
    categories: list[str]
    departments: list[dict[str, Any]]
    facilities: list[dict[str, Any]]
    academic_period_label: str
    academic_period_start: str | None
    academic_period_end: str | None


class AnalyticsDashboardResponse(BaseModel):
    range_preset: RangePreset
    effective_from: date | None
    effective_to: date | None
    granularity: Literal["day", "week", "month"]
    empty_data: bool
    sensitive_excluded_notice: str
    kpis: AnalyticsKPIOut
    trends: list[TrendPointOut]
    categories: list[LabelCountPointOut]
    statuses: list[LabelCountPointOut]
    departments: list[DepartmentPerfPointOut]
    buildings: list[LabelCountPointOut]
    priorities: list[LabelCountPointOut]
    sla_compliance: SlaComplianceBreakdownOut
    resolution_distribution: list[ResolutionBucketOut]
    satisfaction_distribution: list[StarRatingPointOut]
    reopen_analysis: list[ReopenBreakdownPointOut]
    infrastructure: CampusInfrastructureIntelligenceOut
    filter_options: AnalyticsFilterOptionsOut


class NotificationOut(BaseModel):
    id: int
    notification_type: str
    title: str
    message: str
    complaint_reference: str | None
    is_sensitive_complaint: bool
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class NotificationListResponse(BaseModel):
    unread_count: int
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[NotificationOut]


class NotificationMarkReadResponse(BaseModel):
    updated_count: int
    unread_count: int


class EmailDeliveryLogOut(BaseModel):
    id: int
    recipient_role: str
    recipient_email_masked: str
    event_type: str
    subject: str
    body_preview: str
    complaint_reference: str | None
    delivery_mode: str
    status: str
    attempts: int
    last_error: str | None
    sent_at: datetime | None
    created_at: datetime


class EmailLogListResponse(BaseModel):
    smtp_enabled: bool
    smtp_delivery_mode: str
    total: int
    items: list[EmailDeliveryLogOut]


class PlatformSettingsOut(BaseModel):
    institution_name: str
    institution_short_code: str
    institution_logo_url: str | None
    academic_period_label: str
    academic_period_start: date | None
    academic_period_end: date | None
    enable_in_app_notifications: bool
    enable_email_notifications: bool
    sla_warning_hours_before: int
    ai_confidence_threshold: float
    ai_duplicate_threshold: float
    ai_fallback_duplicate_threshold: float
    updated_at: datetime
    # Read-only safe operational posture flags (ZERO secrets exposed)
    smtp_enabled: bool
    smtp_real_delivery_allowed: bool
    rate_limit_backend: str
    redis_configured: bool
    oidc_configured: bool
    security_headers_enabled: bool
    hsts_enabled: bool


class PlatformSettingsUpdateRequest(BaseModel):
    institution_name: str = Field(min_length=2, max_length=120)
    institution_short_code: str = Field(min_length=2, max_length=24)
    institution_logo_url: str | None = Field(default=None, max_length=255)
    academic_period_label: str = Field(min_length=3, max_length=80)
    academic_period_start: date | None = None
    academic_period_end: date | None = None
    enable_in_app_notifications: bool = True
    enable_email_notifications: bool = False
    sla_warning_hours_before: int = Field(default=2, ge=1, le=72)
    ai_confidence_threshold: float = Field(default=0.55, ge=0.05, le=0.99)
    ai_duplicate_threshold: float = Field(default=0.60, ge=0.10, le=0.99)
    ai_fallback_duplicate_threshold: float = Field(default=0.28, ge=0.10, le=0.99)

    @field_validator("institution_name", "institution_short_code", "academic_period_label")
    @classmethod
    def strip_required(cls, value: str) -> str:
        return " ".join(value.strip().split())

    @field_validator("institution_logo_url", mode="before")
    @classmethod
    def validate_safe_logo_url(cls, value: object) -> str | None:
        cleaned = clean_optional_text(value)
        if not cleaned:
            return None
        lowered = cleaned.lower()
        if lowered.startswith(("javascript:", "data:", "vbscript:", "file:")):
            raise ValueError("Logo URL uses a disallowed scheme.")
        if not (cleaned.startswith("/") or lowered.startswith(("https://", "http://"))):
            raise ValueError("Logo URL must be an application-relative path (/) or http(s) URL.")
        return cleaned

    @model_validator(mode="after")
    def validate_dates(self) -> "PlatformSettingsUpdateRequest":
        if (
            self.academic_period_start is not None
            and self.academic_period_end is not None
            and self.academic_period_end < self.academic_period_start
        ):
            raise ValueError("Academic period end date cannot precede start date.")
        return self


class SettingsAuditLogOut(BaseModel):
    id: int
    actor_display: str
    changed_fields: dict[str, Any] | None
    summary: str
    created_at: datetime


class ReportAuditLogOut(BaseModel):
    id: int
    actor_display: str
    report_type: str
    export_format: str
    filters: dict[str, Any] | None
    row_count: int
    filename: str
    created_at: datetime


class ReportCatalogItemOut(BaseModel):
    report_type: ReportTypeLiteral
    title: str
    description: str
    privacy_note: str


class StudentHelpItemOut(BaseModel):
    step: int
    title: str
    detail: str


class SystemCapabilitiesStatusOut(BaseModel):
    report_types: list[ReportCatalogItemOut]
    recent_report_audits: list[ReportAuditLogOut]


class OidcProviderStatusOut(BaseModel):
    provider_configured: bool
    provider_name: str
    issuer_url: str | None
    fail_closed_in_production: bool
    requirements_checklist: list[str]
