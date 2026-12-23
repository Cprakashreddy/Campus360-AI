"""Business logic for student directory CRUD, stats, and CSV/XLSX bulk imports."""

import csv
from io import BytesIO, StringIO
import math
from typing import Literal

from fastapi import HTTPException, status
from openpyxl import Workbook
from pydantic import ValidationError
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_secret, normalize_roll_number
from app.models.user import StudentRecord
from app.schemas.student import (
    CANONICAL_DEPARTMENTS,
    DepartmentStat,
    ImportPreviewRow,
    ImportRowError,
    ManagementStatsResponse,
    StudentCreateRequest,
    StudentImportSummary,
    StudentListResponse,
    StudentOut,
    StudentUpdateRequest,
)
from app.services.import_utils import (
    has_spreadsheet_formula_prefix,
    parse_active_status_cell,
    read_validated_tabular_rows,
)

TEMPLATE_HEADERS: tuple[str, ...] = (
    "roll_number",
    "full_name",
    "department",
    "academic_year",
    "section",
    "college_email",
    "status",
)

FORBIDDEN_SECRET_COLUMNS: frozenset[str] = frozenset(
    {"pin", "password", "passcode", "secret", "verification_hash", "password_hash"}
)

_HEADER_ALIASES: dict[str, str] = {
    "roll_number": "roll_number",
    "rollno": "roll_number",
    "roll_no": "roll_number",
    "full_name": "full_name",
    "name": "full_name",
    "student_name": "full_name",
    "department": "department",
    "dept": "department",
    "academic_year": "academic_year",
    "year": "academic_year",
    "section": "section",
    "sec": "section",
    "college_email": "college_email",
    "institutional_email": "college_email",
    "email": "college_email",
    "status": "status",
    "is_active": "status",
}


def to_student_out(record: StudentRecord) -> StudentOut:
    """Convert ORM model to public API schema without exposing hashes."""
    return StudentOut(
        id=record.id,
        roll_number=record.roll_number,
        full_name=record.full_name,
        department=record.department,
        academic_year=record.academic_year,
        section=record.section,
        institutional_email=record.institutional_email,
        is_active=record.is_active,
        is_demo_record=record.is_demo_record,
        has_demo_pin=bool(record.verification_hash),
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def get_management_stats(db: Session) -> ManagementStatsResponse:
    """Compute live aggregate student and department counts from the database."""
    rows = db.execute(
        select(
            StudentRecord.department,
            func.count(StudentRecord.id).label("total"),
            func.sum(case((StudentRecord.is_active.is_(True), 1), else_=0)).label("active"),
        )
        .group_by(StudentRecord.department)
        .order_by(StudentRecord.department.asc())
    ).all()

    breakdown: list[DepartmentStat] = []
    total_students = 0
    active_students = 0
    for dept, total, active in rows:
        total_int = int(total or 0)
        active_int = int(active or 0)
        inactive_int = total_int - active_int
        total_students += total_int
        active_students += active_int
        breakdown.append(
            DepartmentStat(
                department=dept,
                total=total_int,
                active=active_int,
                inactive=inactive_int,
            )
        )

    return ManagementStatsResponse(
        total_students=total_students,
        active_students=active_students,
        inactive_students=total_students - active_students,
        total_departments=len(breakdown),
        department_breakdown=breakdown,
    )


def list_students(
    db: Session,
    *,
    search: str | None = None,
    department: str | None = None,
    academic_year: int | None = None,
    status_filter: Literal["all", "active", "inactive"] = "all",
    page: int = 1,
    page_size: int = 20,
) -> StudentListResponse:
    """List students with search, department, year, status filters, and pagination."""
    stmt = select(StudentRecord)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                StudentRecord.roll_number.ilike(pattern),
                StudentRecord.full_name.ilike(pattern),
            )
        )

    if department and department.strip() and department.strip().lower() != "all":
        stmt = stmt.where(StudentRecord.department == department.strip())

    if academic_year is not None:
        stmt = stmt.where(StudentRecord.academic_year == academic_year)

    if status_filter == "active":
        stmt = stmt.where(StudentRecord.is_active.is_(True))
    elif status_filter == "inactive":
        stmt = stmt.where(StudentRecord.is_active.is_(False))

    total = int(
        db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    )
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size

    records = db.scalars(
        stmt.order_by(StudentRecord.roll_number.asc()).offset(offset).limit(page_size)
    ).all()

    db_departments = set(
        db.scalars(select(StudentRecord.department).distinct()).all()
    )
    departments = sorted(set(CANONICAL_DEPARTMENTS) | db_departments)

    return StudentListResponse(
        items=[to_student_out(r) for r in records],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        departments=departments,
    )


def create_student(
    db: Session,
    payload: StudentCreateRequest,
    settings: Settings,
) -> StudentOut:
    """Create a single student record without passwords or PINs."""
    existing_roll = db.scalar(
        select(StudentRecord.id).where(StudentRecord.roll_number == payload.roll_number)
    )
    if existing_roll is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A student with roll number '{payload.roll_number}' already exists.",
        )

    if payload.institutional_email:
        existing_email = db.scalar(
            select(StudentRecord.id).where(
                func.lower(StudentRecord.institutional_email) == payload.institutional_email.lower()
            )
        )
        if existing_email is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A student with this college email already exists.",
            )

    record = StudentRecord(
        roll_number=payload.roll_number,
        full_name=payload.full_name,
        department=payload.department,
        academic_year=payload.academic_year,
        section=payload.section,
        institutional_email=payload.institutional_email,
        verification_hash=None,
        is_active=payload.is_active,
        is_demo_record=(settings.AUTH_MODE == "demo"),
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student record conflicts with an existing unique roll number or email.",
        ) from exc
    db.refresh(record)
    return to_student_out(record)


def update_student(
    db: Session,
    *,
    student_id: int,
    payload: StudentUpdateRequest,
) -> StudentOut:
    """Update student metadata while enforcing unique constraints."""
    record = db.get(StudentRecord, student_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student record not found.",
        )

    updates = payload.model_dump(exclude_unset=True)

    if "roll_number" in updates and updates["roll_number"] is not None:
        new_roll = updates["roll_number"]
        conflict = db.scalar(
            select(StudentRecord.id).where(
                StudentRecord.roll_number == new_roll,
                StudentRecord.id != student_id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A student with roll number '{new_roll}' already exists.",
            )

    if "institutional_email" in updates and updates["institutional_email"] is not None:
        new_email = str(updates["institutional_email"]).lower()
        conflict_email = db.scalar(
            select(StudentRecord.id).where(
                func.lower(StudentRecord.institutional_email) == new_email,
                StudentRecord.id != student_id,
            )
        )
        if conflict_email is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A student with this college email already exists.",
            )

    was_active = record.is_active
    for field, val in updates.items():
        setattr(record, field, val)

    # Invalidate active sessions immediately when a student is deactivated.
    if was_active and not record.is_active:
        record.token_version += 1

    db.add(record)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Student update conflicts with an existing unique roll number or email.",
        ) from exc
    db.refresh(record)
    return to_student_out(record)


def set_student_status(
    db: Session,
    *,
    student_id: int,
    is_active: bool,
) -> StudentOut:
    """Activate or deactivate a student without permanently deleting records."""
    record = db.get(StudentRecord, student_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student record not found.",
        )

    if record.is_active and not is_active:
        record.token_version += 1

    record.is_active = is_active
    db.add(record)
    db.commit()
    db.refresh(record)
    return to_student_out(record)


def provision_demo_pin_for_student(
    db: Session,
    *,
    student_id: int,
    pin: str,
    settings: Settings,
) -> StudentOut:
    """Provision an Argon2id demo PIN hash separately from CRUD/import flows."""
    if settings.APP_ENV == "production" or settings.AUTH_MODE != "demo" or not settings.DEMO_AUTH_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo PIN provisioning is strictly disabled outside demo mode.",
        )

    record = db.get(StudentRecord, student_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student record not found.",
        )

    record.verification_hash = hash_secret(pin)
    record.is_demo_record = True
    record.failed_login_attempts = 0
    record.locked_until = None
    db.add(record)
    db.commit()
    db.refresh(record)
    return to_student_out(record)


def build_import_template(fmt: Literal["csv", "xlsx"]) -> tuple[bytes, str, str]:
    """Generate a sample student import template without passwords or PINs."""
    sample_rows = [
        ["25CS101", "Kavya Narayanan", "CSE", 1, "A", "25cs101@demo.campus360.edu", "active"],
        ["24AD102", "Varun Deshpande", "AI & DS", 2, "B", "", "active"],
    ]

    if fmt == "csv":
        buf = StringIO()
        writer = csv.writer(buf)
        writer.writerow(TEMPLATE_HEADERS)
        writer.writerows(sample_rows)
        return (
            buf.getvalue().encode("utf-8"),
            "text/csv; charset=utf-8",
            "campus360_student_import_template.csv",
        )

    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Students"
    ws.append(list(TEMPLATE_HEADERS))
    for row in sample_rows:
        ws.append(row)

    out = BytesIO()
    wb.save(out)
    wb.close()
    return (
        out.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "campus360_student_import_template.xlsx",
    )


def process_student_import(
    db: Session,
    *,
    filename: str,
    raw_bytes: bytes,
    dry_run: bool,
    settings: Settings,
) -> StudentImportSummary:
    """Validate and optionally persist CSV or XLSX student records without PINs."""
    file_type, raw_headers, data_rows = read_validated_tabular_rows(
        filename=filename,
        raw_bytes=raw_bytes,
        max_file_bytes=settings.MAX_IMPORT_FILE_BYTES,
        max_rows=settings.MAX_IMPORT_ROWS,
    )

    if any(h in FORBIDDEN_SECRET_COLUMNS for h in raw_headers if h):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords and PINs are not permitted in student import files.",
        )

    col_map: dict[str, int] = {}
    for idx, header in enumerate(raw_headers):
        canonical = _HEADER_ALIASES.get(header)
        if canonical and canonical not in col_map:
            col_map[canonical] = idx

    required_cols = {"roll_number", "full_name", "department", "academic_year", "section"}
    missing_cols = sorted(required_cols - set(col_map.keys()))
    if missing_cols:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Missing required column(s): {', '.join(missing_cols)}.",
        )

    existing_rolls = set(db.scalars(select(StudentRecord.roll_number)).all())
    existing_emails = {
        email.lower()
        for email in db.scalars(
            select(StudentRecord.institutional_email).where(
                StudentRecord.institutional_email.is_not(None)
            )
        ).all()
        if email
    }

    seen_rolls: set[str] = set()
    seen_emails: set[str] = set()
    errors: list[ImportRowError] = []
    preview_rows: list[ImportPreviewRow] = []
    to_insert: list[StudentRecord] = []

    def _cell(row_vals: list[object], key: str) -> object:
        col_idx = col_map.get(key)
        if col_idx is None or col_idx >= len(row_vals):
            return None
        return row_vals[col_idx]

    for row_num, row_vals in data_rows:
        raw_roll = _cell(row_vals, "roll_number")
        raw_name = _cell(row_vals, "full_name")
        raw_dept = _cell(row_vals, "department")
        raw_year = _cell(row_vals, "academic_year")
        raw_section = _cell(row_vals, "section")
        raw_email = _cell(row_vals, "college_email")
        raw_status = _cell(row_vals, "status")

        roll_preview = normalize_roll_number(str(raw_roll or ""))

        if any(
            has_spreadsheet_formula_prefix(v)
            for v in (raw_roll, raw_name, raw_dept, raw_section, raw_email)
        ):
            msg = "Spreadsheet formula prefix (=, +, @) is not permitted."
            errors.append(ImportRowError(row_number=row_num, roll_number=roll_preview or None, field="row", message=msg))
            preview_rows.append(
                ImportPreviewRow(
                    row_number=row_num,
                    roll_number=roll_preview,
                    full_name=str(raw_name or ""),
                    department=str(raw_dept or ""),
                    academic_year=None,
                    section=str(raw_section or ""),
                    institutional_email=str(raw_email or "") or None,
                    is_active=True,
                    status="error",
                    error_message=msg,
                )
            )
            continue

        try:
            year_val = int(str(raw_year).strip()) if raw_year is not None and str(raw_year).strip() != "" else None
        except ValueError:
            year_val = None

        if year_val is None:
            msg = "Academic year must be an integer between 1 and 6."
            errors.append(ImportRowError(row_number=row_num, roll_number=roll_preview or None, field="academic_year", message=msg))
            preview_rows.append(
                ImportPreviewRow(
                    row_number=row_num,
                    roll_number=roll_preview,
                    full_name=str(raw_name or "").strip(),
                    department=str(raw_dept or "").strip(),
                    academic_year=None,
                    section=str(raw_section or "").strip(),
                    institutional_email=str(raw_email or "").strip() or None,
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
            errors.append(ImportRowError(row_number=row_num, roll_number=roll_preview or None, field="status", message=msg))
            preview_rows.append(
                ImportPreviewRow(
                    row_number=row_num,
                    roll_number=roll_preview,
                    full_name=str(raw_name or "").strip(),
                    department=str(raw_dept or "").strip(),
                    academic_year=year_val,
                    section=str(raw_section or "").strip(),
                    institutional_email=str(raw_email or "").strip() or None,
                    is_active=True,
                    status="error",
                    error_message=msg,
                )
            )
            continue

        try:
            validated = StudentCreateRequest(
                roll_number=str(raw_roll or ""),
                full_name=str(raw_name or ""),
                department=str(raw_dept or ""),
                academic_year=year_val,
                section=str(raw_section or ""),
                institutional_email=raw_email if raw_email is not None else None,
                is_active=is_active_val,
            )
        except ValidationError as exc:
            first_err = exc.errors()[0]
            field_name = ".".join(str(loc) for loc in first_err.get("loc", ("row",)))
            msg = str(first_err.get("msg", "Invalid row data."))
            errors.append(ImportRowError(row_number=row_num, roll_number=roll_preview or None, field=field_name, message=msg))
            preview_rows.append(
                ImportPreviewRow(
                    row_number=row_num,
                    roll_number=roll_preview,
                    full_name=str(raw_name or "").strip(),
                    department=str(raw_dept or "").strip(),
                    academic_year=year_val,
                    section=str(raw_section or "").strip(),
                    institutional_email=str(raw_email or "").strip() or None,
                    is_active=is_active_val,
                    status="error",
                    error_message=msg,
                )
            )
            continue

        if validated.roll_number in existing_rolls or validated.roll_number in seen_rolls:
            source = "file" if validated.roll_number in seen_rolls else "database"
            msg = f"Duplicate roll number '{validated.roll_number}' already exists in {source}."
            errors.append(ImportRowError(row_number=row_num, roll_number=validated.roll_number, field="roll_number", message=msg))
            preview_rows.append(
                ImportPreviewRow(
                    row_number=row_num,
                    roll_number=validated.roll_number,
                    full_name=validated.full_name,
                    department=validated.department,
                    academic_year=validated.academic_year,
                    section=validated.section,
                    institutional_email=validated.institutional_email,
                    is_active=validated.is_active,
                    status="duplicate",
                    error_message=msg,
                )
            )
            continue

        if validated.institutional_email:
            lower_email = validated.institutional_email.lower()
            if lower_email in existing_emails or lower_email in seen_emails:
                msg = f"Duplicate college email '{validated.institutional_email}'."
                errors.append(ImportRowError(row_number=row_num, roll_number=validated.roll_number, field="college_email", message=msg))
                preview_rows.append(
                    ImportPreviewRow(
                        row_number=row_num,
                        roll_number=validated.roll_number,
                        full_name=validated.full_name,
                        department=validated.department,
                        academic_year=validated.academic_year,
                        section=validated.section,
                        institutional_email=validated.institutional_email,
                        is_active=validated.is_active,
                        status="duplicate",
                        error_message=msg,
                    )
                )
                continue
            seen_emails.add(lower_email)

        seen_rolls.add(validated.roll_number)
        preview_rows.append(
            ImportPreviewRow(
                row_number=row_num,
                roll_number=validated.roll_number,
                full_name=validated.full_name,
                department=validated.department,
                academic_year=validated.academic_year,
                section=validated.section,
                institutional_email=validated.institutional_email,
                is_active=validated.is_active,
                status="valid",
            )
        )
        to_insert.append(
            StudentRecord(
                roll_number=validated.roll_number,
                full_name=validated.full_name,
                department=validated.department,
                academic_year=validated.academic_year,
                section=validated.section,
                institutional_email=validated.institutional_email,
                verification_hash=None,
                is_active=validated.is_active,
                is_demo_record=(settings.AUTH_MODE == "demo"),
            )
        )

    imported_count = 0
    if not dry_run and to_insert:
        db.add_all(to_insert)
        db.commit()
        imported_count = len(to_insert)

    return StudentImportSummary(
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
