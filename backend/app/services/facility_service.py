"""Business logic for campus facility registry, bulk CSV/XLSX imports, and student lookup."""

import csv
from io import BytesIO, StringIO
import math
import re
import secrets
from typing import Literal

from fastapi import HTTPException, status
from openpyxl import Workbook
from pydantic import ValidationError
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.enums import FacilityType
from app.models.facility import Facility
from app.schemas.facility import (
    SUPPORTED_FACILITY_TYPES,
    FacilityCreateRequest,
    FacilityImportPreviewRow,
    FacilityImportSummary,
    FacilityListResponse,
    FacilityOut,
    FacilityStatsResponse,
    FacilityTypeStat,
    FacilityUpdateRequest,
    PrintLabelItem,
    PrintSheetResponse,
    StudentFacilityOut,
    build_location_key,
)
from app.schemas.student import ImportRowError
from app.services.import_utils import (
    has_spreadsheet_formula_prefix,
    parse_active_status_cell,
    read_validated_tabular_rows,
)
from app.services.qr_service import (
    build_facility_report_url,
    generate_qr_svg_bytes,
    try_build_facility_report_url,
)

FACILITY_TEMPLATE_HEADERS: tuple[str, ...] = (
    "facility_name",
    "building",
    "floor",
    "room_number",
    "facility_type",
    "department",
    "description",
)

_FACILITY_HEADER_ALIASES: dict[str, str] = {
    "facility_name": "facility_name",
    "name": "facility_name",
    "location_name": "facility_name",
    "building": "building",
    "block": "building",
    "block_name": "building",
    "floor": "floor",
    "floor_label": "floor",
    "room_number": "room_number",
    "room": "room_number",
    "room_no": "room_number",
    "facility_type": "facility_type",
    "type": "facility_type",
    "department": "department",
    "dept": "department",
    "description": "description",
    "desc": "description",
    "status": "status",
    "is_active": "status",
}

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_VALID_FACILITY_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,62}[A-Z0-9]$")


def generate_opaque_facility_code(existing_codes: set[str] | None = None) -> str:
    """Generate a non-guessable, URL-safe opaque facility code (e.g. FAC-8K4M2P9Q)."""
    for _ in range(32):
        suffix = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(8))
        code = f"FAC-{suffix}"
        if existing_codes is None or code not in existing_codes:
            return code
    raise RuntimeError("Unable to generate unique facility code.")


def generate_opaque_qr_token() -> str:
    """Generate unique opaque qr_token retained for Phase 1 schema compatibility."""
    return secrets.token_urlsafe(18)


def to_facility_out(record: Facility, settings: Settings) -> FacilityOut:
    """Serialize Facility ORM model with computed QR target URL when base URL is valid."""
    return FacilityOut(
        id=record.id,
        facility_code=record.facility_code,
        facility_name=record.facility_name,
        block_name=record.block_name,
        floor_label=record.floor_label,
        room_number=record.room_number,
        facility_type=record.facility_type,
        department=record.default_department,
        description=record.description,
        is_active=record.is_active,
        qr_target_url=try_build_facility_report_url(record.facility_code, settings),
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def get_facility_stats(db: Session) -> FacilityStatsResponse:
    """Compute live facility, building, classroom, and laboratory statistics."""
    rows = db.execute(
        select(
            Facility.facility_type,
            func.count(Facility.id).label("total"),
            func.sum(case((Facility.is_active.is_(True), 1), else_=0)).label("active"),
        )
        .group_by(Facility.facility_type)
        .order_by(Facility.facility_type.asc())
    ).all()

    breakdown: list[FacilityTypeStat] = []
    total_facilities = 0
    active_facilities = 0
    classrooms_count = 0
    laboratories_count = 0

    for ftype, total, active in rows:
        total_int = int(total or 0)
        active_int = int(active or 0)
        inactive_int = total_int - active_int
        total_facilities += total_int
        active_facilities += active_int
        if ftype == FacilityType.CLASSROOM.value:
            classrooms_count += total_int
        if ftype in {FacilityType.COMPUTER_LAB.value, FacilityType.ENGINEERING_LAB.value}:
            laboratories_count += total_int
        breakdown.append(
            FacilityTypeStat(
                facility_type=ftype,
                total=total_int,
                active=active_int,
                inactive=inactive_int,
            )
        )

    total_buildings = int(
        db.scalar(select(func.count(func.distinct(func.lower(Facility.block_name))))) or 0
    )

    return FacilityStatsResponse(
        total_facilities=total_facilities,
        active_facilities=active_facilities,
        inactive_facilities=total_facilities - active_facilities,
        total_buildings=total_buildings,
        classrooms_count=classrooms_count,
        laboratories_count=laboratories_count,
        type_breakdown=breakdown,
    )


def list_facilities(
    db: Session,
    *,
    settings: Settings,
    search: str | None = None,
    facility_type: str | None = None,
    block_name: str | None = None,
    status_filter: Literal["all", "active", "inactive"] = "all",
    page: int = 1,
    page_size: int = 20,
) -> FacilityListResponse:
    """Search, filter, and paginate campus facilities."""
    stmt = select(Facility)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Facility.facility_name.ilike(pattern),
                Facility.block_name.ilike(pattern),
                Facility.room_number.ilike(pattern),
                Facility.facility_code.ilike(pattern),
            )
        )

    if facility_type and facility_type.strip() and facility_type.strip().lower() != "all":
        stmt = stmt.where(Facility.facility_type == facility_type.strip())

    if block_name and block_name.strip() and block_name.strip().lower() != "all":
        stmt = stmt.where(Facility.block_name == block_name.strip())

    if status_filter == "active":
        stmt = stmt.where(Facility.is_active.is_(True))
    elif status_filter == "inactive":
        stmt = stmt.where(Facility.is_active.is_(False))

    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size

    records = db.scalars(
        stmt.order_by(Facility.block_name.asc(), Facility.room_number.asc())
        .offset(offset)
        .limit(page_size)
    ).all()

    blocks = sorted(
        {
            b
            for b in db.scalars(select(Facility.block_name).distinct()).all()
            if b
        }
    )

    return FacilityListResponse(
        items=[to_facility_out(r, settings) for r in records],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        blocks=blocks,
        facility_types=list(SUPPORTED_FACILITY_TYPES),
    )


def get_facility_by_id(db: Session, facility_id: int) -> Facility:
    """Return facility record by numeric ID or raise 404."""
    record = db.get(Facility, facility_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility record not found.",
        )
    return record


def get_facilities_by_ids(db: Session, facility_ids: list[int]) -> list[Facility]:
    """Fetch selected facilities in deterministic order, raising 404 if none match."""
    unique_ids = list(dict.fromkeys(facility_ids))
    records = db.scalars(
        select(Facility)
        .where(Facility.id.in_(unique_ids))
        .order_by(Facility.block_name.asc(), Facility.room_number.asc())
    ).all()
    if len(records) != len(unique_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more selected facility records were not found.",
        )
    return list(records)


def create_facility(
    db: Session,
    payload: FacilityCreateRequest,
    settings: Settings,
) -> FacilityOut:
    """Create a new campus facility with a unique opaque facility code."""
    location_key = build_location_key(
        payload.block_name,
        payload.floor_label,
        payload.room_number,
    )
    existing_loc = db.scalar(
        select(Facility.id).where(Facility.location_key == location_key)
    )
    if existing_loc is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"A facility already exists at {payload.block_name}, "
                f"{payload.floor_label}, Room {payload.room_number}."
            ),
        )

    existing_codes = set(db.scalars(select(Facility.facility_code)).all())
    facility_code = generate_opaque_facility_code(existing_codes)
    record = Facility(
        facility_code=facility_code,
        qr_token=generate_opaque_qr_token(),
        facility_name=payload.facility_name,
        block_name=payload.block_name,
        floor_label=payload.floor_label,
        room_number=payload.room_number,
        location_key=location_key,
        facility_type=payload.facility_type.value,
        default_department=payload.department,
        description=payload.description,
        is_active=payload.is_active,
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Facility conflicts with an existing physical location or code.",
        ) from exc
    db.refresh(record)
    return to_facility_out(record, settings)


def update_facility(
    db: Session,
    *,
    facility_id: int,
    payload: FacilityUpdateRequest,
    settings: Settings,
) -> FacilityOut:
    """Update facility attributes while keeping facility_code permanently immutable."""
    record = get_facility_by_id(db, facility_id)
    updates = payload.model_dump(exclude_unset=True)

    new_block = updates.get("block_name", record.block_name)
    new_floor = updates.get("floor_label", record.floor_label)
    new_room = updates.get("room_number", record.room_number)
    new_location_key = build_location_key(new_block, new_floor, new_room)

    conflict = db.scalar(
        select(Facility.id).where(
            Facility.location_key == new_location_key,
            Facility.id != facility_id,
        )
    )
    if conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Another facility already occupies {new_block}, {new_floor}, Room {new_room}.",
        )

    if "facility_name" in updates and updates["facility_name"] is not None:
        record.facility_name = updates["facility_name"]
    if "block_name" in updates and updates["block_name"] is not None:
        record.block_name = updates["block_name"]
    if "floor_label" in updates and updates["floor_label"] is not None:
        record.floor_label = updates["floor_label"]
    if "room_number" in updates and updates["room_number"] is not None:
        record.room_number = updates["room_number"]
    if "facility_type" in updates and updates["facility_type"] is not None:
        ftype = updates["facility_type"]
        record.facility_type = ftype.value if isinstance(ftype, FacilityType) else str(ftype)
    if "department" in updates:
        record.default_department = updates["department"]
    if "description" in updates:
        record.description = updates["description"]
    if "is_active" in updates and updates["is_active"] is not None:
        record.is_active = updates["is_active"]

    record.location_key = new_location_key

    db.add(record)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Facility update conflicts with an existing physical location.",
        ) from exc
    db.refresh(record)
    return to_facility_out(record, settings)


def set_facility_status(
    db: Session,
    *,
    facility_id: int,
    is_active: bool,
    settings: Settings,
) -> FacilityOut:
    """Activate or deactivate a facility without deleting historical records."""
    record = get_facility_by_id(db, facility_id)
    record.is_active = is_active
    db.add(record)
    db.commit()
    db.refresh(record)
    return to_facility_out(record, settings)


def build_print_sheet(
    db: Session,
    *,
    facility_ids: list[int],
    settings: Settings,
) -> PrintSheetResponse:
    """Build on-demand SVG QR labels for A4 printing."""
    records = get_facilities_by_ids(db, facility_ids)
    items: list[PrintLabelItem] = []
    for facility in records:
        target_url = build_facility_report_url(facility.facility_code, settings)
        svg_markup = generate_qr_svg_bytes(target_url).decode("utf-8")
        items.append(
            PrintLabelItem(
                facility=to_facility_out(facility, settings),
                target_url=target_url,
                svg_markup=svg_markup,
            )
        )
    return PrintSheetResponse(items=items)


def build_facility_import_template(fmt: Literal["csv", "xlsx"]) -> tuple[bytes, str, str]:
    """Generate a sample facility import template without auto-assigned facility codes."""
    sample_rows = [
        [
            "AI & DS Deep Learning Lab",
            "Science & Innovation Block",
            "2nd Floor",
            "204",
            "Computer Laboratory",
            "AI & DS",
            "GPU workstations and smart projector",
        ],
        [
            "Lecture Hall 101",
            "Academic Block A",
            "1st Floor",
            "101",
            "Classroom",
            "CSE",
            "Core undergraduate lecture hall",
        ],
    ]

    if fmt == "csv":
        buf = StringIO()
        writer = csv.writer(buf)
        writer.writerow(FACILITY_TEMPLATE_HEADERS)
        writer.writerows(sample_rows)
        return (
            buf.getvalue().encode("utf-8"),
            "text/csv; charset=utf-8",
            "campus360_facility_import_template.csv",
        )

    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Facilities"
    ws.append(list(FACILITY_TEMPLATE_HEADERS))
    for row in sample_rows:
        ws.append(row)

    out = BytesIO()
    wb.save(out)
    wb.close()
    return (
        out.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "campus360_facility_import_template.xlsx",
    )


def process_facility_import(
    db: Session,
    *,
    filename: str,
    raw_bytes: bytes,
    dry_run: bool,
    settings: Settings,
) -> FacilityImportSummary:
    """Validate and optionally bulk-import CSV or XLSX facilities with auto facility codes."""
    file_type, raw_headers, data_rows = read_validated_tabular_rows(
        filename=filename,
        raw_bytes=raw_bytes,
        max_file_bytes=settings.MAX_IMPORT_FILE_BYTES,
        max_rows=settings.MAX_IMPORT_ROWS,
    )

    col_map: dict[str, int] = {}
    for idx, header in enumerate(raw_headers):
        canonical = _FACILITY_HEADER_ALIASES.get(header)
        if canonical and canonical not in col_map:
            col_map[canonical] = idx

    required_cols = {"facility_name", "building", "floor", "room_number", "facility_type"}
    missing_cols = sorted(required_cols - set(col_map.keys()))
    if missing_cols:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Missing required column(s): {', '.join(missing_cols)}.",
        )

    existing_locations = set(db.scalars(select(Facility.location_key)).all())
    existing_codes = set(db.scalars(select(Facility.facility_code)).all())
    seen_locations: set[str] = set()
    errors: list[ImportRowError] = []
    preview_rows: list[FacilityImportPreviewRow] = []
    to_insert: list[Facility] = []

    def _cell(row_vals: list[object], key: str) -> object:
        col_idx = col_map.get(key)
        if col_idx is None or col_idx >= len(row_vals):
            return None
        return row_vals[col_idx]

    for row_num, row_vals in data_rows:
        raw_name = _cell(row_vals, "facility_name")
        raw_building = _cell(row_vals, "building")
        raw_floor = _cell(row_vals, "floor")
        raw_room = _cell(row_vals, "room_number")
        raw_type = _cell(row_vals, "facility_type")
        raw_dept = _cell(row_vals, "department")
        raw_desc = _cell(row_vals, "description")
        raw_status = _cell(row_vals, "status")

        name_preview = str(raw_name or "").strip()
        building_preview = str(raw_building or "").strip()
        floor_preview = str(raw_floor or "").strip()
        room_preview = str(raw_room or "").strip()
        type_preview = str(raw_type or "").strip()

        if any(
            has_spreadsheet_formula_prefix(val)
            for val in (raw_name, raw_building, raw_floor, raw_room, raw_type, raw_dept, raw_desc)
        ):
            msg = "Spreadsheet formula prefix (=, +, @) is not permitted."
            errors.append(ImportRowError(row_number=row_num, roll_number=room_preview or None, field="row", message=msg))
            preview_rows.append(
                FacilityImportPreviewRow(
                    row_number=row_num,
                    facility_name=name_preview,
                    block_name=building_preview,
                    floor_label=floor_preview,
                    room_number=room_preview,
                    facility_type=type_preview,
                    department=str(raw_dept or "").strip() or None,
                    description=str(raw_desc or "").strip() or None,
                    is_active=True,
                    status="error",
                    error_message=msg,
                )
            )
            continue

        try:
            is_active_val = parse_active_status_cell(raw_status)
        except ValueError as exc:
            msg = str(exc)
            errors.append(ImportRowError(row_number=row_num, roll_number=room_preview or None, field="status", message=msg))
            preview_rows.append(
                FacilityImportPreviewRow(
                    row_number=row_num,
                    facility_name=name_preview,
                    block_name=building_preview,
                    floor_label=floor_preview,
                    room_number=room_preview,
                    facility_type=type_preview,
                    department=str(raw_dept or "").strip() or None,
                    description=str(raw_desc or "").strip() or None,
                    is_active=True,
                    status="error",
                    error_message=msg,
                )
            )
            continue

        try:
            validated = FacilityCreateRequest(
                facility_name=str(raw_name or ""),
                block_name=str(raw_building or ""),
                floor_label=str(raw_floor or ""),
                room_number=str(raw_room or ""),
                facility_type=str(raw_type or ""),
                department=raw_dept,
                description=raw_desc,
                is_active=is_active_val,
            )
        except ValidationError as exc:
            first_err = exc.errors()[0]
            field_name = ".".join(str(loc) for loc in first_err.get("loc", ("row",)))
            msg = str(first_err.get("msg", "Invalid location row."))
            errors.append(ImportRowError(row_number=row_num, roll_number=room_preview or None, field=field_name, message=msg))
            preview_rows.append(
                FacilityImportPreviewRow(
                    row_number=row_num,
                    facility_name=name_preview,
                    block_name=building_preview,
                    floor_label=floor_preview,
                    room_number=room_preview,
                    facility_type=type_preview,
                    department=str(raw_dept or "").strip() or None,
                    description=str(raw_desc or "").strip() or None,
                    is_active=is_active_val,
                    status="error",
                    error_message=msg,
                )
            )
            continue

        loc_key = build_location_key(
            validated.block_name,
            validated.floor_label,
            validated.room_number,
        )
        if loc_key in existing_locations or loc_key in seen_locations:
            source = "file" if loc_key in seen_locations else "database"
            msg = (
                f"Duplicate location ({validated.block_name}, {validated.floor_label}, "
                f"Room {validated.room_number}) already exists in {source}."
            )
            errors.append(
                ImportRowError(
                    row_number=row_num,
                    roll_number=validated.room_number,
                    field="location",
                    message=msg,
                )
            )
            preview_rows.append(
                FacilityImportPreviewRow(
                    row_number=row_num,
                    facility_name=validated.facility_name,
                    block_name=validated.block_name,
                    floor_label=validated.floor_label,
                    room_number=validated.room_number,
                    facility_type=validated.facility_type.value,
                    department=validated.department,
                    description=validated.description,
                    is_active=validated.is_active,
                    status="duplicate",
                    error_message=msg,
                )
            )
            continue

        seen_locations.add(loc_key)
        new_code = generate_opaque_facility_code(existing_codes)
        existing_codes.add(new_code)

        preview_rows.append(
            FacilityImportPreviewRow(
                row_number=row_num,
                facility_name=validated.facility_name,
                block_name=validated.block_name,
                floor_label=validated.floor_label,
                room_number=validated.room_number,
                facility_type=validated.facility_type.value,
                department=validated.department,
                description=validated.description,
                is_active=validated.is_active,
                status="valid",
            )
        )
        to_insert.append(
            Facility(
                facility_code=new_code,
                qr_token=generate_opaque_qr_token(),
                facility_name=validated.facility_name,
                block_name=validated.block_name,
                floor_label=validated.floor_label,
                room_number=validated.room_number,
                location_key=loc_key,
                facility_type=validated.facility_type.value,
                default_department=validated.department,
                description=validated.description,
                is_active=validated.is_active,
            )
        )

    imported_count = 0
    if not dry_run and to_insert:
        db.add_all(to_insert)
        db.commit()
        imported_count = len(to_insert)

    return FacilityImportSummary(
        dry_run=dry_run,
        file_type=file_type,
        total_rows=len(data_rows),
        valid_rows=len(to_insert),
        imported_count=imported_count,
        skipped_count=len(errors),
        error_count=len(errors),
        errors=errors,
        preview_rows=preview_rows[:100],
    )


def resolve_facility_for_student(db: Session, raw_facility_code: str) -> StudentFacilityOut:
    """Resolve and validate a registered facility code for an authenticated student."""
    normalized_code = raw_facility_code.strip().upper()
    if not _VALID_FACILITY_CODE_RE.match(normalized_code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid facility QR code format.",
        )

    facility = db.scalar(
        select(Facility).where(Facility.facility_code == normalized_code)
    )
    if facility is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility QR code is invalid or not registered in Campus360 AI.",
        )

    if not facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This campus location is currently inactive and cannot accept complaints.",
        )

    return StudentFacilityOut(
        facility_code=facility.facility_code,
        facility_name=facility.facility_name,
        block_name=facility.block_name,
        floor_label=facility.floor_label,
        room_number=facility.room_number,
        facility_type=facility.facility_type,
        department=facility.default_department,
        description=facility.description,
        is_active=facility.is_active,
    )
