"""Persistent in-app notification outbox, deduplication, and optional safe SMTP delivery service."""

from datetime import timedelta
from email.message import EmailMessage
import math
import smtplib

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import ensure_utc
from app.db.base import utc_now
from app.models.complaint import Complaint
from app.models.enums import ComplaintPriority, ComplaintStatus, UserRole
from app.models.platform import EmailDeliveryLog, Notification, PlatformSettings
from app.models.user import ManagementUser, StudentRecord
from app.schemas.platform import (
    EmailDeliveryLogOut,
    EmailLogListResponse,
    NotificationListResponse,
    NotificationMarkReadResponse,
    NotificationOut,
)


def _mask_email(raw_email: str) -> str:
    cleaned = (raw_email or "").strip()
    if "@" not in cleaned:
        return "unverified"
    local, domain = cleaned.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*" * max(1, len(local) - 1)
    else:
        masked_local = local[:2] + "***"
    return f"{masked_local}@{domain}"


def _scrub_smtp_error(err: Exception, settings: Settings) -> str:
    msg = str(err)
    for secret in (settings.SMTP_PASSWORD, settings.SMTP_USERNAME):
        if secret and secret in msg:
            msg = msg.replace(secret, "***")
    return msg[:290]


def _in_app_enabled(db: Session) -> bool:
    row = db.get(PlatformSettings, 1)
    return True if row is None else bool(row.enable_in_app_notifications)


def _email_preference_enabled(db: Session, settings: Settings) -> bool:
    row = db.get(PlatformSettings, 1)
    if row is not None and not row.enable_email_notifications and not settings.SMTP_ENABLED:
        return False
    return bool(settings.SMTP_ENABLED or (row is not None and row.enable_email_notifications))


def _create_notification_row(
    db: Session,
    *,
    recipient_role: UserRole,
    recipient_student_id: int | None,
    recipient_management_id: int | None,
    notification_type: str,
    title: str,
    message: str,
    complaint: Complaint | None,
    event_dedupe_key: str,
) -> Notification | None:
    """Insert a deduplicated notification atomically using savepoint so duplicates never abort transactions."""
    if not _in_app_enabled(db):
        return None
    existing = db.scalar(
        select(Notification.id).where(Notification.event_dedupe_key == event_dedupe_key)
    )
    if existing is not None:
        return None

    notif = Notification(
        recipient_role=recipient_role,
        recipient_student_id=recipient_student_id,
        recipient_management_id=recipient_management_id,
        notification_type=notification_type,
        title=title[:160],
        message=message[:1000],
        complaint_id=complaint.id if complaint else None,
        complaint_reference=complaint.ticket_code if complaint else None,
        is_sensitive_complaint=bool(complaint.is_sensitive) if complaint else False,
        is_read=False,
        event_dedupe_key=event_dedupe_key[:180],
        created_at=utc_now(),
    )
    try:
        with db.begin_nested():
            db.add(notif)
            db.flush()
        return notif
    except IntegrityError:
        return None


def _attempt_smtp_send(
    *,
    recipient_email: str,
    subject: str,
    body_text: str,
    settings: Settings,
) -> tuple[bool, str | None]:
    """Perform bounded TLS/SSL SMTP transmission only when explicitly enabled & configured."""
    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = recipient_email
    msg["Subject"] = subject
    msg.set_content(body_text)

    try:
        if settings.SMTP_USE_SSL:
            with smtplib.SMTP_SSL(
                settings.SMTP_HOST,
                settings.SMTP_PORT,
                timeout=settings.SMTP_TIMEOUT_SECONDS,
            ) as smtp:
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(
                settings.SMTP_HOST,
                settings.SMTP_PORT,
                timeout=settings.SMTP_TIMEOUT_SECONDS,
            ) as smtp:
                smtp.ehlo()
                if settings.SMTP_USE_TLS:
                    smtp.starttls()
                    smtp.ehlo()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                smtp.send_message(msg)
        return True, None
    except Exception as exc:
        return False, _scrub_smtp_error(exc, settings)


def queue_email_notification(
    db: Session,
    *,
    recipient_role: UserRole,
    recipient_student: StudentRecord | None,
    recipient_management: ManagementUser | None,
    event_type: str,
    subject: str,
    portal_path: str,
    complaint: Complaint | None,
    dedupe_key: str,
    settings: Settings,
) -> EmailDeliveryLog | None:
    """Queue safe portal-link email without sensitive complaint details; simulate in dev cleanly."""
    if not _email_preference_enabled(db, settings):
        return None

    raw_email = (
        recipient_student.institutional_email
        if recipient_student
        else (recipient_management.email if recipient_management else None)
    )
    is_demo_target = bool(
        (recipient_student and recipient_student.is_demo_record)
        or (recipient_management and recipient_management.is_demo_record)
    )

    if not raw_email or "@" not in raw_email:
        return None

    existing = db.scalar(
        select(EmailDeliveryLog.id).where(EmailDeliveryLog.dedupe_key == dedupe_key)
    )
    if existing is not None:
        return None

    base = settings.PUBLIC_APP_BASE_URL.rstrip("/")
    safe_link = f"{base}{portal_path}"
    ref_label = complaint.ticket_code if complaint else "Portal Update"
    body_text = (
        f"Campus360 AI Notification ({ref_label})\n\n"
        f"{subject}\n"
        "For privacy and security, full complaint details are never embedded in email. "
        f"Sign in securely at: {safe_link}\n"
    )

    # Real SMTP delivery strictly requires production permission flags + non-demo verified address.
    can_deliver_live = (
        settings.SMTP_ENABLED
        and settings.SMTP_ALLOW_REAL_DELIVERY
        and bool(settings.SMTP_HOST.strip())
        and not (settings.APP_ENV != "production" and is_demo_target)
    )

    now = utc_now()
    if can_deliver_live:
        ok, err_text = _attempt_smtp_send(
            recipient_email=raw_email,
            subject=f"[Campus360 AI] {subject}"[:200],
            body_text=body_text,
            settings=settings,
        )
        mode = "smtp"
        log_status = "sent" if ok else "failed"
        attempts = 1
        next_retry = None if ok else now + timedelta(minutes=5)
        sent_ts = now if ok else None
        last_err = None if ok else err_text
    else:
        mode = "simulated_dev"
        log_status = "simulated"
        attempts = 1
        next_retry = None
        sent_ts = now
        last_err = (
            "Development simulation mode: message logged locally; no external email delivered."
        )

    entry = EmailDeliveryLog(
        recipient_role=recipient_role,
        recipient_student_id=recipient_student.id if recipient_student else None,
        recipient_management_id=recipient_management.id if recipient_management else None,
        recipient_email_masked=_mask_email(raw_email),
        event_type=event_type[:64],
        subject=subject[:200],
        body_preview=body_text[:1000],
        complaint_reference=complaint.ticket_code if complaint else None,
        delivery_mode=mode,
        status=log_status,
        attempts=attempts,
        max_attempts=3,
        next_retry_at=next_retry,
        last_error=last_err,
        dedupe_key=dedupe_key[:180],
        sent_at=sent_ts,
        created_at=now,
    )
    try:
        with db.begin_nested():
            db.add(entry)
            db.flush()
        return entry
    except IntegrityError:
        return None


def _active_authorized_managers(db: Session, *, is_sensitive: bool) -> list[ManagementUser]:
    stmt = select(ManagementUser).where(ManagementUser.is_active.is_(True))
    if is_sensitive:
        stmt = stmt.where(ManagementUser.can_handle_sensitive.is_(True))
    return list(db.scalars(stmt).all())


def _safe_facility_label(complaint: Complaint) -> str:
    return f"{complaint.facility_name_snapshot} ({complaint.block_name_snapshot})"


def notify_student_event(
    db: Session,
    *,
    complaint: Complaint,
    student: StudentRecord,
    event_type: str,
    title: str,
    message: str,
    dedupe_suffix: str,
    settings: Settings | None = None,
    send_email: bool = False,
) -> None:
    """Create persistent student notification and optional safe portal-link email."""
    dedupe = f"stu:{student.id}:{complaint.id}:{event_type}:{dedupe_suffix}"
    _create_notification_row(
        db,
        recipient_role=UserRole.STUDENT,
        recipient_student_id=student.id,
        recipient_management_id=None,
        notification_type=event_type,
        title=title,
        message=message,
        complaint=complaint,
        event_dedupe_key=dedupe,
    )
    if send_email and settings is not None:
        queue_email_notification(
            db,
            recipient_role=UserRole.STUDENT,
            recipient_student=student,
            recipient_management=None,
            event_type=event_type,
            subject=title,
            portal_path=f"/student/complaints/{complaint.ticket_code}",
            complaint=complaint,
            dedupe_key=f"email:{dedupe}",
            settings=settings,
        )


def notify_management_event(
    db: Session,
    *,
    complaint: Complaint,
    event_type: str,
    title: str,
    message: str,
    dedupe_suffix: str,
    settings: Settings | None = None,
    send_email: bool = False,
) -> int:
    """Dispatch persistent deduplicated notification to authorized active management accounts."""
    safe_msg = (
        f"Restricted safety complaint {complaint.ticket_code} requires cleared Management review."
        if complaint.is_sensitive
        else message
    )
    managers = _active_authorized_managers(db, is_sensitive=complaint.is_sensitive)
    created_count = 0
    for mgr in managers:
        dedupe = f"mgr:{mgr.id}:{complaint.id}:{event_type}:{dedupe_suffix}"
        created = _create_notification_row(
            db,
            recipient_role=UserRole.MANAGEMENT,
            recipient_student_id=None,
            recipient_management_id=mgr.id,
            notification_type=event_type,
            title=title,
            message=safe_msg,
            complaint=complaint,
            event_dedupe_key=dedupe,
        )
        if created is not None:
            created_count += 1
        if send_email and settings is not None:
            queue_email_notification(
                db,
                recipient_role=UserRole.MANAGEMENT,
                recipient_student=None,
                recipient_management=mgr,
                event_type=event_type,
                subject=title,
                portal_path=f"/management/complaints/{complaint.ticket_code}",
                complaint=complaint,
                dedupe_key=f"email:{dedupe}",
                settings=settings,
            )
    return created_count


def dispatch_complaint_submitted_notifications(
    db: Session,
    *,
    complaint: Complaint,
    student: StudentRecord,
    settings: Settings,
) -> None:
    """Emit student submission confirmation and management new/critical safety alerts."""
    notify_student_event(
        db,
        complaint=complaint,
        student=student,
        event_type="complaint_submitted",
        title=f"Complaint {complaint.ticket_code} Submitted",
        message=f"Registered for {_safe_facility_label(complaint)} and queued for Management review.",
        dedupe_suffix="v1",
        settings=settings,
        send_email=True,
    )

    notify_management_event(
        db,
        complaint=complaint,
        event_type="new_complaint",
        title=f"New Complaint {complaint.ticket_code}",
        message=f"New {complaint.category} ticket at {_safe_facility_label(complaint)}.",
        dedupe_suffix="v1",
    )

    if complaint.requires_immediate_attention or complaint.priority == ComplaintPriority.CRITICAL:
        notify_management_event(
            db,
            complaint=complaint,
            event_type="critical_safety_alert",
            title=f"Urgent Safety/Critical Alert: {complaint.ticket_code}",
            message=(
                f"Immediate safety review required for {_safe_facility_label(complaint)} "
                f"(Priority: {complaint.priority.value.upper()})."
            ),
            dedupe_suffix="v1",
            settings=settings,
            send_email=True,
        )


def dispatch_complaint_status_notifications(
    db: Session,
    *,
    complaint: Complaint,
    event_type: str,
    student_title: str,
    student_message: str,
    dedupe_suffix: str,
    settings: Settings | None = None,
    send_student_email: bool = False,
) -> None:
    student = complaint.student or db.get(StudentRecord, complaint.student_id)
    if student is None:
        return
    notify_student_event(
        db,
        complaint=complaint,
        student=student,
        event_type=event_type,
        title=student_title,
        message=student_message,
        dedupe_suffix=dedupe_suffix,
        settings=settings,
        send_email=send_student_email,
    )


def evaluate_sla_deadline_notifications(
    db: Session,
    *,
    settings: Settings,
) -> dict[str, int]:
    """Scan open SLA-tracked complaints for approaching deadlines & overdue alerts (idempotent)."""
    now = utc_now()
    p_settings = db.get(PlatformSettings, 1)
    warning_hours = p_settings.sla_warning_hours_before if p_settings else 2
    warning_delta = timedelta(hours=warning_hours)

    open_rows = list(
        db.scalars(
            select(Complaint).where(
                Complaint.due_at.is_not(None),
                Complaint.status.not_in(
                    [ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED, ComplaintStatus.REJECTED]
                ),
            )
        ).all()
    )

    approaching_created = 0
    overdue_created = 0
    for c in open_rows:
        due = ensure_utc(c.due_at)
        if due is None:
            continue
        if due <= now:
            overdue_created += notify_management_event(
                db,
                complaint=c,
                event_type="sla_overdue",
                title=f"SLA Overdue: {c.ticket_code}",
                message=f"Ticket at {_safe_facility_label(c)} exceeded its SLA deadline.",
                dedupe_suffix=f"cyc{c.sla_cycle}",
                settings=settings,
                send_email=True,
            )
        elif (due - now) <= warning_delta:
            approaching_created += notify_management_event(
                db,
                complaint=c,
                event_type="sla_approaching",
                title=f"SLA Approaching ({warning_hours}h window): {c.ticket_code}",
                message=f"Ticket at {_safe_facility_label(c)} is nearing its resolution deadline.",
                dedupe_suffix=f"cyc{c.sla_cycle}",
            )

    db.commit()
    return {
        "sla_approaching_created": approaching_created,
        "sla_overdue_created": overdue_created,
    }


def retry_pending_email_outbox(
    db: Session,
    *,
    settings: Settings,
    limit: int = 50,
) -> dict[str, int]:
    """Bounded retry worker for failed SMTP deliveries without blocking Uvicorn HTTP requests."""
    if not (
        settings.SMTP_ENABLED
        and settings.SMTP_ALLOW_REAL_DELIVERY
        and settings.SMTP_HOST.strip()
    ):
        return {"checked": 0, "sent": 0, "failed": 0}

    now = utc_now()
    rows = list(
        db.scalars(
            select(EmailDeliveryLog)
            .where(
                EmailDeliveryLog.status == "failed",
                EmailDeliveryLog.attempts < EmailDeliveryLog.max_attempts,
                or_(
                    EmailDeliveryLog.next_retry_at.is_(None),
                    EmailDeliveryLog.next_retry_at <= now,
                ),
            )
            .order_by(EmailDeliveryLog.created_at.asc())
            .limit(limit)
        ).all()
    )

    sent_cnt = 0
    failed_cnt = 0
    for row in rows:
        target_email: str | None = None
        if row.recipient_role == UserRole.STUDENT and row.recipient_student_id:
            stu = db.get(StudentRecord, row.recipient_student_id)
            if stu and not (settings.APP_ENV != "production" and stu.is_demo_record):
                target_email = stu.institutional_email
        elif row.recipient_role == UserRole.MANAGEMENT and row.recipient_management_id:
            mgr = db.get(ManagementUser, row.recipient_management_id)
            if mgr and not (settings.APP_ENV != "production" and mgr.is_demo_record):
                target_email = mgr.email

        row.attempts += 1
        if not target_email:
            row.status = "skipped"
            row.last_error = "Verified recipient email address unavailable for retry."
            continue

        ok, err_msg = _attempt_smtp_send(
            recipient_email=target_email,
            subject=f"[Campus360 AI] {row.subject}"[:200],
            body_text=row.body_preview,
            settings=settings,
        )
        if ok:
            row.status = "sent"
            row.sent_at = now
            row.next_retry_at = None
            row.last_error = None
            sent_cnt += 1
        else:
            row.status = "failed"
            row.last_error = err_msg
            row.next_retry_at = now + timedelta(minutes=15 * row.attempts)
            failed_cnt += 1

    db.commit()
    return {"checked": len(rows), "sent": sent_cnt, "failed": failed_cnt}


def _to_notification_out(item: Notification) -> NotificationOut:
    return NotificationOut(
        id=item.id,
        notification_type=item.notification_type,
        title=item.title,
        message=item.message,
        complaint_reference=item.complaint_reference,
        is_sensitive_complaint=item.is_sensitive_complaint,
        is_read=item.is_read,
        read_at=ensure_utc(item.read_at),
        created_at=ensure_utc(item.created_at) or utc_now(),
    )


def list_notifications_for_student(
    db: Session,
    *,
    student_id: int,
    unread_only: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> NotificationListResponse:
    base_filter = [
        Notification.recipient_role == UserRole.STUDENT,
        Notification.recipient_student_id == student_id,
    ]
    unread_count = int(
        db.scalar(
            select(func.count(Notification.id)).where(
                *base_filter, Notification.is_read.is_(False)
            )
        )
        or 0
    )

    filters = list(base_filter)
    if unread_only is True:
        filters.append(Notification.is_read.is_(False))
    elif unread_only is False:
        filters.append(Notification.is_read.is_(True))

    total = int(db.scalar(select(func.count(Notification.id)).where(*filters)) or 0)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = min(page, total_pages)
    rows = list(
        db.scalars(
            select(Notification)
            .where(*filters)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .offset((safe_page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return NotificationListResponse(
        unread_count=unread_count,
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        items=[_to_notification_out(r) for r in rows],
    )


def mark_student_notification_read(
    db: Session,
    *,
    student_id: int,
    notification_id: int | None,
) -> NotificationMarkReadResponse:
    now = utc_now()
    if notification_id is not None:
        owned = db.scalar(
            select(Notification.id).where(
                Notification.id == notification_id,
                Notification.recipient_role == UserRole.STUDENT,
                Notification.recipient_student_id == student_id,
            )
        )
        if owned is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found.",
            )
    stmt = (
        update(Notification)
        .where(
            Notification.recipient_role == UserRole.STUDENT,
            Notification.recipient_student_id == student_id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True, read_at=now)
    )
    if notification_id is not None:
        stmt = stmt.where(Notification.id == notification_id)
    res = db.execute(stmt)
    db.commit()
    unread = int(
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.recipient_role == UserRole.STUDENT,
                Notification.recipient_student_id == student_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )
    return NotificationMarkReadResponse(updated_count=int(res.rowcount or 0), unread_count=unread)


def list_notifications_for_management(
    db: Session,
    *,
    manager: ManagementUser,
    unread_only: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> NotificationListResponse:
    base_filter = [
        Notification.recipient_role == UserRole.MANAGEMENT,
        Notification.recipient_management_id == manager.id,
    ]
    if not manager.can_handle_sensitive:
        base_filter.append(Notification.is_sensitive_complaint.is_(False))

    unread_count = int(
        db.scalar(
            select(func.count(Notification.id)).where(
                *base_filter, Notification.is_read.is_(False)
            )
        )
        or 0
    )

    filters = list(base_filter)
    if unread_only is True:
        filters.append(Notification.is_read.is_(False))
    elif unread_only is False:
        filters.append(Notification.is_read.is_(True))

    total = int(db.scalar(select(func.count(Notification.id)).where(*filters)) or 0)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = min(page, total_pages)
    rows = list(
        db.scalars(
            select(Notification)
            .where(*filters)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .offset((safe_page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return NotificationListResponse(
        unread_count=unread_count,
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        items=[_to_notification_out(r) for r in rows],
    )


def mark_management_notification_read(
    db: Session,
    *,
    manager: ManagementUser,
    notification_id: int | None,
) -> NotificationMarkReadResponse:
    now = utc_now()
    if notification_id is not None:
        check_filters = [
            Notification.id == notification_id,
            Notification.recipient_role == UserRole.MANAGEMENT,
            Notification.recipient_management_id == manager.id,
        ]
        if not manager.can_handle_sensitive:
            check_filters.append(Notification.is_sensitive_complaint.is_(False))
        owned = db.scalar(select(Notification.id).where(*check_filters))
        if owned is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found.",
            )
    filters = [
        Notification.recipient_role == UserRole.MANAGEMENT,
        Notification.recipient_management_id == manager.id,
        Notification.is_read.is_(False),
    ]
    if not manager.can_handle_sensitive:
        filters.append(Notification.is_sensitive_complaint.is_(False))
    if notification_id is not None:
        filters.append(Notification.id == notification_id)

    res = db.execute(update(Notification).where(*filters).values(is_read=True, read_at=now))
    db.commit()

    unread_filters = [
        Notification.recipient_role == UserRole.MANAGEMENT,
        Notification.recipient_management_id == manager.id,
        Notification.is_read.is_(False),
    ]
    if not manager.can_handle_sensitive:
        unread_filters.append(Notification.is_sensitive_complaint.is_(False))
    unread = int(db.scalar(select(func.count(Notification.id)).where(*unread_filters)) or 0)
    return NotificationMarkReadResponse(updated_count=int(res.rowcount or 0), unread_count=unread)


def list_email_delivery_logs(
    db: Session,
    *,
    settings: Settings,
    limit: int = 40,
) -> EmailLogListResponse:
    total = int(db.scalar(select(func.count(EmailDeliveryLog.id))) or 0)
    rows = list(
        db.scalars(
            select(EmailDeliveryLog)
            .order_by(EmailDeliveryLog.created_at.desc(), EmailDeliveryLog.id.desc())
            .limit(limit)
        ).all()
    )
    mode = (
        "smtp_live"
        if (settings.SMTP_ENABLED and settings.SMTP_ALLOW_REAL_DELIVERY and settings.SMTP_HOST.strip())
        else "simulated_dev"
    )
    return EmailLogListResponse(
        smtp_enabled=settings.SMTP_ENABLED,
        smtp_delivery_mode=mode,
        total=total,
        items=[
            EmailDeliveryLogOut(
                id=r.id,
                recipient_role=r.recipient_role.value,
                recipient_email_masked=r.recipient_email_masked,
                event_type=r.event_type,
                subject=r.subject,
                body_preview=r.body_preview,
                complaint_reference=r.complaint_reference,
                delivery_mode=r.delivery_mode,
                status=r.status,
                attempts=r.attempts,
                last_error=r.last_error,
                sent_at=ensure_utc(r.sent_at),
                created_at=ensure_utc(r.created_at) or utc_now(),
            )
            for r in rows
        ],
    )
