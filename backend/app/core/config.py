"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed environment settings with startup safety guardrails."""

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), str(ROOT_DIR / ".env")),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "Campus360 AI"
    APP_TAGLINE: str = "Scan. Report. Resolve."
    APP_VERSION: str = "1.0.0"
    CURRENT_PHASE: str = "Phase 7-8 - Analytics, Notifications, Reports & Production Readiness"
    APP_ENV: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = True

    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = Field(default=8000, ge=1, le=65535)
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    DATABASE_URL: str = "sqlite:///./data/campus360.db"

    # Security and authentication separation
    AUTH_MODE: Literal["demo", "production"] = "demo"
    DEMO_AUTH_ENABLED: bool = True
    PRODUCTION_AUTH_PROVIDER_CONFIGURED: bool = False
    PRODUCTION_AUTH_PROVIDER_NAME: str = "unconfigured"

    JWT_SECRET_KEY: str = "CHANGE_ME_USE_AT_LEAST_32_RANDOM_CHARACTERS"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, ge=1, le=1440)

    # Cookie & CSRF protection
    SESSION_COOKIE_NAME: str = "campus360_session"
    CSRF_COOKIE_NAME: str = "campus360_csrf"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # Rate limiting & brute-force lockout protection
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=60, ge=1, le=10000)
    AUTH_RATE_LIMIT_MAX_ATTEMPTS: int = Field(default=8, ge=1, le=1000)
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=5, le=3600)
    AUTH_LOCKOUT_THRESHOLD: int = Field(default=5, ge=2, le=50)
    AUTH_LOCKOUT_MINUTES: int = Field(default=15, ge=1, le=1440)

    # Bulk import limits
    MAX_IMPORT_FILE_BYTES: int = Field(default=2 * 1024 * 1024, ge=1024, le=20 * 1024 * 1024)
    MAX_IMPORT_ROWS: int = Field(default=2000, ge=1, le=50000)

    # Development-only seed values (never hardcoded in source; loaded from env)
    SEED_DEV_MANAGEMENT_EMAIL: str | None = None
    SEED_DEV_MANAGEMENT_USERNAME: str | None = None
    SEED_DEV_MANAGEMENT_PASSWORD: str | None = None
    SEED_DEV_MANAGEMENT_FULL_NAME: str = "Campus Operations Admin"
    SEED_DEV_STUDENT_DEFAULT_PIN: str | None = None

    # QR base URL configuration (must be reachable by student smartphones)
    PUBLIC_APP_BASE_URL: str = "http://192.168.1.50:3000"
    QR_SIGNING_SECRET: str = "CHANGE_ME_GENERATE_RANDOM_QR_HMAC_SECRET"

    UPLOAD_DIR: str = "./data/uploads"
    COMPLAINT_UPLOAD_DIR: str = "./data/uploads/complaints"
    QR_OUTPUT_DIR: str = "./data/qr_codes"

    # Evidence image upload guardrails (Phase 4)
    MAX_EVIDENCE_IMAGES_PER_COMPLAINT: int = Field(default=3, ge=1, le=10)
    MAX_EVIDENCE_IMAGE_BYTES: int = Field(default=5 * 1024 * 1024, ge=1024, le=20 * 1024 * 1024)
    MAX_EVIDENCE_IMAGE_DIMENSION: int = Field(default=4096, ge=256, le=10000)
    MAX_EVIDENCE_IMAGE_PIXELS: int = Field(default=16_000_000, ge=100_000, le=100_000_000)

    # Complaint submission rate limiting
    COMPLAINT_RATE_LIMIT_MAX_ATTEMPTS: int = Field(default=15, ge=1, le=500)
    COMPLAINT_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=300, ge=10, le=86400)

    # Local AI & NLP runtime configuration (Phase 6; CPU-only, no external paid APIs)
    AI_ARTIFACTS_DIR: str = "./ml/artifacts"
    AI_EVALUATION_DIR: str = "./ml/evaluation"
    AI_CONFIDENCE_THRESHOLD: float = Field(default=0.55, ge=0.05, le=0.99)
    AI_DUPLICATE_SIMILARITY_THRESHOLD: float = Field(default=0.60, ge=0.10, le=0.99)
    AI_FALLBACK_DUPLICATE_THRESHOLD: float = Field(default=0.28, ge=0.10, le=0.99)
    AI_MAX_DUPLICATE_CANDIDATES: int = Field(default=5, ge=1, le=20)
    AI_INFERENCE_TIMEOUT_MS: int = Field(default=5000, ge=250, le=30000)
    AI_EMBEDDING_MODEL_NAME: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    AI_ALLOW_LOCAL_EMBEDDINGS: bool = True

    # Phase 7 Optional SMTP Email Notifications (disabled by default; simulated in dev)
    SMTP_ENABLED: bool = False
    SMTP_HOST: str = ""
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "no-reply@demo.campus360.edu"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = Field(default=10, ge=2, le=60)
    SMTP_ALLOW_REAL_DELIVERY: bool = False

    # Phase 7 Academic Period & Report Bounds
    ACADEMIC_PERIOD_LABEL: str = "2026-2027 Academic Session"
    ACADEMIC_PERIOD_START: str = "2026-07-01"
    ACADEMIC_PERIOD_END: str = "2027-06-30"
    MAX_REPORT_EXPORT_ROWS: int = Field(default=5000, ge=100, le=50000)

    # Phase 8 Redis Rate Limiter & Security Headers
    REDIS_URL: str | None = None
    RATE_LIMIT_BACKEND: Literal["memory", "redis"] = "memory"
    RATE_LIMIT_FAIL_CLOSED_ON_REDIS_ERROR: bool = False
    SECURITY_HEADERS_ENABLED: bool = True
    ENABLE_HSTS: bool = False

    # Phase 8 Institutional OIDC/SSO Interface (fails closed until configured)
    OIDC_ISSUER_URL: str = ""
    OIDC_CLIENT_ID: str = ""
    OIDC_AUDIENCE: str = ""
    OIDC_JWKS_URL: str = ""
    OIDC_REDIRECT_URI: str = ""

    @property
    def ai_artifacts_path(self) -> Path:
        raw = Path(self.AI_ARTIFACTS_DIR)
        return (BACKEND_DIR / raw).resolve() if not raw.is_absolute() else raw.resolve()

    @property
    def ai_evaluation_path(self) -> Path:
        raw = Path(self.AI_EVALUATION_DIR)
        return (BACKEND_DIR / raw).resolve() if not raw.is_absolute() else raw.resolve()

    @property
    def complaint_upload_path(self) -> Path:
        """Resolve private complaint evidence storage directory against backend root."""
        raw = Path(self.COMPLAINT_UPLOAD_DIR)
        if not raw.is_absolute():
            return (BACKEND_DIR / raw).resolve()
        return raw.resolve()

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def effective_cookie_secure(self) -> bool:
        """Enforce Secure cookies in production while supporting HTTP in local dev."""
        return True if self.APP_ENV == "production" else self.COOKIE_SECURE

    @property
    def is_qr_base_url_mobile_ready(self) -> bool:
        """Return True when PUBLIC_APP_BASE_URL avoids loopback/localhost hosts."""
        parsed = urlparse(self.PUBLIC_APP_BASE_URL.strip())
        host = (parsed.hostname or "").lower()
        return bool(
            parsed.scheme in {"http", "https"}
            and host
            and host not in {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
        )

    @field_validator("DEBUG", mode="before")
    @classmethod
    def coerce_host_debug_flag(cls, value: object) -> bool:
        """Handle Windows/IDE parent env values such as DEBUG=release safely (fail-safe to False)."""
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on", "debug", "dev", "development"}:
                return True
            if normalized in {"0", "false", "no", "off", "release", "prod", "production"}:
                return False
            return False
        return False

    @model_validator(mode="after")
    def validate_security_separation(self) -> "Settings":
        """Enforce strict separation between demo and production environments."""
        if self.APP_ENV == "production":
            if self.DEMO_AUTH_ENABLED or self.AUTH_MODE == "demo":
                raise ValueError(
                    "Demo authentication cannot be enabled when APP_ENV='production'. "
                    "Set AUTH_MODE='production' and DEMO_AUTH_ENABLED='false'."
                )
            if "CHANGE_ME" in self.JWT_SECRET_KEY or len(self.JWT_SECRET_KEY) < 32:
                raise ValueError(
                    "Production deployments require a strong JWT_SECRET_KEY (>= 32 chars)."
                )
            if not self.is_qr_base_url_mobile_ready:
                raise ValueError(
                    "PUBLIC_APP_BASE_URL must be a publicly reachable domain/IP, not localhost."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
