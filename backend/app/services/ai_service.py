"""Database-backed AI triage, explainability, duplicate linking, and review feedback service."""

from collections import deque
import json
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.ai.classifier import predict_category
from app.ai.duplicate_detector import (
    DuplicateCandidateInput,
    _try_load_cached_sentence_transformer,
)
from app.ai.model_registry import get_ai_artifacts
from app.ai.orchestrator import DepartmentCandidateInfo, run_complaint_ai_workflow
from app.ai.safety_rules import evaluate_deterministic_safety
from app.core.config import Settings
from app.core.security import ensure_utc
from app.db.base import utc_now
from app.models.ai import AIReviewFeedback, ComplaintAIAnalysis, ComplaintDuplicateLink
from app.models.complaint import Complaint, ComplaintStatusLog
from app.models.enums import (
    AuditEventType,
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
    UserRole,
)
from app.models.operations import CategoryDepartmentMapping, Department
from app.models.user import ManagementUser
from app.schemas.ai import (
    AIAnalysisOut,
    AIModelReadinessOut,
    AIOperationalStatsOut,
    AIReviewDecisionRequest,
    AIMetricsReportOut,
    DuplicateCandidateOut,
    DuplicateCenterResponse,
    DuplicateLinkActionRequest,
    DuplicateLinkOut,
    StudentAISuggestCategoryOut,
)
from app.schemas.complaint import (
    ComplaintAssignRequest,
    ComplaintCategoryUpdateRequest,
    ComplaintPriorityUpdateRequest,
)


def _assert_mgr_access(manager: ManagementUser, complaint: Complaint) -> None:
    if complaint.is_sensitive and not manager.can_handle_sensitive:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restricted sensitive-case authorization required for this AI analysis.",
        )


def _resolve_intelligent_department(
    db: Session,
    *,
    complaint: Complaint,
    predicted_category: str,
    is_sensitive: bool,
) -> DepartmentCandidateInfo:
    """Combine ML category, CategoryDepartmentMapping, facility default, active availability, and safety."""
    if is_sensitive:
        safety_dept = db.scalar(
            select(Department).where(
                Department.is_active.is_(True),
                or_(
                    Department.department_code == "DEPT-SAFETY",
                    func.lower(Department.department_name) == "safety and security",
                ),
            )
        )
        return DepartmentCandidateInfo(
            department_id=safety_dept.id if safety_dept else None,
            department_name=(
                safety_dept.department_name if safety_dept else "Authorized Safety Officers"
            ),
            department_code=safety_dept.department_code if safety_dept else "DEPT-SAFETY",
            explanation=(
                "Safety/sensitive restriction rule: routes strictly to active Safety and Security "
                "authorized officers; ordinary departments are excluded."
            ),
            source="safety_rule_restricted",
        )

    facility_hint = (
        complaint.facility.default_department.strip()
        if complaint.facility and complaint.facility.default_department
        else ""
    )
    if predicted_category == ComplaintCategory.OTHER.value and facility_hint:
        fac_dept = db.scalar(
            select(Department).where(
                Department.is_active.is_(True),
                or_(
                    func.lower(Department.department_name) == facility_hint.lower(),
                    func.upper(Department.department_code) == facility_hint.upper(),
                ),
            )
        )
        if fac_dept is not None:
            return DepartmentCandidateInfo(
                department_id=fac_dept.id,
                department_name=fac_dept.department_name,
                department_code=fac_dept.department_code,
                explanation=(
                    f"AI-predicted category '{predicted_category}' paired with active registered "
                    f"facility default department '{fac_dept.department_name}'."
                ),
                source="ml_category_plus_facility_default",
            )

    mapping = db.scalar(
        select(CategoryDepartmentMapping)
        .options(selectinload(CategoryDepartmentMapping.department))
        .where(
            CategoryDepartmentMapping.category == predicted_category,
            CategoryDepartmentMapping.is_active.is_(True),
        )
    )
    if mapping is not None and mapping.department is not None and mapping.department.is_active:
        dept = mapping.department
        return DepartmentCandidateInfo(
            department_id=dept.id,
            department_name=dept.department_name,
            department_code=dept.department_code,
            explanation=(
                f"Combined ML predicted category '{predicted_category}' with active "
                f"CategoryDepartmentMapping -> '{dept.department_name}'."
            ),
            source="ml_category_plus_mapping",
        )

    fallback_gen = db.scalar(
        select(Department).where(
            Department.is_active.is_(True),
            Department.department_code == "DEPT-GEN",
        )
    )
    if fallback_gen is not None:
        return DepartmentCandidateInfo(
            department_id=fallback_gen.id,
            department_name=fallback_gen.department_name,
            department_code=fallback_gen.department_code,
            explanation=(
                f"Mapped category department was inactive or unconfigured; routed to active fallback "
                f"'{fallback_gen.department_name}'."
            ),
            source="active_fallback",
        )

    any_active = db.scalar(select(Department).where(Department.is_active.is_(True)))
    if any_active is not None:
        return DepartmentCandidateInfo(
            department_id=any_active.id,
            department_name=any_active.department_name,
            department_code=any_active.department_code,
            explanation=f"Routed to active organizational unit '{any_active.department_name}'.",
            source="active_fallback",
        )

    return DepartmentCandidateInfo(
        department_id=None,
        department_name="Manual Assignment Required",
        department_code=None,
        explanation="No active organizational departments exist.",
        source="no_active_department",
    )


def suggest_category_for_student(
    *,
    title: str,
    description: str,
    settings: Settings,
) -> StudentAISuggestCategoryOut:
    """Provide non-blocking ML category suggestion for /report/[facility_code]."""
    artifacts = get_ai_artifacts(settings)
    safety = evaluate_deterministic_safety(
        category=None, title=title, description=description
    )
    safety_warning = safety.emergency_disclaimer if safety.requires_immediate_attention else None

    if not artifacts.category_ready:
        return StudentAISuggestCategoryOut(
            available=False,
            predicted_category=None,
            confidence=None,
            alternatives=[],
            is_low_confidence=True,
            manual_review_message="AI category assistant is currently unavailable; please choose a category manually.",
            safety_warning=safety_warning,
            model_version=artifacts.model_version,
            message="Local category model not loaded; manual category selection works normally.",
        )

    pred = predict_category(
        title=title, description=description, artifacts=artifacts, top_k_alternatives=3
    )
    low_conf = pred.confidence is None or pred.confidence < settings.AI_CONFIDENCE_THRESHOLD
    return StudentAISuggestCategoryOut(
        available=pred.available,
        predicted_category=pred.predicted_category,
        confidence=pred.confidence,
        alternatives=[
            {"category": a.category, "confidence": a.confidence} for a in pred.alternatives
        ],
        is_low_confidence=low_conf,
        manual_review_message=(
            "Manual review recommended." if low_conf else None
        ),
        safety_warning=safety_warning,
        model_version=pred.model_version,
        message=(
            f"Suggested '{pred.predicted_category}' using local CPU model "
            f"(review or change freely before submitting)."
        ),
    )


def _to_analysis_out(
    complaint: Complaint, analysis: ComplaintAIAnalysis
) -> AIAnalysisOut:
    exp = analysis.explanation_json or {}
    return AIAnalysisOut(
        complaint_reference=complaint.ticket_code,
        analysis_status=analysis.analysis_status,
        predicted_category=analysis.predicted_category,
        category_confidence=analysis.category_confidence,
        alternative_categories=analysis.alternative_categories or [],
        recommended_priority=analysis.recommended_priority,
        priority_confidence=analysis.priority_confidence,
        recommended_department_id=analysis.recommended_department_id,
        recommended_department_name=analysis.recommended_department_name,
        department_explanation=exp.get("department_explanation"),
        extractive_summary=analysis.extractive_summary,
        contributing_features=exp.get("contributing_features", []),
        safety_flags=analysis.safety_flags_json or {},
        duplicate_candidates=analysis.duplicate_candidates_json or [],
        duplicate_engine=analysis.duplicate_engine,
        duplicate_threshold=float(exp.get("duplicate_threshold", 0.52)),
        duplicate_note=exp.get("duplicate_note"),
        is_low_confidence=analysis.is_low_confidence,
        manual_review_message=exp.get("manual_review_message"),
        model_version=analysis.model_version,
        inference_latency_ms=analysis.inference_latency_ms,
        error_message=analysis.error_message,
        execution_trace=exp.get("execution_trace", []),
        human_reviewed=analysis.human_reviewed,
        human_decision=analysis.human_decision,
        reviewed_at=ensure_utc(analysis.reviewed_at),
        analyzed_at=ensure_utc(analysis.analyzed_at) or utc_now(),
    )


def run_and_persist_ai_analysis(
    db: Session,
    *,
    complaint: Complaint,
    settings: Settings,
) -> AIAnalysisOut:
    """Execute bounded 10-node AI workflow and store analysis separately from human decisions."""
    artifacts = get_ai_artifacts(settings)

    eligible_pool: list[DuplicateCandidateInput] = []
    if not complaint.is_sensitive:
        pool_rows = list(
            db.scalars(
                select(Complaint)
                .where(
                    Complaint.facility_id == complaint.facility_id,
                    Complaint.id != complaint.id,
                    Complaint.is_sensitive.is_(False),
                    Complaint.status.not_in(
                        [
                            ComplaintStatus.RESOLVED,
                            ComplaintStatus.CLOSED,
                            ComplaintStatus.REJECTED,
                        ]
                    ),
                )
                .order_by(Complaint.created_at.desc())
                .limit(50)
            ).all()
        )
        eligible_pool = [
            DuplicateCandidateInput(
                complaint_id=row.id,
                complaint_reference=row.ticket_code,
                title=row.title,
                description=row.description,
                status=row.status.value,
                created_at_iso=(ensure_utc(row.created_at) or utc_now()).isoformat(),
            )
            for row in pool_rows
        ]

    wf = run_complaint_ai_workflow(
        title=complaint.title,
        description=complaint.description,
        submitted_category=complaint.category,
        facility_type=complaint.facility_type_snapshot,
        is_sensitive_complaint=complaint.is_sensitive,
        eligible_duplicate_pool=eligible_pool,
        resolve_department_fn=lambda predicted_category, is_sensitive: _resolve_intelligent_department(
            db,
            complaint=complaint,
            predicted_category=predicted_category,
            is_sensitive=is_sensitive,
        ),
        artifacts=artifacts,
        settings=settings,
    )

    now = utc_now()
    explanation_payload = {
        "distinction": "ML predictions and deterministic safety rules are advisory; human Management decisions are authoritative.",
        "contributing_features": wf.contributing_features,
        "department_explanation": wf.department_explanation,
        "duplicate_threshold": wf.duplicate_threshold,
        "duplicate_note": wf.duplicate_note,
        "manual_review_message": wf.manual_review_message,
        "confidence_threshold": settings.AI_CONFIDENCE_THRESHOLD,
        "execution_trace": wf.execution_trace,
    }

    analysis = db.scalar(
        select(ComplaintAIAnalysis).where(
            ComplaintAIAnalysis.complaint_id == complaint.id
        )
    )
    if analysis is None:
        analysis = ComplaintAIAnalysis(complaint_id=complaint.id)
        db.add(analysis)

    analysis.predicted_category = wf.predicted_category
    analysis.category_confidence = wf.category_confidence
    analysis.alternative_categories = wf.alternative_categories
    analysis.recommended_priority = wf.recommended_priority
    analysis.priority_confidence = wf.priority_confidence
    analysis.recommended_department_id = wf.recommended_department_id
    analysis.recommended_department_name = wf.recommended_department_name
    analysis.extractive_summary = wf.extractive_summary
    analysis.explanation_json = explanation_payload
    analysis.safety_flags_json = wf.safety_flags
    analysis.duplicate_candidates_json = wf.duplicate_candidates
    analysis.is_low_confidence = wf.is_low_confidence
    analysis.model_version = wf.model_version
    analysis.duplicate_engine = wf.duplicate_engine
    analysis.analysis_status = wf.analysis_status
    analysis.error_message = wf.error_message
    analysis.inference_latency_ms = wf.inference_latency_ms
    analysis.analyzed_at = now

    # Populate read-only summary AI columns on Complaint without altering status or human choices.
    complaint.ai_category = wf.predicted_category
    complaint.ai_recommended_priority = wf.recommended_priority
    complaint.ai_confidence = wf.category_confidence
    complaint.ai_routing_metadata = {
        "model_version": wf.model_version,
        "recommended_department_name": wf.recommended_department_name,
        "analysis_status": wf.analysis_status,
        "duplicate_candidates_count": len(wf.duplicate_candidates),
    }

    db.commit()
    db.expire_all()

    refreshed = db.scalar(
        select(ComplaintAIAnalysis).where(
            ComplaintAIAnalysis.complaint_id == complaint.id
        )
    )
    assert refreshed is not None
    return _to_analysis_out(complaint, refreshed)


def analyze_complaint_safe(
    db: Session,
    *,
    complaint_id: int,
    settings: Settings,
) -> None:
    """Fail-safe post-registration AI hook so AI errors NEVER block complaint submission."""
    try:
        complaint = db.scalar(
            select(Complaint)
            .options(selectinload(Complaint.facility))
            .where(Complaint.id == complaint_id)
        )
        if complaint is None:
            return
        run_and_persist_ai_analysis(db, complaint=complaint, settings=settings)
    except Exception as exc:
        db.rollback()
        try:
            existing = db.scalar(
                select(ComplaintAIAnalysis).where(
                    ComplaintAIAnalysis.complaint_id == complaint_id
                )
            )
            if existing is None:
                existing = ComplaintAIAnalysis(
                    complaint_id=complaint_id,
                    analysis_status="failed",
                    error_message=str(exc)[:290],
                    analyzed_at=utc_now(),
                )
                db.add(existing)
            else:
                existing.analysis_status = "failed"
                existing.error_message = str(exc)[:290]
                existing.analyzed_at = utc_now()
            failed_complaint = db.get(Complaint, complaint_id)
            if failed_complaint is not None:
                from app.services.notification_service import notify_management_event

                notify_management_event(
                    db,
                    complaint=failed_complaint,
                    event_type="ai_analysis_failed",
                    title=f"AI Analysis Requires Review: {failed_complaint.ticket_code}",
                    message=f"Local AI pipeline failed for {failed_complaint.ticket_code}; manual triage required.",
                    dedupe_suffix=f"fail_{utc_now().strftime('%Y%m%d%H%M')}",
                )
            db.commit()
            db.expire_all()
        except Exception:
            db.rollback()


def get_management_ai_analysis(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    settings: Settings,
) -> AIAnalysisOut:
    ref = complaint_reference.strip().upper()
    complaint = db.scalar(
        select(Complaint)
        .options(selectinload(Complaint.facility), selectinload(Complaint.ai_analysis))
        .where(Complaint.ticket_code == ref)
    )
    if complaint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")
    _assert_mgr_access(manager, complaint)

    if complaint.ai_analysis is None:
        return run_and_persist_ai_analysis(db, complaint=complaint, settings=settings)
    return _to_analysis_out(complaint, complaint.ai_analysis)


def rerun_management_ai_analysis(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    settings: Settings,
) -> AIAnalysisOut:
    ref = complaint_reference.strip().upper()
    complaint = db.scalar(
        select(Complaint)
        .options(selectinload(Complaint.facility))
        .where(Complaint.ticket_code == ref)
    )
    if complaint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")
    _assert_mgr_access(manager, complaint)
    return run_and_persist_ai_analysis(db, complaint=complaint, settings=settings)


def review_ai_recommendations(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    payload: AIReviewDecisionRequest,
    settings: Settings,
) -> AIAnalysisOut:
    """Record Management acceptance/override feedback and optionally apply approved fields cleanly."""
    from app.services.complaint_service import (
        assign_department_by_management,
        update_complaint_category_by_management,
        update_complaint_priority_by_management,
    )

    ref = complaint_reference.strip().upper()
    complaint = db.scalar(
        select(Complaint)
        .options(selectinload(Complaint.facility), selectinload(Complaint.ai_analysis))
        .where(Complaint.ticket_code == ref)
    )
    if complaint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")
    _assert_mgr_access(manager, complaint)

    analysis = complaint.ai_analysis
    if analysis is None:
        run_and_persist_ai_analysis(db, complaint=complaint, settings=settings)
        complaint = db.scalar(
            select(Complaint)
            .options(selectinload(Complaint.ai_analysis))
            .where(Complaint.id == complaint.id)
        )
        assert complaint is not None and complaint.ai_analysis is not None
        analysis = complaint.ai_analysis

    # Compute final choices
    target_cat_str = (
        payload.override_category.value
        if payload.override_category is not None
        else (
            analysis.predicted_category
            if payload.accept_category and analysis.predicted_category
            else complaint.category
        )
    )
    target_prio = (
        payload.override_priority
        if payload.override_priority is not None
        else (
            analysis.recommended_priority
            if payload.accept_priority and analysis.recommended_priority
            else complaint.priority
        )
    )
    target_dept_id = (
        payload.override_department_id
        if payload.override_department_id is not None
        else (
            analysis.recommended_department_id
            if payload.accept_department and analysis.recommended_department_id
            else complaint.assigned_department_id
        )
    )

    acc_cat = bool(
        analysis.predicted_category and target_cat_str == analysis.predicted_category
    )
    acc_prio = bool(
        analysis.recommended_priority and target_prio == analysis.recommended_priority
    )
    acc_dept = bool(
        analysis.recommended_department_id and target_dept_id == analysis.recommended_department_id
    )

    if not (acc_cat and acc_prio and acc_dept) and not payload.correction_reason:
        if (
            payload.override_category is not None
            or payload.override_priority is not None
            or payload.override_department_id is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Please enter a correction reason when overriding an AI recommendation.",
            )

    current_version = payload.expected_version
    if payload.apply_to_complaint:
        if target_cat_str != complaint.category:
            updated_c = update_complaint_category_by_management(
                db,
                complaint_reference=ref,
                manager=manager,
                payload=ComplaintCategoryUpdateRequest(
                    category=ComplaintCategory(target_cat_str),
                    comment=payload.correction_reason or "Applied via AI review approval.",
                    expected_version=current_version,
                ),
            )
            current_version = updated_c.version

        if target_prio != complaint.priority:
            updated_p = update_complaint_priority_by_management(
                db,
                complaint_reference=ref,
                manager=manager,
                payload=ComplaintPriorityUpdateRequest(
                    priority=target_prio,
                    reason=payload.correction_reason
                    or "Applied AI priority recommendation after management review.",
                    expected_version=current_version,
                ),
            )
            current_version = updated_p.version

        if (
            target_dept_id is not None
            and target_dept_id != complaint.assigned_department_id
        ):
            refreshed_status = db.scalar(
                select(Complaint.status).where(Complaint.id == complaint.id)
            )
            if refreshed_status in {
                ComplaintStatus.UNDER_REVIEW,
                ComplaintStatus.ASSIGNED,
                ComplaintStatus.IN_PROGRESS,
            }:
                updated_d = assign_department_by_management(
                    db,
                    complaint_reference=ref,
                    manager=manager,
                    payload=ComplaintAssignRequest(
                        department_id=target_dept_id,
                        reason=payload.correction_reason
                        or "Applied via Management AI routing review.",
                        expected_version=current_version,
                    ),
                )
                current_version = updated_d.version

    final_dept_name: str | None = None
    if target_dept_id is not None:
        d_obj = db.get(Department, target_dept_id)
        final_dept_name = d_obj.department_name if d_obj else None

    now = utc_now()
    if acc_cat and acc_prio and acc_dept:
        human_decision = "accepted"
    elif not acc_cat and not acc_prio and not acc_dept:
        human_decision = "overridden"
    else:
        human_decision = "partial_override"

    analysis = db.scalar(
        select(ComplaintAIAnalysis).where(ComplaintAIAnalysis.complaint_id == complaint.id)
    )
    assert analysis is not None
    analysis.human_reviewed = True
    analysis.human_decision = human_decision
    analysis.reviewed_by_management_id = manager.id
    analysis.reviewed_at = now

    db.add(
        AIReviewFeedback(
            complaint_id=complaint.id,
            ai_analysis_id=analysis.id,
            predicted_category=analysis.predicted_category,
            predicted_priority=(
                analysis.recommended_priority.value if analysis.recommended_priority else None
            ),
            recommended_department=analysis.recommended_department_name,
            final_category=target_cat_str,
            final_priority=target_prio.value,
            final_department=final_dept_name,
            accepted_category=acc_cat,
            accepted_priority=acc_prio,
            accepted_department=acc_dept,
            correction_reason=payload.correction_reason,
            model_version=analysis.model_version,
            reviewed_by_management_id=manager.id,
            created_at=now,
        )
    )
    db.commit()
    db.expire_all()

    refreshed_complaint = db.scalar(
        select(Complaint)
        .options(selectinload(Complaint.ai_analysis))
        .where(Complaint.id == complaint.id)
    )
    assert refreshed_complaint is not None and refreshed_complaint.ai_analysis is not None
    return _to_analysis_out(refreshed_complaint, refreshed_complaint.ai_analysis)


def _would_create_cycle(
    db: Session, *, primary_id: int, related_id: int
) -> bool:
    """BFS reachability check ensuring confirmed duplicate links never form A->B->...->A."""
    if primary_id == related_id:
        return True
    confirmed_edges = db.execute(
        select(
            ComplaintDuplicateLink.primary_complaint_id,
            ComplaintDuplicateLink.related_complaint_id,
        ).where(ComplaintDuplicateLink.relationship_status == "confirmed")
    ).all()

    adj: dict[int, list[int]] = {}
    for src, dst in confirmed_edges:
        adj.setdefault(int(src), []).append(int(dst))

    visited: set[int] = set()
    queue: deque[int] = deque([related_id])
    while queue:
        node = queue.popleft()
        if node == primary_id:
            return True
        if node in visited:
            continue
        visited.add(node)
        for nxt in adj.get(node, []):
            if nxt not in visited:
                queue.append(nxt)
    return False


def get_duplicate_center(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    settings: Settings,
) -> DuplicateCenterResponse:
    ref = complaint_reference.strip().upper()
    complaint = db.scalar(
        select(Complaint)
        .options(selectinload(Complaint.facility), selectinload(Complaint.ai_analysis))
        .where(Complaint.ticket_code == ref)
    )
    if complaint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")
    _assert_mgr_access(manager, complaint)

    if complaint.is_sensitive:
        return DuplicateCenterResponse(
            complaint_reference=complaint.ticket_code,
            engine="excluded_sensitive",
            threshold_used=settings.AI_DUPLICATE_SIMILARITY_THRESHOLD,
            note="Sensitive safety complaints are excluded from duplicate-similarity searches.",
            is_sensitive_excluded=True,
            candidates=[],
            links=[],
        )

    analysis = complaint.ai_analysis
    if analysis is None:
        analysis_out = run_and_persist_ai_analysis(db, complaint=complaint, settings=settings)
        candidates = analysis_out.duplicate_candidates
        engine = analysis_out.duplicate_engine
        threshold = analysis_out.duplicate_threshold
        note = analysis_out.duplicate_note or ""
    else:
        exp = analysis.explanation_json or {}
        candidates = [
            DuplicateCandidateOut(**item)
            for item in (analysis.duplicate_candidates_json or [])
        ]
        engine = analysis.duplicate_engine
        threshold = float(exp.get("duplicate_threshold", settings.AI_FALLBACK_DUPLICATE_THRESHOLD))
        note = str(exp.get("duplicate_note") or "")

    links_rows = list(
        db.scalars(
            select(ComplaintDuplicateLink)
            .options(
                selectinload(ComplaintDuplicateLink.primary_complaint),
                selectinload(ComplaintDuplicateLink.related_complaint),
                selectinload(ComplaintDuplicateLink.confirmed_by_management),
            )
            .where(
                or_(
                    ComplaintDuplicateLink.primary_complaint_id == complaint.id,
                    ComplaintDuplicateLink.related_complaint_id == complaint.id,
                )
            )
            .order_by(ComplaintDuplicateLink.updated_at.desc())
        ).all()
    )

    links_out: list[DuplicateLinkOut] = []
    for link in links_rows:
        other = (
            link.related_complaint
            if link.primary_complaint_id == complaint.id
            else link.primary_complaint
        )
        if other.is_sensitive and not manager.can_handle_sensitive:
            continue
        links_out.append(
            DuplicateLinkOut(
                id=link.id,
                primary_complaint_reference=link.primary_complaint.ticket_code,
                related_complaint_reference=link.related_complaint.ticket_code,
                related_title=other.title,
                related_status=other.status.value,
                related_category=other.category,
                similarity_score=link.similarity_score,
                relationship_status=link.relationship_status,
                decision_notes=link.decision_notes,
                confirmed_by_display=(
                    f"{link.confirmed_by_management.full_name} ({link.confirmed_by_management.staff_id})"
                    if link.confirmed_by_management
                    else None
                ),
                updated_at=ensure_utc(link.updated_at) or utc_now(),
            )
        )

    return DuplicateCenterResponse(
        complaint_reference=complaint.ticket_code,
        engine=engine,
        threshold_used=threshold,
        note=note,
        is_sensitive_excluded=False,
        candidates=candidates,
        links=links_out,
    )


def apply_duplicate_link_decision(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    payload: DuplicateLinkActionRequest,
    settings: Settings,
) -> DuplicateCenterResponse:
    """Confirm, reject, or unlink a non-destructive duplicate relationship with cycle guards."""
    primary = db.scalar(
        select(Complaint).where(Complaint.ticket_code == complaint_reference.strip().upper())
    )
    related = db.scalar(
        select(Complaint).where(Complaint.ticket_code == payload.related_complaint_reference)
    )
    if primary is None or related is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or both complaint references were not found.",
        )

    _assert_mgr_access(manager, primary)
    _assert_mgr_access(manager, related)

    if primary.id == related.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A complaint cannot be linked as a duplicate of itself.",
        )
    if primary.is_sensitive or related.is_sensitive:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sensitive safety/harassment complaints cannot be linked in general duplicate workflows.",
        )

    # Check existing link in either direction
    link = db.scalar(
        select(ComplaintDuplicateLink).where(
            or_(
                (
                    (ComplaintDuplicateLink.primary_complaint_id == primary.id)
                    & (ComplaintDuplicateLink.related_complaint_id == related.id)
                ),
                (
                    (ComplaintDuplicateLink.primary_complaint_id == related.id)
                    & (ComplaintDuplicateLink.related_complaint_id == primary.id)
                ),
            )
        )
    )

    status_map = {
        "confirm": "confirmed",
        "reject": "rejected",
        "unlink": "unlinked",
    }
    target_rel_status = status_map[payload.action]

    if target_rel_status == "confirmed" and _would_create_cycle(
        db, primary_id=primary.id, related_id=related.id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Circular or reverse duplicate link detected and blocked.",
        )

    sim_score = payload.similarity_score if payload.similarity_score is not None else 0.0
    now = utc_now()
    if link is None:
        link = ComplaintDuplicateLink(
            primary_complaint_id=primary.id,
            related_complaint_id=related.id,
            similarity_score=sim_score,
            relationship_status=target_rel_status,
            decision_notes=payload.notes,
            confirmed_by_management_id=manager.id,
        )
        db.add(link)
    else:
        if payload.similarity_score is not None:
            link.similarity_score = payload.similarity_score
        link.relationship_status = target_rel_status
        link.decision_notes = payload.notes
        link.confirmed_by_management_id = manager.id

    if target_rel_status == "confirmed":
        primary.duplicate_of_complaint_id = related.id
    elif target_rel_status == "unlinked" and primary.duplicate_of_complaint_id == related.id:
        primary.duplicate_of_complaint_id = None

    db.add(
        ComplaintStatusLog(
            complaint_id=primary.id,
            event_type=AuditEventType.CATEGORY_CHANGE.value,
            actor_role=UserRole.MANAGEMENT.value,
            actor_display=f"{manager.full_name} ({manager.staff_id})",
            changed_by_management_id=manager.id,
            from_status=primary.status,
            to_status=primary.status,
            note=(
                f"Duplicate link {target_rel_status}: {primary.ticket_code} -> {related.ticket_code} "
                f"(cosine similarity={link.similarity_score:.2f}). {payload.notes or ''}"
            ).strip(),
            created_at=now,
        )
    )
    db.commit()
    db.expire_all()
    return get_duplicate_center(
        db,
        complaint_reference=primary.ticket_code,
        manager=manager,
        settings=settings,
    )


def get_ai_model_readiness(settings: Settings) -> AIModelReadinessOut:
    artifacts = get_ai_artifacts(settings)
    st_model, _ = _try_load_cached_sentence_transformer(settings)
    st_cached = st_model is not None
    active_engine = (
        "sentence_transformers"
        if st_cached
        else ("tfidf_fallback" if artifacts.duplicate_tfidf_ready else "tfidf_adhoc_fallback")
    )
    return AIModelReadinessOut(
        category_ready=artifacts.category_ready,
        priority_ready=artifacts.priority_ready,
        duplicate_tfidf_ready=artifacts.duplicate_tfidf_ready,
        sentence_transformers_cached=st_cached,
        duplicate_active_engine=active_engine,
        model_version=artifacts.model_version,
        confidence_threshold=settings.AI_CONFIDENCE_THRESHOLD,
        duplicate_threshold=settings.AI_DUPLICATE_SIMILARITY_THRESHOLD,
        fallback_duplicate_threshold=settings.AI_FALLBACK_DUPLICATE_THRESHOLD,
        load_errors=list(artifacts.load_errors),
        manifest=artifacts.manifest,
    )


def get_ai_evaluation_metrics(settings: Settings) -> AIMetricsReportOut:
    metrics_path = (settings.ai_evaluation_path / "metrics_report.json").resolve()
    if not metrics_path.is_file():
        return AIMetricsReportOut(report_available=False, report=None)
    try:
        data = json.loads(metrics_path.read_text(encoding="utf-8"))
        return AIMetricsReportOut(report_available=True, report=data)
    except (OSError, ValueError):
        return AIMetricsReportOut(report_available=False, report=None)


def get_ai_operational_stats(db: Session, manager: ManagementUser) -> AIOperationalStatsOut:
    scope = [] if manager.can_handle_sensitive else [Complaint.is_sensitive.is_(False)]

    analyses = list(
        db.scalars(
            select(ComplaintAIAnalysis)
            .join(Complaint, Complaint.id == ComplaintAIAnalysis.complaint_id)
            .where(*scope)
        ).all()
    )
    total = len(analyses)
    completed = sum(1 for a in analyses if a.analysis_status == "completed")
    fallback_or_partial = sum(
        1 for a in analyses if a.analysis_status in {"fallback", "partial"}
    )
    failed = sum(1 for a in analyses if a.analysis_status == "failed")
    low_conf = sum(1 for a in analyses if a.is_low_confidence)
    reviewed = sum(1 for a in analyses if a.human_reviewed)
    accepted = sum(1 for a in analyses if a.human_decision == "accepted")
    overridden = sum(
        1 for a in analyses if a.human_decision in {"overridden", "partial_override"}
    )

    acc_rate = round((accepted / reviewed) * 100.0, 1) if reviewed > 0 else None
    ovr_rate = round((overridden / reviewed) * 100.0, 1) if reviewed > 0 else None

    confirmed_links = int(
        db.scalar(
            select(func.count(ComplaintDuplicateLink.id)).where(
                ComplaintDuplicateLink.relationship_status == "confirmed"
            )
        )
        or 0
    )
    rejected_links = int(
        db.scalar(
            select(func.count(ComplaintDuplicateLink.id)).where(
                ComplaintDuplicateLink.relationship_status == "rejected"
            )
        )
        or 0
    )
    total_complaints_in_scope = int(
        db.scalar(select(func.count(Complaint.id)).where(*scope)) or 0
    )
    pending_analyses = max(0, total_complaints_in_scope - total) + sum(
        1 for a in analyses if a.analysis_status == "pending"
    )
    latencies = [
        float(a.inference_latency_ms)
        for a in analyses
        if a.inference_latency_ms is not None
    ]
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None
    fb_total = int(
        db.scalar(
            select(func.count(AIReviewFeedback.id))
            .join(Complaint, Complaint.id == AIReviewFeedback.complaint_id)
            .where(*scope)
        )
        or 0
    )
    export_ready = int(
        db.scalar(
            select(func.count(AIReviewFeedback.id))
            .join(Complaint, Complaint.id == AIReviewFeedback.complaint_id)
            .where(Complaint.is_sensitive.is_(False))
        )
        or 0
    )

    return AIOperationalStatsOut(
        total_analyzed=total,
        completed_analyses=completed,
        fallback_or_partial=fallback_or_partial,
        failed_analyses=failed,
        pending_analyses=pending_analyses,
        low_confidence_count=low_conf,
        human_reviewed_count=reviewed,
        accepted_count=accepted,
        override_count=overridden,
        acceptance_rate_percent=acc_rate,
        override_rate_percent=ovr_rate,
        confirmed_duplicate_links=confirmed_links,
        rejected_duplicate_links=rejected_links,
        avg_inference_latency_ms=avg_latency,
        feedback_records_count=fb_total,
        anonymized_export_ready_count=export_ready,
    )


def export_anonymized_feedback_records(db: Session) -> list[dict[str, Any]]:
    """Export strictly non-sensitive complaint text + verified human corrections without PII."""
    rows = db.execute(
        select(AIReviewFeedback, Complaint)
        .join(Complaint, Complaint.id == AIReviewFeedback.complaint_id)
        .where(Complaint.is_sensitive.is_(False))
        .order_by(AIReviewFeedback.created_at.asc())
    ).all()
    return [
        {
            "title": cmp.title,
            "description": cmp.description,
            "final_category": fb.final_category,
            "final_priority": fb.final_priority,
            "model_version": fb.model_version,
            "data_source": "management_reviewed_feedback_anonymized",
        }
        for fb, cmp in rows
    ]
