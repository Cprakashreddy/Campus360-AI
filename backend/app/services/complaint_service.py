"""Domain service layer for complaints, evidence, resolution lifecycle, SLA, and feedback."""

from datetime import date, datetime, time, timedelta, timezone
import math
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.exc import StaleDataError

from app.ai.safety_rules import evaluate_deterministic_safety
from app.core.config import Settings, get_settings
from app.core.security import ensure_utc
from app.services.ai_service import analyze_complaint_safe
from app.services.notification_service import (
    dispatch_complaint_status_notifications,
    dispatch_complaint_submitted_notifications,
    notify_management_event,
)
from app.db.base import utc_now
from app.models.complaint import (
    Complaint,
    ComplaintAttachment,
    ComplaintFeedback,
    ComplaintStatusLog,
)
from app.models.enums import (
    AuditEventType,
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
    EvidenceStage,
    UserRole,
)
from app.models.facility import Facility
from app.models.operations import ComplaintProgressNote, Department
from app.models.user import ManagementUser, StudentRecord
from app.schemas.complaint import (
    BreakdownCountItem,
    ComplaintAdminCloseRequest,
    ComplaintAssignRequest,
    ComplaintAttachmentOut,
    ComplaintCategoryUpdateRequest,
    ComplaintCreateValidated,
    ComplaintEscalationItemOut,
    ComplaintFeedbackOut,
    ComplaintLocationSnapshotOut,
    ComplaintPriorityUpdateRequest,
    ComplaintProgressNoteCreateRequest,
    ComplaintProgressNoteOut,
    ComplaintRejectRequest,
    ComplaintReviewRequest,
    ComplaintStartRequest,
    ComplaintStatusLogOut,
    ComplaintStudentSummaryOut,
    ComplaintSummaryOut,
    DepartmentFilterOption,
    DepartmentWorkloadItem,
    FacilityBreakdownCountItem,
    FacilityFilterOption,
    ManagementComplaintDetailOut,
    ManagementComplaintListResponse,
    ManagementComplaintStatsOut,
    ManagementComplaintSummaryOut,
    ManagementFeedbackSummaryOut,
    PRIORITY_LABELS,
    STATUS_LABELS,
    SUPPORTED_COMPLAINT_CATEGORIES,
    StudentComplaintConfirmRequest,
    StudentComplaintDetailOut,
    StudentComplaintListResponse,
    StudentComplaintReopenRequest,
    StudentComplaintStatsOut,
)
from app.services.evidence_service import (
    PreparedEvidenceFile,
    cleanup_stored_files,
    persist_evidence_files,
    read_stored_evidence_bytes,
)
from app.services.operations_service import (
    compute_due_at_for_priority,
    is_complaint_overdue,
    recommend_department_for_complaint,
)

# Normal management review transitions handled by /review endpoint.
MANAGEMENT_REVIEW_TRANSITIONS: dict[ComplaintStatus, set[ComplaintStatus]] = {
    ComplaintStatus.SUBMITTED: {ComplaintStatus.UNDER_REVIEW},
    ComplaintStatus.REOPENED: {ComplaintStatus.UNDER_REVIEW},
}

_PRIORITY_RANK: dict[ComplaintPriority, int] = {
    ComplaintPriority.LOW: 0,
    ComplaintPriority.MEDIUM: 1,
    ComplaintPriority.HIGH: 2,
    ComplaintPriority.CRITICAL: 3,
}


def get_status_label(status_value: ComplaintStatus) -> str:
    return STATUS_LABELS.get(status_value, status_value.value.replace("_", " ").title())


def get_priority_label(priority_value: ComplaintPriority) -> str:
    return PRIORITY_LABELS.get(priority_value, priority_value.value.title())


def _normalize_complaint_ref(raw_ref: str) -> str:
    cleaned = raw_ref.strip().upper()
    if not cleaned or len(cleaned) > 40:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    return cleaned


def _check_expected_version(complaint: Complaint, expected_version: int | None) -> None:
    if expected_version is not None and complaint.version != expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Complaint was updated concurrently by another user or action. Please refresh and try again.",
        )


def _commit_with_concurrency_guard(db: Session) -> None:
    try:
        db.commit()
        db.expire_all()
    except StaleDataError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Complaint was modified concurrently. Please refresh and retry.",
        ) from exc


def _assert_management_can_access(manager: ManagementUser, complaint: Complaint) -> None:
    """Restrict sensitive safety/harassment cases to authorized Management users."""
    if complaint.is_sensitive and not manager.can_handle_sensitive:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restricted sensitive-case permission is required to view or manage this complaint.",
        )


def _to_location_snapshot(complaint: Complaint) -> ComplaintLocationSnapshotOut:
    return ComplaintLocationSnapshotOut(
        facility_id=complaint.facility_id,
        facility_code=complaint.facility_code_snapshot,
        facility_name=complaint.facility_name_snapshot,
        block_name=complaint.block_name_snapshot,
        floor_label=complaint.floor_label_snapshot,
        room_number=complaint.room_number_snapshot,
        facility_type=complaint.facility_type_snapshot,
    )


def _to_student_summary(student: StudentRecord) -> ComplaintStudentSummaryOut:
    return ComplaintStudentSummaryOut(
        id=student.id,
        roll_number=student.roll_number,
        full_name=student.full_name,
        department=student.department,
        academic_year=student.academic_year,
        section=student.section,
        institutional_email=student.institutional_email,
    )


def _to_attachment_out(
    complaint_reference: str,
    attachment: ComplaintAttachment,
) -> ComplaintAttachmentOut:
    return ComplaintAttachmentOut(
        id=attachment.id,
        original_filename=attachment.original_filename,
        mime_type=attachment.mime_type,
        file_size=attachment.file_size,
        evidence_stage=attachment.evidence_stage,
        uploader_role=attachment.uploader_role,
        created_at=ensure_utc(attachment.created_at) or utc_now(),
        download_url=f"/api/v1/complaints/{complaint_reference}/attachments/{attachment.id}",
    )


def _to_status_log_out(log: ComplaintStatusLog) -> ComplaintStatusLogOut:
    return ComplaintStatusLogOut(
        id=log.id,
        event_type=log.event_type,
        from_status=log.from_status,
        from_status_label=get_status_label(log.from_status) if log.from_status else None,
        to_status=log.to_status,
        to_status_label=get_status_label(log.to_status),
        actor_role=log.actor_role,
        actor_display=log.actor_display,
        comment=log.note,
        created_at=ensure_utc(log.created_at) or utc_now(),
    )


def _to_progress_note_out(note: ComplaintProgressNote) -> ComplaintProgressNoteOut:
    return ComplaintProgressNoteOut(
        id=note.id,
        author_display=note.author_display,
        is_internal=note.is_internal,
        note=note.note,
        created_at=ensure_utc(note.created_at) or utc_now(),
    )


def _to_feedback_out(feedback: ComplaintFeedback | None) -> ComplaintFeedbackOut | None:
    if feedback is None:
        return None
    return ComplaintFeedbackOut(
        id=feedback.id,
        rating=feedback.rating,
        comments=feedback.comments,
        created_at=ensure_utc(feedback.created_at) or utc_now(),
    )


def _to_complaint_summary(complaint: Complaint, now: datetime | None = None) -> ComplaintSummaryOut:
    complaint_stage_count = sum(
        1
        for item in complaint.attachments
        if item.evidence_stage != EvidenceStage.RESOLUTION.value
    )
    return ComplaintSummaryOut(
        complaint_reference=complaint.ticket_code,
        version=complaint.version,
        title=complaint.title,
        category=complaint.category,
        status=complaint.status,
        status_label=get_status_label(complaint.status),
        priority=complaint.priority,
        priority_label=get_priority_label(complaint.priority),
        is_sensitive=complaint.is_sensitive,
        requires_immediate_attention=complaint.requires_immediate_attention,
        assigned_department_id=complaint.assigned_department_id,
        assigned_department=complaint.assigned_department,
        sla_cycle=complaint.sla_cycle,
        original_due_at=ensure_utc(complaint.original_due_at),
        due_at=ensure_utc(complaint.due_at),
        is_overdue=is_complaint_overdue(complaint, now=now),
        escalation_level=complaint.escalation_level,
        reopened_count=complaint.reopened_count,
        is_admin_closed=complaint.is_admin_closed,
        location=_to_location_snapshot(complaint),
        attachment_count=complaint_stage_count,
        created_at=ensure_utc(complaint.created_at) or utc_now(),
        updated_at=ensure_utc(complaint.updated_at) or utc_now(),
    )


def _to_student_detail(complaint: Complaint) -> StudentComplaintDetailOut:
    summary = _to_complaint_summary(complaint)
    complaint_photos = [
        _to_attachment_out(complaint.ticket_code, item)
        for item in complaint.attachments
        if item.evidence_stage != EvidenceStage.RESOLUTION.value
    ]
    resolution_photos = [
        _to_attachment_out(complaint.ticket_code, item)
        for item in complaint.attachments
        if item.evidence_stage == EvidenceStage.RESOLUTION.value
    ]
    # Strictly exclude internal management notes from student views.
    student_notes = [
        _to_progress_note_out(entry)
        for entry in complaint.progress_notes
        if not entry.is_internal
    ]

    return StudentComplaintDetailOut(
        **summary.model_dump(),
        description=complaint.description,
        student=_to_student_summary(complaint.student),
        attachments=complaint_photos,
        resolution_attachments=resolution_photos,
        status_history=[_to_status_log_out(entry) for entry in complaint.status_logs],
        student_updates=student_notes,
        resolution_notes=complaint.resolution_notes,
        assigned_at=ensure_utc(complaint.assigned_at),
        started_at=ensure_utc(complaint.started_at),
        resolved_at=ensure_utc(complaint.resolved_at),
        student_confirmed_at=ensure_utc(complaint.student_confirmed_at),
        closed_at=ensure_utc(complaint.closed_at),
        deadline_adjustment_reason=complaint.deadline_adjustment_reason,
        last_escalated_at=ensure_utc(complaint.last_escalated_at),
        reopen_reason=complaint.reopen_reason,
        rejected_reason=complaint.rejected_reason,
        admin_closed_reason=complaint.admin_closed_reason,
        feedback=_to_feedback_out(complaint.feedback),
    )


def _to_management_summary(
    complaint: Complaint, now: datetime | None = None
) -> ManagementComplaintSummaryOut:
    summary = _to_complaint_summary(complaint, now=now)
    return ManagementComplaintSummaryOut(
        **summary.model_dump(),
        student=_to_student_summary(complaint.student),
    )


def _to_management_detail(db: Session, complaint: Complaint) -> ManagementComplaintDetailOut:
    student_detail = _to_student_detail(complaint)
    allowed_next = sorted(
        MANAGEMENT_REVIEW_TRANSITIONS.get(complaint.status, set()),
        key=lambda item: item.value,
    )
    recommendation = recommend_department_for_complaint(db, complaint)
    internal_notes = [
        _to_progress_note_out(entry)
        for entry in complaint.progress_notes
        if entry.is_internal
    ]
    escalations = [
        ComplaintEscalationItemOut(
            id=esc.id,
            sla_cycle=esc.sla_cycle,
            escalation_level=esc.escalation_level,
            trigger_source=esc.trigger_source,
            reason=esc.reason,
            escalated_at=ensure_utc(esc.escalated_at) or utc_now(),
        )
        for esc in complaint.escalations
    ]

    return ManagementComplaintDetailOut(
        **student_detail.model_dump(),
        department_recommendation=recommendation,
        internal_notes=internal_notes,
        escalations=escalations,
        allowed_next_statuses=allowed_next,
        can_assign_department=complaint.status
        in {
            ComplaintStatus.UNDER_REVIEW,
            ComplaintStatus.ASSIGNED,
            ComplaintStatus.IN_PROGRESS,
        },
        can_start_work=complaint.status == ComplaintStatus.ASSIGNED,
        can_resolve=complaint.status == ComplaintStatus.IN_PROGRESS,
        can_reject=complaint.status == ComplaintStatus.UNDER_REVIEW,
        can_admin_close=complaint.status
        not in {ComplaintStatus.CLOSED, ComplaintStatus.REJECTED},
        current_facility_is_active=(
            bool(complaint.facility.is_active) if complaint.facility else False
        ),
    )


def _load_complaint_by_ref(
    db: Session,
    complaint_reference: str,
    *,
    student_id: int | None = None,
) -> Complaint | None:
    normalized = _normalize_complaint_ref(complaint_reference)
    stmt = (
        select(Complaint)
        .execution_options(populate_existing=True)
        .options(
            selectinload(Complaint.student),
            selectinload(Complaint.facility),
            selectinload(Complaint.department_ref),
            selectinload(Complaint.attachments),
            selectinload(Complaint.status_logs),
            selectinload(Complaint.progress_notes),
            selectinload(Complaint.escalations),
            selectinload(Complaint.feedback),
        )
        .where(Complaint.ticket_code == normalized)
    )
    if student_id is not None:
        stmt = stmt.where(Complaint.student_id == student_id)
    return db.scalar(stmt)


def create_complaint(
    db: Session,
    *,
    student: StudentRecord,
    payload: ComplaintCreateValidated,
    prepared_files: list[PreparedEvidenceFile],
    settings: Settings,
) -> tuple[StudentComplaintDetailOut, bool]:
    """Create a complaint safely with snapshot capture, deterministic safety flags, SLA, and idempotency."""
    if not student.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive student accounts cannot submit complaints.",
        )

    if payload.idempotency_key:
        existing = db.scalar(
            select(Complaint)
            .options(
                selectinload(Complaint.student),
                selectinload(Complaint.facility),
                selectinload(Complaint.attachments),
                selectinload(Complaint.status_logs),
                selectinload(Complaint.progress_notes),
                selectinload(Complaint.escalations),
                selectinload(Complaint.feedback),
            )
            .where(
                Complaint.student_id == student.id,
                Complaint.idempotency_key == payload.idempotency_key,
            )
        )
        if existing is not None:
            return _to_student_detail(existing), True

    facility = db.scalar(
        select(Facility).where(Facility.facility_code == payload.facility_code)
    )
    if facility is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campus location QR code was not found in the registry.",
        )
    if not facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This campus facility is currently inactive and cannot accept complaints.",
        )

    safety_result = evaluate_deterministic_safety(
        category=payload.category,
        title=payload.title,
        description=payload.description,
    )
    initial_priority = safety_result.minimum_priority
    is_sensitive = safety_result.is_sensitive
    requires_immediate = safety_result.requires_immediate_attention
    created_ts = utc_now()
    initial_due_at, _ = compute_due_at_for_priority(db, initial_priority, created_ts)

    written_paths = persist_evidence_files(prepared_files, settings.complaint_upload_path)
    try:
        complaint = Complaint(
            ticket_code=f"TMP-{uuid4().hex}",
            facility_id=facility.id,
            student_id=student.id,
            title=payload.title,
            description=payload.description,
            category=payload.category.value,
            is_sensitive=is_sensitive,
            requires_immediate_attention=requires_immediate,
            idempotency_key=payload.idempotency_key,
            facility_code_snapshot=facility.facility_code,
            facility_name_snapshot=facility.facility_name,
            block_name_snapshot=facility.block_name,
            floor_label_snapshot=facility.floor_label,
            room_number_snapshot=facility.room_number,
            facility_type_snapshot=facility.facility_type,
            assigned_department_id=None,
            assigned_department=None,
            status=ComplaintStatus.SUBMITTED,
            priority=initial_priority,
            sla_cycle=1,
            original_due_at=initial_due_at,
            due_at=initial_due_at,
            created_at=created_ts,
            updated_at=created_ts,
        )
        db.add(complaint)
        db.flush()

        current_year = created_ts.year
        complaint.ticket_code = f"C360-{current_year}-{complaint.id:05d}"

        for item in prepared_files:
            db.add(
                ComplaintAttachment(
                    complaint_id=complaint.id,
                    stored_filename=item.stored_filename,
                    original_filename=item.original_filename,
                    mime_type=item.mime_type,
                    file_size=item.file_size,
                    evidence_stage=EvidenceStage.COMPLAINT.value,
                    uploader_role=UserRole.STUDENT.value,
                    uploaded_by_student_id=student.id,
                )
            )

        db.add(
            ComplaintStatusLog(
                complaint_id=complaint.id,
                event_type=AuditEventType.STATUS_CHANGE.value,
                actor_role=UserRole.STUDENT.value,
                actor_display=f"{student.full_name} ({student.roll_number})",
                changed_by_student_id=student.id,
                from_status=None,
                to_status=ComplaintStatus.SUBMITTED,
                note="Complaint submitted via campus facility QR verification.",
            )
        )

        dispatch_complaint_submitted_notifications(
            db,
            complaint=complaint,
            student=student,
            settings=settings,
        )

        db.commit()
    except IntegrityError:
        db.rollback()
        cleanup_stored_files(written_paths)
        if payload.idempotency_key:
            replay = db.scalar(
                select(Complaint)
                .options(
                    selectinload(Complaint.student),
                    selectinload(Complaint.facility),
                    selectinload(Complaint.attachments),
                    selectinload(Complaint.status_logs),
                    selectinload(Complaint.progress_notes),
                    selectinload(Complaint.escalations),
                    selectinload(Complaint.feedback),
                )
                .where(
                    Complaint.student_id == student.id,
                    Complaint.idempotency_key == payload.idempotency_key,
                )
            )
            if replay is not None:
                return _to_student_detail(replay), True
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate complaint submission conflict detected. Please refresh.",
        )
    except Exception:
        db.rollback()
        cleanup_stored_files(written_paths)
        raise

    # Fail-safe Phase 6 AI triage hook: runs AFTER persistence so AI issues never block registration.
    analyze_complaint_safe(db, complaint_id=complaint.id, settings=settings)

    created = _load_complaint_by_ref(db, complaint.ticket_code, student_id=student.id)
    assert created is not None
    return _to_student_detail(created), False


def get_student_complaint_stats(db: Session, student_id: int) -> StudentComplaintStatsOut:
    """Compute real database complaint statistics scoped strictly to the student."""
    rows = db.execute(
        select(Complaint.status, func.count(Complaint.id))
        .where(Complaint.student_id == student_id)
        .group_by(Complaint.status)
    ).all()

    counts: dict[ComplaintStatus, int] = {status_val: int(cnt) for status_val, cnt in rows}
    total = sum(counts.values())
    pending = counts.get(ComplaintStatus.SUBMITTED, 0) + counts.get(
        ComplaintStatus.UNDER_REVIEW, 0
    )
    in_progress = (
        counts.get(ComplaintStatus.ASSIGNED, 0)
        + counts.get(ComplaintStatus.IN_PROGRESS, 0)
        + counts.get(ComplaintStatus.REOPENED, 0)
    )
    resolved = counts.get(ComplaintStatus.RESOLVED, 0) + counts.get(
        ComplaintStatus.CLOSED, 0
    )
    return StudentComplaintStatsOut(
        total_complaints=total,
        pending_complaints=pending,
        in_progress_complaints=in_progress,
        resolved_complaints=resolved,
    )


def list_student_complaints(
    db: Session,
    *,
    student_id: int,
    search: str | None = None,
    category: str | None = None,
    status_filter: ComplaintStatus | None = None,
    page: int = 1,
    page_size: int = 10,
) -> StudentComplaintListResponse:
    """Return paginated complaints owned strictly by the authenticated student."""
    filters = [Complaint.student_id == student_id]

    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                Complaint.ticket_code.ilike(term),
                Complaint.title.ilike(term),
                Complaint.facility_name_snapshot.ilike(term),
            )
        )
    if category and category.strip() and category.strip().lower() != "all":
        filters.append(Complaint.category == category.strip())
    if status_filter is not None:
        filters.append(Complaint.status == status_filter)

    total = int(db.scalar(select(func.count(Complaint.id)).where(*filters)) or 0)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = min(page, total_pages)
    offset = (safe_page - 1) * page_size

    rows = list(
        db.scalars(
            select(Complaint)
            .options(selectinload(Complaint.attachments))
            .where(*filters)
            .order_by(Complaint.created_at.desc(), Complaint.id.desc())
            .offset(offset)
            .limit(page_size)
        )
    )

    now = utc_now()
    return StudentComplaintListResponse(
        items=[_to_complaint_summary(item, now=now) for item in rows],
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_student_complaint_detail(
    db: Session,
    *,
    student_id: int,
    complaint_reference: str,
) -> StudentComplaintDetailOut:
    """Fetch a student's complaint detail or 404 (never reveals others' references)."""
    complaint = _load_complaint_by_ref(db, complaint_reference, student_id=student_id)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    return _to_student_detail(complaint)


def get_student_complaint_history(
    db: Session,
    *,
    student_id: int,
    complaint_reference: str,
) -> list[ComplaintStatusLogOut]:
    """Fetch status history for a complaint owned by the authenticated student."""
    complaint = _load_complaint_by_ref(db, complaint_reference, student_id=student_id)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    return [_to_status_log_out(entry) for entry in complaint.status_logs]


def confirm_complaint_resolution_by_student(
    db: Session,
    *,
    student: StudentRecord,
    complaint_reference: str,
    payload: StudentComplaintConfirmRequest,
) -> StudentComplaintDetailOut:
    """Student confirms resolution, submits 1-5 rating/feedback, and closes complaint atomically."""
    complaint = _load_complaint_by_ref(db, complaint_reference, student_id=student.id)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )

    if complaint.status != ComplaintStatus.RESOLVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only RESOLVED complaints can be confirmed and closed by the student.",
        )

    if complaint.feedback is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resolution feedback has already been submitted for this complaint.",
        )

    _check_expected_version(complaint, payload.expected_version)

    now = utc_now()
    complaint.status = ComplaintStatus.CLOSED
    complaint.student_confirmed_at = now
    complaint.closed_at = now
    complaint.is_admin_closed = False
    complaint.updated_at = now

    db.add(
        ComplaintFeedback(
            complaint_id=complaint.id,
            student_id=student.id,
            rating=payload.rating,
            comments=payload.comments,
            created_at=now,
        )
    )
    db.add(
        ComplaintStatusLog(
            complaint_id=complaint.id,
            event_type=AuditEventType.STATUS_CHANGE.value,
            actor_role=UserRole.STUDENT.value,
            actor_display=f"{student.full_name} ({student.roll_number})",
            changed_by_student_id=student.id,
            from_status=ComplaintStatus.RESOLVED,
            to_status=ComplaintStatus.CLOSED,
            note=f"Student confirmed resolution (rating: {payload.rating}/5). {payload.comments or ''}".strip(),
            created_at=now,
        )
    )
    dispatch_complaint_status_notifications(
        db,
        complaint=complaint,
        event_type="complaint_closed",
        student_title=f"Complaint {complaint.ticket_code} Closed",
        student_message="Thank you for confirming resolution and submitting feedback.",
        dedupe_suffix=f"stuclose_{complaint.sla_cycle}",
    )
    notify_management_event(
        db,
        complaint=complaint,
        event_type="student_feedback_received",
        title=f"Student Feedback Received: {complaint.ticket_code}",
        message=f"Resolution confirmed by student ({payload.rating}/5 stars).",
        dedupe_suffix=f"fb_{complaint.sla_cycle}",
    )
    try:
        _commit_with_concurrency_guard(db)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resolution feedback was already recorded.",
        ) from exc

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code, student_id=student.id)
    assert refreshed is not None
    return _to_student_detail(refreshed)


def reopen_complaint_by_student(
    db: Session,
    *,
    student: StudentRecord,
    complaint_reference: str,
    payload: StudentComplaintReopenRequest,
) -> StudentComplaintDetailOut:
    """Student marks a RESOLVED complaint as not resolved -> REOPENED with new SLA cycle."""
    complaint = _load_complaint_by_ref(db, complaint_reference, student_id=student.id)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )

    if complaint.status != ComplaintStatus.RESOLVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only RESOLVED complaints can be reopened by the student.",
        )

    _check_expected_version(complaint, payload.expected_version)

    now = utc_now()
    complaint.status = ComplaintStatus.REOPENED
    complaint.reopened_count += 1
    complaint.sla_cycle += 1
    complaint.escalation_level = 0
    complaint.reopen_reason = payload.reason
    complaint.updated_at = now

    new_due_at, policy = compute_due_at_for_priority(db, complaint.priority, now)
    if new_due_at is not None and policy is not None:
        complaint.due_at = new_due_at
        complaint.deadline_adjustment_reason = (
            f"Reopened SLA cycle #{complaint.sla_cycle} set to {policy.target_hours}h "
            f"for priority {complaint.priority.value.upper()}."
        )

    db.add(
        ComplaintStatusLog(
            complaint_id=complaint.id,
            event_type=AuditEventType.STATUS_CHANGE.value,
            actor_role=UserRole.STUDENT.value,
            actor_display=f"{student.full_name} ({student.roll_number})",
            changed_by_student_id=student.id,
            from_status=ComplaintStatus.RESOLVED,
            to_status=ComplaintStatus.REOPENED,
            note=f"Student reopened complaint: {payload.reason}",
            created_at=now,
        )
    )
    if new_due_at is not None and policy is not None:
        db.add(
            ComplaintStatusLog(
                complaint_id=complaint.id,
                event_type=AuditEventType.SLA_ADJUSTMENT.value,
                actor_role="system",
                actor_display="SLA Policy Engine",
                from_status=ComplaintStatus.REOPENED,
                to_status=ComplaintStatus.REOPENED,
                note=complaint.deadline_adjustment_reason,
                created_at=now,
            )
        )

    dispatch_complaint_status_notifications(
        db,
        complaint=complaint,
        event_type="complaint_reopened",
        student_title=f"Complaint {complaint.ticket_code} Reopened",
        student_message=f"Ticket reopened (Cycle #{complaint.sla_cycle}) and returned to Management review.",
        dedupe_suffix=f"cyc{complaint.sla_cycle}",
        settings=get_settings(),
        send_student_email=True,
    )
    notify_management_event(
        db,
        complaint=complaint,
        event_type="complaint_reopened_alert",
        title=f"Complaint Reopened: {complaint.ticket_code}",
        message=f"Student marked {complaint.ticket_code} unresolved and initiated SLA cycle #{complaint.sla_cycle}.",
        dedupe_suffix=f"cyc{complaint.sla_cycle}",
        settings=get_settings(),
        send_email=True,
    )

    _commit_with_concurrency_guard(db)

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code, student_id=student.id)
    assert refreshed is not None
    return _to_student_detail(refreshed)


def list_management_complaints(
    db: Session,
    *,
    manager: ManagementUser,
    search: str | None = None,
    category: str | None = None,
    status_filter: ComplaintStatus | None = None,
    priority_filter: ComplaintPriority | None = None,
    department_id: int | None = None,
    building: str | None = None,
    facility_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    due_before: date | None = None,
    overdue_only: bool = False,
    escalation_level: int | None = None,
    sort_by: Literal["newest", "oldest", "highest_priority", "nearest_deadline"] = "newest",
    page: int = 1,
    page_size: int = 15,
) -> ManagementComplaintListResponse:
    """List, filter, and sort campus complaints for Management with restricted safety enforcement."""
    now = utc_now()
    filters = []
    if not manager.can_handle_sensitive:
        filters.append(Complaint.is_sensitive.is_(False))

    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                Complaint.ticket_code.ilike(term),
                Complaint.title.ilike(term),
                Complaint.facility_name_snapshot.ilike(term),
            )
        )
    if category and category.strip() and category.strip().lower() != "all":
        filters.append(Complaint.category == category.strip())
    if status_filter is not None:
        filters.append(Complaint.status == status_filter)
    if priority_filter is not None:
        filters.append(Complaint.priority == priority_filter)
    if department_id is not None:
        filters.append(Complaint.assigned_department_id == department_id)
    if building and building.strip() and building.strip().lower() != "all":
        filters.append(Complaint.block_name_snapshot == building.strip())
    if facility_id is not None:
        filters.append(Complaint.facility_id == facility_id)
    if date_from is not None:
        start_dt = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        filters.append(Complaint.created_at >= start_dt)
    if date_to is not None:
        end_exclusive = datetime.combine(
            date_to + timedelta(days=1), time.min, tzinfo=timezone.utc
        )
        filters.append(Complaint.created_at < end_exclusive)
    if due_before is not None:
        due_exclusive = datetime.combine(
            due_before + timedelta(days=1), time.min, tzinfo=timezone.utc
        )
        filters.append(Complaint.due_at.is_not(None))
        filters.append(Complaint.due_at < due_exclusive)
    if overdue_only:
        filters.append(Complaint.due_at.is_not(None))
        filters.append(Complaint.due_at < now)
        filters.append(
            Complaint.status.not_in(
                [ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED, ComplaintStatus.REJECTED]
            )
        )
    if escalation_level is not None:
        filters.append(Complaint.escalation_level >= escalation_level)

    total = int(db.scalar(select(func.count(Complaint.id)).where(*filters)) or 0)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = min(page, total_pages)
    offset = (safe_page - 1) * page_size

    priority_rank_expr = case(
        (Complaint.priority == ComplaintPriority.CRITICAL, 4),
        (Complaint.priority == ComplaintPriority.HIGH, 3),
        (Complaint.priority == ComplaintPriority.MEDIUM, 2),
        else_=1,
    )

    if sort_by == "oldest":
        order_clauses = (Complaint.created_at.asc(), Complaint.id.asc())
    elif sort_by == "highest_priority":
        order_clauses = (
            priority_rank_expr.desc(),
            Complaint.requires_immediate_attention.desc(),
            Complaint.created_at.desc(),
        )
    elif sort_by == "nearest_deadline":
        order_clauses = (
            case((Complaint.due_at.is_(None), 1), else_=0).asc(),
            Complaint.due_at.asc(),
            priority_rank_expr.desc(),
        )
    else:
        order_clauses = (Complaint.created_at.desc(), Complaint.id.desc())

    rows = list(
        db.scalars(
            select(Complaint)
            .options(
                selectinload(Complaint.student),
                selectinload(Complaint.attachments),
            )
            .where(*filters)
            .order_by(*order_clauses)
            .offset(offset)
            .limit(page_size)
        )
    )

    building_rows = list(
        db.scalars(
            select(Facility.block_name).distinct().order_by(Facility.block_name.asc())
        )
    )
    facility_rows = list(
        db.scalars(
            select(Facility).order_by(Facility.block_name.asc(), Facility.facility_name.asc())
        )
    )
    dept_rows = list(
        db.scalars(select(Department).order_by(Department.department_name.asc()))
    )

    return ManagementComplaintListResponse(
        items=[_to_management_summary(item, now=now) for item in rows],
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        buildings=building_rows,
        facilities=[
            FacilityFilterOption(
                id=fac.id,
                facility_code=fac.facility_code,
                facility_name=fac.facility_name,
                block_name=fac.block_name,
            )
            for fac in facility_rows
        ],
        departments=[
            DepartmentFilterOption(
                id=dept.id,
                department_code=dept.department_code,
                department_name=dept.department_name,
                is_active=dept.is_active,
            )
            for dept in dept_rows
        ],
        categories=list(SUPPORTED_COMPLAINT_CATEGORIES),
    )


def list_overdue_complaints_for_management(
    db: Session,
    *,
    manager: ManagementUser,
    page: int = 1,
    page_size: int = 25,
) -> ManagementComplaintListResponse:
    """Return active open complaints that have passed their database due_at timestamp."""
    return list_management_complaints(
        db,
        manager=manager,
        overdue_only=True,
        sort_by="nearest_deadline",
        page=page,
        page_size=page_size,
    )


def get_management_complaint_stats(
    db: Session,
    manager: ManagementUser,
) -> ManagementComplaintStatsOut:
    """Compute real operational KPIs and breakdown tables for Management Overview."""
    now = utc_now()
    base_scope = []
    if not manager.can_handle_sensitive:
        base_scope.append(Complaint.is_sensitive.is_(False))

    status_rows = db.execute(
        select(Complaint.status, func.count(Complaint.id))
        .where(*base_scope)
        .group_by(Complaint.status)
    ).all()
    status_map: dict[ComplaintStatus, int] = {st: int(cnt) for st, cnt in status_rows}
    total = sum(status_map.values())

    overdue_count = int(
        db.scalar(
            select(func.count(Complaint.id)).where(
                *base_scope,
                Complaint.due_at.is_not(None),
                Complaint.due_at < now,
                Complaint.status.not_in(
                    [
                        ComplaintStatus.RESOLVED,
                        ComplaintStatus.CLOSED,
                        ComplaintStatus.REJECTED,
                    ]
                ),
            )
        )
        or 0
    )

    critical_count = int(
        db.scalar(
            select(func.count(Complaint.id)).where(
                *base_scope,
                Complaint.priority == ComplaintPriority.CRITICAL,
                Complaint.status.not_in([ComplaintStatus.CLOSED, ComplaintStatus.REJECTED]),
            )
        )
        or 0
    )

    escalated_count = int(
        db.scalar(
            select(func.count(Complaint.id)).where(
                *base_scope,
                Complaint.escalation_level >= 1,
                Complaint.status.not_in(
                    [
                        ComplaintStatus.RESOLVED,
                        ComplaintStatus.CLOSED,
                        ComplaintStatus.REJECTED,
                    ]
                ),
            )
        )
        or 0
    )

    resolved_times = db.execute(
        select(Complaint.created_at, Complaint.resolved_at).where(
            *base_scope,
            Complaint.resolved_at.is_not(None),
        )
    ).all()
    if resolved_times:
        total_hours = sum(
            max(
                0.0,
                (
                    (ensure_utc(res_at) or now) - (ensure_utc(created_at) or now)
                ).total_seconds()
                / 3600.0,
            )
            for created_at, res_at in resolved_times
        )
        average_resolution_hours: float | None = round(total_hours / len(resolved_times), 2)
    else:
        average_resolution_hours = None

    resolved_plus_closed = status_map.get(ComplaintStatus.RESOLVED, 0) + status_map.get(
        ComplaintStatus.CLOSED, 0
    )
    resolution_rate_percent: float | None = (
        round((resolved_plus_closed / total) * 100.0, 1) if total > 0 else None
    )

    fb_agg = db.execute(
        select(func.count(ComplaintFeedback.id), func.avg(ComplaintFeedback.rating))
        .join(Complaint, Complaint.id == ComplaintFeedback.complaint_id)
        .where(Complaint.is_sensitive.is_(False))
    ).one()
    feedback_count = int(fb_agg[0] or 0)
    average_satisfaction_rating: float | None = (
        round(float(fb_agg[1]), 2) if feedback_count > 0 and fb_agg[1] is not None else None
    )

    category_rows = db.execute(
        select(Complaint.category, func.count(Complaint.id))
        .where(*base_scope)
        .group_by(Complaint.category)
        .order_by(func.count(Complaint.id).desc(), Complaint.category.asc())
    ).all()

    facility_rows = db.execute(
        select(
            Complaint.facility_id,
            Complaint.facility_code_snapshot,
            Complaint.facility_name_snapshot,
            Complaint.block_name_snapshot,
            func.count(Complaint.id),
        )
        .where(*base_scope)
        .group_by(
            Complaint.facility_id,
            Complaint.facility_code_snapshot,
            Complaint.facility_name_snapshot,
            Complaint.block_name_snapshot,
        )
        .order_by(func.count(Complaint.id).desc(), Complaint.facility_name_snapshot.asc())
        .limit(10)
    ).all()

    # Keep sensitive complaints isolated from general department workload and shared overview tables.
    all_depts = list(db.scalars(select(Department).order_by(Department.department_name.asc())))
    non_sensitive_assigned = list(
        db.scalars(
            select(Complaint).where(
                Complaint.assigned_department_id.is_not(None),
                Complaint.is_sensitive.is_(False),
            )
        )
    )
    workload_map: dict[int, dict[str, int]] = {
        dept.id: {"total": 0, "active": 0, "resolved": 0, "overdue": 0}
        for dept in all_depts
    }
    for item in non_sensitive_assigned:
        if item.assigned_department_id not in workload_map:
            continue
        bucket = workload_map[item.assigned_department_id]
        bucket["total"] += 1
        if item.status in {ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED}:
            bucket["resolved"] += 1
        elif item.status != ComplaintStatus.REJECTED:
            bucket["active"] += 1
        if is_complaint_overdue(item, now=now):
            bucket["overdue"] += 1

    department_workload = [
        DepartmentWorkloadItem(
            department_id=dept.id,
            department_name=dept.department_name,
            department_code=dept.department_code,
            is_active=dept.is_active,
            total_assigned=workload_map[dept.id]["total"],
            active_count=workload_map[dept.id]["active"],
            resolved_or_closed_count=workload_map[dept.id]["resolved"],
            overdue_count=workload_map[dept.id]["overdue"],
        )
        for dept in all_depts
        if workload_map[dept.id]["total"] > 0 or dept.is_active
    ]

    # Exclude sensitive complaints from general overview summary lists.
    public_overview_scope = [Complaint.is_sensitive.is_(False)]

    recent_rows = list(
        db.scalars(
            select(Complaint)
            .options(selectinload(Complaint.attachments))
            .where(*public_overview_scope)
            .order_by(Complaint.created_at.desc(), Complaint.id.desc())
            .limit(8)
        )
    )

    overdue_rows = list(
        db.scalars(
            select(Complaint)
            .options(selectinload(Complaint.student), selectinload(Complaint.attachments))
            .where(
                *public_overview_scope,
                Complaint.due_at.is_not(None),
                Complaint.due_at < now,
                Complaint.status.not_in(
                    [
                        ComplaintStatus.RESOLVED,
                        ComplaintStatus.CLOSED,
                        ComplaintStatus.REJECTED,
                    ]
                ),
            )
            .order_by(Complaint.due_at.asc())
            .limit(8)
        )
    )

    critical_rows = list(
        db.scalars(
            select(Complaint)
            .options(selectinload(Complaint.student), selectinload(Complaint.attachments))
            .where(
                *public_overview_scope,
                or_(
                    Complaint.priority == ComplaintPriority.CRITICAL,
                    Complaint.requires_immediate_attention.is_(True),
                ),
                Complaint.status.not_in([ComplaintStatus.CLOSED, ComplaintStatus.REJECTED]),
            )
            .order_by(Complaint.created_at.desc())
            .limit(8)
        )
    )

    recent_resolved_rows = list(
        db.scalars(
            select(Complaint)
            .options(selectinload(Complaint.student), selectinload(Complaint.attachments))
            .where(
                *public_overview_scope,
                Complaint.status.in_([ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED]),
            )
            .order_by(Complaint.resolved_at.desc(), Complaint.updated_at.desc())
            .limit(8)
        )
    )

    recent_fb_rows = db.execute(
        select(ComplaintFeedback, Complaint)
        .join(Complaint, Complaint.id == ComplaintFeedback.complaint_id)
        .where(*public_overview_scope)
        .order_by(ComplaintFeedback.created_at.desc())
        .limit(8)
    ).all()

    return ManagementComplaintStatsOut(
        total_complaints=total,
        submitted_count=status_map.get(ComplaintStatus.SUBMITTED, 0),
        under_review_count=status_map.get(ComplaintStatus.UNDER_REVIEW, 0),
        assigned_count=status_map.get(ComplaintStatus.ASSIGNED, 0),
        in_progress_count=status_map.get(ComplaintStatus.IN_PROGRESS, 0),
        resolved_count=status_map.get(ComplaintStatus.RESOLVED, 0),
        reopened_count=status_map.get(ComplaintStatus.REOPENED, 0),
        closed_count=status_map.get(ComplaintStatus.CLOSED, 0),
        rejected_count=status_map.get(ComplaintStatus.REJECTED, 0),
        overdue_count=overdue_count,
        critical_count=critical_count,
        escalated_count=escalated_count,
        average_resolution_hours=average_resolution_hours,
        resolution_rate_percent=resolution_rate_percent,
        average_satisfaction_rating=average_satisfaction_rating,
        feedback_count=feedback_count,
        category_breakdown=[
            BreakdownCountItem(label=str(cat), count=int(cnt))
            for cat, cnt in category_rows
        ],
        facility_breakdown=[
            FacilityBreakdownCountItem(
                facility_id=int(fid),
                facility_code=str(fcode),
                facility_name=str(fname),
                block_name=str(bname),
                count=int(cnt),
            )
            for fid, fcode, fname, bname, cnt in facility_rows
        ],
        status_breakdown=[
            BreakdownCountItem(
                label=get_status_label(status_val),
                count=status_map.get(status_val, 0),
            )
            for status_val in (
                ComplaintStatus.SUBMITTED,
                ComplaintStatus.UNDER_REVIEW,
                ComplaintStatus.ASSIGNED,
                ComplaintStatus.IN_PROGRESS,
                ComplaintStatus.RESOLVED,
                ComplaintStatus.REOPENED,
                ComplaintStatus.CLOSED,
                ComplaintStatus.REJECTED,
            )
            if status_map.get(status_val, 0) > 0
        ],
        department_workload=department_workload,
        recent_complaints=[_to_complaint_summary(item, now=now) for item in recent_rows],
        overdue_complaints=[_to_management_summary(item, now=now) for item in overdue_rows],
        critical_complaints=[_to_management_summary(item, now=now) for item in critical_rows],
        recent_resolved_complaints=[
            _to_management_summary(item, now=now) for item in recent_resolved_rows
        ],
        recent_feedback=[
            ManagementFeedbackSummaryOut(
                complaint_reference=cmp.ticket_code,
                title=cmp.title,
                category=cmp.category,
                department_name=cmp.assigned_department,
                rating=fb.rating,
                comments=fb.comments,
                created_at=ensure_utc(fb.created_at) or now,
            )
            for fb, cmp in recent_fb_rows
        ],
    )


def get_management_complaint_detail(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
) -> ManagementComplaintDetailOut:
    complaint = _load_complaint_by_ref(db, complaint_reference)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    _assert_management_can_access(manager, complaint)
    return _to_management_detail(db, complaint)


def review_complaint_by_management(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    payload: ComplaintReviewRequest,
) -> ManagementComplaintDetailOut:
    """Acknowledge SUBMITTED or REOPENED complaints -> UNDER_REVIEW."""
    complaint = _load_complaint_by_ref(db, complaint_reference)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    _assert_management_can_access(manager, complaint)
    _check_expected_version(complaint, payload.expected_version)

    allowed_targets = MANAGEMENT_REVIEW_TRANSITIONS.get(complaint.status, set())
    if payload.target_status not in allowed_targets:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid status transition from '{complaint.status.value}' to "
                f"'{payload.target_status.value}'."
            ),
        )

    now = utc_now()
    previous_status = complaint.status
    complaint.status = payload.target_status
    complaint.updated_at = now

    db.add(
        ComplaintStatusLog(
            complaint_id=complaint.id,
            event_type=AuditEventType.STATUS_CHANGE.value,
            actor_role=UserRole.MANAGEMENT.value,
            actor_display=f"{manager.full_name} ({manager.staff_id})",
            changed_by_management_id=manager.id,
            from_status=previous_status,
            to_status=payload.target_status,
            note=payload.comment or "Complaint acknowledged and moved under review by management.",
            created_at=now,
        )
    )
    dispatch_complaint_status_notifications(
        db,
        complaint=complaint,
        event_type="complaint_under_review",
        student_title=f"Complaint {complaint.ticket_code} Under Review",
        student_message="Management has acknowledged your complaint and begun review.",
        dedupe_suffix=f"cyc{complaint.sla_cycle}",
        settings=get_settings(),
        send_student_email=True,
    )
    _commit_with_concurrency_guard(db)

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code)
    assert refreshed is not None
    return _to_management_detail(db, refreshed)


def update_complaint_category_by_management(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    payload: ComplaintCategoryUpdateRequest,
) -> ManagementComplaintDetailOut:
    """Allow management to review and correct the manually selected complaint category."""
    complaint = _load_complaint_by_ref(db, complaint_reference)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    _assert_management_can_access(manager, complaint)
    _check_expected_version(complaint, payload.expected_version)

    old_category = complaint.category
    new_category = payload.category.value
    if old_category != new_category:
        now = utc_now()
        complaint.category = new_category
        if payload.category == ComplaintCategory.SAFETY_AND_SECURITY:
            complaint.is_sensitive = True
            complaint.requires_immediate_attention = True
            if _PRIORITY_RANK[complaint.priority] < _PRIORITY_RANK[ComplaintPriority.HIGH]:
                complaint.priority = ComplaintPriority.HIGH
        complaint.updated_at = now
        note_parts = [f"Category corrected from '{old_category}' to '{new_category}'."]
        if payload.comment:
            note_parts.append(payload.comment)
        db.add(
            ComplaintStatusLog(
                complaint_id=complaint.id,
                event_type=AuditEventType.CATEGORY_CHANGE.value,
                actor_role=UserRole.MANAGEMENT.value,
                actor_display=f"{manager.full_name} ({manager.staff_id})",
                changed_by_management_id=manager.id,
                from_status=complaint.status,
                to_status=complaint.status,
                note=" ".join(note_parts),
                created_at=now,
            )
        )
        _commit_with_concurrency_guard(db)

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code)
    assert refreshed is not None
    return _to_management_detail(db, refreshed)


def update_complaint_priority_by_management(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    payload: ComplaintPriorityUpdateRequest,
) -> ManagementComplaintDetailOut:
    """Update complaint priority with mandatory reason; preserve deadlines unless explicitly adjusted."""
    complaint = _load_complaint_by_ref(db, complaint_reference)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    _assert_management_can_access(manager, complaint)
    _check_expected_version(complaint, payload.expected_version)

    if complaint.status in {ComplaintStatus.CLOSED, ComplaintStatus.REJECTED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Priority cannot be changed after a complaint is closed or rejected.",
        )

    now = utc_now()
    old_priority = complaint.priority
    complaint.priority = payload.priority
    if payload.priority == ComplaintPriority.CRITICAL:
        complaint.requires_immediate_attention = True
    elif not complaint.is_sensitive:
        safety_check = evaluate_deterministic_safety(
            category=ComplaintCategory(complaint.category),
            title=complaint.title,
            description=complaint.description,
        )
        complaint.requires_immediate_attention = safety_check.requires_immediate_attention

    complaint.updated_at = now
    db.add(
        ComplaintStatusLog(
            complaint_id=complaint.id,
            event_type=AuditEventType.PRIORITY_CHANGE.value,
            actor_role=UserRole.MANAGEMENT.value,
            actor_display=f"{manager.full_name} ({manager.staff_id})",
            changed_by_management_id=manager.id,
            from_status=complaint.status,
            to_status=complaint.status,
            note=f"Priority updated from {old_priority.value.upper()} to {payload.priority.value.upper()}. Reason: {payload.reason}",
            created_at=now,
        )
    )

    if payload.adjust_due_date_to_policy:
        if not payload.deadline_adjustment_reason:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Deadline adjustment reason is required when recalculating SLA due date.",
            )
        base_start = ensure_utc(complaint.created_at) or now
        new_due, policy = compute_due_at_for_priority(db, payload.priority, base_start)
        if new_due is not None and policy is not None:
            complaint.due_at = new_due
            complaint.deadline_adjustment_reason = payload.deadline_adjustment_reason
            db.add(
                ComplaintStatusLog(
                    complaint_id=complaint.id,
                    event_type=AuditEventType.SLA_ADJUSTMENT.value,
                    actor_role=UserRole.MANAGEMENT.value,
                    actor_display=f"{manager.full_name} ({manager.staff_id})",
                    changed_by_management_id=manager.id,
                    from_status=complaint.status,
                    to_status=complaint.status,
                    note=f"SLA deadline explicitly adjusted ({policy.target_hours}h policy). Reason: {payload.deadline_adjustment_reason}",
                    created_at=now,
                )
            )

    _commit_with_concurrency_guard(db)

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code)
    assert refreshed is not None
    return _to_management_detail(db, refreshed)


def assign_department_by_management(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    payload: ComplaintAssignRequest,
) -> ManagementComplaintDetailOut:
    """Assign an UNDER_REVIEW complaint or reassign an active ticket to an active department."""
    complaint = _load_complaint_by_ref(db, complaint_reference)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    _assert_management_can_access(manager, complaint)
    _check_expected_version(complaint, payload.expected_version)

    dept = db.get(Department, payload.department_id)
    if dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected department not found.",
        )
    if not dept.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign complaints to an inactive department.",
        )

    if complaint.is_sensitive and dept.department_code != "DEPT-SAFETY":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sensitive safety or harassment complaints cannot be routed to ordinary departments; assign only to Safety and Security.",
        )

    if complaint.status == ComplaintStatus.UNDER_REVIEW:
        is_reassignment = False
    elif complaint.status in {ComplaintStatus.ASSIGNED, ComplaintStatus.IN_PROGRESS}:
        is_reassignment = True
        if not payload.reason or len(payload.reason.strip()) < 3:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="A reason (at least 3 characters) is required when reassigning a department.",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Department assignment is not allowed from status '{complaint.status.value}'.",
        )

    now = utc_now()
    previous_status = complaint.status
    previous_dept = complaint.assigned_department
    complaint.assigned_department_id = dept.id
    complaint.assigned_department = dept.department_name
    if not is_reassignment:
        complaint.status = ComplaintStatus.ASSIGNED
        complaint.assigned_at = now
    complaint.updated_at = now

    reason_text = f" Reason: {payload.reason}" if payload.reason else ""
    audit_note = (
        f"Reassigned department from '{previous_dept or 'Unassigned'}' to '{dept.department_name}'.{reason_text}"
        if is_reassignment
        else f"Assigned to department '{dept.department_name}' ({dept.department_code}).{reason_text}"
    )

    db.add(
        ComplaintStatusLog(
            complaint_id=complaint.id,
            event_type=(
                AuditEventType.DEPARTMENT_ASSIGNMENT.value
                if is_reassignment
                else AuditEventType.STATUS_CHANGE.value
            ),
            actor_role=UserRole.MANAGEMENT.value,
            actor_display=f"{manager.full_name} ({manager.staff_id})",
            changed_by_management_id=manager.id,
            from_status=previous_status,
            to_status=complaint.status,
            note=audit_note,
            created_at=now,
        )
    )
    dispatch_complaint_status_notifications(
        db,
        complaint=complaint,
        event_type="department_assigned",
        student_title=f"Department Assigned: {complaint.ticket_code}",
        student_message=f"Assigned to {dept.department_name} for resolution.",
        dedupe_suffix=f"dept{dept.id}_v{complaint.version}",
    )

    _commit_with_concurrency_guard(db)

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code)
    assert refreshed is not None
    return _to_management_detail(db, refreshed)


def start_maintenance_by_management(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    payload: ComplaintStartRequest,
) -> ManagementComplaintDetailOut:
    """Transition ASSIGNED -> IN_PROGRESS."""
    complaint = _load_complaint_by_ref(db, complaint_reference)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    _assert_management_can_access(manager, complaint)
    _check_expected_version(complaint, payload.expected_version)

    if complaint.status != ComplaintStatus.ASSIGNED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only ASSIGNED complaints can transition to IN_PROGRESS.",
        )
    if not complaint.assigned_department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An active responsible department must be assigned before starting work.",
        )

    now = utc_now()
    complaint.status = ComplaintStatus.IN_PROGRESS
    complaint.started_at = now
    complaint.updated_at = now
    db.add(
        ComplaintStatusLog(
            complaint_id=complaint.id,
            event_type=AuditEventType.STATUS_CHANGE.value,
            actor_role=UserRole.MANAGEMENT.value,
            actor_display=f"{manager.full_name} ({manager.staff_id})",
            changed_by_management_id=manager.id,
            from_status=ComplaintStatus.ASSIGNED,
            to_status=ComplaintStatus.IN_PROGRESS,
            note=payload.comment or f"Maintenance work started under {complaint.assigned_department}.",
            created_at=now,
        )
    )
    dispatch_complaint_status_notifications(
        db,
        complaint=complaint,
        event_type="maintenance_started",
        student_title=f"Maintenance Started: {complaint.ticket_code}",
        student_message=f"Work is now in progress under {complaint.assigned_department or 'Management'}.",
        dedupe_suffix=f"cyc{complaint.sla_cycle}_v{complaint.version}",
        settings=get_settings(),
        send_student_email=True,
    )
    _commit_with_concurrency_guard(db)

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code)
    assert refreshed is not None
    return _to_management_detail(db, refreshed)


def add_progress_note_by_management(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    payload: ComplaintProgressNoteCreateRequest,
) -> ManagementComplaintDetailOut:
    """Add either a student-visible progress note or an internal management note."""
    complaint = _load_complaint_by_ref(db, complaint_reference)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    _assert_management_can_access(manager, complaint)
    _check_expected_version(complaint, payload.expected_version)

    now = utc_now()
    complaint.updated_at = now
    db.add(
        ComplaintProgressNote(
            complaint_id=complaint.id,
            author_management_id=manager.id,
            author_display=f"{manager.full_name} ({manager.staff_id})",
            is_internal=payload.is_internal,
            note=payload.note,
            created_at=now,
        )
    )
    if not payload.is_internal:
        dispatch_complaint_status_notifications(
            db,
            complaint=complaint,
            event_type="progress_update",
            student_title=f"Progress Update: {complaint.ticket_code}",
            student_message=f"New progress note posted: {payload.note[:140]}",
            dedupe_suffix=f"v{complaint.version}_{int(now.timestamp())}",
        )
    _commit_with_concurrency_guard(db)

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code)
    assert refreshed is not None
    return _to_management_detail(db, refreshed)


def resolve_complaint_by_management(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    resolution_notes: str,
    expected_version: int | None,
    prepared_files: list[PreparedEvidenceFile],
    settings: Settings,
) -> ManagementComplaintDetailOut:
    """Mark IN_PROGRESS -> RESOLVED with mandatory notes and optional resolution photos."""
    complaint = _load_complaint_by_ref(db, complaint_reference)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    _assert_management_can_access(manager, complaint)
    _check_expected_version(complaint, expected_version)

    if complaint.status != ComplaintStatus.IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only IN_PROGRESS complaints can be marked as RESOLVED.",
        )

    cleaned_notes = "\n".join(line.strip() for line in resolution_notes.strip().splitlines()).strip()
    if len(cleaned_notes) < 5 or len(cleaned_notes) > 2000:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Resolution notes are required (5 to 2000 characters).",
        )

    written_paths = persist_evidence_files(prepared_files, settings.complaint_upload_path)
    try:
        now = utc_now()
        complaint.status = ComplaintStatus.RESOLVED
        complaint.resolution_notes = cleaned_notes
        complaint.resolved_at = now
        complaint.updated_at = now

        for item in prepared_files:
            db.add(
                ComplaintAttachment(
                    complaint_id=complaint.id,
                    stored_filename=item.stored_filename,
                    original_filename=item.original_filename,
                    mime_type=item.mime_type,
                    file_size=item.file_size,
                    evidence_stage=EvidenceStage.RESOLUTION.value,
                    uploader_role=UserRole.MANAGEMENT.value,
                    uploaded_by_management_id=manager.id,
                    created_at=now,
                )
            )

        db.add(
            ComplaintProgressNote(
                complaint_id=complaint.id,
                author_management_id=manager.id,
                author_display=f"{manager.full_name} ({manager.staff_id})",
                is_internal=False,
                note=f"[Resolution Cycle #{complaint.sla_cycle}] {cleaned_notes}",
                created_at=now,
            )
        )
        db.add(
            ComplaintStatusLog(
                complaint_id=complaint.id,
                event_type=AuditEventType.STATUS_CHANGE.value,
                actor_role=UserRole.MANAGEMENT.value,
                actor_display=f"{manager.full_name} ({manager.staff_id})",
                changed_by_management_id=manager.id,
                from_status=ComplaintStatus.IN_PROGRESS,
                to_status=ComplaintStatus.RESOLVED,
                note=cleaned_notes,
                created_at=now,
            )
        )
        dispatch_complaint_status_notifications(
            db,
            complaint=complaint,
            event_type="complaint_resolved",
            student_title=f"Complaint {complaint.ticket_code} Resolved",
            student_message="Management has marked your complaint resolved. Please review and confirm or reopen.",
            dedupe_suffix=f"cyc{complaint.sla_cycle}",
            settings=get_settings(),
            send_student_email=True,
        )
        _commit_with_concurrency_guard(db)
    except Exception:
        db.rollback()
        cleanup_stored_files(written_paths)
        raise

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code)
    assert refreshed is not None
    return _to_management_detail(db, refreshed)


def reject_complaint_by_management(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    payload: ComplaintRejectRequest,
) -> ManagementComplaintDetailOut:
    """Reject a complaint ONLY from UNDER_REVIEW with a mandatory reason."""
    complaint = _load_complaint_by_ref(db, complaint_reference)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    _assert_management_can_access(manager, complaint)
    _check_expected_version(complaint, payload.expected_version)

    if complaint.status != ComplaintStatus.UNDER_REVIEW:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Complaints can only be rejected while in UNDER_REVIEW status.",
        )

    now = utc_now()
    complaint.status = ComplaintStatus.REJECTED
    complaint.rejected_reason = payload.reason
    complaint.closed_at = now
    complaint.updated_at = now
    db.add(
        ComplaintStatusLog(
            complaint_id=complaint.id,
            event_type=AuditEventType.STATUS_CHANGE.value,
            actor_role=UserRole.MANAGEMENT.value,
            actor_display=f"{manager.full_name} ({manager.staff_id})",
            changed_by_management_id=manager.id,
            from_status=ComplaintStatus.UNDER_REVIEW,
            to_status=ComplaintStatus.REJECTED,
            note=f"Rejected by management: {payload.reason}",
            created_at=now,
        )
    )
    dispatch_complaint_status_notifications(
        db,
        complaint=complaint,
        event_type="complaint_rejected",
        student_title=f"Complaint {complaint.ticket_code} Rejected",
        student_message=f"Ticket closed as rejected by Management: {payload.reason[:140]}",
        dedupe_suffix="rejected_v1",
        settings=get_settings(),
        send_student_email=True,
    )
    _commit_with_concurrency_guard(db)

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code)
    assert refreshed is not None
    return _to_management_detail(db, refreshed)


def admin_close_complaint_by_management(
    db: Session,
    *,
    complaint_reference: str,
    manager: ManagementUser,
    payload: ComplaintAdminCloseRequest,
) -> ManagementComplaintDetailOut:
    """Exceptional administrative closure clearly distinguished from student confirmation."""
    complaint = _load_complaint_by_ref(db, complaint_reference)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    _assert_management_can_access(manager, complaint)
    _check_expected_version(complaint, payload.expected_version)

    if complaint.status in {ComplaintStatus.CLOSED, ComplaintStatus.REJECTED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Complaint is already closed or rejected.",
        )

    now = utc_now()
    previous_status = complaint.status
    complaint.status = ComplaintStatus.CLOSED
    complaint.is_admin_closed = True
    complaint.admin_closed_reason = payload.reason
    complaint.closed_at = now
    complaint.updated_at = now
    db.add(
        ComplaintStatusLog(
            complaint_id=complaint.id,
            event_type=AuditEventType.ADMIN_CLOSURE.value,
            actor_role=UserRole.MANAGEMENT.value,
            actor_display=f"{manager.full_name} ({manager.staff_id})",
            changed_by_management_id=manager.id,
            from_status=previous_status,
            to_status=ComplaintStatus.CLOSED,
            note=f"Administrative closure (non-student confirmation): {payload.reason}",
            created_at=now,
        )
    )
    dispatch_complaint_status_notifications(
        db,
        complaint=complaint,
        event_type="complaint_closed",
        student_title=f"Complaint {complaint.ticket_code} Closed",
        student_message="Management completed administrative closure on your ticket.",
        dedupe_suffix="admclose_v1",
    )
    _commit_with_concurrency_guard(db)

    refreshed = _load_complaint_by_ref(db, complaint.ticket_code)
    assert refreshed is not None
    return _to_management_detail(db, refreshed)


def fetch_protected_attachment_content(
    db: Session,
    *,
    complaint_reference: str,
    attachment_id: int,
    caller_role: UserRole,
    caller_student_id: int | None,
    caller_management: ManagementUser | None,
    settings: Settings,
) -> tuple[bytes, str, str]:
    """Authorize and return image evidence bytes for the complaint owner or authorized Management."""
    normalized = _normalize_complaint_ref(complaint_reference)
    complaint = db.scalar(select(Complaint).where(Complaint.ticket_code == normalized))
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found.",
        )

    if caller_role == UserRole.STUDENT and complaint.student_id != caller_student_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found.",
        )
    if caller_role == UserRole.MANAGEMENT and caller_management is not None:
        _assert_management_can_access(caller_management, complaint)

    attachment = db.scalar(
        select(ComplaintAttachment).where(
            ComplaintAttachment.id == attachment_id,
            ComplaintAttachment.complaint_id == complaint.id,
        )
    )
    if attachment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found.",
        )

    raw_bytes = read_stored_evidence_bytes(
        settings.complaint_upload_path,
        attachment.stored_filename,
    )
    return raw_bytes, attachment.mime_type, attachment.original_filename
