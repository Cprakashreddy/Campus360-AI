"""Authentication services for Student and Management portals."""

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    DUMMY_ARGON2_HASH,
    ensure_utc,
    is_valid_roll_number,
    normalize_roll_number,
    verify_secret,
)
from app.models.enums import UserRole
from app.models.user import ManagementUser, StudentRecord
from app.schemas.auth import AuthSessionResponse, ManagementSessionUser, StudentSessionUser

GENERIC_AUTH_ERROR = "Invalid credentials or account is inactive."


def ensure_auth_mode_ready(settings: Settings) -> None:
    """Separate demo auth from production and fail closed when production lacks a provider."""
    if settings.AUTH_MODE == "production":
        if not settings.PRODUCTION_AUTH_PROVIDER_CONFIGURED:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Production institutional authentication provider is not configured.",
            )
        return

    if settings.APP_ENV == "production" or not settings.DEMO_AUTH_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo authentication is disabled.",
        )


def _record_failed_attempt(
    db: Session,
    record: StudentRecord | ManagementUser,
    settings: Settings,
) -> None:
    """Increment failed login attempts and apply temporary lockout at threshold."""
    now = datetime.now(timezone.utc)
    record.failed_login_attempts += 1
    if record.failed_login_attempts >= settings.AUTH_LOCKOUT_THRESHOLD:
        record.locked_until = now + timedelta(minutes=settings.AUTH_LOCKOUT_MINUTES)
    db.add(record)
    db.commit()


def _is_locked(record: StudentRecord | ManagementUser) -> bool:
    """Return True if account is currently inside a brute-force lockout window."""
    locked_until = ensure_utc(record.locked_until)
    if locked_until is None:
        return False
    return locked_until > datetime.now(timezone.utc)


def authenticate_student(
    db: Session,
    *,
    roll_number: str,
    pin: str,
    settings: Settings,
) -> StudentRecord:
    """Verify student roll number and Argon2id PIN hash without leaking account existence."""
    ensure_auth_mode_ready(settings)

    normalized_roll = normalize_roll_number(roll_number)
    if not is_valid_roll_number(normalized_roll):
        verify_secret(pin, DUMMY_ARGON2_HASH)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_ERROR,
        )

    student = db.scalar(
        select(StudentRecord).where(StudentRecord.roll_number == normalized_roll)
    )

    if student is None or not student.verification_hash:
        verify_secret(pin, DUMMY_ARGON2_HASH)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_ERROR,
        )

    if _is_locked(student):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please try again later.",
        )

    pin_matches = verify_secret(pin, student.verification_hash)
    if not pin_matches:
        _record_failed_attempt(db, student, settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_ERROR,
        )

    if not student.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_ERROR,
        )

    if student.failed_login_attempts > 0 or student.locked_until is not None:
        student.failed_login_attempts = 0
        student.locked_until = None
        db.add(student)
        db.commit()
        db.refresh(student)

    return student


def authenticate_management(
    db: Session,
    *,
    identifier: str,
    password: str,
    settings: Settings,
) -> ManagementUser:
    """Verify management email/username and Argon2id password hash."""
    ensure_auth_mode_ready(settings)

    normalized_id = identifier.strip().lower()
    management = db.scalar(
        select(ManagementUser).where(
            or_(
                func.lower(ManagementUser.email) == normalized_id,
                func.lower(ManagementUser.username) == normalized_id,
            )
        )
    )

    if management is None or not management.password_hash:
        verify_secret(password, DUMMY_ARGON2_HASH)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_ERROR,
        )

    if _is_locked(management):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please try again later.",
        )

    password_matches = verify_secret(password, management.password_hash)
    if not password_matches:
        _record_failed_attempt(db, management, settings)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_ERROR,
        )

    if not management.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_ERROR,
        )

    if management.failed_login_attempts > 0 or management.locked_until is not None:
        management.failed_login_attempts = 0
        management.locked_until = None
        db.add(management)
        db.commit()
        db.refresh(management)

    return management


def build_session_response(
    *,
    role: UserRole,
    settings: Settings,
    csrf_token: str,
    expires_at: datetime,
    student: StudentRecord | None = None,
    management: ManagementUser | None = None,
) -> AuthSessionResponse:
    """Serialize authenticated student or management profile cleanly."""
    student_user = None
    management_user = None

    if role == UserRole.STUDENT and student is not None:
        student_user = StudentSessionUser(
            id=student.id,
            roll_number=student.roll_number,
            full_name=student.full_name,
            department=student.department,
            academic_year=student.academic_year,
            section=student.section,
            institutional_email=student.institutional_email,
            is_active=student.is_active,
            is_demo_record=student.is_demo_record,
        )
    elif role == UserRole.MANAGEMENT and management is not None:
        management_user = ManagementSessionUser(
            id=management.id,
            staff_id=management.staff_id,
            username=management.username,
            email=management.email,
            full_name=management.full_name,
            department=management.department,
            role_title=management.role_title,
            is_active=management.is_active,
            is_demo_record=management.is_demo_record,
        )

    return AuthSessionResponse(
        authenticated=True,
        role=role,
        auth_mode=settings.AUTH_MODE,
        csrf_token=csrf_token,
        expires_at=expires_at,
        student=student_user,
        management=management_user,
    )
