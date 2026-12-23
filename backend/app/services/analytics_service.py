"""Real-time SQL/Python analytics engine and Campus Infrastructure Intelligence for Phase 7."""

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
import statistics
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.core.security import ensure_utc
from app.db.base import utc_now
from app.models.complaint import Complaint, ComplaintFeedback
from app.models.enums import ComplaintCategory, ComplaintPriority, ComplaintStatus
from app.models.facility import Facility
from app.models.operations import Department
from app.models.user import ManagementUser
from app.schemas.platform import (
    AnalyticsDashboardResponse,
    AnalyticsFilterOptionsOut,
    AnalyticsKPIOut,
    BuildingIntensityItemOut,
    CampusInfrastructureIntelligenceOut,
    DepartmentPerfPointOut,
    FacilityHealthItemOut,
    LabelCountPointOut,
    RangePreset,
    ReopenBreakdownPointOut,
    ResolutionBucketOut,
    SlaComplianceBreakdownOut,
    StarRatingPointOut,
    TrendPointOut,
)
from app.services.complaint_service import SUPPORTED_COMPLAINT_CATEGORIES
from app.services.operations_service import is_complaint_overdue
from app.services.settings_service import get_or_create_platform_settings

OPEN_STATUSES = {
    ComplaintStatus.SUBMITTED,
    ComplaintStatus.UNDER_REVIEW,
    ComplaintStatus.ASSIGNED,
    ComplaintStatus.IN_PROGRESS,
    ComplaintStatus.REOPENED,
}

HEALTH_FORMULA_EXPLANATION = (
    "Rule-based workload classification derived solely from live non-sensitive open & overdue counts: "
    "Good (0 overdue, 0 critical open, <=2 open); Attention Required (<=5 open, <=2 overdue, 0 critical open); "
    "High Maintenance Workload (>=6 open, >=3 overdue, or >=1 critical open). Not a predictive failure model."
)


def resolve_analytics_date_window(
    db: Session,
    *,
    settings: Settings,
    range_preset: RangePreset,
    date_from: date | None,
    date_to: date | None,
) -> tuple[date | None, date | None, Literal["day", "week", "month"]]:
    """Compute inclusive UTC calendar date bounds cleanly across all presets."""
    today = utc_now().date()
    if range_preset == "today":
        return today, today, "day"
    if range_preset == "7d":
        return today - timedelta(days=6), today, "day"
    if range_preset == "30d":
        return today - timedelta(days=29), today, "day"
    if range_preset == "90d":
        return today - timedelta(days=89), today, "week"
    if range_preset == "academic_period":
        p_settings = get_or_create_platform_settings(db, settings)
        start = p_settings.academic_period_start
        end = p_settings.academic_period_end
        if start and end:
            span = (end - start).days
            gran = "day" if span <= 45 else ("week" if span <= 150 else "month")
            return start, end, gran
        return today - timedelta(days=179), today, "month"
    if range_preset == "custom":
        if date_from and date_to and date_to < date_from:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="End date cannot be earlier than start date.",
            )
        if date_from and date_to:
            span = (date_to - date_from).days
            gran = "day" if span <= 45 else ("week" if span <= 150 else "month")
        else:
            gran = "week"
        return date_from, date_to, gran
    return None, None, "month"


def query_filtered_complaints(
    db: Session,
    *,
    manager: ManagementUser,
    settings: Settings,
    range_preset: RangePreset = "30d",
    date_from: date | None = None,
    date_to: date | None = None,
    category: str | None = None,
    building: str | None = None,
    facility_id: int | None = None,
    department_id: int | None = None,
    status_filter: ComplaintStatus | None = None,
    priority: ComplaintPriority | None = None,
    sla_compliance: Literal["all", "within_sla", "overdue"] = "all",
    escalation_level: int | None = None,
    exclude_all_sensitive: bool = False,
) -> tuple[list[Complaint], date | None, date | None, Literal["day", "week", "month"]]:
    """Query DB complaints honoring filters, timezone bounds, and sensitive permissions."""
    eff_from, eff_to, granularity = resolve_analytics_date_window(
        db,
        settings=settings,
        range_preset=range_preset,
        date_from=date_from,
        date_to=date_to,
    )

    filters = []
    if exclude_all_sensitive or not manager.can_handle_sensitive:
        filters.append(Complaint.is_sensitive.is_(False))
    if eff_from is not None:
        filters.append(
            Complaint.created_at >= datetime.combine(eff_from, time.min, tzinfo=timezone.utc)
        )
    if eff_to is not None:
        filters.append(
            Complaint.created_at
            < datetime.combine(eff_to + timedelta(days=1), time.min, tzinfo=timezone.utc)
        )
    if category and category.strip():
        filters.append(Complaint.category == category.strip())
    if building and building.strip():
        filters.append(Complaint.block_name_snapshot == building.strip())
    if facility_id is not None:
        filters.append(Complaint.facility_id == facility_id)
    if department_id is not None:
        filters.append(Complaint.assigned_department_id == department_id)
    if status_filter is not None:
        filters.append(Complaint.status == status_filter)
    if priority is not None:
        filters.append(Complaint.priority == priority)
    if escalation_level is not None:
        filters.append(Complaint.escalation_level >= escalation_level)

    rows = list(
        db.scalars(
            select(Complaint)
            .options(
                selectinload(Complaint.feedback),
                selectinload(Complaint.facility),
            )
            .where(*filters)
            .order_by(Complaint.created_at.asc(), Complaint.id.asc())
        ).all()
    )

    now = utc_now()
    if sla_compliance == "overdue":
        rows = [
            c
            for c in rows
            if is_complaint_overdue(c, now)
            or (
                c.status in {ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED}
                and c.resolved_at is not None
                and c.due_at is not None
                and ensure_utc(c.resolved_at) > ensure_utc(c.due_at)  # type: ignore[operator]
            )
        ]
    elif sla_compliance == "within_sla":
        rows = [
            c
            for c in rows
            if c.due_at is not None
            and not is_complaint_overdue(c, now)
            and not (
                c.status in {ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED}
                and c.resolved_at is not None
                and ensure_utc(c.resolved_at) > ensure_utc(c.due_at)  # type: ignore[operator]
            )
        ]

    return rows, eff_from, eff_to, granularity


def _bucket_for_dt(dt: datetime, granularity: Literal["day", "week", "month"]) -> str:
    utc_dt = ensure_utc(dt) or utc_now()
    d = utc_dt.date()
    if granularity == "day":
        return d.isoformat()
    if granularity == "week":
        monday = d - timedelta(days=d.weekday())
        return monday.isoformat()
    return f"{d.year:04d}-{d.month:02d}"


def _classify_health(
    *, open_cnt: int, overdue_cnt: int, critical_open: int
) -> tuple[Literal["good", "attention_required", "high_maintenance_workload"], str]:
    if overdue_cnt >= 3 or critical_open >= 1 or open_cnt >= 6:
        return "high_maintenance_workload", "High Maintenance Workload"
    if overdue_cnt >= 1 or open_cnt >= 3:
        return "attention_required", "Attention Required"
    return "good", "Good"


def get_analytics_dashboard(
    db: Session,
    *,
    manager: ManagementUser,
    settings: Settings,
    range_preset: RangePreset = "30d",
    date_from: date | None = None,
    date_to: date | None = None,
    category: str | None = None,
    building: str | None = None,
    facility_id: int | None = None,
    department_id: int | None = None,
    status_filter: ComplaintStatus | None = None,
    priority: ComplaintPriority | None = None,
    sla_compliance: Literal["all", "within_sla", "overdue"] = "all",
    escalation_level: int | None = None,
) -> AnalyticsDashboardResponse:
    """Compute real database KPIs, 10 interactive chart series, and campus health intelligence."""
    complaints, eff_from, eff_to, granularity = query_filtered_complaints(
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
        sla_compliance=sla_compliance,
        escalation_level=escalation_level,
        exclude_all_sensitive=False,
    )

    now = utc_now()
    total = len(complaints)
    open_cnt = sum(1 for c in complaints if c.status in OPEN_STATUSES)
    new_cnt = sum(1 for c in complaints if c.status == ComplaintStatus.SUBMITTED)
    under_rev = sum(1 for c in complaints if c.status == ComplaintStatus.UNDER_REVIEW)
    in_prog = sum(1 for c in complaints if c.status == ComplaintStatus.IN_PROGRESS)
    resolved_cnt = sum(1 for c in complaints if c.status == ComplaintStatus.RESOLVED)
    closed_rows = [c for c in complaints if c.status == ComplaintStatus.CLOSED]
    closed_cnt = len(closed_rows)
    stu_closed = sum(1 for c in closed_rows if not c.is_admin_closed)
    adm_closed = sum(1 for c in closed_rows if c.is_admin_closed)
    reopened_cnt = sum(1 for c in complaints if c.status == ComplaintStatus.REOPENED)
    rejected_cnt = sum(1 for c in complaints if c.status == ComplaintStatus.REJECTED)
    overdue_cnt = sum(1 for c in complaints if is_complaint_overdue(c, now))
    crit_cnt = sum(1 for c in complaints if c.priority == ComplaintPriority.CRITICAL)

    completed_hours: list[float] = []
    res_within = 0
    res_after = 0
    open_within = 0
    open_over = 0
    no_sla = 0
    ratings: list[int] = []
    rating_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}

    for c in complaints:
        created = ensure_utc(c.created_at) or now
        resolved_ts = ensure_utc(c.resolved_at)
        due_ts = ensure_utc(c.due_at)

        if c.status in {ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED} and resolved_ts:
            hrs = max(0.0, (resolved_ts - created).total_seconds() / 3600.0)
            completed_hours.append(hrs)
            if due_ts is None:
                no_sla += 1
            elif resolved_ts <= due_ts:
                res_within += 1
            else:
                res_after += 1
        elif c.status in OPEN_STATUSES:
            if due_ts is None:
                no_sla += 1
            elif now > due_ts:
                open_over += 1
            else:
                open_within += 1
        else:
            no_sla += 1

        if c.feedback is not None:
            r_val = int(c.feedback.rating)
            if 1 <= r_val <= 5:
                ratings.append(r_val)
                rating_counts[r_val] += 1

    res_rate = round(((resolved_cnt + closed_cnt) / total) * 100.0, 1) if total > 0 else None
    avg_res_h = round(sum(completed_hours) / len(completed_hours), 2) if completed_hours else None
    med_res_h = round(statistics.median(completed_hours), 2) if completed_hours else None
    sla_eval_denom = res_within + res_after
    sla_comp_rate = (
        round((res_within / sla_eval_denom) * 100.0, 1) if sla_eval_denom > 0 else None
    )
    avg_sat = round(sum(ratings) / len(ratings), 2) if ratings else None

    kpis = AnalyticsKPIOut(
        total_complaints=total,
        open_complaints=open_cnt,
        new_complaints=new_cnt,
        under_review_complaints=under_rev,
        in_progress_complaints=in_prog,
        resolved_complaints=resolved_cnt,
        closed_complaints=closed_cnt,
        student_confirmed_closures=stu_closed,
        administrative_closures=adm_closed,
        reopened_complaints=reopened_cnt,
        rejected_complaints=rejected_cnt,
        overdue_complaints=overdue_cnt,
        critical_complaints=crit_cnt,
        resolution_rate_percent=res_rate,
        avg_resolution_hours=avg_res_h,
        median_resolution_hours=med_res_h,
        sla_compliance_rate_percent=sla_comp_rate,
        avg_satisfaction_rating=avg_sat,
        feedback_count=len(ratings),
    )

    # Privacy-protected cohort for granular location/building/department breakdowns:
    # always exclude sensitive incidents from general location breakdowns to prevent small-group exposure.
    general_rows = [c for c in complaints if not c.is_sensitive]

    # 1. Trends
    trend_map: dict[str, dict[str, int]] = defaultdict(lambda: {"reported": 0, "resolved": 0})
    for c in complaints:
        b_rep = _bucket_for_dt(c.created_at, granularity)
        trend_map[b_rep]["reported"] += 1
        if c.resolved_at is not None:
            b_res = _bucket_for_dt(c.resolved_at, granularity)
            trend_map[b_res]["resolved"] += 1
    trends = [
        TrendPointOut(bucket_label=k, reported=trend_map[k]["reported"], resolved=trend_map[k]["resolved"])
        for k in sorted(trend_map.keys())
    ]

    # 2. Categories
    cat_counts: dict[str, int] = defaultdict(int)
    for c in general_rows:
        cat_counts[c.category] += 1
    categories = [
        LabelCountPointOut(label=k, count=v)
        for k, v in sorted(cat_counts.items(), key=lambda x: (-x[1], x[0]))
    ]

    # 3. Statuses
    status_counts: dict[str, int] = defaultdict(int)
    for c in complaints:
        status_counts[c.status.value] += 1
    statuses = [
        LabelCountPointOut(label=st.value.replace("_", " ").title(), count=status_counts.get(st.value, 0))
        for st in ComplaintStatus
        if status_counts.get(st.value, 0) > 0
    ]

    # 4. Department performance (general rows only)
    dept_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"assigned": 0, "resolved": 0, "pending": 0, "overdue": 0}
    )
    for c in general_rows:
        dname = c.assigned_department or "Unassigned"
        dept_map[dname]["assigned"] += 1
        if c.status in {ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED}:
            dept_map[dname]["resolved"] += 1
        elif c.status in OPEN_STATUSES:
            dept_map[dname]["pending"] += 1
        if is_complaint_overdue(c, now):
            dept_map[dname]["overdue"] += 1
    departments = [
        DepartmentPerfPointOut(
            department=d,
            assigned=vals["assigned"],
            resolved=vals["resolved"],
            pending=vals["pending"],
            overdue=vals["overdue"],
        )
        for d, vals in sorted(dept_map.items(), key=lambda x: (-x[1]["assigned"], x[0]))
    ]

    # 5. Buildings & 6. Priorities
    b_counts: dict[str, int] = defaultdict(int)
    p_counts: dict[str, int] = defaultdict(int)
    for c in general_rows:
        b_counts[c.block_name_snapshot] += 1
    for c in complaints:
        p_counts[c.priority.value] += 1
    buildings = [
        LabelCountPointOut(label=k, count=v)
        for k, v in sorted(b_counts.items(), key=lambda x: (-x[1], x[0]))
    ]
    priorities = [
        LabelCountPointOut(label=pr.value.upper(), count=p_counts.get(pr.value, 0))
        for pr in (ComplaintPriority.LOW, ComplaintPriority.MEDIUM, ComplaintPriority.HIGH, ComplaintPriority.CRITICAL)
    ]

    # 8. Resolution duration buckets
    dur_buckets = {"< 2h": 0, "2h - 24h": 0, "24h - 72h": 0, "> 72h": 0}
    for hrs in completed_hours:
        if hrs < 2:
            dur_buckets["< 2h"] += 1
        elif hrs <= 24:
            dur_buckets["2h - 24h"] += 1
        elif hrs <= 72:
            dur_buckets["24h - 72h"] += 1
        else:
            dur_buckets["> 72h"] += 1
    resolution_distribution = [
        ResolutionBucketOut(bucket=k, count=v) for k, v in dur_buckets.items()
    ]

    # 9. Satisfaction star breakdown
    satisfaction_distribution = [
        StarRatingPointOut(stars=s, label=f"{s} Star{'s' if s > 1 else ''}", count=rating_counts[s])
        for s in (1, 2, 3, 4, 5)
    ]

    # 10. Reopened complaint analysis
    reopen_map: dict[str, dict[str, int]] = defaultdict(lambda: {"tickets": 0, "events": 0})
    for c in general_rows:
        if c.reopened_count > 0 or c.status == ComplaintStatus.REOPENED:
            reopen_map[c.category]["tickets"] += 1
            reopen_map[c.category]["events"] += max(1, int(c.reopened_count))
    reopen_analysis = [
        ReopenBreakdownPointOut(
            category=cat,
            reopened_tickets=vals["tickets"],
            total_reopen_events=vals["events"],
        )
        for cat, vals in sorted(reopen_map.items(), key=lambda x: (-x[1]["events"], x[0]))
    ]

    # Campus Infrastructure Intelligence (general non-sensitive rows grouped by registered facility)
    fac_agg: dict[int, list[Complaint]] = defaultdict(list)
    blk_agg: dict[str, list[Complaint]] = defaultdict(list)
    for c in general_rows:
        fac_agg[c.facility_id].append(c)
        blk_agg[c.block_name_snapshot].append(c)

    fac_health_items: list[FacilityHealthItemOut] = []
    for fid, items in fac_agg.items():
        sample = items[0]
        f_open = sum(1 for x in items if x.status in OPEN_STATUSES)
        f_over = sum(1 for x in items if is_complaint_overdue(x, now))
        f_crit = sum(
            1 for x in items if x.status in OPEN_STATUSES and x.priority == ComplaintPriority.CRITICAL
        )
        f_elec = sum(1 for x in items if x.category == ComplaintCategory.ELECTRICAL.value)
        f_it = sum(1 for x in items if x.category == ComplaintCategory.IT_AND_INTERNET.value)
        f_lab = sum(1 for x in items if x.category == ComplaintCategory.LAB_EQUIPMENT.value)
        f_dur = [
            max(0.0, ((ensure_utc(x.resolved_at) or now) - (ensure_utc(x.created_at) or now)).total_seconds() / 3600.0)
            for x in items
            if x.status in {ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED} and x.resolved_at
        ]
        h_status, h_label = _classify_health(
            open_cnt=f_open, overdue_cnt=f_over, critical_open=f_crit
        )
        fac_health_items.append(
            FacilityHealthItemOut(
                facility_id=fid,
                facility_code=sample.facility_code_snapshot,
                facility_name=sample.facility_name_snapshot,
                block_name=sample.block_name_snapshot,
                floor_label=sample.floor_label_snapshot,
                room_number=sample.room_number_snapshot,
                facility_type=sample.facility_type_snapshot,
                total_complaints=len(items),
                open_complaints=f_open,
                overdue_complaints=f_over,
                critical_open=f_crit,
                electrical_issues=f_elec,
                internet_issues=f_it,
                lab_equipment_issues=f_lab,
                avg_resolution_hours=round(sum(f_dur) / len(f_dur), 2) if f_dur else None,
                health_status=h_status,
                health_label=h_label,
            )
        )

    blk_items: list[BuildingIntensityItemOut] = []
    for blk_name, items in blk_agg.items():
        b_open = sum(1 for x in items if x.status in OPEN_STATUSES)
        b_over = sum(1 for x in items if is_complaint_overdue(x, now))
        b_crit = sum(
            1 for x in items if x.status in OPEN_STATUSES and x.priority == ComplaintPriority.CRITICAL
        )
        h_st, _ = _classify_health(open_cnt=b_open, overdue_cnt=b_over, critical_open=b_crit)
        blk_items.append(
            BuildingIntensityItemOut(
                block_name=blk_name,
                total_complaints=len(items),
                open_complaints=b_open,
                overdue_complaints=b_over,
                electrical_issues=sum(1 for x in items if x.category == ComplaintCategory.ELECTRICAL.value),
                internet_issues=sum(1 for x in items if x.category == ComplaintCategory.IT_AND_INTERNET.value),
                lab_equipment_issues=sum(1 for x in items if x.category == ComplaintCategory.LAB_EQUIPMENT.value),
                health_status=h_st,
            )
        )
    blk_items.sort(key=lambda b: (-b.total_complaints, b.block_name))

    infrastructure = CampusInfrastructureIntelligenceOut(
        health_formula_explanation=HEALTH_FORMULA_EXPLANATION,
        top_reported_locations=sorted(fac_health_items, key=lambda x: (-x.total_complaints, x.facility_name))[:10],
        buildings=blk_items,
        recurring_electrical_locations=sorted(
            [x for x in fac_health_items if x.electrical_issues > 0],
            key=lambda x: (-x.electrical_issues, -x.total_complaints),
        )[:6],
        recurring_internet_locations=sorted(
            [x for x in fac_health_items if x.internet_issues > 0],
            key=lambda x: (-x.internet_issues, -x.total_complaints),
        )[:6],
        recurring_lab_equipment_locations=sorted(
            [x for x in fac_health_items if x.lab_equipment_issues > 0],
            key=lambda x: (-x.lab_equipment_issues, -x.total_complaints),
        )[:6],
        repeated_complaint_facilities=sorted(
            [x for x in fac_health_items if x.total_complaints >= 2],
            key=lambda x: (-x.total_complaints, -x.open_complaints),
        )[:10],
        locations_needing_attention=sorted(
            [x for x in fac_health_items if x.health_status != "good"],
            key=lambda x: (0 if x.health_status == "high_maintenance_workload" else 1, -x.overdue_complaints, -x.open_complaints),
        )[:10],
    )

    # Filter options metadata
    all_depts = list(db.scalars(select(Department).order_by(Department.department_name.asc())).all())
    all_facs = list(db.scalars(select(Facility).order_by(Facility.block_name.asc(), Facility.facility_name.asc())).all())
    p_settings = get_or_create_platform_settings(db, settings)
    filter_options = AnalyticsFilterOptionsOut(
        buildings=sorted({f.block_name for f in all_facs}),
        categories=list(SUPPORTED_COMPLAINT_CATEGORIES),
        departments=[{"id": d.id, "name": d.department_name} for d in all_depts],
        facilities=[
            {
                "id": f.id,
                "label": f"{f.facility_name} ({f.block_name} - {f.room_number})",
                "block_name": f.block_name,
            }
            for f in all_facs
        ],
        academic_period_label=p_settings.academic_period_label,
        academic_period_start=p_settings.academic_period_start.isoformat() if p_settings.academic_period_start else None,
        academic_period_end=p_settings.academic_period_end.isoformat() if p_settings.academic_period_end else None,
    )

    return AnalyticsDashboardResponse(
        range_preset=range_preset,
        effective_from=eff_from,
        effective_to=eff_to,
        granularity=granularity,
        empty_data=total == 0,
        sensitive_excluded_notice=(
            "Restricted safety/harassment complaints are excluded from general location breakdowns "
            "and strictly scoped to cleared administrators."
        ),
        kpis=kpis,
        trends=trends,
        categories=categories,
        statuses=statuses,
        departments=departments,
        buildings=buildings,
        priorities=priorities,
        sla_compliance=SlaComplianceBreakdownOut(
            resolved_within_sla=res_within,
            resolved_after_sla=res_after,
            open_within_sla=open_within,
            open_overdue=open_over,
            no_sla_policy=no_sla,
        ),
        resolution_distribution=resolution_distribution,
        satisfaction_distribution=satisfaction_distribution,
        reopen_analysis=reopen_analysis,
        infrastructure=infrastructure,
        filter_options=filter_options,
    )
