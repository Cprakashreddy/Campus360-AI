"""Shared FastAPI dependencies for DB sessions, authentication, CSRF, and RBAC."""

from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import decode_session_token, verify_csrf_tokens
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import ManagementUser, StudentRecord


@dataclass(frozen=True)
class AuthContext:
    """Verified server-side identity extracted from HttpOnly JWT session cookie."""

    role: UserRole
    csrf_hash: str
    expires_at: datetime
    student: StudentRecord | None = None
    management: ManagementUser | None = None


def get_current_auth_context(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    """Authenticate current caller using the HttpOnly JWT session cookie."""
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    payload = decode_session_token(token, settings)
    try:
        user_id = int(payload["sub"])
        token_version = int(payload["tv"])
        role = UserRole(payload["role"])
        expires_at = datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc)
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or expired.",
        ) from exc

    csrf_hash = str(payload.get("csrf_hash", ""))

    if role == UserRole.STUDENT:
        student = db.get(StudentRecord, user_id)
        if student is None or not student.is_active or student.token_version != token_version:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session is invalid or expired.",
            )
        return AuthContext(
            role=role,
            csrf_hash=csrf_hash,
            expires_at=expires_at,
            student=student,
        )

    management = db.get(ManagementUser, user_id)
    if management is None or not management.is_active or management.token_version != token_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or expired.",
        )
    return AuthContext(
        role=role,
        csrf_hash=csrf_hash,
        expires_at=expires_at,
        management=management,
    )


def require_csrf(
    request: Request,
    auth: AuthContext = Depends(get_current_auth_context),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    """Enforce CSRF token header/cookie match against JWT-bound digest."""
    header_token = request.headers.get("X-CSRF-Token")
    cookie_token = request.cookies.get(settings.CSRF_COOKIE_NAME)
    if not verify_csrf_tokens(header_token, cookie_token, auth.csrf_hash):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed.",
        )
    return auth


def require_student(auth: AuthContext = Depends(get_current_auth_context)) -> StudentRecord:
    """Ensure caller is an authenticated active student."""
    if auth.role != UserRole.STUDENT or auth.student is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student access required.",
        )
    return auth.student


def require_student_csrf(
    auth: AuthContext = Depends(require_csrf),
) -> StudentRecord:
    """Enforce both student role and CSRF validation on mutating student routes."""
    if auth.role != UserRole.STUDENT or auth.student is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student access required.",
        )
    return auth.student


def require_management(auth: AuthContext = Depends(get_current_auth_context)) -> ManagementUser:
    """Ensure caller is an authenticated active management user."""
    if auth.role != UserRole.MANAGEMENT or auth.management is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Management access required.",
        )
    return auth.management


def require_management_csrf(
    auth: AuthContext = Depends(require_csrf),
) -> ManagementUser:
    """Enforce both management role and CSRF validation on mutating routes."""
    if auth.role != UserRole.MANAGEMENT or auth.management is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Management access required.",
        )
    return auth.management


__all__ = [
    "AuthContext",
    "Settings",
    "get_current_auth_context",
    "get_db",
    "get_settings",
    "require_csrf",
    "require_management",
    "require_management_csrf",
    "require_student",
]
