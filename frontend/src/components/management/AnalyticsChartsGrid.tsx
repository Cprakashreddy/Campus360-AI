"use client";

import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { AnalyticsDashboardResponse } from "@/types/platform";

const CHART_PALETTE = [
  "#0F294A",
  "#1D4ED8",
  "#0369A1",
  "#047857",
  "#B45309",
  "#6D28D9",
  "#0E7490",
  "#4338CA",
  "#BE123C",
  "#334155",
];

function EmptyChartState({ label }: { label: string }) {
  return (
    <div className="flex h-56 items-center justify-center rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 text-center text-xs text-slate-500">
      No data available for {label} under the active filters.
    </div>
  );
}

export default function AnalyticsChartsGrid({
  data,
}: {
  data: AnalyticsDashboardResponse;
}) {
  const [tableView, setTableView] = useState(false);

  const slaPieData = [
    { name: "Resolved Within SLA", value: data.sla_compliance.resolved_within_sla, color: "#047857" },
    { name: "Resolved After SLA", value: data.sla_compliance.resolved_after_sla, color: "#B45309" },
    { name: "Open Within SLA", value: data.sla_compliance.open_within_sla, color: "#1D4ED8" },
    { name: "Open Overdue", value: data.sla_compliance.open_overdue, color: "#B91C1C" },
    { name: "No SLA Policy", value: data.sla_compliance.no_sla_policy, color: "#64748B" },
  ].filter((x) => x.value > 0);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
          Interactive Operational Charts (10 Views)
        </h2>
        <button
          type="button"
          onClick={() => setTableView((v) => !v)}
          className="h-8 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
        >
          {tableView ? "Switch to Recharts Views" : "Show Accessible Data Tables"}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* 1. Complaint Trends */}
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-bold text-navy-900">
            1. Complaint Trends ({data.granularity} buckets)
          </h3>
          <p className="mb-3 text-xs text-slate-500">
            Reported vs resolved complaints across the selected period.
          </p>
          {data.trends.length === 0 ? (
            <EmptyChartState label="complaint trends" />
          ) : tableView ? (
            <div className="max-h-56 overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                  <tr><th className="px-2 py-1.5">Period</th><th className="px-2 py-1.5">Reported</th><th className="px-2 py-1.5">Resolved</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.trends.map((t) => (
                    <tr key={t.bucket_label}><td className="px-2 py-1.5 font-mono">{t.bucket_label}</td><td className="px-2 py-1.5">{t.reported}</td><td className="px-2 py-1.5">{t.resolved}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="bucket_label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line type="monotone" dataKey="reported" name="Reported" stroke="#1D4ED8" strokeWidth={2.5} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="resolved" name="Resolved" stroke="#047857" strokeWidth={2.5} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 2. Category Distribution */}
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-bold text-navy-900">
            2. Complaint Category Distribution
          </h3>
          <p className="mb-3 text-xs text-slate-500">
            Non-sensitive category volumes in current scope.
          </p>
          {data.categories.length === 0 ? (
            <EmptyChartState label="categories" />
          ) : tableView ? (
            <div className="max-h-56 overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                  <tr><th className="px-2 py-1.5">Category</th><th className="px-2 py-1.5">Complaints</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.categories.map((c) => (
                    <tr key={c.label}><td className="px-2 py-1.5">{c.label}</td><td className="px-2 py-1.5 font-mono">{c.count}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.categories}
                    dataKey="count"
                    nameKey="label"
                    cx="50%"
                    cy="50%"
                    innerRadius={48}
                    outerRadius={82}
                    paddingAngle={2}
                  >
                    {data.categories.map((entry, idx) => (
                      <Cell key={entry.label} fill={CHART_PALETTE[idx % CHART_PALETTE.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 3. Status Distribution */}
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-bold text-navy-900">
            3. Lifecycle Status Distribution
          </h3>
          <p className="mb-3 text-xs text-slate-500">
            Current 8-stage operational lifecycle counts.
          </p>
          {data.statuses.length === 0 ? (
            <EmptyChartState label="status distribution" />
          ) : tableView ? (
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                <tr><th className="px-2 py-1.5">Status</th><th className="px-2 py-1.5">Count</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.statuses.map((s) => (
                  <tr key={s.label}><td className="px-2 py-1.5">{s.label}</td><td className="px-2 py-1.5 font-mono">{s.count}</td></tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.statuses}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Tickets" fill="#0F294A" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 4. Department Performance */}
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-bold text-navy-900">
            4. Department Workload &amp; Performance
          </h3>
          <p className="mb-3 text-xs text-slate-500">
            Assigned vs resolved, pending, and overdue counts per unit.
          </p>
          {data.departments.length === 0 ? (
            <EmptyChartState label="department performance" />
          ) : tableView ? (
            <div className="max-h-56 overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                  <tr><th className="px-2 py-1.5">Department</th><th className="px-2 py-1.5">Assigned</th><th className="px-2 py-1.5">Resolved</th><th className="px-2 py-1.5">Pending</th><th className="px-2 py-1.5">Overdue</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.departments.map((d) => (
                    <tr key={d.department}><td className="px-2 py-1.5">{d.department}</td><td className="px-2 py-1.5 font-mono">{d.assigned}</td><td className="px-2 py-1.5 font-mono">{d.resolved}</td><td className="px-2 py-1.5 font-mono">{d.pending}</td><td className="px-2 py-1.5 font-mono text-red-700">{d.overdue}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.departments}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="department" tick={{ fontSize: 10 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="resolved" name="Resolved" fill="#047857" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="pending" name="Pending" fill="#1D4ED8" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="overdue" name="Overdue" fill="#B91C1C" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 5. Building Distribution */}
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-bold text-navy-900">
            5. Building-Wise Complaint Distribution
          </h3>
          <p className="mb-3 text-xs text-slate-500">
            Infrastructure issue counts grouped across campus blocks.
          </p>
          {data.buildings.length === 0 ? (
            <EmptyChartState label="building distribution" />
          ) : tableView ? (
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                <tr><th className="px-2 py-1.5">Building</th><th className="px-2 py-1.5">Complaints</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.buildings.map((b) => (
                  <tr key={b.label}><td className="px-2 py-1.5">{b.label}</td><td className="px-2 py-1.5 font-mono">{b.count}</td></tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.buildings} layout="vertical" margin={{ left: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="label" width={120} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Complaints" fill="#0369A1" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 6. Priority Distribution */}
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-bold text-navy-900">
            6. Priority Distribution
          </h3>
          <p className="mb-3 text-xs text-slate-500">
            LOW, MEDIUM, HIGH, and CRITICAL severity breakdown.
          </p>
          {data.empty_data ? (
            <EmptyChartState label="priorities" />
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.priorities}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Complaints" radius={[4, 4, 0, 0]}>
                    {data.priorities.map((entry) => {
                      const fill =
                        entry.label === "CRITICAL"
                          ? "#B91C1C"
                          : entry.label === "HIGH"
                            ? "#D97706"
                            : entry.label === "MEDIUM"
                              ? "#1D4ED8"
                              : "#64748B";
                      return <Cell key={entry.label} fill={fill} />;
                    })}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 7. SLA Compliance */}
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-bold text-navy-900">
            7. SLA Compliance Breakdown
          </h3>
          <p className="mb-3 text-xs text-slate-500">
            Deadline adherence across completed and active open complaints.
          </p>
          {slaPieData.length === 0 ? (
            <EmptyChartState label="SLA compliance" />
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={slaPieData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={44}
                    outerRadius={80}
                    paddingAngle={2}
                  >
                    {slaPieData.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 8. Resolution Time Analysis */}
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-navy-900">
                8. Resolution Time Distribution (Completed Only)
              </h3>
              <p className="mb-3 text-xs text-slate-500">
                Mean: {data.kpis.avg_resolution_hours ?? "N/A"}h &bull; Median:{" "}
                {data.kpis.median_resolution_hours ?? "N/A"}h (unresolved tickets excluded).
              </p>
            </div>
          </div>
          {data.resolution_distribution.every((b) => b.count === 0) ? (
            <EmptyChartState label="completed resolution times" />
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.resolution_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Completed Complaints" fill="#0F294A" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 9. Student Satisfaction Distribution */}
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-bold text-navy-900">
            9. Student Satisfaction Rating Distribution (1&ndash;5 Stars)
          </h3>
          <p className="mb-3 text-xs text-slate-500">
            Collected exclusively during student confirmation feedback (
            {data.kpis.feedback_count} response{data.kpis.feedback_count === 1 ? "" : "s"}).
          </p>
          {data.satisfaction_distribution.every((s) => s.count === 0) ? (
            <EmptyChartState label="student ratings" />
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.satisfaction_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Ratings" fill="#047857" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 10. Reopened Complaint Analysis */}
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-bold text-navy-900">
            10. Reopened Complaint Analysis
          </h3>
          <p className="mb-3 text-xs text-slate-500">
            Categories where students reported unresolved fixes.
          </p>
          {data.reopen_analysis.length === 0 ? (
            <EmptyChartState label="reopened complaints" />
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.reopen_analysis}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="category" tick={{ fontSize: 10 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="reopened_tickets" name="Tickets Reopened" fill="#D97706" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="total_reopen_events" name="Total Reopen Cycles" fill="#B91C1C" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
