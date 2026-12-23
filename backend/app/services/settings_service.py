"""Management settings persistence, validation, and immutable audit service."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import ensure_utc
from app.db.base import utc_now
from app.models.platform import PlatformSettings, SettingsAuditLog
from app.models.user import ManagementUser
from app.schemas.platform import (
    PlatformSettingsOut,
    PlatformSettingsUpdateRequest,
    SettingsAuditLogOut,
)


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


def get_or_create_platform_settings(db: Session, settings: Settings) -> PlatformSettings:
    """Load singleton PlatformSettings row idempotently without exposing env secrets."""
    row = db.get(PlatformSettings, 1)
    if row is not None:
        return row

    row = PlatformSettings(
        id=1,
        institution_name="Annamacharya University, Rajampet",
        institution_short_code="AUR",
        institution_logo_url="/images/annamacharya-logo.png",
        academic_period_label=settings.ACADEMIC_PERIOD_LABEL,
        academic_period_start=_parse_iso_date(settings.ACADEMIC_PERIOD_START),
        academic_period_end=_parse_iso_date(settings.ACADEMIC_PERIOD_END),
        enable_in_app_notifications=True,
        enable_email_notifications=settings.SMTP_ENABLED,
        sla_warning_hours_before=2,
        ai_confidence_threshold=settings.AI_CONFIDENCE_THRESHOLD,
        ai_duplicate_threshold=settings.AI_DUPLICATE_SIMILARITY_THRESHOLD,
        ai_fallback_duplicate_threshold=settings.AI_FALLBACK_DUPLICATE_THRESHOLD,
        updated_at=utc_now(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _to_settings_out(row: PlatformSettings, settings: Settings) -> PlatformSettingsOut:
    return PlatformSettingsOut(
        institution_name=row.institution_name,
        institution_short_code=row.institution_short_code,
        institution_logo_url=row.institution_logo_url,
        academic_period_label=row.academic_period_label,
        academic_period_start=row.academic_period_start,
        academic_period_end=row.academic_period_end,
        enable_in_app_notifications=row.enable_in_app_notifications,
        enable_email_notifications=row.enable_email_notifications,
        sla_warning_hours_before=row.sla_warning_hours_before,
        ai_confidence_threshold=row.ai_confidence_threshold,
        ai_duplicate_threshold=row.ai_duplicate_threshold,
        ai_fallback_duplicate_threshold=row.ai_fallback_duplicate_threshold,
        updated_at=ensure_utc(row.updated_at) or utc_now(),
        smtp_enabled=settings.SMTP_ENABLED,
        smtp_real_delivery_allowed=(
            settings.SMTP_ENABLED
            and settings.SMTP_ALLOW_REAL_DELIVERY
            and bool(settings.SMTP_HOST.strip())
        ),
        rate_limit_backend=settings.RATE_LIMIT_BACKEND,
        redis_configured=bool(settings.REDIS_URL and settings.REDIS_URL.strip()),
        oidc_configured=bool(
            settings.PRODUCTION_AUTH_PROVIDER_CONFIGURED
            and settings.OIDC_ISSUER_URL.strip()
            and settings.OIDC_CLIENT_ID.strip()
        ),
        security_headers_enabled=settings.SECURITY_HEADERS_ENABLED,
        hsts_enabled=bool(settings.APP_ENV == "production" and settings.ENABLE_HSTS),
    )


def read_platform_settings(db: Session, settings: Settings) -> PlatformSettingsOut:
    row = get_or_create_platform_settings(db, settings)
    return _to_settings_out(row, settings)


def update_platform_settings(
    db: Session,
    *,
    manager: ManagementUser,
    payload: PlatformSettingsUpdateRequest,
    settings: Settings,
) -> PlatformSettingsOut:
    """Update safe UI settings while preserving mandatory env security/safety guardrails."""
    row = get_or_create_platform_settings(db, settings)
    changes: dict[str, dict[str, object]] = {}

    fields = (
        "institution_name",
        "institution_short_code",
        "institution_logo_url",
        "academic_period_label",
        "academic_period_start",
        "academic_period_end",
        "enable_in_app_notifications",
        "enable_email_notifications",
        "sla_warning_hours_before",
        "ai_confidence_threshold",
        "ai_duplicate_threshold",
        "ai_fallback_duplicate_threshold",
    )
    for fname in fields:
        old_val = getattr(row, fname)
        new_val = getattr(payload, fname)
        if old_val != new_val:
            changes[fname] = {
                "from": old_val.isoformat() if isinstance(old_val, date) else old_val,
                "to": new_val.isoformat() if isinstance(new_val, date) else new_val,
            }
            setattr(row, fname, new_val)

    now = utc_now()
    row.updated_by_management_id = manager.id
    row.updated_at = now

    if changes:
        db.add(
            SettingsAuditLog(
                management_user_id=manager.id,
                actor_display=f"{manager.full_name} ({manager.staff_id})",
                changed_fields_json=changes,
                summary=f"Updated setting(s): {', '.join(sorted(changes.keys()))}",
                created_at=now,
            )
        )

    db.commit()
    db.refresh(row)
    return _to_settings_out(row, settings)


def list_settings_audit_logs(db: Session, *, limit: int = 25) -> list[SettingsAuditLogOut]:
    rows = list(
        db.scalars(
            select(SettingsAuditLog)
            .order_by(SettingsAuditLog.created_at.desc(), SettingsAuditLog.id.desc())
            .limit(limit)
        ).all()
    )
    return [
        SettingsAuditLogOut(
            id=r.id,
            actor_display=r.actor_display,
            changed_fields=r.changed_fields_json,
            summary=r.summary,
            created_at=ensure_utc(r.created_at) or utc_now(),
        )
        for r in rows
    ]
