"""FastAPI application entrypoint for Campus360 AI."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from app.api.deps import Settings, get_db, get_settings
from app.api.v1.endpoints.health import read_health
from app.api.v1.router import api_router
from app.db.init_db import init_db
from app.schemas.health import HealthResponse


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize SQLAlchemy database schema cleanly on startup."""
    init_db()
    yield


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.APP_NAME,
        description="QR-Based Online Complaint System — Scan. Report. Resolve.",
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "X-CSRF-Token"],
        expose_headers=["Content-Disposition"],
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        active_settings = application.dependency_overrides.get(get_settings, get_settings)()
        if active_settings.SECURITY_HEADERS_ENABLED:
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
            response.headers.setdefault(
                "Permissions-Policy",
                "camera=(self), microphone=(), geolocation=()",
            )
            if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
                response.headers.setdefault(
                    "Content-Security-Policy",
                    "default-src 'self'; frame-ancestors 'none'",
                )
            if active_settings.APP_ENV == "production" and active_settings.ENABLE_HSTS:
                response.headers.setdefault(
                    "Strict-Transport-Security",
                    "max-age=31536000; includeSubDomains",
                )
        return response

    application.include_router(api_router, prefix="/api/v1")

    @application.get("/", tags=["meta"])
    def read_root() -> dict[str, str]:
        return {
            "service": settings.APP_NAME,
            "tagline": settings.APP_TAGLINE,
            "phase": settings.CURRENT_PHASE,
            "health_url": "/api/v1/health",
            "docs_url": "/docs",
        }

    @application.get("/health", response_model=HealthResponse, tags=["health"])
    def read_root_health(
        db: Session = Depends(get_db),
        cfg: Settings = Depends(get_settings),
    ) -> HealthResponse | JSONResponse:
        return read_health(db=db, settings=cfg)

    return application


app = create_app()
