"""Security primitives: Argon2id hashing, signed JWT sessions, and CSRF verification."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
from typing import Any
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import HTTPException, Response, status
import jwt
from jwt import InvalidTokenError

from app.core.config import Settings
from app.models.enums import UserRole

# Strictly two roles in Campus360 AI; no faculty portal exists.
SUPPORTED_ROLES: tuple[str, ...] = ("student", "management")

ROLL_NUMBER_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9-]{2,30}[A-Z0-9]$")

# Argon2id is the default Type.ID in argon2-cffi PasswordHasher.
_password_hasher = PasswordHasher()
DUMMY_ARGON2_HASH: str = _password_hasher.hash("campus360-dummy-timing-guard-secret")


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Attach UTC tzinfo when reading naive datetimes back from SQLite."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def normalize_roll_number(raw_roll: str) -> str:
    """Trim and uppercase student roll numbers consistently."""
    return raw_roll.strip().upper()


def is_valid_roll_number(roll_number: str) -> bool:
    """Validate normalized roll number shape."""
    return bool(ROLL_NUMBER_PATTERN.match(roll_number))


def hash_secret(plain_secret: str) -> str:
    """Hash a password or personal PIN using Argon2id."""
    return _password_hasher.hash(plain_secret)


def verify_secret(plain_secret: str, secret_hash: str) -> bool:
    """Verify a plaintext password or PIN against an Argon2id hash."""
    if not plain_secret or not secret_hash:
        return False
    try:
        return bool(_password_hasher.verify(secret_hash, plain_secret))
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def generate_csrf_token() -> str:
    """Generate a cryptographically random CSRF token."""
    return secrets.token_urlsafe(32)


def hash_csrf_token(csrf_token: str) -> str:
    """Return SHA-256 hex digest for binding CSRF token into signed JWT claims."""
    return hashlib.sha256(csrf_token.encode("utf-8")).hexdigest()


def verify_csrf_tokens(header_token: str | None, cookie_token: str | None, expected_hash: str) -> bool:
    """Constant-time double-submit + JWT-bound CSRF validation."""
    if not header_token or not cookie_token or not expected_hash:
        return False
    if not hmac.compare_digest(header_token, cookie_token):
        return False
    computed_hash = hash_csrf_token(header_token)
    return hmac.compare_digest(computed_hash, expected_hash)


def create_session_token(
    *,
    subject_id: int,
    role: UserRole,
    token_version: int,
    csrf_token: str,
    settings: Settings,
    expires_delta: timedelta | None = None,
) -> tuple[str, datetime]:
    """Create a signed JWT session token bound to token_version and CSRF digest."""
    now = datetime.now(timezone.utc)
    lifetime = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expires_at = now + lifetime

    payload: dict[str, Any] = {
        "sub": str(subject_id),
        "role": role.value,
        "tv": token_version,
        "csrf_hash": hash_csrf_token(csrf_token),
        "jti": uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    encoded = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return encoded, expires_at


def decode_session_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate JWT signature, expiration, and required claims."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "role", "tv", "csrf_hash", "exp", "iat"]},
        )
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or expired.",
        ) from exc

    if payload.get("role") not in SUPPORTED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session role is invalid.",
        )
    return payload


def set_auth_cookies(
    response: Response,
    *,
    session_token: str,
    csrf_token: str,
    settings: Settings,
) -> None:
    """Attach HttpOnly session cookie and readable CSRF cookie."""
    max_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    secure_flag = settings.effective_cookie_secure

    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=session_token,
        max_age=max_age,
        httponly=True,
        secure=secure_flag,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=secure_flag,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    """Clear session and CSRF cookies on logout."""
    secure_flag = settings.effective_cookie_secure
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        path="/",
        samesite=settings.COOKIE_SAMESITE,
        secure=secure_flag,
    )
    response.delete_cookie(
        key=settings.CSRF_COOKIE_NAME,
        path="/",
        samesite=settings.COOKIE_SAMESITE,
        secure=secure_flag,
    )


def build_security_posture(settings: Settings) -> dict[str, object]:
    """Return non-sensitive security posture metadata for health diagnostics."""
    return {
        "auth_mode": settings.AUTH_MODE,
        "demo_auth_enabled": settings.DEMO_AUTH_ENABLED,
        "supported_roles": list(SUPPORTED_ROLES),
        "roll_number_only_login_allowed": False,
        "qr_base_url_mobile_ready": settings.is_qr_base_url_mobile_ready,
    }
