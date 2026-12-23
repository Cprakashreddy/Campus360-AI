"""Management-only endpoints for campus facilities, bulk imports, and on-demand QR codes."""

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
from app.schemas.facility import (
    BulkQrRequest,
    FacilityCreateRequest,
    FacilityImportSummary,
    FacilityListResponse,
    FacilityOut,
    FacilityStatsResponse,
    FacilityStatusUpdateRequest,
    FacilityUpdateRequest,
    PrintSheetResponse,
)
from app.services.facility_service import (
    build_facility_import_template,
    build_print_sheet,
    create_facility,
    get_facilities_by_ids,
    get_facility_by_id,
    get_facility_stats,
    list_facilities,
    process_facility_import,
    set_facility_status,
    to_facility_out,
    update_facility,
)
from app.services.qr_service import build_bulk_qr_zip, generate_qr_asset

router = APIRouter(prefix="/management/facilities", tags=["management-facilities"])


@router.get(
    "/stats",
    response_model=FacilityStatsResponse,
    summary="Fetch real campus facility counts and distribution by type",
)
def read_facility_stats(
    _management: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> FacilityStatsResponse:
    return get_facility_stats(db)


@router.get(
    "/import-template",
    summary="Download sample CSV or Excel (.xlsx) template for facility imports",
)
def download_facility_import_template(
    format: Literal["csv", "xlsx"] = Query(default="csv"),
    _management: ManagementUser = Depends(require_management),
) -> Response:
    content, media_type, filename = build_facility_import_template(format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/import",
    response_model=FacilityImportSummary,
    summary="Validate or bulk-import campus locations from CSV or Excel (.xlsx)",
)
async def bulk_import_facilities(
    file: UploadFile = File(...),
    dry_run: bool = Query(default=False),
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FacilityImportSummary:
    raw_bytes = await file.read(settings.MAX_IMPORT_FILE_BYTES + 1)
    return process_facility_import(
        db,
        filename=file.filename or "",
        raw_bytes=raw_bytes,
        dry_run=dry_run,
        settings=settings,
    )


@router.post(
    "/qr/bulk",
    summary="Download a ZIP archive containing QR code images for selected facilities",
)
def bulk_download_facility_qr_codes(
    payload: BulkQrRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    facilities = get_facilities_by_ids(db, payload.facility_ids)
    zip_bytes = build_bulk_qr_zip(facilities, fmt=payload.format, settings=settings)
    filename = f"campus360_facility_qr_codes_{payload.format}.zip"
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/qr/print-sheet",
    response_model=PrintSheetResponse,
    summary="Generate printable A4 SVG QR label payloads for selected facilities",
)
def generate_facility_print_sheet(
    payload: BulkQrRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PrintSheetResponse:
    return build_print_sheet(db, facility_ids=payload.facility_ids, settings=settings)


@router.get(
    "",
    response_model=FacilityListResponse,
    summary="Search, filter, and paginate registered campus facilities",
)
def read_facilities(
    search: str | None = Query(default=None, max_length=120),
    facility_type: str | None = Query(default=None, max_length=64),
    block_name: str | None = Query(default=None, max_length=120),
    status_filter: Literal["all", "active", "inactive"] = Query(default="all", alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _management: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FacilityListResponse:
    return list_facilities(
        db,
        settings=settings,
        search=search,
        facility_type=facility_type,
        block_name=block_name,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=FacilityOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new campus facility with auto-generated opaque facility_code",
)
def create_facility_record(
    payload: FacilityCreateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FacilityOut:
    return create_facility(db, payload, settings)


@router.get(
    "/{facility_id}",
    response_model=FacilityOut,
    summary="Retrieve full details of a registered campus facility",
)
def read_facility_detail(
    facility_id: int,
    _management: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FacilityOut:
    record = get_facility_by_id(db, facility_id)
    return to_facility_out(record, settings)


@router.patch(
    "/{facility_id}",
    response_model=FacilityOut,
    summary="Update campus facility details while keeping facility_code immutable",
)
def patch_facility_record(
    facility_id: int,
    payload: FacilityUpdateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FacilityOut:
    return update_facility(
        db,
        facility_id=facility_id,
        payload=payload,
        settings=settings,
    )


@router.patch(
    "/{facility_id}/status",
    response_model=FacilityOut,
    summary="Activate or deactivate a campus facility without permanent deletion",
)
def patch_facility_status(
    facility_id: int,
    payload: FacilityStatusUpdateRequest,
    _management: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FacilityOut:
    return set_facility_status(
        db,
        facility_id=facility_id,
        is_active=payload.is_active,
        settings=settings,
    )


@router.get(
    "/{facility_id}/qr",
    summary="Generate and return on-demand PNG or SVG QR code for a facility",
)
def download_facility_qr_code(
    facility_id: int,
    format: Literal["png", "svg"] = Query(default="png"),
    download: bool = Query(default=True),
    _management: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    facility = get_facility_by_id(db, facility_id)
    content, media_type, filename, _target_url = generate_qr_asset(
        facility,
        fmt=format,
        settings=settings,
    )
    disposition = "attachment" if download else "inline"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'{disposition}; filename="{filename}"'},
    )
