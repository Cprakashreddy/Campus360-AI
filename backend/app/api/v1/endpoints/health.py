"""Backend health-check endpoint verifying FastAPI and SQLAlchemy database health."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import Settings, get_db, get_settings
from app.core.security import build_security_posture
from app.db.session import check_db_health
from app.schemas.health import DatabaseHealth, HealthResponse, SecurityPosture

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Verify API and database connectivity",
)
def read_health(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse | JSONResponse:
    """Return service status, SQLAlchemy database health, and safe security metadata."""
    db_ok, dialect, table_count = check_db_health(db)
    security_meta = build_security_posture(settings)

    payload = HealthResponse(
        status="healthy" if db_ok else "degraded",
        service=settings.APP_NAME,
        tagline=settings.APP_TAGLINE,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        phase=settings.CURRENT_PHASE,
        timestamp_utc=datetime.now(timezone.utc),
        database=DatabaseHealth(
            status="connected" if db_ok else "error",
            dialect=dialect,
            tables_count=table_count,
        ),
        security=SecurityPosture(**security_meta),
    )

    if not db_ok:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(mode="json"),
        )
    return payload
