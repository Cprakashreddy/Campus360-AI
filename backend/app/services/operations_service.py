"""Services for Departments, rule-based routing, SLA policies, and deterministic escalations."""

from datetime import datetime, timedelta
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.security import ensure_utc
from app.db.base import utc_now
from app.models.complaint import Complaint, ComplaintStatusLog
from app.models.enums import (
    AuditEventType,
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
    UserRole,
)
from app.models.operations import (
    CategoryDepartmentMapping,
    ComplaintEscalation,
    Department,
    SLAPolicy,
)
from app.models.user import ManagementUser
from app.schemas.complaint import PRIORITY_LABELS, DepartmentRecommendationOut
from app.schemas.operations import (
    CategoryMappingOut,
    CategoryMappingUpdateRequest,
    DepartmentCreateRequest,
    DepartmentListResponse,
    DepartmentOut,
    DepartmentUpdateRequest,
    EscalationCheckResultOut,
    SLAPolicyOut,
    SLAPolicyUpdateRequest,
)


def _to_department_out(
    dept: Department,
    *,
    assigned_total: int,
    active_open: int,
) -> DepartmentOut:
    return DepartmentOut(
        id=dept.id,
        department_name=dept.department_name,
        department_code=dept.department_code,
        description=dept.description,
        contact_name=dept.contact_name,
        contact_email=dept.contact_email,
        is_active=dept.is_active,
        assigned_complaints_count=assigned_total,
        active_complaints_count=active_open,
        created_at=ensure_utc(dept.created_at) or utc_now(),
        updated_at=ensure_utc(dept.updated_at) or utc_now(),
    )


def _to_mapping_out(mapping: CategoryDepartmentMapping) -> CategoryMappingOut:
    dept = mapping.department
    return CategoryMappingOut(
        id=mapping.id,
        category=mapping.category,
        department_id=mapping.department_id,
        department_name=dept.department_name,
        department_code=dept.department_code,
        department_is_active=dept.is_active,
        rule_notes=mapping.rule_notes,
        is_active=mapping.is_active,
        updated_at=ensure_utc(mapping.updated_at) or utc_now(),
    )


def _to_sla_out(policy: SLAPolicy) -> SLAPolicyOut:
    return SLAPolicyOut(
        id=policy.id,
        priority=policy.priority,
        priority_label=PRIORITY_LABELS.get(policy.priority, policy.priority.value.title()),
        target_hours=policy.target_hours,
        escalation_step_hours=policy.escalation_step_hours,
        is_active=policy.is_active,
        notes=policy.notes,
        updated_at=ensure_utc(policy.updated_at) or utc_now(),
    )


def list_departments(
    db: Session,
    *,
    search: str | None = None,
    status_filter: Literal["all", "active", "inactive"] = "all",
) -> DepartmentListResponse:
    stmt = select(Department)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Department.department_name.ilike(term),
                Department.department_code.ilike(term),
                Department.contact_name.ilike(term),
            )
        )
    if status_filter == "active":
        stmt = stmt.where(Department.is_active.is_(True))
    elif status_filter == "inactive":
        stmt = stmt.where(Department.is_active.is_(False))

    departments = list(db.scalars(stmt.order_by(Department.department_name.asc())).all())

    # Count non-sensitive complaints grouped by assigned_department_id so sensitive cases remain isolated.
    total_rows = db.execute(
        select(Complaint.assigned_department_id, func.count(Complaint.id))
        .where(
            Complaint.assigned_department_id.is_not(None),
            Complaint.is_sensitive.is_(False),
        )
        .group_by(Complaint.assigned_department_id)
    ).all()
    open_rows = db.execute(
        select(Complaint.assigned_department_id, func.count(Complaint.id))
        .where(
            Complaint.assigned_department_id.is_not(None),
            Complaint.is_sensitive.is_(False),
            Complaint.status.not_in(
                [ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED, ComplaintStatus.REJECTED]
            ),
        )
        .group_by(Complaint.assigned_department_id)
    ).all()

    total_map = {int(did): int(cnt) for did, cnt in total_rows if did is not None}
    open_map = {int(did): int(cnt) for did, cnt in open_rows if did is not None}

    mappings = list(
        db.scalars(
            select(CategoryDepartmentMapping)
            .options(selectinload(CategoryDepartmentMapping.department))
            .order_by(CategoryDepartmentMapping.category.asc())
        ).all()
    )

    items = [
        _to_department_out(
            dept,
            assigned_total=total_map.get(dept.id, 0),
            active_open=open_map.get(dept.id, 0),
        )
        for dept in departments
    ]

    return DepartmentListResponse(
        items=items,
        total=len(items),
        mappings=[_to_mapping_out(m) for m in mappings],
    )


def _check_department_duplicates(
    db: Session,
    *,
    name: str | None,
    code: str | None,
    exclude_id: int | None = None,
) -> None:
    if name is not None:
        stmt = select(Department).where(
            func.lower(Department.department_name) == name.lower()
        )
        if exclude_id is not None:
            stmt = stmt.where(Department.id != exclude_id)
        if db.scalar(stmt) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A department named '{name}' already exists.",
            )
    if code is not None:
        stmt = select(Department).where(
            func.upper(Department.department_code) == code.upper()
        )
        if exclude_id is not None:
            stmt = stmt.where(Department.id != exclude_id)
        if db.scalar(stmt) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Department code '{code}' already exists.",
            )


def create_department(db: Session, payload: DepartmentCreateRequest) -> DepartmentOut:
    _check_department_duplicates(
        db,
        name=payload.department_name,
        code=payload.department_code,
    )
    dept = Department(
        department_name=payload.department_name,
        department_code=payload.department_code,
        description=payload.description,
        contact_name=payload.contact_name,
        contact_email=payload.contact_email,
        is_active=payload.is_active,
    )
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return _to_department_out(dept, assigned_total=0, active_open=0)


def update_department(
    db: Session,
    *,
    department_id: int,
    payload: DepartmentUpdateRequest,
) -> DepartmentOut:
    dept = db.get(Department, department_id)
    if dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )

    _check_department_duplicates(
        db,
        name=payload.department_name,
        code=payload.department_code,
        exclude_id=department_id,
    )

    if payload.department_name is not None:
        dept.department_name = payload.department_name
    if payload.department_code is not None:
        dept.department_code = payload.department_code
    if payload.description is not None:
        dept.description = payload.description
    if payload.contact_name is not None:
        dept.contact_name = payload.contact_name
    if payload.contact_email is not None:
        dept.contact_email = payload.contact_email
    if payload.is_active is not None:
        dept.is_active = payload.is_active

    db.commit()
    db.refresh(dept)

    assigned_total = int(
        db.scalar(
            select(func.count(Complaint.id)).where(
                Complaint.assigned_department_id == dept.id,
                Complaint.is_sensitive.is_(False),
            )
        )
        or 0
    )
    active_open = int(
        db.scalar(
            select(func.count(Complaint.id)).where(
                Complaint.assigned_department_id == dept.id,
                Complaint.is_sensitive.is_(False),
                Complaint.status.not_in(
                    [ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED, ComplaintStatus.REJECTED]
                ),
            )
        )
        or 0
    )
    return _to_department_out(dept, assigned_total=assigned_total, active_open=active_open)


def set_department_status(
    db: Session,
    *,
    department_id: int,
    is_active: bool,
) -> DepartmentOut:
    dept = db.get(Department, department_id)
    if dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )
    dept.is_active = is_active
    db.commit()
    db.refresh(dept)

    assigned_total = int(
        db.scalar(
            select(func.count(Complaint.id)).where(
                Complaint.assigned_department_id == dept.id,
                Complaint.is_sensitive.is_(False),
            )
        )
        or 0
    )
    active_open = int(
        db.scalar(
            select(func.count(Complaint.id)).where(
                Complaint.assigned_department_id == dept.id,
                Complaint.is_sensitive.is_(False),
                Complaint.status.not_in(
                    [ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED, ComplaintStatus.REJECTED]
                ),
            )
        )
        or 0
    )
    return _to_department_out(dept, assigned_total=assigned_total, active_open=active_open)


def update_category_mapping(
    db: Session,
    *,
    category: str,
    payload: CategoryMappingUpdateRequest,
) -> CategoryMappingOut:
    dept = db.get(Department, payload.department_id)
    if dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target department not found.",
        )

    mapping = db.scalar(
        select(CategoryDepartmentMapping).where(
            CategoryDepartmentMapping.category == category
        )
    )
    if mapping is None:
        mapping = CategoryDepartmentMapping(
            category=category,
            department_id=dept.id,
            rule_notes=payload.rule_notes,
            is_active=payload.is_active,
        )
        db.add(mapping)
    else:
        mapping.department_id = dept.id
        mapping.rule_notes = payload.rule_notes
        mapping.is_active = payload.is_active

    db.commit()
    refreshed = db.scalar(
        select(CategoryDepartmentMapping)
        .options(selectinload(CategoryDepartmentMapping.department))
        .where(CategoryDepartmentMapping.id == mapping.id)
    )
    assert refreshed is not None
    return _to_mapping_out(refreshed)


def recommend_department_for_complaint(
    db: Session,
    complaint: Complaint,
) -> DepartmentRecommendationOut:
    """Compute deterministic, rule-based routing guidance (explicitly non-AI)."""
    if complaint.is_sensitive or complaint.category == ComplaintCategory.SAFETY_AND_SECURITY.value:
        safety_dept = db.scalar(
            select(Department).where(
                or_(
                    Department.department_code == "DEPT-SAFETY",
                    func.lower(Department.department_name) == "safety and security",
                )
            )
        )
        return DepartmentRecommendationOut(
            department_id=safety_dept.id if safety_dept else None,
            department_name=(
                safety_dept.department_name
                if safety_dept
                else "Authorized Safety Officers"
            ),
            department_code=safety_dept.department_code if safety_dept else "DEPT-SAFETY",
            department_is_active=bool(safety_dept.is_active) if safety_dept else True,
            source="rule_sensitive_safety",
            is_ai_generated=False,
            explanation=(
                "Rule-based safety policy (not AI-generated): Safety/sensitive reports "
                "must be handled exclusively by Authorized Safety Officers / sensitive-cleared "
                "Management and never routed to ordinary facility teams."
            ),
        )

    facility_default_dept: Department | None = None
    facility_hint_label = (
        complaint.facility.default_department.strip()
        if complaint.facility and complaint.facility.default_department
        else ""
    )
    if facility_hint_label:
        facility_default_dept = db.scalar(
            select(Department).where(
                Department.is_active.is_(True),
                or_(
                    func.lower(Department.department_name) == facility_hint_label.lower(),
                    func.upper(Department.department_code) == facility_hint_label.upper(),
                ),
            )
        )

    if (
        complaint.category == ComplaintCategory.OTHER.value
        and facility_default_dept is not None
    ):
        return DepartmentRecommendationOut(
            department_id=facility_default_dept.id,
            department_name=facility_default_dept.department_name,
            department_code=facility_default_dept.department_code,
            department_is_active=facility_default_dept.is_active,
            source="rule_facility_default",
            is_ai_generated=False,
            explanation=(
                f"Rule-based recommendation (not AI-generated): matched registered "
                f"facility default department '{facility_hint_label}'."
            ),
        )

    mapping = db.scalar(
        select(CategoryDepartmentMapping)
        .options(selectinload(CategoryDepartmentMapping.department))
        .where(
            CategoryDepartmentMapping.category == complaint.category,
            CategoryDepartmentMapping.is_active.is_(True),
        )
    )
    if mapping is not None and mapping.department is not None:
        dept = mapping.department
        hint_suffix = (
            f" Facility registry also notes '{facility_hint_label}'."
            if facility_hint_label
            else ""
        )
        return DepartmentRecommendationOut(
            department_id=dept.id,
            department_name=dept.department_name,
            department_code=dept.department_code,
            department_is_active=dept.is_active,
            source="rule_category_mapping",
            is_ai_generated=False,
            explanation=(
                f"Rule-based category mapping (not AI-generated): '{complaint.category}' "
                f"maps to '{dept.department_name}'.{hint_suffix}"
            ),
        )

    if facility_default_dept is not None:
        return DepartmentRecommendationOut(
            department_id=facility_default_dept.id,
            department_name=facility_default_dept.department_name,
            department_code=facility_default_dept.department_code,
            department_is_active=facility_default_dept.is_active,
            source="rule_facility_default",
            is_ai_generated=False,
            explanation=(
                f"Rule-based recommendation (not AI-generated): facility default "
                f"department '{facility_default_dept.department_name}'."
            ),
        )

    general_dept = db.scalar(
        select(Department).where(Department.department_code == "DEPT-GEN")
    )
    return DepartmentRecommendationOut(
        department_id=general_dept.id if general_dept else None,
        department_name=(
            general_dept.department_name if general_dept else "General Administration"
        ),
        department_code=general_dept.department_code if general_dept else "DEPT-GEN",
        department_is_active=bool(general_dept.is_active) if general_dept else True,
        source="rule_category_mapping",
        is_ai_generated=False,
        explanation=(
            "Rule-based fallback mapping (not AI-generated): routed to General Administration for manual triage."
        ),
    )


def list_sla_policies(db: Session) -> list[SLAPolicyOut]:
    policies = list(db.scalars(select(SLAPolicy)).all())
    order = {
        ComplaintPriority.CRITICAL: 0,
        ComplaintPriority.HIGH: 1,
        ComplaintPriority.MEDIUM: 2,
        ComplaintPriority.LOW: 3,
    }
    policies.sort(key=lambda item: order.get(item.priority, 99))
    return [_to_sla_out(p) for p in policies]


def update_sla_policy(
    db: Session,
    *,
    priority: ComplaintPriority,
    payload: SLAPolicyUpdateRequest,
) -> SLAPolicyOut:
    policy = db.scalar(select(SLAPolicy).where(SLAPolicy.priority == priority))
    if policy is None:
        policy = SLAPolicy(
            priority=priority,
            target_hours=payload.target_hours,
            escalation_step_hours=payload.escalation_step_hours,
            is_active=payload.is_active,
            notes=payload.notes,
        )
        db.add(policy)
    else:
        policy.target_hours = payload.target_hours
        policy.escalation_step_hours = payload.escalation_step_hours
        policy.is_active = payload.is_active
        if payload.notes is not None:
            policy.notes = payload.notes

    db.commit()
    db.refresh(policy)
    return _to_sla_out(policy)


def compute_due_at_for_priority(
    db: Session,
    priority: ComplaintPriority,
    base_time: datetime,
) -> tuple[datetime | None, SLAPolicy | None]:
    policy = db.scalar(
        select(SLAPolicy).where(
            SLAPolicy.priority == priority,
            SLAPolicy.is_active.is_(True),
        )
    )
    if policy is None:
        return None, None
    return base_time + timedelta(hours=policy.target_hours), policy


def is_complaint_overdue(complaint: Complaint, now: datetime | None = None) -> bool:
    if complaint.status in {
        ComplaintStatus.RESOLVED,
        ComplaintStatus.CLOSED,
        ComplaintStatus.REJECTED,
    }:
        return False
    due = ensure_utc(complaint.due_at)
    if due is None:
        return False
    ref_now = now or utc_now()
    return ref_now > due


def compute_target_escalation_level(
    complaint: Complaint,
    *,
    step_hours: int,
    now: datetime,
) -> tuple[int, str | None]:
    if complaint.status in {
        ComplaintStatus.RESOLVED,
        ComplaintStatus.CLOSED,
        ComplaintStatus.REJECTED,
    }:
        return complaint.escalation_level, None

    due = ensure_utc(complaint.due_at)
    if due is None or now <= due:
        return 0, None

    overdue_hours = (now - due).total_seconds() / 3600.0
    safe_step = max(1, step_hours)

    if overdue_hours >= safe_step * 2 or (
        complaint.priority == ComplaintPriority.CRITICAL and overdue_hours > 0
    ):
        return (
            3,
            f"Level 3 urgent escalation: SLA deadline exceeded by {overdue_hours:.1f}h "
            f"(priority={complaint.priority.value}). Immediate management attention required.",
        )
    if overdue_hours >= safe_step:
        return (
            2,
            f"Level 2 escalation: unresolved {overdue_hours:.1f}h past SLA deadline "
            f"(interval >= {safe_step}h).",
        )
    return (
        1,
        f"Level 1 escalation: SLA deadline exceeded by {overdue_hours:.1f}h.",
    )


def run_escalation_check(
    db: Session,
    *,
    trigger_source: str,
    triggered_by_management: ManagementUser | None = None,
) -> EscalationCheckResultOut:
    """Idempotently evaluate overdue open complaints and record escalation levels."""
    now = utc_now()
    policies = {p.priority: p for p in db.scalars(select(SLAPolicy)).all()}

    eligible = list(
        db.scalars(
            select(Complaint).where(
                Complaint.due_at.is_not(None),
                Complaint.status.not_in(
                    [
                        ComplaintStatus.RESOLVED,
                        ComplaintStatus.CLOSED,
                        ComplaintStatus.REJECTED,
                    ]
                ),
            )
        ).all()
    )

    newly_escalated = 0
    lvl1 = 0
    lvl2 = 0
    lvl3 = 0

    for complaint in eligible:
        policy = policies.get(complaint.priority)
        step_hours = policy.escalation_step_hours if policy else 12
        target_level, reason = compute_target_escalation_level(
            complaint, step_hours=step_hours, now=now
        )
        if target_level <= complaint.escalation_level or not reason:
            continue

        existing_record = db.scalar(
            select(ComplaintEscalation).where(
                ComplaintEscalation.complaint_id == complaint.id,
                ComplaintEscalation.sla_cycle == complaint.sla_cycle,
                ComplaintEscalation.escalation_level == target_level,
            )
        )
        if existing_record is not None:
            complaint.escalation_level = max(complaint.escalation_level, target_level)
            continue

        try:
            with db.begin_nested():
                db.add(
                    ComplaintEscalation(
                        complaint_id=complaint.id,
                        sla_cycle=complaint.sla_cycle,
                        escalation_level=target_level,
                        trigger_source=trigger_source,
                        triggered_by_management_id=(
                            triggered_by_management.id if triggered_by_management else None
                        ),
                        reason=reason[:300],
                        escalated_at=now,
                    )
                )
                complaint.escalation_level = target_level
                complaint.last_escalated_at = now
                if target_level >= 3:
                    complaint.requires_immediate_attention = True

                db.add(
                    ComplaintStatusLog(
                        complaint_id=complaint.id,
                        event_type=AuditEventType.ESCALATION.value,
                        actor_role=(
                            UserRole.MANAGEMENT.value
                            if triggered_by_management
                            else "system"
                        ),
                        actor_display=(
                            f"{triggered_by_management.full_name} ({triggered_by_management.staff_id})"
                            if triggered_by_management
                            else "Automated Escalation Job"
                        ),
                        changed_by_management_id=(
                            triggered_by_management.id if triggered_by_management else None
                        ),
                        from_status=complaint.status,
                        to_status=complaint.status,
                        note=reason,
                        created_at=now,
                    )
                )
                db.flush()
        except IntegrityError:
            continue

        newly_escalated += 1
        if target_level == 1:
            lvl1 += 1
        elif target_level == 2:
            lvl2 += 1
        elif target_level >= 3:
            lvl3 += 1

        from app.services.notification_service import notify_management_event

        notify_management_event(
            db,
            complaint=complaint,
            event_type="escalation_increased",
            title=f"Escalation Level {target_level}: {complaint.ticket_code}",
            message=f"{complaint.ticket_code} escalated to Level {target_level}. {reason}",
            dedupe_suffix=f"cyc{complaint.sla_cycle}_l{target_level}",
            settings=get_settings(),
            send_email=True,
        )

    db.commit()
    db.expire_all()

    from app.services.notification_service import evaluate_sla_deadline_notifications

    evaluate_sla_deadline_notifications(db, settings=get_settings())
    return EscalationCheckResultOut(
        checked_complaints=len(eligible),
        newly_escalated_count=newly_escalated,
        level1_triggered=lvl1,
        level2_triggered=lvl2,
        level3_triggered=lvl3,
        checked_at=now,
    )
