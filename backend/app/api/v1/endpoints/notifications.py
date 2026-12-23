"""Authenticated in-app notification endpoints for Student & Management portals plus email delivery log."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import (
    Settings,
    get_db,
    get_settings,
    require_management,
    require_management_csrf,
    require_student,
    require_student_csrf,
)
from app.models.user import ManagementUser, StudentRecord
from app.schemas.platform import (
    EmailLogListResponse,
    NotificationListResponse,
    NotificationMarkReadResponse,
)
from app.services.notification_service import (
    evaluate_sla_deadline_notifications,
    list_email_delivery_logs,
    list_notifications_for_management,
    list_notifications_for_student,
    mark_management_notification_read,
    mark_student_notification_read,
    retry_pending_email_outbox,
)

router = APIRouter(tags=["notifications"])


@router.get(
    "/student/notifications",
    response_model=NotificationListResponse,
    summary="Fetch paginated in-app notifications scoped strictly to authenticated student",
)
def read_student_notifications(
    unread_only: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
    student: StudentRecord = Depends(require_student),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    return list_notifications_for_student(
        db,
        student_id=student.id,
        unread_only=unread_only,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/student/notifications/{notification_id}/read",
    response_model=NotificationMarkReadResponse,
    summary="Mark one student notification as read",
)
def mark_one_student_notification_read(
    notification_id: int,
    student: StudentRecord = Depends(require_student_csrf),
    db: Session = Depends(get_db),
) -> NotificationMarkReadResponse:
    return mark_student_notification_read(
        db, student_id=student.id, notification_id=notification_id
    )


@router.post(
    "/student/notifications/read-all",
    response_model=NotificationMarkReadResponse,
    summary="Mark all student notifications as read",
)
def mark_all_student_notifications_read(
    student: StudentRecord = Depends(require_student_csrf),
    db: Session = Depends(get_db),
) -> NotificationMarkReadResponse:
    return mark_student_notification_read(db, student_id=student.id, notification_id=None)


@router.get(
    "/management/notifications",
    response_model=NotificationListResponse,
    summary="Fetch paginated notifications scoped to management user and sensitive-case clearance",
)
def read_management_notifications(
    unread_only: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
    manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    return list_notifications_for_management(
        db,
        manager=manager,
        unread_only=unread_only,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/management/notifications/{notification_id}/read",
    response_model=NotificationMarkReadResponse,
    summary="Mark one management notification as read",
)
def mark_one_management_notification_read(
    notification_id: int,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> NotificationMarkReadResponse:
    return mark_management_notification_read(
        db, manager=manager, notification_id=notification_id
    )


@router.post(
    "/management/notifications/read-all",
    response_model=NotificationMarkReadResponse,
    summary="Mark all visible management notifications as read",
)
def mark_all_management_notifications_read(
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> NotificationMarkReadResponse:
    return mark_management_notification_read(db, manager=manager, notification_id=None)


@router.get(
    "/management/notifications/email-logs",
    response_model=EmailLogListResponse,
    summary="Inspect optional SMTP delivery outbox and development simulation logs",
)
def read_email_outbox_logs(
    _manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EmailLogListResponse:
    return list_email_delivery_logs(db, settings=settings)


@router.post(
    "/management/notifications/process",
    summary="Run bounded SLA deadline warning scan and retry pending email outbox entries",
)
def process_notifications_and_emails(
    _manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, int]:
    sla_res = evaluate_sla_deadline_notifications(db, settings=settings)
    email_res = retry_pending_email_outbox(db, settings=settings)
    return {**sla_res, **email_res}
