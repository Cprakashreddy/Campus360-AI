"""Management complaint resolution endpoints and protected attachment streaming."""

from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import (
    AuthContext,
    Settings,
    get_current_auth_context,
    get_db,
    get_settings,
    require_management,
    require_management_csrf,
)
from app.models.enums import ComplaintPriority, ComplaintStatus
from app.models.user import ManagementUser
from app.schemas.complaint import (
    ComplaintAdminCloseRequest,
    ComplaintAssignRequest,
    ComplaintCategoryUpdateRequest,
    ComplaintPriorityUpdateRequest,
    ComplaintProgressNoteCreateRequest,
    ComplaintRejectRequest,
    ComplaintReviewRequest,
    ComplaintStartRequest,
    ManagementComplaintDetailOut,
    ManagementComplaintListResponse,
    ManagementComplaintStatsOut,
)
from app.services.complaint_service import (
    add_progress_note_by_management,
    admin_close_complaint_by_management,
    assign_department_by_management,
    fetch_protected_attachment_content,
    get_management_complaint_detail,
    get_management_complaint_stats,
    list_management_complaints,
    list_overdue_complaints_for_management,
    reject_complaint_by_management,
    resolve_complaint_by_management,
    review_complaint_by_management,
    start_maintenance_by_management,
    update_complaint_category_by_management,
    update_complaint_priority_by_management,
)
from app.services.evidence_service import prepare_evidence_uploads

router = APIRouter(tags=["complaints"])


@router.get(
    "/management/complaints/stats",
    response_model=ManagementComplaintStatsOut,
    summary="Fetch database complaint statistics, SLA metrics, workload, and recent feedback",
)
def read_management_complaint_stats(
    manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> ManagementComplaintStatsOut:
    return get_management_complaint_stats(db, manager)


@router.get(
    "/management/complaints/overdue",
    response_model=ManagementComplaintListResponse,
    summary="Fetch active open complaints that have passed their SLA deadline",
)
def read_overdue_management_complaints(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> ManagementComplaintListResponse:
    return list_overdue_complaints_for_management(
        db, manager=manager, page=page, page_size=page_size
    )


@router.get(
    "/management/complaints",
    response_model=ManagementComplaintListResponse,
    summary="List, search, filter, and sort campus complaints for Management Inbox",
)
def read_management_complaints(
    search: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=64),
    status_filter: ComplaintStatus | None = Query(default=None, alias="status"),
    priority: ComplaintPriority | None = Query(default=None),
    department_id: int | None = Query(default=None, ge=1),
    building: str | None = Query(default=None, max_length=120),
    facility_id: int | None = Query(default=None, ge=1),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    due_before: date | None = Query(default=None),
    overdue_only: bool = Query(default=False),
    escalation_level: int | None = Query(default=None, ge=1, le=3),
    sort_by: Literal["newest", "oldest", "highest_priority", "nearest_deadline"] = Query(
        default="newest"
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> ManagementComplaintListResponse:
    return list_management_complaints(
        db,
        manager=manager,
        search=search,
        category=category,
        status_filter=status_filter,
        priority_filter=priority,
        department_id=department_id,
        building=building,
        facility_id=facility_id,
        date_from=date_from,
        date_to=date_to,
        due_before=due_before,
        overdue_only=overdue_only,
        escalation_level=escalation_level,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/management/complaints/{complaint_reference}",
    response_model=ManagementComplaintDetailOut,
    summary="View full complaint details, routing hint, evidence, SLA, notes, and audit timeline",
)
def read_management_complaint_detail(
    complaint_reference: str,
    manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> ManagementComplaintDetailOut:
    return get_management_complaint_detail(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
    )


@router.patch(
    "/management/complaints/{complaint_reference}/review",
    response_model=ManagementComplaintDetailOut,
    summary="Acknowledge SUBMITTED or REOPENED complaint and move to UNDER_REVIEW",
)
def review_complaint(
    complaint_reference: str,
    payload: ComplaintReviewRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> ManagementComplaintDetailOut:
    return review_complaint_by_management(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        payload=payload,
    )


@router.patch(
    "/management/complaints/{complaint_reference}/category",
    response_model=ManagementComplaintDetailOut,
    summary="Correct or refine a complaint's manually selected category",
)
def update_complaint_category(
    complaint_reference: str,
    payload: ComplaintCategoryUpdateRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> ManagementComplaintDetailOut:
    return update_complaint_category_by_management(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        payload=payload,
    )


@router.patch(
    "/management/complaints/{complaint_reference}/priority",
    response_model=ManagementComplaintDetailOut,
    summary="Set or update complaint priority with documented reason",
)
def update_complaint_priority(
    complaint_reference: str,
    payload: ComplaintPriorityUpdateRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> ManagementComplaintDetailOut:
    return update_complaint_priority_by_management(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        payload=payload,
    )


@router.patch(
    "/management/complaints/{complaint_reference}/assign",
    response_model=ManagementComplaintDetailOut,
    summary="Assign or reassign complaint to an active responsible department",
)
def assign_complaint_department(
    complaint_reference: str,
    payload: ComplaintAssignRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> ManagementComplaintDetailOut:
    return assign_department_by_management(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        payload=payload,
    )


@router.patch(
    "/management/complaints/{complaint_reference}/start",
    response_model=ManagementComplaintDetailOut,
    summary="Start maintenance work (ASSIGNED -> IN_PROGRESS)",
)
def start_complaint_work(
    complaint_reference: str,
    payload: ComplaintStartRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> ManagementComplaintDetailOut:
    return start_maintenance_by_management(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        payload=payload,
    )


@router.post(
    "/management/complaints/{complaint_reference}/progress",
    response_model=ManagementComplaintDetailOut,
    summary="Add a student-visible progress update or internal management note",
)
def post_complaint_progress_note(
    complaint_reference: str,
    payload: ComplaintProgressNoteCreateRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> ManagementComplaintDetailOut:
    return add_progress_note_by_management(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        payload=payload,
    )


@router.post(
    "/management/complaints/{complaint_reference}/resolve",
    response_model=ManagementComplaintDetailOut,
    summary="Resolve an IN_PROGRESS complaint with notes and optional resolution photos",
)
async def resolve_complaint(
    complaint_reference: str,
    resolution_notes: str = Form(...),
    expected_version: int | None = Form(default=None),
    files: list[UploadFile] = File(default=[]),
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ManagementComplaintDetailOut:
    prepared_files = await prepare_evidence_uploads(files, settings)
    return resolve_complaint_by_management(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        resolution_notes=resolution_notes,
        expected_version=expected_version,
        prepared_files=prepared_files,
        settings=settings,
    )


@router.post(
    "/management/complaints/{complaint_reference}/reject",
    response_model=ManagementComplaintDetailOut,
    summary="Reject an UNDER_REVIEW complaint with a mandatory documented reason",
)
def reject_complaint(
    complaint_reference: str,
    payload: ComplaintRejectRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> ManagementComplaintDetailOut:
    return reject_complaint_by_management(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        payload=payload,
    )


@router.post(
    "/management/complaints/{complaint_reference}/admin-close",
    response_model=ManagementComplaintDetailOut,
    summary="Perform an exceptional audited administrative closure",
)
def admin_close_complaint(
    complaint_reference: str,
    payload: ComplaintAdminCloseRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> ManagementComplaintDetailOut:
    return admin_close_complaint_by_management(
        db,
        complaint_reference=complaint_reference,
        manager=manager,
        payload=payload,
    )


@router.get(
    "/complaints/{complaint_reference}/attachments/{attachment_id}",
    summary="Stream a protected evidence or resolution image for owner student or Management",
)
def read_complaint_attachment(
    complaint_reference: str,
    attachment_id: int,
    auth: AuthContext = Depends(get_current_auth_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    raw_bytes, mime_type, original_filename = fetch_protected_attachment_content(
        db,
        complaint_reference=complaint_reference,
        attachment_id=attachment_id,
        caller_role=auth.role,
        caller_student_id=auth.student.id if auth.student else None,
        caller_management=auth.management,
        settings=settings,
    )
    safe_filename = Path(original_filename).name.replace('"', "") or f"evidence-{attachment_id}"
    return Response(
        content=raw_bytes,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{safe_filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
