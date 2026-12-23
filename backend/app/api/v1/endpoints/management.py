"""Management-only endpoints for dashboard stats, student records, and bulk imports."""

from typing import Literal

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import (
    Settings,
    get_db,
    get_settings,
    require_management,
    require_management_csrf,
)
from app.models.user import ManagementUser
from app.schemas.student import (
    DemoPinProvisionRequest,
    ManagementStatsResponse,
    StudentCreateRequest,
    StudentImportSummary,
    StudentListResponse,
    StudentOut,
    StudentStatusUpdateRequest,
    StudentUpdateRequest,
)
from app.services.student_service import (
    build_import_template,
    create_student,
    get_management_stats,
    list_students,
    process_student_import,
    provision_demo_pin_for_student,
    set_student_status,
    update_student,
)

router = APIRouter(prefix="/management", tags=["management"])


@router.get(
    "/stats",
    response_model=ManagementStatsResponse,
    summary="Fetch real student and department counts for Management Dashboard",
)
def read_management_stats(
    _management: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> ManagementStatsResponse:
    return get_management_stats(db)


@router.get(
    "/students",
    response_model=StudentListResponse,
    summary="Search, filter, and paginate college student records",
)
def read_students(
    search: str | None = Query(default=None, max_length=100),
    department: str | None = Query(default=None, max_length=100),
    academic_year: int | None = Query(default=None, ge=1, le=6),
    status_filter: Literal["all", "active", "inactive"] = Query(default="all", alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _management: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> StudentListResponse:
    return list_students(
        db,
        search=search,
        department=department,
        academic_year=academic_year,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/students/import-template",
    summary="Download sample CSV or Excel (.xlsx) import template without PINs",
)
def download_student_import_template(
    format: Literal["csv", "xlsx"] = Query(default="csv"),
    _management: ManagementUser = Depends(require_management),
) -> Response:
    content, media_type, filename = build_import_template(format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/students",
    response_model=StudentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a new student record",
)
def create_student_record(
    payload: StudentCreateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StudentOut:
    return create_student(db, payload, settings)


@router.post(
    "/students/import",
    response_model=StudentImportSummary,
    summary="Validate or bulk-import students from CSV or Excel (.xlsx)",
)
async def bulk_import_students(
    file: UploadFile = File(...),
    dry_run: bool = Query(default=False),
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StudentImportSummary:
    raw_bytes = await file.read(settings.MAX_IMPORT_FILE_BYTES + 1)
    return process_student_import(
        db,
        filename=file.filename or "",
        raw_bytes=raw_bytes,
        dry_run=dry_run,
        settings=settings,
    )


@router.patch(
    "/students/{student_id}",
    response_model=StudentOut,
    summary="Update existing student record details",
)
def patch_student_record(
    student_id: int,
    payload: StudentUpdateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> StudentOut:
    return update_student(db, student_id=student_id, payload=payload)


@router.patch(
    "/students/{student_id}/status",
    response_model=StudentOut,
    summary="Activate or deactivate a student record without deletion",
)
def patch_student_status(
    student_id: int,
    payload: StudentStatusUpdateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
) -> StudentOut:
    return set_student_status(db, student_id=student_id, is_active=payload.is_active)


@router.post(
    "/students/{student_id}/provision-demo-pin",
    response_model=StudentOut,
    summary="Provision a hashed demo PIN separately (demo mode only)",
)
def provision_student_demo_pin_endpoint(
    student_id: int,
    payload: DemoPinProvisionRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StudentOut:
    return provision_demo_pin_for_student(
        db,
        student_id=student_id,
        pin=payload.pin,
        settings=settings,
    )
