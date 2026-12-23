"""Bounded 10-node AI complaint analysis state machine (observable & deterministic)."""

from dataclasses import dataclass, field
import time
from typing import Any

from app.ai.classifier import CategoryPredictionResult, predict_category
from app.ai.duplicate_detector import (
    DuplicateCandidateInput,
    DuplicateDetectionResult,
    detect_semantic_duplicates,
)
from app.ai.explainability import FeatureContribution, extract_top_contributing_features
from app.ai.model_registry import LoadedAIArtifacts
from app.ai.preprocessing import preprocess_complaint_text
from app.ai.priority_predictor import PriorityPredictionResult, predict_priority
from app.ai.safety_rules import SafetyEvaluationResult, evaluate_deterministic_safety
from app.ai.summarizer import generate_extractive_summary
from app.core.config import Settings
from app.models.enums import ComplaintPriority


@dataclass(frozen=True)
class WorkflowStepTrace:
    node: str
    status: str
    duration_ms: float
    detail: str


@dataclass(frozen=True)
class DepartmentCandidateInfo:
    department_id: int | None
    department_name: str
    department_code: str | None
    explanation: str
    source: str


@dataclass
class AIWorkflowResult:
    """Structured output of the bounded 10-node AI orchestration pipeline."""

    analysis_status: str  # completed | partial | fallback | failed
    predicted_category: str | None = None
    category_confidence: float | None = None
    alternative_categories: list[dict[str, Any]] = field(default_factory=list)
    recommended_priority: ComplaintPriority = ComplaintPriority.MEDIUM
    priority_confidence: float | None = None
    recommended_department_id: int | None = None
    recommended_department_name: str | None = None
    department_explanation: str = ""
    extractive_summary: str = ""
    contributing_features: list[dict[str, Any]] = field(default_factory=list)
    safety_flags: dict[str, Any] = field(default_factory=dict)
    duplicate_candidates: list[dict[str, Any]] = field(default_factory=list)
    duplicate_engine: str = "tfidf_fallback"
    duplicate_threshold: float = 0.52
    duplicate_note: str = ""
    is_low_confidence: bool = False
    manual_review_message: str | None = None
    model_version: str = "untrained-fallback"
    inference_latency_ms: float = 0.0
    error_message: str | None = None
    execution_trace: list[dict[str, Any]] = field(default_factory=list)


def run_complaint_ai_workflow(
    *,
    title: str,
    description: str,
    submitted_category: str | None,
    facility_type: str | None,
    is_sensitive_complaint: bool,
    eligible_duplicate_pool: list[DuplicateCandidateInput],
    resolve_department_fn: Any,
    artifacts: LoadedAIArtifacts,
    settings: Settings,
) -> AIWorkflowResult:
    """Execute the explicit 10-node AI triage pipeline with strict human-in-loop boundaries."""
    t0 = time.perf_counter()
    trace: list[WorkflowStepTrace] = []
    errors: list[str] = []

    def _remaining_ms() -> float:
        return settings.AI_INFERENCE_TIMEOUT_MS - ((time.perf_counter() - t0) * 1000.0)

    # Node 1: Input Validation
    s = time.perf_counter()
    safe_title = (title or "").strip()[:200]
    safe_desc = (description or "").strip()[:4000]
    if not safe_title and not safe_desc:
        trace.append(
            WorkflowStepTrace(
                node="input_validation",
                status="failed",
                duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
                detail="Empty complaint text rejected.",
            )
        )
        return AIWorkflowResult(
            analysis_status="failed",
            error_message="Empty complaint input.",
            model_version=artifacts.model_version,
            execution_trace=[vars(t) for t in trace],
        )
    trace.append(
        WorkflowStepTrace(
            node="input_validation",
            status="completed",
            duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
            detail="Validated untrusted text bounds cleanly.",
        )
    )

    # Node 2: Text Preprocessing
    s = time.perf_counter()
    clean_text = preprocess_complaint_text(f"{safe_title}. {safe_desc}")
    trace.append(
        WorkflowStepTrace(
            node="text_preprocessing",
            status="completed",
            duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
            detail=f"Normalized multilingual text ({len(clean_text)} chars).",
        )
    )

    # Node 3: Category Classification
    s = time.perf_counter()
    cat_res: CategoryPredictionResult
    try:
        cat_res = predict_category(
            title=safe_title, description=safe_desc, artifacts=artifacts
        )
        node_status = "completed" if cat_res.available else "fallback"
        node_detail = (
            f"Predicted '{cat_res.predicted_category}' ({cat_res.confidence:.2f})"
            if cat_res.available and cat_res.confidence is not None
            else "Trained category model unavailable."
        )
    except Exception as exc:
        errors.append(f"Category classifier error: {exc}")
        cat_res = CategoryPredictionResult(
            available=False,
            predicted_category=None,
            confidence=None,
            alternatives=(),
            model_name="error",
            model_version=artifacts.model_version,
        )
        node_status = "failed"
        node_detail = str(exc)
    trace.append(
        WorkflowStepTrace(
            node="category_classification",
            status=node_status,
            duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
            detail=node_detail,
        )
    )

    # Node 4 & 5: Safety Rule Evaluation & Priority Prediction (deterministic rules always protect floor)
    s = time.perf_counter()
    effective_category_for_rules = (
        submitted_category or cat_res.predicted_category or "Other"
    )
    safety_res: SafetyEvaluationResult = evaluate_deterministic_safety(
        category=effective_category_for_rules,
        title=safe_title,
        description=safe_desc,
    )
    trace.append(
        WorkflowStepTrace(
            node="safety_rule_evaluation",
            status="completed",
            duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
            detail=safety_res.rule_reason,
        )
    )

    s = time.perf_counter()
    prio_res: PriorityPredictionResult
    try:
        prio_res = predict_priority(
            title=safe_title,
            description=safe_desc,
            facility_type=facility_type,
            safety_result=safety_res,
            artifacts=artifacts,
        )
        p_status = "completed" if prio_res.available else "fallback"
        p_detail = (
            f"Recommended '{prio_res.recommended_priority.value}'"
            + (" (safety rule override active)" if prio_res.overridden_by_safety_rule else "")
        )
    except Exception as exc:
        errors.append(f"Priority predictor error: {exc}")
        prio_res = PriorityPredictionResult(
            available=False,
            ml_predicted_priority=None,
            ml_confidence=None,
            recommended_priority=safety_res.minimum_priority,
            overridden_by_safety_rule=safety_res.requires_immediate_attention,
            model_name="error",
        )
        p_status = "failed"
        p_detail = str(exc)
    trace.append(
        WorkflowStepTrace(
            node="priority_prediction",
            status=p_status,
            duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
            detail=p_detail,
        )
    )

    # Node 6: Duplicate Detection (respecting sensitive privacy & same-facility open filter)
    s = time.perf_counter()
    if is_sensitive_complaint or safety_res.is_sensitive:
        dup_res = DuplicateDetectionResult(
            engine="excluded_sensitive",
            threshold_used=settings.AI_DUPLICATE_SIMILARITY_THRESHOLD,
            candidates=(),
            note="Sensitive safety/harassment complaints are excluded from duplicate-similarity comparison.",
        )
        dup_status = "skipped"
    elif _remaining_ms() <= 0:
        dup_res = DuplicateDetectionResult(
            engine="timeout_skipped",
            threshold_used=settings.AI_DUPLICATE_SIMILARITY_THRESHOLD,
            candidates=(),
            note="Duplicate scan skipped due to inference budget limit.",
        )
        dup_status = "skipped"
    else:
        try:
            dup_res = detect_semantic_duplicates(
                target_title=safe_title,
                target_description=safe_desc,
                eligible_pool=eligible_duplicate_pool,
                artifacts=artifacts,
                settings=settings,
            )
            dup_status = "completed"
        except Exception as exc:
            errors.append(f"Duplicate detector error: {exc}")
            dup_res = DuplicateDetectionResult(
                engine="failed",
                threshold_used=settings.AI_DUPLICATE_SIMILARITY_THRESHOLD,
                candidates=(),
                note=str(exc),
            )
            dup_status = "failed"
    trace.append(
        WorkflowStepTrace(
            node="duplicate_detection",
            status=dup_status,
            duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
            detail=f"Found {len(dup_res.candidates)} candidate(s) via {dup_res.engine}.",
        )
    )

    # Node 7: Department Recommendation (combining ML category + rule mappings + active availability + safety)
    s = time.perf_counter()
    routing_category = cat_res.predicted_category or submitted_category or "Other"
    try:
        dept_info: DepartmentCandidateInfo = resolve_department_fn(
            predicted_category=routing_category,
            is_sensitive=(is_sensitive_complaint or safety_res.is_sensitive),
        )
        dept_status = "completed"
    except Exception as exc:
        errors.append(f"Department recommender error: {exc}")
        dept_info = DepartmentCandidateInfo(
            department_id=None,
            department_name="Manual Management Triage",
            department_code=None,
            explanation="Unable to resolve active department automatically.",
            source="fallback",
        )
        dept_status = "failed"
    trace.append(
        WorkflowStepTrace(
            node="department_recommendation",
            status=dept_status,
            duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
            detail=f"Recommended '{dept_info.department_name}' ({dept_info.source}).",
        )
    )

    # Node 8: Complaint Summarization (pure extractive local NLP)
    s = time.perf_counter()
    summary_res = generate_extractive_summary(title=safe_title, description=safe_desc)
    trace.append(
        WorkflowStepTrace(
            node="complaint_summarization",
            status="completed",
            duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
            detail=f"Generated {len(summary_res.summary)}-char extractive summary.",
        )
    )

    # Node 9: Confidence Evaluation & Explainability Feature Extraction
    s = time.perf_counter()
    features: list[FeatureContribution] = extract_top_contributing_features(
        pipeline=artifacts.category_pipeline,
        title=safe_title,
        description=safe_desc,
        target_class=cat_res.predicted_category,
    )
    threshold = settings.AI_CONFIDENCE_THRESHOLD
    low_cat = cat_res.confidence is None or cat_res.confidence < threshold
    low_prio = prio_res.ml_confidence is None or prio_res.ml_confidence < threshold
    is_low_confidence = low_cat or low_prio
    manual_msg = (
        "Manual review recommended."
        if is_low_confidence or safety_res.requires_immediate_attention
        else None
    )
    trace.append(
        WorkflowStepTrace(
            node="confidence_evaluation",
            status="completed",
            duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
            detail=(
                f"Low-confidence/review flag active (threshold={threshold:.2f})."
                if is_low_confidence
                else f"Confidence meets threshold ({threshold:.2f})."
            ),
        )
    )

    # Node 10: Human Review Preparation (strictly advisory; never mutates status/department automatically)
    s = time.perf_counter()
    if errors and not cat_res.available and not prio_res.available:
        overall_status = "failed"
    elif not cat_res.available or not prio_res.available:
        overall_status = "fallback"
    elif errors:
        overall_status = "partial"
    else:
        overall_status = "completed"

    trace.append(
        WorkflowStepTrace(
            node="human_review_preparation",
            status="completed",
            duration_ms=round((time.perf_counter() - s) * 1000.0, 2),
            detail="Prepared advisory AI payload for Management human approval.",
        )
    )

    total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return AIWorkflowResult(
        analysis_status=overall_status,
        predicted_category=cat_res.predicted_category,
        category_confidence=cat_res.confidence,
        alternative_categories=[
            {"category": a.category, "confidence": a.confidence}
            for a in cat_res.alternatives
        ],
        recommended_priority=prio_res.recommended_priority,
        priority_confidence=prio_res.ml_confidence,
        recommended_department_id=dept_info.department_id,
        recommended_department_name=dept_info.department_name,
        department_explanation=dept_info.explanation,
        extractive_summary=summary_res.summary,
        contributing_features=[
            {"feature": f.feature, "weight": f.weight} for f in features
        ],
        safety_flags={
            "is_sensitive": safety_res.is_sensitive,
            "requires_immediate_attention": safety_res.requires_immediate_attention,
            "minimum_priority": safety_res.minimum_priority.value,
            "overridden_by_safety_rule": prio_res.overridden_by_safety_rule,
            "matched_triggers": list(safety_res.matched_triggers),
            "rule_reason": safety_res.rule_reason,
            "emergency_disclaimer": safety_res.emergency_disclaimer,
        },
        duplicate_candidates=[
            {
                "complaint_id": d.complaint_id,
                "complaint_reference": d.complaint_reference,
                "title": d.title,
                "status": d.status,
                "similarity_score": d.similarity_score,
                "created_at": d.created_at_iso,
            }
            for d in dup_res.candidates
        ],
        duplicate_engine=dup_res.engine,
        duplicate_threshold=dup_res.threshold_used,
        duplicate_note=dup_res.note,
        is_low_confidence=is_low_confidence,
        manual_review_message=manual_msg,
        model_version=artifacts.model_version,
        inference_latency_ms=total_ms,
        error_message="; ".join(errors)[:290] if errors else None,
        execution_trace=[vars(step) for step in trace],
    )
