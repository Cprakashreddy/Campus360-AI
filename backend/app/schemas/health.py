"""Health-check response schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    """Database connectivity status without leaking connection secrets."""

    status: Literal["connected", "error"]
    dialect: str
    tables_count: int = Field(ge=0)


class SecurityPosture(BaseModel):
    """Publicly safe summary of active authentication and QR configuration."""

    auth_mode: Literal["demo", "production"]
    demo_auth_enabled: bool
    supported_roles: list[str]
    roll_number_only_login_allowed: bool
    qr_base_url_mobile_ready: bool


class HealthResponse(BaseModel):
    """Top-level payload returned by GET /api/v1/health."""

    status: Literal["healthy", "degraded"]
    service: str
    tagline: str
    version: str
    environment: str
    phase: str
    timestamp_utc: datetime
    database: DatabaseHealth
    security: SecurityPosture
