"""AI endpoints for Management review, duplicate linking, metrics, and operational telemetry."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import Settings, get_db, get_settings, require_management, require_management_csrf
from app.models.user import ManagementUser
from app.schemas.ai import (
    AIAnalysisOut,
    AIMetricsReportOut,
    AIModelReadinessOut,
    AIOperationalStatsOut,
    AIReviewDecisionRequest,
    DuplicateCenterResponse,
    DuplicateLinkActionRequest,
)
from app.services.ai_service import (
    apply_duplicate_link_decision,
    export_anonymized_feedback_records,
    get_ai_evaluation_metrics,
    get_ai_model_readiness,
    get_ai_operational_stats,
    get_duplicate_center,
    get_management_ai_analysis,
    rerun_management_ai_analysis,
    review_ai_recommendations,
)

router = APIRouter(prefix="/management", tags=["management-ai"])


@router.get(
    "/ai/models",
    response_model=AIModelReadinessOut,
    summary="Inspect loaded CPU ML model readiness and version metadata",
)
def read_ai_models(
    _management: ManagementUser = Depends(require_management),
    settings: Settings = Depends(get_settings),
) -> AIModelReadinessOut:
    return get_ai_model_readiness(settings)


@router.get(
    "/ai/metrics",
    response_model=AIMetricsReportOut,
    summary="Fetch real measured model evaluation reports and confusion matrices",
)
def read_ai_metrics(
    _management: ManagementUser = Depends(require_management),
    settings: Settings = Depends(get_settings),
) -> AIMetricsReportOut:
    return get_ai_evaluation_metrics(settings)


@router.get(
    "/ai/stats",
    response_model=AIOperationalStatsOut,
    summary="Fetch live DB statistics on AI analyses, acceptance rate, and duplicate links",
)
def read_ai_operational_stats(
    manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> AIOperationalStatsOut:
    return get_ai_operational_stats(db, manager)


@router.get(
    "/ai/feedback-export",
    summary="Preview anonymized non-sensitive human feedback records prepared for offline retraining",
)
def preview_anonymized_feedback_export(
    _management: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    records = export_anonymized_feedback_records(db)
    return {"count": len(records), "records": records}


@router.get(
    "/complaints/{complaint_reference}/ai-analysis",
    response_model=AIAnalysisOut,
    summary="Retrieve persisted AI analysis, explainability, and safety signals",
)
def read_complaint_ai_analysis(
    complaint_reference: str,
    manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AIAnalysisOut:
    return get_management_ai_analysis(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        settings=settings,
    )


@router.post(
    "/complaints/{complaint_reference}/ai-analysis/run",
    response_model=AIAnalysisOut,
    summary="Re-run bounded local AI orchestration workflow on demand",
)
def rerun_complaint_ai_analysis(
    complaint_reference: str,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AIAnalysisOut:
    return rerun_management_ai_analysis(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        settings=settings,
    )


@router.post(
    "/complaints/{complaint_reference}/ai-analysis/review",
    response_model=AIAnalysisOut,
    summary="Accept or override AI recommendations with audited human feedback",
)
def submit_ai_review_decision(
    complaint_reference: str,
    payload: AIReviewDecisionRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AIAnalysisOut:
    return review_ai_recommendations(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        payload=payload,
        settings=settings,
    )


@router.get(
    "/complaints/{complaint_reference}/duplicates",
    response_model=DuplicateCenterResponse,
    summary="Fetch ranked same-facility semantic duplicate candidates and recorded links",
)
def read_complaint_duplicates(
    complaint_reference: str,
    manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DuplicateCenterResponse:
    return get_duplicate_center(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        settings=settings,
    )


@router.post(
    "/complaints/{complaint_reference}/duplicates",
    response_model=DuplicateCenterResponse,
    summary="Confirm, reject, or unlink a non-destructive duplicate relationship",
)
def update_complaint_duplicate_link(
    complaint_reference: str,
    payload: DuplicateLinkActionRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DuplicateCenterResponse:
    return apply_duplicate_link_decision(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        payload=payload,
        settings=settings,
    )
