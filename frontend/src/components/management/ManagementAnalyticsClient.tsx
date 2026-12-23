"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  BarChart3,
  Building2,
  Cpu,
  Download,
  Droplets,
  Info,
  Loader2,
  RefreshCw,
  Wrench,
  Zap,
} from "lucide-react";

import { ManagementShell } from "@/components/management/ManagementShell";
import { fetchManagementAnalytics } from "@/lib/api/platform";
import {
  COMPLAINT_CATEGORIES,
  COMPLAINT_PRIORITY_OPTIONS,
  COMPLAINT_STATUS_OPTIONS,
  type ComplaintPriority,
  type ComplaintStatus,
} from "@/types/complaint";
import type {
  AnalyticsDashboardResponse,
  AnalyticsFilterQuery,
  FacilityHealthItem,
  RangePreset,
} from "@/types/platform";

const AnalyticsChartsGrid = dynamic(() => import("./AnalyticsChartsGrid"), {
  ssr: false,
  loading: () => (
    <div className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white py-14 text-xs text-slate-500">
      <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
      Loading interactive Recharts dashboards...
    </div>
  ),
});

function HealthBadge({
  status,
  label,
}: {
  status: FacilityHealthItem["health_status"];
  label: string;
}) {
  const cls =
    status === "high_maintenance_workload"
      ? "border-red-200 bg-red-50 text-red-900"
      : status === "attention_required"
        ? "border-amber-200 bg-amber-50 text-amber-900"
        : "border-emerald-200 bg-emerald-50 text-emerald-900";
  return (
    <span className={`inline-flex rounded-full border px-2.5 py-0.5 text-[10px] font-bold ${cls}`}>
      {label}
    </span>
  );
}

function AnalyticsContent() {
  const [data, setData] = useState<AnalyticsDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [rangePreset, setRangePreset] = useState<RangePreset>("30d");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [category, setCategory] = useState("");
  const [building, setBuilding] = useState("");
  const [facilityId, setFacilityId] = useState<number | "">("");
  const [departmentId, setDepartmentId] = useState<number | "">("");
  const [statusFilter, setStatusFilter] = useState<ComplaintStatus | "">("");
  const [priority, setPriority] = useState<ComplaintPriority | "">("");
  const [slaCompliance, setSlaCompliance] = useState<"all" | "within_sla" | "overdue">("all");
  const [escalationLevel, setEscalationLevel] = useState<number | "">("");

  const loadAnalytics = useCallback(async (query: AnalyticsFilterQuery) => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchManagementAnalytics(query);
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load analytics dashboard."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const query: AnalyticsFilterQuery = {
      range_preset: rangePreset,
      date_from: rangePreset === "custom" && dateFrom ? dateFrom : undefined,
      date_to: rangePreset === "custom" && dateTo ? dateTo : undefined,
      category: category || undefined,
      building: building || undefined,
      facility_id: typeof facilityId === "number" ? facilityId : undefined,
      department_id: typeof departmentId === "number" ? departmentId : undefined,
      status: statusFilter || undefined,
      priority: priority || undefined,
      sla_compliance: slaCompliance,
      escalation_level: typeof escalationLevel === "number" ? escalationLevel : undefined,
    };
    const t = setTimeout(() => {
      void loadAnalytics(query);
    }, 0);
    return () => clearTimeout(t);
  }, [
    loadAnalytics,
    rangePreset,
    dateFrom,
    dateTo,
    category,
    building,
    facilityId,
    departmentId,
    statusFilter,
    priority,
    slaCompliance,
    escalationLevel,
  ]);

  function resetFilters() {
    setRangePreset("30d");
    setDateFrom("");
    setDateTo("");
    setCategory("");
    setBuilding("");
    setFacilityId("");
    setDepartmentId("");
    setStatusFilter("");
    setPriority("");
    setSlaCompliance("all");
    setEscalationLevel("");
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
          <div className="flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <h2 className="text-sm font-bold text-navy-900">
              Analytics Scope &amp; Real-Time Database Filters
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={resetFilters}
              className="h-8 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
            >
              Reset Filters
            </button>
            <Link
              href="/management/reports"
              className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-navy-900 px-3 text-xs font-semibold text-white hover:bg-navy-800"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Export Reports
            </Link>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label htmlFor="an-range" className="block text-[11px] font-semibold text-navy-900">
              Date Range Preset
            </label>
            <select
              id="an-range"
              value={rangePreset}
              onChange={(e) => setRangePreset(e.target.value as RangePreset)}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
            >
              <option value="today">Today</option>
              <option value="7d">Last 7 Days</option>
              <option value="30d">Last 30 Days</option>
              <option value="90d">Last 90 Days</option>
              <option value="academic_period">
                {data?.filter_options.academic_period_label || "This Academic Period"}
              </option>
              <option value="all">All Time</option>
              <option value="custom">Custom Date Range</option>
            </select>
          </div>

          {rangePreset === "custom" && (
            <>
              <div>
                <label htmlFor="an-from" className="block text-[11px] font-semibold text-navy-900">
                  From Date
                </label>
                <input
                  id="an-from"
                  type="date"
                  value={dateFrom}
                  onChange={(e) => setDateFrom(e.target.value)}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-2.5 text-xs text-navy-900"
                />
              </div>
              <div>
                <label htmlFor="an-to" className="block text-[11px] font-semibold text-navy-900">
                  To Date
                </label>
                <input
                  id="an-to"
                  type="date"
                  value={dateTo}
                  onChange={(e) => setDateTo(e.target.value)}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-2.5 text-xs text-navy-900"
                />
              </div>
            </>
          )}

          <div>
            <label htmlFor="an-cat" className="block text-[11px] font-semibold text-navy-900">
              Category
            </label>
            <select
              id="an-cat"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
            >
              <option value="">All Categories</option>
              {COMPLAINT_CATEGORIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="an-bld" className="block text-[11px] font-semibold text-navy-900">
              Building
            </label>
            <select
              id="an-bld"
              value={building}
              onChange={(e) => setBuilding(e.target.value)}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
            >
              <option value="">All Buildings</option>
              {(data?.filter_options.buildings || []).map((b) => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="an-fac" className="block text-[11px] font-semibold text-navy-900">
              Campus Facility
            </label>
            <select
              id="an-fac"
              value={facilityId}
              onChange={(e) => setFacilityId(e.target.value ? Number(e.target.value) : "")}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
            >
              <option value="">All Facilities</option>
              {(data?.filter_options.facilities || []).map((f) => (
                <option key={f.id} value={f.id}>{f.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="an-dept" className="block text-[11px] font-semibold text-navy-900">
              Department
            </label>
            <select
              id="an-dept"
              value={departmentId}
              onChange={(e) => setDepartmentId(e.target.value ? Number(e.target.value) : "")}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
            >
              <option value="">All Departments</option>
              {(data?.filter_options.departments || []).map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="an-status" className="block text-[11px] font-semibold text-navy-900">
              Status
            </label>
            <select
              id="an-status"
              value={statusFilter}
              onChange={(e) => setStatusFilter((e.target.value as ComplaintStatus) || "")}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
            >
              <option value="">All Statuses</option>
              {COMPLAINT_STATUS_OPTIONS.map((s) => (
                <option key={s.value} value={s.value}>{s.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="an-prio" className="block text-[11px] font-semibold text-navy-900">
              Priority
            </label>
            <select
              id="an-prio"
              value={priority}
              onChange={(e) => setPriority((e.target.value as ComplaintPriority) || "")}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
            >
              <option value="">All Priorities</option>
              {COMPLAINT_PRIORITY_OPTIONS.map((p) => (
                <option key={p.value} value={p.value}>{p.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="an-sla" className="block text-[11px] font-semibold text-navy-900">
              SLA Compliance
            </label>
            <select
              id="an-sla"
              value={slaCompliance}
              onChange={(e) => setSlaCompliance(e.target.value as "all" | "within_sla" | "overdue")}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
            >
              <option value="all">All SLA States</option>
              <option value="within_sla">Within SLA Only</option>
              <option value="overdue">Overdue / Breached Only</option>
            </select>
          </div>

          <div>
            <label htmlFor="an-esc" className="block text-[11px] font-semibold text-navy-900">
              Escalation Level
            </label>
            <select
              id="an-esc"
              value={escalationLevel}
              onChange={(e) => setEscalationLevel(e.target.value ? Number(e.target.value) : "")}
              className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
            >
              <option value="">All Escalation Levels</option>
              <option value="1">Level 1+</option>
              <option value="2">Level 2+</option>
              <option value="3">Level 3 Only</option>
            </select>
          </div>
        </div>
      </section>

      {error && (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-900">
          {error}
        </div>
      )}

      {loading && !data ? (
        <div className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white py-16 text-sm font-medium text-navy-900 shadow-xs">
          <RefreshCw className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
          Aggregating real complaint &amp; infrastructure metrics...
        </div>
      ) : data ? (
        <>
          <div className="flex items-start gap-2 rounded-xl border border-blue-200 bg-blue-50/60 px-4 py-3 text-xs text-blue-950">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
            <span>
              <strong>Privacy Scope:</strong> {data.sensitive_excluded_notice} Window:{" "}
              <span className="font-mono">
                {data.effective_from || "Start"} &rarr; {data.effective_to || "Present"}
              </span>
              .
            </span>
          </div>

          <section className="space-y-3">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              15 Real Database Operational &amp; Performance KPIs
            </h2>
            <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 lg:grid-cols-5">
              {[
                { label: "Total Complaints", val: data.kpis.total_complaints },
                { label: "Open Complaints", val: data.kpis.open_complaints },
                { label: "New (Submitted)", val: data.kpis.new_complaints },
                { label: "Under Review", val: data.kpis.under_review_complaints },
                { label: "In Progress", val: data.kpis.in_progress_complaints },
                { label: "Resolved (Pending Conf.)", val: data.kpis.resolved_complaints },
                {
                  label: "Closed (Stu / Admin)",
                  val: `${data.kpis.closed_complaints} (${data.kpis.student_confirmed_closures}/${data.kpis.administrative_closures})`,
                },
                { label: "Reopened", val: data.kpis.reopened_complaints },
                { label: "Overdue Open", val: data.kpis.overdue_complaints },
                { label: "Critical Severity", val: data.kpis.critical_complaints },
                {
                  label: "Resolution Rate",
                  val: data.kpis.resolution_rate_percent !== null ? `${data.kpis.resolution_rate_percent}%` : "N/A",
                },
                {
                  label: "Avg Resolution Time",
                  val: data.kpis.avg_resolution_hours !== null ? `${data.kpis.avg_resolution_hours}h` : "N/A",
                },
                {
                  label: "Median Resolution Time",
                  val: data.kpis.median_resolution_hours !== null ? `${data.kpis.median_resolution_hours}h` : "N/A",
                },
                {
                  label: "SLA Compliance Rate",
                  val: data.kpis.sla_compliance_rate_percent !== null ? `${data.kpis.sla_compliance_rate_percent}%` : "N/A",
                },
                {
                  label: "Student Satisfaction",
                  val: data.kpis.avg_satisfaction_rating !== null ? `${data.kpis.avg_satisfaction_rating} / 5 (${data.kpis.feedback_count})` : "N/A",
                },
              ].map((kpi) => (
                <div
                  key={kpi.label}
                  className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
                >
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    {kpi.label}
                  </p>
                  <p className="mt-1.5 text-xl font-bold text-navy-900">{kpi.val}</p>
                </div>
              ))}
            </div>
          </section>

          {data.empty_data ? (
            <div className="rounded-xl border border-slate-200 bg-white px-6 py-14 text-center shadow-xs">
              <BarChart3 className="mx-auto h-9 w-9 text-slate-300" aria-hidden="true" />
              <p className="mt-2 text-sm font-bold text-navy-900">
                No complaints recorded for the selected filters
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Adjust date preset, building, or status filters above, or run the expo demo seed to populate sample complaints.
              </p>
            </div>
          ) : (
            <AnalyticsChartsGrid data={data} />
          )}

          {/* Campus Infrastructure Intelligence */}
          <section className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Campus Infrastructure Intelligence &amp; Health Overview
              </h2>
            </div>

            <div className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-700 shadow-xs">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
              <div>
                <p className="font-bold text-navy-900">
                  Transparent Rule-Based Campus Health Overview (Non-Predictive Schematic Table)
                </p>
                <p className="mt-0.5">{data.infrastructure.health_formula_explanation}</p>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="flex items-center gap-2 text-sm font-bold text-navy-900">
                <Building2 className="h-4 w-4 text-blue-700" aria-hidden="true" />
                Building-Wise Complaint Intensity Schematic Matrix
              </h3>
              {data.infrastructure.buildings.length === 0 ? (
                <p className="mt-3 text-xs text-slate-500">No building complaint data yet.</p>
              ) : (
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Campus Building / Block</th>
                        <th className="px-3 py-2">Total</th>
                        <th className="px-3 py-2">Open</th>
                        <th className="px-3 py-2">Overdue</th>
                        <th className="px-3 py-2">Electrical</th>
                        <th className="px-3 py-2">IT / Internet</th>
                        <th className="px-3 py-2">Lab Equip</th>
                        <th className="px-3 py-2">Health Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {data.infrastructure.buildings.map((blk) => (
                        <tr key={blk.block_name}>
                          <td className="px-3 py-2 font-semibold text-navy-900">{blk.block_name}</td>
                          <td className="px-3 py-2 font-mono">{blk.total_complaints}</td>
                          <td className="px-3 py-2 font-mono">{blk.open_complaints}</td>
                          <td className="px-3 py-2 font-mono text-red-700">{blk.overdue_complaints}</td>
                          <td className="px-3 py-2 font-mono">{blk.electrical_issues}</td>
                          <td className="px-3 py-2 font-mono">{blk.internet_issues}</td>
                          <td className="px-3 py-2 font-mono">{blk.lab_equipment_issues}</td>
                          <td className="px-3 py-2">
                            <HealthBadge
                              status={blk.health_status}
                              label={
                                blk.health_status === "high_maintenance_workload"
                                  ? "High Maintenance Workload"
                                  : blk.health_status === "attention_required"
                                    ? "Attention Required"
                                    : "Good"
                              }
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <h3 className="text-sm font-bold text-navy-900">
                  Top Reported Facilities &amp; Average Resolution Duration
                </h3>
                {data.infrastructure.top_reported_locations.length === 0 ? (
                  <p className="mt-3 text-xs text-slate-500">No facility complaints recorded.</p>
                ) : (
                  <div className="mt-3 overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
                        <tr>
                          <th className="px-2 py-1.5">Facility</th>
                          <th className="px-2 py-1.5">Total</th>
                          <th className="px-2 py-1.5">Open</th>
                          <th className="px-2 py-1.5">Avg Res (h)</th>
                          <th className="px-2 py-1.5">Indicator</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {data.infrastructure.top_reported_locations.map((f) => (
                          <tr key={f.facility_code}>
                            <td className="px-2 py-1.5">
                              <span className="font-semibold text-navy-900">{f.facility_name}</span>
                              <span className="block font-mono text-[10px] text-slate-500">
                                {f.block_name} &bull; Rm {f.room_number}
                              </span>
                            </td>
                            <td className="px-2 py-1.5 font-mono">{f.total_complaints}</td>
                            <td className="px-2 py-1.5 font-mono">{f.open_complaints}</td>
                            <td className="px-2 py-1.5 font-mono">
                              {f.avg_resolution_hours ?? "N/A"}
                            </td>
                            <td className="px-2 py-1.5">
                              <HealthBadge status={f.health_status} label={f.health_label} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 gap-4">
                {[
                  {
                    title: "Recurring Electrical Issues",
                    icon: Zap,
                    items: data.infrastructure.recurring_electrical_locations,
                    countFn: (x: FacilityHealthItem) => `${x.electrical_issues} electrical`,
                  },
                  {
                    title: "Recurring Internet & WiFi Issues",
                    icon: Cpu,
                    items: data.infrastructure.recurring_internet_locations,
                    countFn: (x: FacilityHealthItem) => `${x.internet_issues} IT/network`,
                  },
                  {
                    title: "Recurring Laboratory Equipment Issues",
                    icon: Wrench,
                    items: data.infrastructure.recurring_lab_equipment_locations,
                    countFn: (x: FacilityHealthItem) => `${x.lab_equipment_issues} lab equip`,
                  },
                  {
                    title: "Repeated-Complaint Locations Needing Attention",
                    icon: Droplets,
                    items: data.infrastructure.locations_needing_attention,
                    countFn: (x: FacilityHealthItem) =>
                      `${x.open_complaints} open (${x.overdue_complaints} overdue)`,
                  },
                ].map((grp) => {
                  const Icon = grp.icon;
                  return (
                    <div
                      key={grp.title}
                      className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
                    >
                      <h4 className="flex items-center gap-1.5 text-xs font-bold text-navy-900">
                        <Icon className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                        {grp.title}
                      </h4>
                      {grp.items.length === 0 ? (
                        <p className="mt-1.5 text-[11px] text-slate-500">None flagged in range.</p>
                      ) : (
                        <ul className="mt-2 space-y-1 text-xs">
                          {grp.items.slice(0, 4).map((f) => (
                            <li
                              key={`${grp.title}-${f.facility_code}`}
                              className="flex items-center justify-between gap-2 text-[11px]"
                            >
                              <span className="truncate font-medium text-slate-800">
                                {f.facility_name} ({f.block_name})
                              </span>
                              <span className="shrink-0 font-mono font-semibold text-blue-800">
                                {grp.countFn(f)}
                              </span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}

export function ManagementAnalyticsClient() {
  return (
    <ManagementShell
      title="Analytics & Infrastructure Intelligence"
      subtitle="Interactive Recharts trends, SLA compliance, department performance, campus facility health, and real KPI telemetry."
    >
      {() => <AnalyticsContent />}
    </ManagementShell>
  );
}
