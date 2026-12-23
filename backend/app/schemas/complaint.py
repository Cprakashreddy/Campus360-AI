"""Pydantic schemas for complaints, evidence uploads, full resolution lifecycle, SLA, and feedback."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import (
    AuditEventType,
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
    EvidenceStage,
)
from app.schemas.facility import clean_optional_text, collapse_whitespace

SUPPORTED_COMPLAINT_CATEGORIES: tuple[str, ...] = tuple(
    cat.value for cat in ComplaintCategory
)
_CATEGORY_LOOKUP: dict[str, ComplaintCategory] = {
    cat.value.lower(): cat for cat in ComplaintCategory
}

STATUS_LABELS: dict[ComplaintStatus, str] = {
    ComplaintStatus.SUBMITTED: "Submitted",
    ComplaintStatus.UNDER_REVIEW: "Under Review",
    ComplaintStatus.ASSIGNED: "Assigned",
    ComplaintStatus.IN_PROGRESS: "In Progress",
    ComplaintStatus.RESOLVED: "Resolved",
    ComplaintStatus.REOPENED: "Reopened",
    ComplaintStatus.CLOSED: "Closed",
    ComplaintStatus.REJECTED: "Rejected",
}

PRIORITY_LABELS: dict[ComplaintPriority, str] = {
    ComplaintPriority.LOW: "Low",
    ComplaintPriority.MEDIUM: "Medium",
    ComplaintPriority.HIGH: "High",
    ComplaintPriority.CRITICAL: "Critical",
}


def parse_complaint_category(value: object) -> ComplaintCategory:
    """Validate manual complaint category against the 12 official categories."""
    if value is None:
        raise ValueError("Complaint category is required.")
    cleaned = collapse_whitespace(str(value))
    match = _CATEGORY_LOOKUP.get(cleaned.lower())
    if match is None:
        allowed = ", ".join(SUPPORTED_COMPLAINT_CATEGORIES)
        raise ValueError(f"Unsupported complaint category '{cleaned}'. Allowed: {allowed}")
    return match


class ComplaintCreateValidated(BaseModel):
    """Server-side validation model for multipart complaint creation."""

    facility_code: str = Field(min_length=2, max_length=64)
    category: ComplaintCategory
    title: str = Field(min_length=5, max_length=120)
    description: str = Field(min_length=10, max_length=2000)
    idempotency_key: str | None = Field(default=None, max_length=128)

    @field_validator("facility_code")
    @classmethod
    def normalize_facility_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("Facility code is required.")
        return cleaned

    @field_validator("category", mode="before")
    @classmethod
    def validate_category(cls, value: object) -> ComplaintCategory:
        return parse_complaint_category(value)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        cleaned = collapse_whitespace(value)
        if len(cleaned) < 5 or len(cleaned) > 120:
            raise ValueError("Complaint title must be between 5 and 120 characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str) -> str:
        cleaned = "\n".join(line.strip() for line in value.strip().splitlines()).strip()
        if len(cleaned) < 10 or len(cleaned) > 2000:
            raise ValueError("Complaint description must be between 10 and 2000 characters.")
        return cleaned

    @field_validator("idempotency_key", mode="before")
    @classmethod
    def normalize_idempotency(cls, value: object) -> str | None:
        return clean_optional_text(value)


class ComplaintReviewRequest(BaseModel):
    """Management request to move SUBMITTED or REOPENED complaints to UNDER_REVIEW."""

    target_status: ComplaintStatus = ComplaintStatus.UNDER_REVIEW
    comment: str | None = Field(default=None, max_length=500)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("comment", mode="before")
    @classmethod
    def clean_comment(cls, value: object) -> str | None:
        return clean_optional_text(value)


class ComplaintCategoryUpdateRequest(BaseModel):
    """Management request to correct the manually selected complaint category."""

    category: ComplaintCategory
    comment: str | None = Field(default=None, max_length=500)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("category", mode="before")
    @classmethod
    def validate_category(cls, value: object) -> ComplaintCategory:
        return parse_complaint_category(value)

    @field_validator("comment", mode="before")
    @classmethod
    def clean_comment(cls, value: object) -> str | None:
        return clean_optional_text(value)


class ComplaintPriorityUpdateRequest(BaseModel):
    """Management request to adjust priority with a documented reason."""

    priority: ComplaintPriority
    reason: str = Field(min_length=3, max_length=500)
    adjust_due_date_to_policy: bool = False
    deadline_adjustment_reason: str | None = Field(default=None, max_length=300)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = collapse_whitespace(value)
        if len(cleaned) < 3:
            raise ValueError("Reason for priority change must be at least 3 characters.")
        return cleaned

    @field_validator("deadline_adjustment_reason", mode="before")
    @classmethod
    def clean_deadline_reason(cls, value: object) -> str | None:
        return clean_optional_text(value)


class ComplaintAssignRequest(BaseModel):
    """Assign or reassign a complaint to an active organizational department."""

    department_id: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=500)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("reason", mode="before")
    @classmethod
    def clean_reason(cls, value: object) -> str | None:
        return clean_optional_text(value)


class ComplaintStartRequest(BaseModel):
    """Start maintenance work (ASSIGNED -> IN_PROGRESS)."""

    comment: str | None = Field(default=None, max_length=500)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("comment", mode="before")
    @classmethod
    def clean_comment(cls, value: object) -> str | None:
        return clean_optional_text(value)


class ComplaintProgressNoteCreateRequest(BaseModel):
    """Add either a student-visible progress update or an internal management note."""

    note: str = Field(min_length=3, max_length=1500)
    is_internal: bool = False
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str) -> str:
        cleaned = collapse_whitespace(value)
        if len(cleaned) < 3:
            raise ValueError("Note must be at least 3 characters.")
        return cleaned


class ComplaintRejectRequest(BaseModel):
    """Reject a complaint from UNDER_REVIEW with a mandatory reason."""

    reason: str = Field(min_length=5, max_length=1000)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = collapse_whitespace(value)
        if len(cleaned) < 5:
            raise ValueError("Rejection reason must be at least 5 characters.")
        return cleaned


class ComplaintAdminCloseRequest(BaseModel):
    """Exceptional administrative closure requiring a separately audited reason."""

    reason: str = Field(min_length=5, max_length=1000)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = collapse_whitespace(value)
        if len(cleaned) < 5:
            raise ValueError("Administrative closure reason must be at least 5 characters.")
        return cleaned


class StudentComplaintConfirmRequest(BaseModel):
    """Student resolution confirmation closing the complaint and recording 1-5 feedback."""

    rating: int = Field(ge=1, le=5)
    comments: str | None = Field(default=None, max_length=1500)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("comments", mode="before")
    @classmethod
    def clean_comments(cls, value: object) -> str | None:
        return clean_optional_text(value)


class StudentComplaintReopenRequest(BaseModel):
    """Student request to reopen a resolved complaint when the issue persists."""

    reason: str = Field(min_length=5, max_length=1000)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = collapse_whitespace(value)
        if len(cleaned) < 5:
            raise ValueError("Reopening reason must be at least 5 characters.")
        return cleaned


class ComplaintLocationSnapshotOut(BaseModel):
    """Immutable facility snapshot recorded at complaint submission time."""

    facility_id: int
    facility_code: str
    facility_name: str
    block_name: str
    floor_label: str
    room_number: str
    facility_type: str


class ComplaintAttachmentOut(BaseModel):
    """Safe metadata and authenticated URL for an uploaded photo."""

    id: int
    original_filename: str
    mime_type: str
    file_size: int
    evidence_stage: str = EvidenceStage.COMPLAINT.value
    uploader_role: str = "student"
    created_at: datetime
    download_url: str


class ComplaintStatusLogOut(BaseModel):
    """Audit trail entry for complaint lifecycle transitions and administrative updates."""

    id: int
    event_type: str = AuditEventType.STATUS_CHANGE.value
    from_status: ComplaintStatus | None
    from_status_label: str | None
    to_status: ComplaintStatus
    to_status_label: str
    actor_role: str
    actor_display: str | None
    comment: str | None
    created_at: datetime


class ComplaintProgressNoteOut(BaseModel):
    """Student-visible or internal management progress update."""

    id: int
    author_display: str
    is_internal: bool
    note: str
    created_at: datetime


class ComplaintFeedbackOut(BaseModel):
    """Post-resolution student satisfaction rating and comment."""

    id: int
    rating: int
    comments: str | None
    created_at: datetime


class ComplaintStudentSummaryOut(BaseModel):
    """Student identity attached to a complaint (shown to the student owner and Management)."""

    id: int
    roll_number: str
    full_name: str
    department: str
    academic_year: int
    section: str
    institutional_email: str | None


class DepartmentRecommendationOut(BaseModel):
    """Deterministic rule-based routing hint (explicitly marked as non-AI)."""

    department_id: int | None
    department_name: str
    department_code: str | None
    department_is_active: bool
    source: Literal[
        "rule_category_mapping",
        "rule_facility_default",
        "rule_sensitive_safety",
    ]
    is_ai_generated: bool = False
    explanation: str


class ComplaintEscalationItemOut(BaseModel):
    """Escalation trigger record shown in complaint detail."""

    id: int
    sla_cycle: int
    escalation_level: int
    trigger_source: str
    reason: str
    escalated_at: datetime


class ComplaintSummaryOut(BaseModel):
    """Complaint row model for dashboards, student lists, and management inbox."""

    complaint_reference: str
    version: int
    title: str
    category: str
    status: ComplaintStatus
    status_label: str
    priority: ComplaintPriority
    priority_label: str
    is_sensitive: bool
    requires_immediate_attention: bool
    assigned_department_id: int | None
    assigned_department: str | None
    sla_cycle: int
    original_due_at: datetime | None
    due_at: datetime | None
    is_overdue: bool
    escalation_level: int
    reopened_count: int
    is_admin_closed: bool
    location: ComplaintLocationSnapshotOut
    attachment_count: int
    created_at: datetime
    updated_at: datetime


class ManagementComplaintSummaryOut(ComplaintSummaryOut):
    """Management inbox row including authorized student identity."""

    student: ComplaintStudentSummaryOut


class StudentComplaintDetailOut(ComplaintSummaryOut):
    """Full student-scoped complaint details, evidence metadata, updates, and timeline."""

    description: str
    student: ComplaintStudentSummaryOut
    attachments: list[ComplaintAttachmentOut]
    resolution_attachments: list[ComplaintAttachmentOut]
    status_history: list[ComplaintStatusLogOut]
    student_updates: list[ComplaintProgressNoteOut]
    resolution_notes: str | None
    assigned_at: datetime | None
    started_at: datetime | None
    resolved_at: datetime | None
    student_confirmed_at: datetime | None
    closed_at: datetime | None
    deadline_adjustment_reason: str | None
    last_escalated_at: datetime | None
    reopen_reason: str | None
    rejected_reason: str | None
    admin_closed_reason: str | None
    feedback: ComplaintFeedbackOut | None


class ManagementComplaintDetailOut(StudentComplaintDetailOut):
    """Full management complaint view with student details, routing, internal notes, and actions."""

    department_recommendation: DepartmentRecommendationOut
    internal_notes: list[ComplaintProgressNoteOut]
    escalations: list[ComplaintEscalationItemOut]
    allowed_next_statuses: list[ComplaintStatus]
    can_assign_department: bool
    can_start_work: bool
    can_resolve: bool
    can_reject: bool
    can_admin_close: bool
    current_facility_is_active: bool


class ComplaintSubmissionResponse(BaseModel):
    """Confirmation payload returned after complaint registration."""

    idempotent_replay: bool = False
    complaint: StudentComplaintDetailOut


class StudentComplaintStatsOut(BaseModel):
    """Database-computed complaint counts for the authenticated student."""

    total_complaints: int
    pending_complaints: int
    in_progress_complaints: int
    resolved_complaints: int


class StudentComplaintListResponse(BaseModel):
    """Paginated student complaints list."""

    items: list[ComplaintSummaryOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class FacilityFilterOption(BaseModel):
    """Facility dropdown option for Management complaint filters."""

    id: int
    facility_code: str
    facility_name: str
    block_name: str


class DepartmentFilterOption(BaseModel):
    """Department dropdown option for Management inbox filtering."""

    id: int
    department_code: str
    department_name: str
    is_active: bool


class ManagementComplaintListResponse(BaseModel):
    """Paginated management complaint inbox with dynamic filter metadata."""

    items: list[ManagementComplaintSummaryOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    buildings: list[str]
    facilities: list[FacilityFilterOption]
    departments: list[DepartmentFilterOption]
    categories: list[str]


class BreakdownCountItem(BaseModel):
    """Simple label-count item for Overview breakdown tables."""

    label: str
    count: int


class FacilityBreakdownCountItem(BaseModel):
    """Complaint counts grouped by registered facility snapshot."""

    facility_id: int
    facility_code: str
    facility_name: str
    block_name: str
    count: int


class DepartmentWorkloadItem(BaseModel):
    """Department workload breakdown on Management Overview."""

    department_id: int
    department_name: str
    department_code: str
    is_active: bool
    total_assigned: int
    active_count: int
    resolved_or_closed_count: int
    overdue_count: int


class ManagementFeedbackSummaryOut(BaseModel):
    """Recent student feedback entry shown on Management Overview."""

    complaint_reference: str
    title: str
    category: str
    department_name: str | None
    rating: int
    comments: str | None
    created_at: datetime


class ManagementComplaintStatsOut(BaseModel):
    """Real database complaint KPIs and operational breakdowns for Management Overview."""

    total_complaints: int
    submitted_count: int
    under_review_count: int
    assigned_count: int
    in_progress_count: int
    resolved_count: int
    reopened_count: int
    closed_count: int
    rejected_count: int
    overdue_count: int
    critical_count: int
    escalated_count: int
    average_resolution_hours: float | None
    resolution_rate_percent: float | None
    average_satisfaction_rating: float | None
    feedback_count: int
    category_breakdown: list[BreakdownCountItem]
    facility_breakdown: list[FacilityBreakdownCountItem]
    status_breakdown: list[BreakdownCountItem]
    department_workload: list[DepartmentWorkloadItem]
    recent_complaints: list[ComplaintSummaryOut]
    overdue_complaints: list[ManagementComplaintSummaryOut]
    critical_complaints: list[ManagementComplaintSummaryOut]
    recent_resolved_complaints: list[ManagementComplaintSummaryOut]
    recent_feedback: list[ManagementFeedbackSummaryOut]
