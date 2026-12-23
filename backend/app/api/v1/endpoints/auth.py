"""Authentication API endpoints for Student and Management sessions."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import (
    AuthContext,
    Settings,
    get_current_auth_context,
    get_db,
    get_settings,
    require_csrf,
)
from app.core.rate_limit import enforce_auth_rate_limit
from app.core.security import (
    clear_auth_cookies,
    create_session_token,
    generate_csrf_token,
    set_auth_cookies,
)
from app.models.enums import UserRole
from app.core.oidc import InstitutionalOIDCProvider
from app.schemas.platform import OidcProviderStatusOut
from app.schemas.auth import (
    AuthSessionResponse,
    LogoutResponse,
    ManagementLoginRequest,
    StudentLoginRequest,
)
from app.services.auth_service import (
    authenticate_management,
    authenticate_student,
    build_session_response,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/student/login",
    response_model=AuthSessionResponse,
    summary="Authenticate student with roll number and demo verification PIN",
)
def student_login(
    payload: StudentLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    enforce_auth_rate_limit(
        request,
        scope="student_login",
        identifier=payload.roll_number,
        settings=settings,
    )
    student = authenticate_student(
        db,
        roll_number=payload.roll_number,
        pin=payload.pin,
        settings=settings,
    )
    csrf_token = generate_csrf_token()
    session_token, expires_at = create_session_token(
        subject_id=student.id,
        role=UserRole.STUDENT,
        token_version=student.token_version,
        csrf_token=csrf_token,
        settings=settings,
    )
    set_auth_cookies(
        response,
        session_token=session_token,
        csrf_token=csrf_token,
        settings=settings,
    )
    return build_session_response(
        role=UserRole.STUDENT,
        settings=settings,
        csrf_token=csrf_token,
        expires_at=expires_at,
        student=student,
    )


@router.post(
    "/management/login",
    response_model=AuthSessionResponse,
    summary="Authenticate management user with email or username and password",
)
def management_login(
    payload: ManagementLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    enforce_auth_rate_limit(
        request,
        scope="management_login",
        identifier=payload.identifier,
        settings=settings,
    )
    management = authenticate_management(
        db,
        identifier=payload.identifier,
        password=payload.password,
        settings=settings,
    )
    csrf_token = generate_csrf_token()
    session_token, expires_at = create_session_token(
        subject_id=management.id,
        role=UserRole.MANAGEMENT,
        token_version=management.token_version,
        csrf_token=csrf_token,
        settings=settings,
    )
    set_auth_cookies(
        response,
        session_token=session_token,
        csrf_token=csrf_token,
        settings=settings,
    )
    return build_session_response(
        role=UserRole.MANAGEMENT,
        settings=settings,
        csrf_token=csrf_token,
        expires_at=expires_at,
        management=management,
    )


@router.get(
    "/me",
    response_model=AuthSessionResponse,
    summary="Return currently authenticated Student or Management session",
)
def read_current_session(
    request: Request,
    auth: AuthContext = Depends(get_current_auth_context),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    csrf_token = request.cookies.get(settings.CSRF_COOKIE_NAME) or ""
    return build_session_response(
        role=auth.role,
        settings=settings,
        csrf_token=csrf_token,
        expires_at=auth.expires_at,
        student=auth.student,
        management=auth.management,
    )


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Revoke server session token version and clear auth cookies",
)
def logout(
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LogoutResponse:
    if auth.role == UserRole.STUDENT and auth.student is not None:
        auth.student.token_version += 1
        db.add(auth.student)
        db.commit()
    elif auth.role == UserRole.MANAGEMENT and auth.management is not None:
        auth.management.token_version += 1
        db.add(auth.management)
        db.commit()

    clear_auth_cookies(response, settings)
    return LogoutResponse(message="Logged out successfully.")


@router.get(
    "/sso/status",
    response_model=OidcProviderStatusOut,
    summary="Report institutional OIDC/SSO readiness without exposing client secrets",
)
def sso_provider_status(
    settings: Settings = Depends(get_settings),
) -> OidcProviderStatusOut:
    provider = InstitutionalOIDCProvider(settings)
    return OidcProviderStatusOut(
        provider_configured=provider.is_configured,
        provider_name=settings.PRODUCTION_AUTH_PROVIDER_NAME,
        issuer_url=settings.OIDC_ISSUER_URL.strip() or None,
        fail_closed_in_production=not settings.PRODUCTION_AUTH_PROVIDER_CONFIGURED,
        requirements_checklist=provider.build_readiness_checklist(),
    )
