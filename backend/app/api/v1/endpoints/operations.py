"""Management endpoints for Departments, category routing mappings, SLA policies, and escalations."""

from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_management, require_management_csrf
from app.models.enums import ComplaintPriority
from app.models.user import ManagementUser
from app.schemas.complaint import parse_complaint_category
from app.schemas.operations import (
    CategoryMappingOut,
    CategoryMappingUpdateRequest,
    DepartmentCreateRequest,
    DepartmentListResponse,
    DepartmentOut,
    DepartmentStatusUpdateRequest,
    DepartmentUpdateRequest,
    EscalationCheckResultOut,
    SLAPolicyOut,
    SLAPolicyUpdateRequest,
)
from app.services.operations_service import (
    create_department,
    list_departments,
    list_sla_policies,
    run_escalation_check,
    set_department_status,
    update_category_mapping,
    update_department,
    update_sla_policy,
)

router = APIRouter(prefix="/management", tags=["management-operations"])


@router.get(
    "/departments",
    response_model=DepartmentListResponse,
    summary="List campus departments, workload counts, and category routing rules",
)
def read_departments(
    search: str | None = Query(default=None, max_length=100),
    status_filter: Literal["all", "active", "inactive"] = Query(default="all", alias="status"),
    _management: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> DepartmentListResponse:
    return list_departments(db, search=search, status_filter=status_filter)


@router.post(
    "/departments",
    response_model=DepartmentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new organizational department",
)
def create_department_record(
    payload: DepartmentCreateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    return create_department(db, payload)


@router.patch(
    "/departments/mappings/{category}",
    response_model=CategoryMappingOut,
    summary="Configure rule-based category-to-department mapping",
)
def patch_category_mapping(
    category: str,
    payload: CategoryMappingUpdateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> CategoryMappingOut:
    parsed = parse_complaint_category(category)
    return update_category_mapping(db, category=parsed.value, payload=payload)


@router.patch(
    "/departments/{department_id}",
    response_model=DepartmentOut,
    summary="Edit organizational department metadata",
)
def patch_department(
    department_id: int,
    payload: DepartmentUpdateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    return update_department(db, department_id=department_id, payload=payload)


@router.patch(
    "/departments/{department_id}/status",
    response_model=DepartmentOut,
    summary="Activate or deactivate a department while preserving historical assignments",
)
def patch_department_status(
    department_id: int,
    payload: DepartmentStatusUpdateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    return set_department_status(db, department_id=department_id, is_active=payload.is_active)


@router.get(
    "/sla-policies",
    response_model=list[SLAPolicyOut],
    summary="List configurable demonstration SLA targets per priority",
)
def read_sla_policies(
    _management: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> list[SLAPolicyOut]:
    return list_sla_policies(db)


@router.patch(
    "/sla-policies/{priority}",
    response_model=SLAPolicyOut,
    summary="Update SLA target hours and escalation interval for a priority tier",
)
def patch_sla_policy(
    priority: ComplaintPriority,
    payload: SLAPolicyUpdateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> SLAPolicyOut:
    return update_sla_policy(db, priority=priority, payload=payload)


@router.post(
    "/escalations/check",
    response_model=EscalationCheckResultOut,
    summary="Idempotently evaluate overdue open complaints and trigger SLA escalations",
)
def trigger_escalation_check(
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> EscalationCheckResultOut:
    return run_escalation_check(
        db,
        trigger_source="management_manual_check",
        triggered_by_management=manager,
    )
