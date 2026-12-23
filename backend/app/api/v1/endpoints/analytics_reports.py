"""Analytics dashboard, downloadable reports (CSV/XLSX/PDF), and Management Settings APIs."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import Settings, get_db, get_settings, require_management, require_management_csrf
from app.core.rate_limit import enforce_report_export_rate_limit
from app.models.enums import ComplaintPriority, ComplaintStatus
from app.models.user import ManagementUser
from app.schemas.platform import (
    AnalyticsDashboardResponse,
    PlatformSettingsOut,
    PlatformSettingsUpdateRequest,
    RangePreset,
    ReportFormatLiteral,
    ReportTypeLiteral,
    SettingsAuditLogOut,
    SystemCapabilitiesStatusOut,
)
from app.services.analytics_service import get_analytics_dashboard
from app.services.report_service import (
    REPORT_CATALOG,
    generate_and_audit_report,
    list_report_audit_logs,
)
from app.services.settings_service import (
    list_settings_audit_logs,
    read_platform_settings,
    update_platform_settings,
)

router = APIRouter(prefix="/management", tags=["management-analytics-reports-settings"])


@router.get(
    "/analytics",
    response_model=AnalyticsDashboardResponse,
    summary="Fetch real database analytics KPIs, chart series, and campus health intelligence",
)
def read_management_analytics(
    range_preset: RangePreset = Query(default="30d"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category: str | None = Query(default=None, max_length=64),
    building: str | None = Query(default=None, max_length=120),
    facility_id: int | None = Query(default=None, ge=1),
    department_id: int | None = Query(default=None, ge=1),
    status: ComplaintStatus | None = Query(default=None),
    priority: ComplaintPriority | None = Query(default=None),
    sla_compliance: Literal["all", "within_sla", "overdue"] = Query(default="all"),
    escalation_level: int | None = Query(default=None, ge=0, le=3),
    manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AnalyticsDashboardResponse:
    return get_analytics_dashboard(
        db,
        manager=manager,
        settings=settings,
        range_preset=range_preset,
        date_from=date_from,
        date_to=date_to,
        category=category,
        building=building,
        facility_id=facility_id,
        department_id=department_id,
        status_filter=status,
        priority=priority,
        sla_compliance=sla_compliance,
        escalation_level=escalation_level,
    )


@router.get(
    "/reports/catalog",
    response_model=SystemCapabilitiesStatusOut,
    summary="List available management report types and recent export audit entries",
)
def read_reports_catalog(
    _manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> SystemCapabilitiesStatusOut:
    return SystemCapabilitiesStatusOut(
        report_types=list(REPORT_CATALOG),
        recent_report_audits=list_report_audit_logs(db),
    )


@router.get(
    "/reports/export",
    summary="Generate and audit downloadable anonymized CSV, Excel (.xlsx), or PDF report",
)
def export_management_report(
    request: Request,
    report_type: ReportTypeLiteral = Query(...),
    export_format: ReportFormatLiteral = Query(...),
    range_preset: RangePreset = Query(default="30d"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category: str | None = Query(default=None, max_length=64),
    building: str | None = Query(default=None, max_length=120),
    facility_id: int | None = Query(default=None, ge=1),
    department_id: int | None = Query(default=None, ge=1),
    status: ComplaintStatus | None = Query(default=None),
    priority: ComplaintPriority | None = Query(default=None),
    manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    enforce_report_export_rate_limit(request, manager_id=manager.id)
    content, media_type, filename = generate_and_audit_report(
        db,
        manager=manager,
        settings=settings,
        report_type=report_type,
        export_format=export_format,
        range_preset=range_preset,
        date_from=date_from,
        date_to=date_to,
        category=category,
        building=building,
        facility_id=facility_id,
        department_id=department_id,
        status_filter=status,
        priority=priority,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/settings",
    response_model=PlatformSettingsOut,
    summary="Fetch management platform settings and safe non-secret operational posture flags",
)
def get_management_settings(
    _manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PlatformSettingsOut:
    return read_platform_settings(db, settings)


@router.patch(
    "/settings",
    response_model=PlatformSettingsOut,
    summary="Update institution metadata, academic period, notification toggles, and AI thresholds",
)
def patch_management_settings(
    payload: PlatformSettingsUpdateRequest,
    manager: ManagementUser = Depends(require_management_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PlatformSettingsOut:
    return update_platform_settings(
        db,
        manager=manager,
        payload=payload,
        settings=settings,
    )


@router.get(
    "/settings/audits",
    response_model=list[SettingsAuditLogOut],
    summary="List recent audited platform configuration changes",
)
def read_settings_audits(
    _manager: ManagementUser = Depends(require_management),
    db: Session = Depends(get_db),
) -> list[SettingsAuditLogOut]:
    return list_settings_audit_logs(db)
