"""Pydantic schemas for Phase 6 local AI classification, explainability, duplicates, and review."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import ComplaintCategory, ComplaintPriority
from app.schemas.complaint import parse_complaint_category
from app.schemas.facility import clean_optional_text, collapse_whitespace


class StudentAISuggestCategoryRequest(BaseModel):
    """Input for optional non-blocking student category suggestion."""

    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=4000)
    facility_code: str | None = Field(default=None, max_length=64)

    @field_validator("title", "description", mode="before")
    @classmethod
    def clean_text(cls, value: object) -> str:
        return collapse_whitespace(str(value or ""))


class AlternativeCategoryOut(BaseModel):
    category: str
    confidence: float


class StudentAISuggestCategoryOut(BaseModel):
    available: bool
    predicted_category: str | None
    confidence: float | None
    alternatives: list[AlternativeCategoryOut]
    is_low_confidence: bool
    manual_review_message: str | None
    safety_warning: str | None
    model_version: str
    message: str


class FeatureContributionOut(BaseModel):
    feature: str
    weight: float


class DuplicateCandidateOut(BaseModel):
    complaint_id: int
    complaint_reference: str
    title: str
    status: str
    similarity_score: float
    created_at: str


class DuplicateLinkOut(BaseModel):
    id: int
    primary_complaint_reference: str
    related_complaint_reference: str
    related_title: str
    related_status: str
    related_category: str
    similarity_score: float
    relationship_status: str
    decision_notes: str | None
    confirmed_by_display: str | None
    updated_at: datetime


class DuplicateCenterResponse(BaseModel):
    complaint_reference: str
    engine: str
    threshold_used: float
    note: str
    is_sensitive_excluded: bool
    candidates: list[DuplicateCandidateOut]
    links: list[DuplicateLinkOut]


class DuplicateLinkActionRequest(BaseModel):
    related_complaint_reference: str = Field(min_length=3, max_length=40)
    action: Literal["confirm", "reject", "unlink"]
    similarity_score: float | None = Field(default=None, ge=0.0, le=1.0)
    notes: str | None = Field(default=None, max_length=300)

    @field_validator("related_complaint_reference")
    @classmethod
    def norm_ref(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("notes", mode="before")
    @classmethod
    def clean_notes(cls, value: object) -> str | None:
        return clean_optional_text(value)


class AIWorkflowTraceStepOut(BaseModel):
    node: str
    status: str
    duration_ms: float
    detail: str


class AIAnalysisOut(BaseModel):
    complaint_reference: str
    analysis_status: str
    predicted_category: str | None
    category_confidence: float | None
    alternative_categories: list[AlternativeCategoryOut]
    recommended_priority: ComplaintPriority | None
    priority_confidence: float | None
    recommended_department_id: int | None
    recommended_department_name: str | None
    department_explanation: str | None
    extractive_summary: str | None
    contributing_features: list[FeatureContributionOut]
    safety_flags: dict[str, Any]
    duplicate_candidates: list[DuplicateCandidateOut]
    duplicate_engine: str
    duplicate_threshold: float
    duplicate_note: str | None
    is_low_confidence: bool
    manual_review_message: str | None
    model_version: str | None
    inference_latency_ms: float | None
    error_message: str | None
    execution_trace: list[AIWorkflowTraceStepOut]
    human_reviewed: bool
    human_decision: str | None
    reviewed_at: datetime | None
    analyzed_at: datetime


class AIReviewDecisionRequest(BaseModel):
    accept_category: bool = False
    override_category: ComplaintCategory | None = None
    accept_priority: bool = False
    override_priority: ComplaintPriority | None = None
    accept_department: bool = False
    override_department_id: int | None = Field(default=None, ge=1)
    apply_to_complaint: bool = True
    correction_reason: str | None = Field(default=None, max_length=500)
    expected_version: int | None = Field(default=None, ge=1)

    @field_validator("override_category", mode="before")
    @classmethod
    def clean_cat(cls, value: object) -> ComplaintCategory | None:
        if value is None or value == "":
            return None
        return parse_complaint_category(value)

    @field_validator("correction_reason", mode="before")
    @classmethod
    def clean_reason(cls, value: object) -> str | None:
        return clean_optional_text(value)


class AIModelReadinessOut(BaseModel):
    category_ready: bool
    priority_ready: bool
    duplicate_tfidf_ready: bool
    sentence_transformers_cached: bool
    duplicate_active_engine: str
    model_version: str
    confidence_threshold: float
    duplicate_threshold: float
    fallback_duplicate_threshold: float
    load_errors: list[str]
    manifest: dict[str, Any]


class AIMetricsReportOut(BaseModel):
    report_available: bool
    report: dict[str, Any] | None


class AIOperationalStatsOut(BaseModel):
    total_analyzed: int
    completed_analyses: int
    fallback_or_partial: int
    failed_analyses: int
    pending_analyses: int
    low_confidence_count: int
    human_reviewed_count: int
    accepted_count: int
    override_count: int
    acceptance_rate_percent: float | None
    override_rate_percent: float | None
    confirmed_duplicate_links: int
    rejected_duplicate_links: int
    avg_inference_latency_ms: float | None
    feedback_records_count: int
    anonymized_export_ready_count: int
