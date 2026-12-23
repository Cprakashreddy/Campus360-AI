"""Privacy-preserving CSV, Excel (.xlsx), and ReportLab PDF report generation with audit logging."""

import csv
from datetime import date
from io import BytesIO, StringIO
from typing import Any, Literal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import ensure_utc
from app.db.base import utc_now
from app.models.complaint import Complaint
from app.models.enums import ComplaintPriority, ComplaintStatus
from app.models.operations import SLAPolicy
from app.models.platform import ReportAuditLog
from app.models.user import ManagementUser
from app.schemas.platform import (
    RangePreset,
    ReportAuditLogOut,
    ReportCatalogItemOut,
    ReportFormatLiteral,
    ReportTypeLiteral,
)
from app.services.ai_service import get_ai_evaluation_metrics, get_ai_model_readiness, get_ai_operational_stats
from app.services.analytics_service import OPEN_STATUSES, get_analytics_dashboard, query_filtered_complaints
from app.services.import_utils import sanitize_export_cell
from app.services.operations_service import is_complaint_overdue
from app.services.qr_service import sanitize_download_filename
from app.services.settings_service import get_or_create_platform_settings

REPORT_CATALOG: tuple[ReportCatalogItemOut, ...] = (
    ReportCatalogItemOut(
        report_type="complete_summary",
        title="Complete Complaint Summary",
        description="Anonymized complaint register covering status, category, priority, building, room, department, SLA, and resolution duration.",
        privacy_note="Excludes student names, roll numbers, sensitive safety cases, and private complaint descriptions.",
    ),
    ReportCatalogItemOut(
        report_type="department_performance",
        title="Department Performance Report",
        description="Assigned, resolved, pending, overdue counts, and resolution performance across active organizational units.",
        privacy_note="Aggregated operational counts only; excludes student PII.",
    ),
    ReportCatalogItemOut(
        report_type="building_facility",
        title="Building & Facility Infrastructure Report",
        description="Location-wise complaint intensity, recurring electrical/IT/lab counts, and rule-based health indicators.",
        privacy_note="Excludes restricted safety incidents from general location cells.",
    ),
    ReportCatalogItemOut(
        report_type="sla_compliance",
        title="SLA Compliance Report",
        description="Configured SLA target durations paired with within-deadline vs breached counts per priority tier.",
        privacy_note="Aggregated SLA performance metrics.",
    ),
    ReportCatalogItemOut(
        report_type="overdue_complaints",
        title="Overdue Complaint Report",
        description="Currently open tickets that have exceeded SLA due timestamps with escalation level and hours overdue.",
        privacy_note="Excludes restricted safety descriptions and reporter identities.",
    ),
    ReportCatalogItemOut(
        report_type="student_satisfaction",
        title="Student Satisfaction Report",
        description="1-5 star student confirmation feedback distribution and anonymized feedback records.",
        privacy_note="Excludes student names, roll numbers, and sensitive records.",
    ),
    ReportCatalogItemOut(
        report_type="monthly_management",
        title="Monthly Management Report",
        description="Month-by-month volume of reported, resolved, reopened, and overdue activity plus overall KPIs.",
        privacy_note="Executive institutional summary without PII.",
    ),
    ReportCatalogItemOut(
        report_type="ai_performance",
        title="AI Model Performance & Triage Report",
        description="Live operational AI triage metrics alongside disclosed synthetic evaluation scores (`c360-sklearn-v1.0.0`).",
        privacy_note="Distinguishes synthetic offline evaluation from live triage counts; excludes student PII.",
    ),
)


def _sla_status_label(c: Complaint, now) -> str:
    if c.due_at is None:
        return "No Policy"
    due = ensure_utc(c.due_at)
    res = ensure_utc(c.resolved_at)
    if c.status in {ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED} and res and due:
        return "Within SLA" if res <= due else "Breached"
    if is_complaint_overdue(c, now):
        return "Overdue"
    return "On Track"


def _build_report_dataset(
    db: Session,
    *,
    manager: ManagementUser,
    settings: Settings,
    report_type: ReportTypeLiteral,
    range_preset: RangePreset,
    date_from: date | None,
    date_to: date | None,
    category: str | None,
    building: str | None,
    facility_id: int | None,
    department_id: int | None,
    status_filter: ComplaintStatus | None,
    priority: ComplaintPriority | None,
) -> tuple[str, list[tuple[str, str]], list[str], list[list[object]], str]:
    """Assemble strictly anonymized, non-sensitive summary & row data for the selected report."""
    # General exports ALWAYS exclude sensitive records (`exclude_all_sensitive=True`) per privacy rules.
    complaints, eff_from, eff_to, _ = query_filtered_complaints(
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
        status_filter=status_filter,
        priority=priority,
        exclude_all_sensitive=True,
    )
    max_rows = settings.MAX_REPORT_EXPORT_ROWS
    now = utc_now()
    date_span = f"{eff_from.isoformat() if eff_from else 'All'} to {eff_to.isoformat() if eff_to else 'Present'}"

    dashboard = get_analytics_dashboard(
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
        status_filter=status_filter,
        priority=priority,
    )

    if report_type == "complete_summary":
        title = "Complete Complaint Summary Report"
        headers = [
            "Reference",
            "Created (UTC)",
            "Title",
            "Category",
            "Priority",
            "Status",
            "Building",
            "Facility",
            "Room",
            "Assigned Department",
            "SLA Status",
            "Resolution Hours",
        ]
        rows = []
        for c in complaints[:max_rows]:
            res_hrs = (
                round(
                    max(0.0, ((ensure_utc(c.resolved_at) or now) - (ensure_utc(c.created_at) or now)).total_seconds() / 3600.0),
                    2,
                )
                if c.status in {ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED} and c.resolved_at
                else ""
            )
            rows.append(
                [
                    c.ticket_code,
                    (ensure_utc(c.created_at) or now).strftime("%Y-%m-%d %H:%M"),
                    c.title,
                    c.category,
                    c.priority.value.upper(),
                    c.status.value.replace("_", " ").title(),
                    c.block_name_snapshot,
                    c.facility_name_snapshot,
                    c.room_number_snapshot,
                    c.assigned_department or "Unassigned",
                    _sla_status_label(c, now),
                    res_hrs,
                ]
            )
        summary = [
            ("Total Non-Sensitive Complaints", str(len(complaints))),
            ("Open Tickets", str(dashboard.kpis.open_complaints)),
            ("Resolution Rate", f"{dashboard.kpis.resolution_rate_percent or 0}%"),
            ("SLA Compliance Rate", f"{dashboard.kpis.sla_compliance_rate_percent or 'N/A'}"),
        ]
        return title, summary, headers, rows, date_span

    if report_type == "department_performance":
        title = "Department Performance Report"
        headers = ["Department", "Assigned", "Resolved / Closed", "Pending Open", "Currently Overdue", "Resolution %"]
        rows = []
        for d in dashboard.departments[:max_rows]:
            pct = round((d.resolved / d.assigned) * 100.0, 1) if d.assigned > 0 else 0.0
            rows.append([d.department, d.assigned, d.resolved, d.pending, d.overdue, pct])
        summary = [
            ("Departments Represented", str(len(dashboard.departments))),
            ("Total Assigned Non-Sensitive", str(sum(d.assigned for d in dashboard.departments))),
            ("Average Resolution Hours", str(dashboard.kpis.avg_resolution_hours or "N/A")),
        ]
        return title, summary, headers, rows, date_span

    if report_type == "building_facility":
        title = "Building & Facility Infrastructure Report"
        headers = [
            "Facility Code",
            "Facility Name",
            "Building",
            "Floor",
            "Room",
            "Type",
            "Total",
            "Open",
            "Overdue",
            "Electrical",
            "IT",
            "Lab Equip",
            "Avg Resolution (h)",
            "Health Indicator",
        ]
        # Build across all general facilities represented
        rows = []
        for fac in dashboard.infrastructure.top_reported_locations[:max_rows]:
            rows.append(
                [
                    fac.facility_code,
                    fac.facility_name,
                    fac.block_name,
                    fac.floor_label,
                    fac.room_number,
                    fac.facility_type,
                    fac.total_complaints,
                    fac.open_complaints,
                    fac.overdue_complaints,
                    fac.electrical_issues,
                    fac.internet_issues,
                    fac.lab_equipment_issues,
                    fac.avg_resolution_hours if fac.avg_resolution_hours is not None else "N/A",
                    fac.health_label,
                ]
            )
        summary = [
            ("Buildings Affected", str(len(dashboard.infrastructure.buildings))),
            ("Locations Needing Attention", str(len(dashboard.infrastructure.locations_needing_attention))),
            ("Repeated Complaint Locations", str(len(dashboard.infrastructure.repeated_complaint_facilities))),
        ]
        return title, summary, headers, rows, date_span

    if report_type == "sla_compliance":
        title = "SLA Compliance Report"
        policies = {
            p.priority.value: p for p in db.scalars(select(SLAPolicy)).all()
        }
        headers = ["Priority", "Target SLA Hours", "Policy Active", "Total Tickets", "Within SLA / On Track", "Overdue / Breached"]
        rows = []
        for pr in (ComplaintPriority.CRITICAL, ComplaintPriority.HIGH, ComplaintPriority.MEDIUM, ComplaintPriority.LOW):
            subset = [c for c in complaints if c.priority == pr]
            over = sum(1 for c in subset if _sla_status_label(c, now) in {"Overdue", "Breached"})
            within = sum(1 for c in subset if _sla_status_label(c, now) in {"Within SLA", "On Track"})
            pol = policies.get(pr.value)
            rows.append(
                [
                    pr.value.upper(),
                    pol.target_hours if pol else "N/A",
                    "Yes" if (pol and pol.is_active) else "No",
                    len(subset),
                    within,
                    over,
                ]
            )
        summary = [
            ("Resolved Within SLA", str(dashboard.sla_compliance.resolved_within_sla)),
            ("Resolved After SLA", str(dashboard.sla_compliance.resolved_after_sla)),
            ("Open Overdue", str(dashboard.sla_compliance.open_overdue)),
            ("Compliance Rate %", str(dashboard.kpis.sla_compliance_rate_percent or "N/A")),
        ]
        return title, summary, headers, rows, date_span

    if report_type == "overdue_complaints":
        title = "Overdue Complaint Report"
        headers = [
            "Reference",
            "Title",
            "Category",
            "Priority",
            "Status",
            "Building",
            "Facility",
            "Assigned Department",
            "Escalation Level",
            "Hours Overdue",
        ]
        overdue_items = [c for c in complaints if is_complaint_overdue(c, now)]
        rows = []
        for c in overdue_items[:max_rows]:
            due = ensure_utc(c.due_at) or now
            hrs_over = round(max(0.0, (now - due).total_seconds() / 3600.0), 2)
            rows.append(
                [
                    c.ticket_code,
                    c.title,
                    c.category,
                    c.priority.value.upper(),
                    c.status.value.replace("_", " ").title(),
                    c.block_name_snapshot,
                    c.facility_name_snapshot,
                    c.assigned_department or "Unassigned",
                    c.escalation_level,
                    hrs_over,
                ]
            )
        summary = [
            ("Currently Overdue Non-Sensitive", str(len(overdue_items))),
            ("Escalated (L1+)", str(sum(1 for c in overdue_items if c.escalation_level >= 1))),
        ]
        return title, summary, headers, rows, date_span

    if report_type == "student_satisfaction":
        title = "Student Satisfaction Report"
        headers = ["Complaint Reference", "Category", "Assigned Department", "Rating (1-5)", "Feedback Date (UTC)", "Anonymized Comment"]
        fb_rows = [c for c in complaints if c.feedback is not None][:max_rows]
        rows = [
            [
                c.ticket_code,
                c.category,
                c.assigned_department or "Unassigned",
                c.feedback.rating,  # type: ignore[union-attr]
                (ensure_utc(c.feedback.created_at) or now).strftime("%Y-%m-%d %H:%M"),  # type: ignore[union-attr]
                c.feedback.comments or "(No written comment)",  # type: ignore[union-attr]
            ]
            for c in fb_rows
        ]
        summary = [
            ("Total Feedback Responses", str(dashboard.kpis.feedback_count)),
            ("Average Star Rating", str(dashboard.kpis.avg_satisfaction_rating or "N/A")),
            ("Student-Confirmed Closures", str(dashboard.kpis.student_confirmed_closures)),
        ]
        return title, summary, headers, rows, date_span

    if report_type == "monthly_management":
        title = "Monthly Management Executive Report"
        headers = ["Period Bucket", "Reported Tickets", "Resolved Tickets"]
        rows = [[pt.bucket_label, pt.reported, pt.resolved] for pt in dashboard.trends[:max_rows]]
        summary = [
            ("Total Complaints", str(dashboard.kpis.total_complaints)),
            ("Closed (Student vs Admin)", f"{dashboard.kpis.student_confirmed_closures} / {dashboard.kpis.administrative_closures}"),
            ("Median Resolution Hours", str(dashboard.kpis.median_resolution_hours or "N/A")),
            ("Overdue Count", str(dashboard.kpis.overdue_complaints)),
        ]
        return title, summary, headers, rows, date_span

    # ai_performance
    title = "AI Model Performance & Operational Triage Report"
    readiness = get_ai_model_readiness(settings)
    stats = get_ai_operational_stats(db, manager)
    metrics_wrap = get_ai_evaluation_metrics(settings)
    headers = ["Metric Scope", "Metric Name", "Value / Disclosure"]
    rows: list[list[object]] = [
        ["Operational (Live DB)", "Active Model Version", readiness.model_version],
        ["Operational (Live DB)", "Duplicate Engine", readiness.duplicate_active_engine],
        ["Operational (Live DB)", "Total Analyzed Complaints", stats.total_analyzed],
        ["Operational (Live DB)", "Completed / Fallback / Failed", f"{stats.completed_analyses} / {stats.fallback_or_partial} / {stats.failed_analyses}"],
        ["Operational (Live DB)", "Low Confidence Count", stats.low_confidence_count],
        ["Operational (Live DB)", "Human Reviewed / Accept Rate", f"{stats.human_reviewed_count} / {stats.acceptance_rate_percent or 'N/A'}%"],
        ["Operational (Live DB)", "Confirmed Duplicate Links", stats.confirmed_duplicate_links],
    ]
    if metrics_wrap.report_available and metrics_wrap.report:
        rep = metrics_wrap.report
        cat_test = rep.get("category_held_out_test", {})
        cat_ind = rep.get("category_independent_eval", {})
        prio_test = rep.get("priority_held_out_test", {})
        prio_ind = rep.get("priority_independent_eval", {})
        rows.extend(
            [
                ["Synthetic Held-Out Test", "Category Accuracy / Macro F1", f"{cat_test.get('accuracy')} / {cat_test.get('macro_f1')}"],
                ["Synthetic Independent Eval", "Category Accuracy / Macro F1", f"{cat_ind.get('accuracy')} / {cat_ind.get('macro_f1')}"],
                ["Synthetic Held-Out Test", "Priority Accuracy / Macro F1", f"{prio_test.get('accuracy')} / {prio_test.get('macro_f1')}"],
                ["Synthetic Independent Eval", "Priority Accuracy / Macro F1", f"{prio_ind.get('accuracy')} / {prio_ind.get('macro_f1')}"],
            ]
        )
    summary = [
        ("Model Version", readiness.model_version),
        ("Dataset Benchmark Disclosure", "Synthetic evaluation results; not live institutional accuracy."),
    ]
    return title, summary, headers, rows, date_span


def _render_csv_bytes(headers: list[str], rows: list[list[object]]) -> bytes:
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow([sanitize_export_cell(h) for h in headers])
    for row in rows:
        writer.writerow([sanitize_export_cell(cell) for cell in row])
    return buf.getvalue().encode("utf-8-sig")


def _render_xlsx_bytes(
    *,
    institution_name: str,
    title: str,
    date_span: str,
    generated_at: str,
    summary: list[tuple[str, str]],
    headers: list[str],
    rows: list[list[object]],
) -> bytes:
    wb = Workbook()
    ws_sum = wb.active
    assert ws_sum is not None
    ws_sum.title = "Summary"

    navy_fill = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    title_font = Font(bold=True, color="0F294A", size=14)

    ws_sum["A1"] = sanitize_export_cell(f"{institution_name} — Campus360 AI")
    ws_sum["A1"].font = title_font
    ws_sum["A2"] = "QR-Based Online Complaint System | Scan. Report. Resolve."
    ws_sum["A4"] = "Report"
    ws_sum["B4"] = sanitize_export_cell(title)
    ws_sum["A5"] = "Date Range"
    ws_sum["B5"] = sanitize_export_cell(date_span)
    ws_sum["A6"] = "Generated (UTC)"
    ws_sum["B6"] = generated_at

    ws_sum["A8"] = "Metric"
    ws_sum["B8"] = "Value"
    ws_sum["A8"].fill = navy_fill
    ws_sum["B8"].fill = navy_fill
    ws_sum["A8"].font = header_font
    ws_sum["B8"].font = header_font

    for idx, (k, v) in enumerate(summary, start=9):
        ws_sum[f"A{idx}"] = sanitize_export_cell(k)
        ws_sum[f"B{idx}"] = sanitize_export_cell(v)

    ws_sum.column_dimensions["A"].width = 36
    ws_sum.column_dimensions["B"].width = 48

    ws_data = wb.create_sheet(title="Data")
    ws_data.append([sanitize_export_cell(h) for h in headers])
    for col_idx in range(1, len(headers) + 1):
        cell = ws_data.cell(row=1, column=col_idx)
        cell.fill = navy_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")

    for row in rows:
        ws_data.append([sanitize_export_cell(c) for c in row])

    ws_data.freeze_panes = "A2"
    if len(headers) > 0:
        last_col = get_column_letter(len(headers))
        ws_data.auto_filter.ref = f"A1:{last_col}{max(1, len(rows) + 1)}"
        for col_idx, h in enumerate(headers, start=1):
            max_len = max([len(str(h))] + [len(str(r[col_idx - 1])) for r in rows[:200]])
            ws_data.column_dimensions[get_column_letter(col_idx)].width = min(44, max(12, max_len + 4))

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def _render_pdf_bytes(
    *,
    institution_name: str,
    title: str,
    date_span: str,
    generated_at: str,
    summary: list[tuple[str, str]],
    headers: list[str],
    rows: list[list[object]],
) -> bytes:
    buf = BytesIO()
    use_landscape = len(headers) >= 7
    pagesize = landscape(A4) if use_landscape else A4
    doc = SimpleDocTemplate(
        buf,
        pagesize=pagesize,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "C360Title",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#0F294A"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "C360Sub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=8,
    )
    cell_style = ParagraphStyle(
        "C360Cell",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#0F172A"),
    )
    hdr_style = ParagraphStyle(
        "C360Hdr",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    story: list[Any] = [
        Paragraph(f"{institution_name} — Campus360 AI", title_style),
        Paragraph("QR-Based Online Complaint System &bull; Scan. Report. Resolve.", sub_style),
        Paragraph(f"<b>{title}</b>", styles["Heading2"]),
        Paragraph(f"Date Range: {date_span} &bull; Generated (UTC): {generated_at}", sub_style),
    ]

    if summary:
        sum_rows = [["Summary Metric", "Value"]] + [[k, v] for k, v in summary]
        sum_table = Table(sum_rows, colWidths=[75 * mm, 95 * mm], hAlign="LEFT")
        sum_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F294A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8FAFC")),
                ]
            )
        )
        story.append(sum_table)
        story.append(Spacer(1, 8))

    if not rows:
        story.append(Paragraph("No matching anonymized non-sensitive records found for selected filters.", sub_style))
    else:
        avail_w = pagesize[0] - (28 * mm)
        col_w = [avail_w / max(1, len(headers))] * len(headers)
        table_data = [[Paragraph(str(h), hdr_style) for h in headers]]
        for r in rows[:500]:
            table_data.append(
                [Paragraph(str(c)[:160].replace("&", "&amp;").replace("<", "&lt;"), cell_style) for c in r]
            )
        data_table = Table(table_data, colWidths=col_w, repeatRows=1)
        data_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1D4ED8")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(data_table)

    def _draw_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(14 * mm, 9 * mm, "Campus360 AI | General report excludes student PII & sensitive safety descriptions")
        canvas.drawRightString(pagesize[0] - 14 * mm, 9 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()


def generate_and_audit_report(
    db: Session,
    *,
    manager: ManagementUser,
    settings: Settings,
    report_type: ReportTypeLiteral,
    export_format: ReportFormatLiteral,
    range_preset: RangePreset = "30d",
    date_from: date | None = None,
    date_to: date | None = None,
    category: str | None = None,
    building: str | None = None,
    facility_id: int | None = None,
    department_id: int | None = None,
    status_filter: ComplaintStatus | None = None,
    priority: ComplaintPriority | None = None,
) -> tuple[bytes, str, str]:
    """Generate CSV/Excel/PDF report bytes cleanly and persist a ReportAuditLog record."""
    p_settings = get_or_create_platform_settings(db, settings)
    now = utc_now()
    generated_at = now.strftime("%Y-%m-%d %H:%M:%S UTC")
    title, summary, headers, rows, date_span = _build_report_dataset(
        db,
        manager=manager,
        settings=settings,
        report_type=report_type,
        range_preset=range_preset,
        date_from=date_from,
        date_to=date_to,
        category=category,
        building=building,
        facility_id=facility_id,
        department_id=department_id,
        status_filter=status_filter,
        priority=priority,
    )

    safe_stem = sanitize_download_filename(f"campus360_{report_type}_{now.strftime('%Y%m%d_%H%M')}")
    if export_format == "csv":
        content = _render_csv_bytes(headers, rows)
        media_type = "text/csv; charset=utf-8"
        filename = f"{safe_stem}.csv"
    elif export_format == "xlsx":
        content = _render_xlsx_bytes(
            institution_name=p_settings.institution_name,
            title=title,
            date_span=date_span,
            generated_at=generated_at,
            summary=summary,
            headers=headers,
            rows=rows,
        )
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = f"{safe_stem}.xlsx"
    else:
        content = _render_pdf_bytes(
            institution_name=p_settings.institution_name,
            title=title,
            date_span=date_span,
            generated_at=generated_at,
            summary=summary,
            headers=headers,
            rows=rows,
        )
        media_type = "application/pdf"
        filename = f"{safe_stem}.pdf"

    db.add(
        ReportAuditLog(
            management_user_id=manager.id,
            actor_display=f"{manager.full_name} ({manager.staff_id})",
            report_type=report_type,
            export_format=export_format,
            filters_json={
                "range_preset": range_preset,
                "date_from": date_from.isoformat() if date_from else None,
                "date_to": date_to.isoformat() if date_to else None,
                "category": category,
                "building": building,
                "facility_id": facility_id,
                "department_id": department_id,
                "status": status_filter.value if status_filter else None,
                "priority": priority.value if priority else None,
            },
            row_count=len(rows),
            filename=filename,
            created_at=now,
        )
    )
    db.commit()
    return content, media_type, filename


def list_report_audit_logs(db: Session, *, limit: int = 20) -> list[ReportAuditLogOut]:
    rows = list(
        db.scalars(
            select(ReportAuditLog)
            .order_by(ReportAuditLog.created_at.desc(), ReportAuditLog.id.desc())
            .limit(limit)
        ).all()
    )
    return [
        ReportAuditLogOut(
            id=r.id,
            actor_display=r.actor_display,
            report_type=r.report_type,
            export_format=r.export_format,
            filters=r.filters_json,
            row_count=r.row_count,
            filename=r.filename,
            created_at=ensure_utc(r.created_at) or utc_now(),
        )
        for r in rows
    ]
