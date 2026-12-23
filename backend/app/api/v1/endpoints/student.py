"""Student-only protected dashboard, facility QR lookup, and complaint tracking endpoints."""

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.api.deps import Settings, get_db, get_settings, require_student, require_student_csrf
from app.core.rate_limit import (
    enforce_ai_suggest_rate_limit,
    enforce_complaint_rate_limit,
    enforce_qr_decode_rate_limit,
)
from app.models.enums import ComplaintStatus
from app.models.user import StudentRecord
from app.schemas.ai import StudentAISuggestCategoryOut, StudentAISuggestCategoryRequest
from app.schemas.auth import StudentSessionUser
from app.schemas.complaint import (
    ComplaintCreateValidated,
    ComplaintStatusLogOut,
    ComplaintSubmissionResponse,
    ComplaintSummaryOut,
    StudentComplaintConfirmRequest,
    StudentComplaintDetailOut,
    StudentComplaintListResponse,
    StudentComplaintReopenRequest,
    StudentComplaintStatsOut,
)
from app.schemas.facility import StudentFacilityOut
from app.schemas.platform import StudentHelpItemOut
from app.services.ai_service import suggest_category_for_student
from app.services.complaint_service import (
    confirm_complaint_resolution_by_student,
    create_complaint,
    get_student_complaint_detail,
    get_student_complaint_history,
    get_student_complaint_stats,
    list_student_complaints,
    reopen_complaint_by_student,
)
from app.services.evidence_service import prepare_evidence_uploads, validate_and_sanitize_image
from app.services.facility_service import resolve_facility_for_student
from app.services.notification_service import list_notifications_for_student
from app.services.qr_service import decode_qr_facility_code_from_image

router = APIRouter(prefix="/student", tags=["student"])


class UpcomingFeatureInfo(BaseModel):
    key: str
    title: str
    phase: str
    description: str


class StudentDashboardResponse(BaseModel):
    student: StudentSessionUser
    stats: StudentComplaintStatsOut
    unread_notifications_count: int
    recent_complaints: list[ComplaintSummaryOut]
    upcoming_modules: list[UpcomingFeatureInfo]


@router.get(
    "/overview",
    response_model=StudentDashboardResponse,
    summary="Authenticated student dashboard profile, complaint stats, recent complaints, and notification count",
)
def read_student_overview(
    student: StudentRecord = Depends(require_student),
    db: Session = Depends(get_db),
) -> StudentDashboardResponse:
    stats = get_student_complaint_stats(db, student.id)
    recent_res = list_student_complaints(db, student_id=student.id, page=1, page_size=5)
    notif_res = list_notifications_for_student(
        db, student_id=student.id, unread_only=True, page=1, page_size=1
    )
    return StudentDashboardResponse(
        student=StudentSessionUser(
            id=student.id,
            roll_number=student.roll_number,
            full_name=student.full_name,
            department=student.department,
            academic_year=student.academic_year,
            section=student.section,
            institutional_email=student.institutional_email,
            is_active=student.is_active,
            is_demo_record=student.is_demo_record,
        ),
        stats=stats,
        unread_notifications_count=notif_res.unread_count,
        recent_complaints=recent_res.items,
        upcoming_modules=[],
    )


@router.get(
    "/help",
    response_model=list[StudentHelpItemOut],
    summary="Fetch step-by-step QR complaint workflow & emergency guidance for students",
)
def read_student_help_instructions(
    _student: StudentRecord = Depends(require_student),
) -> list[StudentHelpItemOut]:
    return [
        StudentHelpItemOut(
            step=1,
            title="Scan the Campus Location QR Code",
            detail="Point your smartphone camera at the printed Campus360 AI QR label in the classroom, lab, or facility and tap the link to open the verified facility page.",
        ),
        StudentHelpItemOut(
            step=2,
            title="Verify Your Student Identity",
            detail="Enter your normalized college roll number and personal verification PIN (demo mode) or institutional SSO session. Roll number alone never grants portal access.",
        ),
        StudentHelpItemOut(
            step=3,
            title="Register Your Complaint & Optional Evidence",
            detail="Select the issue category (or click Suggest Category for an advisory local AI recommendation), describe the problem clearly, attach up to 3 photos (JPEG/PNG/WebP <= 5 MB), and submit. Location details are locked automatically from the QR code.",
        ),
        StudentHelpItemOut(
            step=4,
            title="Track Status & Progress Notes",
            detail="Open My Complaints or click notifications to view ticket milestones (Submitted -> Under Review -> Assigned -> In Progress -> Resolved) and public department progress updates.",
        ),
        StudentHelpItemOut(
            step=5,
            title="Confirm Resolution or Reopen",
            detail="Once Management resolves your ticket and uploads completion notes/photos, inspect the fix and submit a 1-5 star rating to close the complaint, or choose Issue Not Resolved with a reason to reopen it.",
        ),
        StudentHelpItemOut(
            step=6,
            title="Immediate Emergency Disclaimer",
            detail="Campus360 AI is not a substitute for emergency services. For active fire, electric shock, gas leaks, structural danger, or urgent personal safety threats, contact campus security and emergency responders immediately.",
        ),
    ]


@router.get(
    "/facilities/{facility_code}",
    response_model=StudentFacilityOut,
    summary="Resolve active campus facility details from a scanned QR facility_code",
)
def read_student_facility(
    facility_code: str,
    _student: StudentRecord = Depends(require_student),
    db: Session = Depends(get_db),
) -> StudentFacilityOut:
    return resolve_facility_for_student(db, facility_code)


@router.post(
    "/qr/decode",
    response_model=StudentFacilityOut,
    summary="Decode a photographed or uploaded Campus360 facility QR image and resolve the location",
)
async def decode_student_qr_image(
    request: Request,
    file: UploadFile = File(...),
    student: StudentRecord = Depends(require_student_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StudentFacilityOut:
    enforce_qr_decode_rate_limit(request, student_id=student.id, settings=settings)
    raw_bytes = await file.read(settings.MAX_EVIDENCE_IMAGE_BYTES + 1)
    if len(raw_bytes) > settings.MAX_EVIDENCE_IMAGE_BYTES:
        max_mb = settings.MAX_EVIDENCE_IMAGE_BYTES / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"QR image must be {max_mb:.0f} MB or smaller.",
        )

    sanitized = validate_and_sanitize_image(
        raw_bytes=raw_bytes,
        original_filename=file.filename,
        settings=settings,
    )
    facility_code = decode_qr_facility_code_from_image(sanitized.file_bytes)
    return resolve_facility_for_student(db, facility_code)


@router.get(
    "/complaints/stats",
    response_model=StudentComplaintStatsOut,
    summary="Fetch real database complaint statistics for the authenticated student",
)
def read_student_complaint_stats(
    student: StudentRecord = Depends(require_student),
    db: Session = Depends(get_db),
) -> StudentComplaintStatsOut:
    return get_student_complaint_stats(db, student.id)


@router.get(
    "/complaints",
    response_model=StudentComplaintListResponse,
    summary="Search, filter, and paginate complaints submitted by the authenticated student",
)
def read_student_complaints(
    search: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=64),
    status_filter: ComplaintStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    student: StudentRecord = Depends(require_student),
    db: Session = Depends(get_db),
) -> StudentComplaintListResponse:
    return list_student_complaints(
        db,
        student_id=student.id,
        search=search,
        category=category,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/complaints",
    response_model=ComplaintSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a complaint for a QR-verified campus facility with optional evidence photos",
)
async def submit_student_complaint(
    request: Request,
    facility_code: str = Form(...),
    category: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    idempotency_key: str | None = Form(default=None),
    files: list[UploadFile] = File(default=[]),
    student: StudentRecord = Depends(require_student_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    enforce_complaint_rate_limit(request, student_id=student.id, settings=settings)

    try:
        validated = ComplaintCreateValidated(
            facility_code=facility_code,
            category=category,
            title=title,
            description=description,
            idempotency_key=idempotency_key,
        )
    except ValidationError as exc:
        first_err = exc.errors()[0] if exc.errors() else {"msg": "Invalid complaint form input."}
        raw_msg = str(first_err.get("msg", "Invalid complaint form input."))
        clean_msg = raw_msg.removeprefix("Value error, ").strip()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=clean_msg,
        ) from exc

    prepared_files = await prepare_evidence_uploads(files, settings)
    detail_out, idempotent_replay = create_complaint(
        db,
        student=student,
        payload=validated,
        prepared_files=prepared_files,
        settings=settings,
    )
    response_payload = ComplaintSubmissionResponse(
        idempotent_replay=idempotent_replay,
        complaint=detail_out,
    )
    return JSONResponse(
        status_code=status.HTTP_200_OK if idempotent_replay else status.HTTP_201_CREATED,
        content=jsonable_encoder(response_payload),
    )


@router.get(
    "/complaints/{complaint_reference}",
    response_model=StudentComplaintDetailOut,
    summary="Fetch full complaint details and attachments owned by the authenticated student",
)
def read_student_complaint_detail(
    complaint_reference: str,
    student: StudentRecord = Depends(require_student),
    db: Session = Depends(get_db),
) -> StudentComplaintDetailOut:
    return get_student_complaint_detail(
        db,
        student_id=student.id,
        complaint_reference=complaint_reference,
    )


@router.get(
    "/complaints/{complaint_reference}/history",
    response_model=list[ComplaintStatusLogOut],
    summary="Fetch chronological status audit history for a student's own complaint",
)
def read_student_complaint_history(
    complaint_reference: str,
    student: StudentRecord = Depends(require_student),
    db: Session = Depends(get_db),
) -> list[ComplaintStatusLogOut]:
    return get_student_complaint_history(
        db,
        student_id=student.id,
        complaint_reference=complaint_reference,
    )


@router.post(
    "/complaints/{complaint_reference}/confirm",
    response_model=StudentComplaintDetailOut,
    summary="Confirm complaint resolution, submit 1-5 feedback, and close ticket atomically",
)
def confirm_student_complaint_resolution(
    complaint_reference: str,
    payload: StudentComplaintConfirmRequest,
    student: StudentRecord = Depends(require_student_csrf),
    db: Session = Depends(get_db),
) -> StudentComplaintDetailOut:
    return confirm_complaint_resolution_by_student(
        db,
        student=student,
        complaint_reference=complaint_reference,
        payload=payload,
    )


@router.post(
    "/complaints/{complaint_reference}/reopen",
    response_model=StudentComplaintDetailOut,
    summary="Reopen a resolved complaint with a mandatory reason when issue persists",
)
def reopen_student_complaint(
    complaint_reference: str,
    payload: StudentComplaintReopenRequest,
    student: StudentRecord = Depends(require_student_csrf),
    db: Session = Depends(get_db),
) -> StudentComplaintDetailOut:
    return reopen_complaint_by_student(
        db,
        student=student,
        complaint_reference=complaint_reference,
        payload=payload,
    )


@router.post(
    "/ai/suggest-category",
    response_model=StudentAISuggestCategoryOut,
    summary="Optional local CPU ML suggestion for complaint category during submission",
)
def suggest_student_complaint_category(
    request: Request,
    payload: StudentAISuggestCategoryRequest,
    student: StudentRecord = Depends(require_student_csrf),
    settings: Settings = Depends(get_settings),
) -> StudentAISuggestCategoryOut:
    enforce_ai_suggest_rate_limit(request, student_id=student.id)
    return suggest_category_for_student(
        title=payload.title,
        description=payload.description,
        settings=settings,
    )
