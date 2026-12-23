"use client";

import { useEffect, useState } from "react";
import {
  Download,
  FileSpreadsheet,
  FileText,
  History,
  Info,
  Loader2,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";

import { ManagementShell } from "@/components/management/ManagementShell";
import {
  downloadManagementReport,
  fetchManagementAnalytics,
  fetchReportsCatalog,
} from "@/lib/api/platform";
import {
  COMPLAINT_CATEGORIES,
  COMPLAINT_PRIORITY_OPTIONS,
  COMPLAINT_STATUS_OPTIONS,
  type ComplaintPriority,
  type ComplaintStatus,
} from "@/types/complaint";
import type {
  AnalyticsFilterOptions,
  RangePreset,
  ReportAuditLogItem,
  ReportCatalogItem,
  ReportFormat,
  ReportType,
} from "@/types/platform";

function ReportsContent() {
  const [catalog, setCatalog] = useState<ReportCatalogItem[]>([]);
  const [audits, setAudits] = useState<ReportAuditLogItem[]>([]);
  const [filterOpts, setFilterOpts] = useState<AnalyticsFilterOptions | null>(null);
  const [selectedType, setSelectedType] = useState<ReportType>("complete_summary");
  const [selectedFormat, setSelectedFormat] = useState<ReportFormat>("pdf");

  const [rangePreset, setRangePreset] = useState<RangePreset>("30d");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [category, setCategory] = useState("");
  const [building, setBuilding] = useState("");
  const [departmentId, setDepartmentId] = useState<number | "">("");
  const [statusFilter, setStatusFilter] = useState<ComplaintStatus | "">("");
  const [priority, setPriority] = useState<ComplaintPriority | "">("");

  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  async function reloadCatalog() {
    const [catRes, analyticsRes] = await Promise.all([
      fetchReportsCatalog(),
      fetchManagementAnalytics({ range_preset: "30d" }),
    ]);
    setCatalog(catRes.report_types);
    setAudits(catRes.recent_report_audits);
    setFilterOpts(analyticsRes.filter_options);
  }

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchReportsCatalog(),
      fetchManagementAnalytics({ range_preset: "30d" }),
    ])
      .then(([catRes, analyticsRes]) => {
        if (!active) return;
        setCatalog(catRes.report_types);
        setAudits(catRes.recent_report_audits);
        setFilterOpts(analyticsRes.filter_options);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setErrorMsg(err instanceof Error ? err.message : "Failed to load report catalog.");
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleDownload() {
    setDownloading(true);
    setStatusMsg("");
    setErrorMsg("");
    try {
      await downloadManagementReport(selectedType, selectedFormat, {
        range_preset: rangePreset,
        date_from: rangePreset === "custom" && dateFrom ? dateFrom : undefined,
        date_to: rangePreset === "custom" && dateTo ? dateTo : undefined,
        category: category || undefined,
        building: building || undefined,
        department_id: typeof departmentId === "number" ? departmentId : undefined,
        status: statusFilter || undefined,
        priority: priority || undefined,
      });
      await reloadCatalog();
      setStatusMsg(
        `Generated & audited ${selectedFormat.toUpperCase()} download for "${selectedType}".`
      );
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Unable to generate report export."
      );
    } finally {
      setDownloading(false);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white py-16 text-sm font-medium text-navy-900 shadow-xs">
        <Loader2 className="h-5 w-5 animate-spin text-blue-700" aria-hidden="true" />
        Loading management report templates...
      </div>
    );
  }

  const activeTemplate = catalog.find((c) => c.report_type === selectedType);

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-3 rounded-xl border border-blue-200 bg-blue-50/70 p-4 text-xs text-blue-950">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
        <div>
          <p className="font-bold">Privacy-Preserving &amp; Formula-Safe Exports</p>
          <p className="mt-0.5">
            All general CSV, Excel (.xlsx), and PDF exports strictly exclude student names, roll numbers, sensitive safety/harassment cases, and private evidence attachments. Spreadsheet cells neutralize formula-injection prefixes and every download is logged below.
          </p>
        </div>
      </div>

      {statusMsg && (
        <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-900">
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-900">
          {errorMsg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="space-y-3 lg:col-span-5">
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
            1. Select Report Template (8 Types)
          </h2>
          <div className="space-y-2.5">
            {catalog.map((item) => {
              const selected = item.report_type === selectedType;
              return (
                <button
                  key={item.report_type}
                  type="button"
                  onClick={() => setSelectedType(item.report_type)}
                  className={`w-full rounded-xl border p-4 text-left transition-colors ${
                    selected
                      ? "border-blue-600 bg-blue-50/60 shadow-xs"
                      : "border-slate-200 bg-white hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-bold text-navy-900">{item.title}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                        selected
                          ? "bg-blue-700 text-white"
                          : "bg-slate-100 text-slate-600"
                      }`}
                    >
                      {selected ? "Selected" : "Choose"}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">{item.description}</p>
                  <p className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-medium text-blue-800">
                    <Info className="h-3 w-3 shrink-0" aria-hidden="true" />
                    {item.privacy_note}
                  </p>
                </button>
              );
            })}
          </div>
        </section>

        <section className="space-y-5 lg:col-span-7">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="text-sm font-bold text-navy-900">
              2. Configure Filters &amp; Export Format
            </h2>
            {activeTemplate && (
              <p className="mt-1 text-xs text-slate-500">
                Preparing: <strong className="text-navy-900">{activeTemplate.title}</strong>
              </p>
            )}

            <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="rep-range" className="block text-[11px] font-semibold text-navy-900">
                  Date Range
                </label>
                <select
                  id="rep-range"
                  value={rangePreset}
                  onChange={(e) => setRangePreset(e.target.value as RangePreset)}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
                >
                  <option value="today">Today</option>
                  <option value="7d">Last 7 Days</option>
                  <option value="30d">Last 30 Days</option>
                  <option value="90d">Last 90 Days</option>
                  <option value="academic_period">
                    {filterOpts?.academic_period_label || "Academic Period"}
                  </option>
                  <option value="all">All Time</option>
                  <option value="custom">Custom Range</option>
                </select>
              </div>

              <div>
                <label htmlFor="rep-format" className="block text-[11px] font-semibold text-navy-900">
                  Download Format
                </label>
                <div className="mt-1 grid grid-cols-3 gap-2">
                  {(
                    [
                      { id: "pdf", label: "PDF", icon: FileText },
                      { id: "xlsx", label: "Excel", icon: FileSpreadsheet },
                      { id: "csv", label: "CSV", icon: FileText },
                    ] as const
                  ).map((fmt) => {
                    const Icon = fmt.icon;
                    return (
                      <button
                        key={fmt.id}
                        type="button"
                        onClick={() => setSelectedFormat(fmt.id)}
                        className={`inline-flex h-9 items-center justify-center gap-1 rounded-lg border text-xs font-semibold ${
                          selectedFormat === fmt.id
                            ? "border-blue-600 bg-blue-700 text-white"
                            : "border-slate-300 bg-white text-navy-900 hover:bg-slate-50"
                        }`}
                      >
                        <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                        {fmt.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              {rangePreset === "custom" && (
                <>
                  <div>
                    <label htmlFor="rep-from" className="block text-[11px] font-semibold text-navy-900">
                      From Date
                    </label>
                    <input
                      id="rep-from"
                      type="date"
                      value={dateFrom}
                      onChange={(e) => setDateFrom(e.target.value)}
                      className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-2.5 text-xs text-navy-900"
                    />
                  </div>
                  <div>
                    <label htmlFor="rep-to" className="block text-[11px] font-semibold text-navy-900">
                      To Date
                    </label>
                    <input
                      id="rep-to"
                      type="date"
                      value={dateTo}
                      onChange={(e) => setDateTo(e.target.value)}
                      className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-2.5 text-xs text-navy-900"
                    />
                  </div>
                </>
              )}

              <div>
                <label htmlFor="rep-cat" className="block text-[11px] font-semibold text-navy-900">
                  Category Filter
                </label>
                <select
                  id="rep-cat"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
                >
                  <option value="">All Categories</option>
                  {COMPLAINT_CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="rep-bld" className="block text-[11px] font-semibold text-navy-900">
                  Building Filter
                </label>
                <select
                  id="rep-bld"
                  value={building}
                  onChange={(e) => setBuilding(e.target.value)}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
                >
                  <option value="">All Buildings</option>
                  {(filterOpts?.buildings || []).map((b) => (
                    <option key={b} value={b}>
                      {b}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="rep-dept" className="block text-[11px] font-semibold text-navy-900">
                  Department Filter
                </label>
                <select
                  id="rep-dept"
                  value={departmentId}
                  onChange={(e) =>
                    setDepartmentId(e.target.value ? Number(e.target.value) : "")
                  }
                  className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
                >
                  <option value="">All Departments</option>
                  {(filterOpts?.departments || []).map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="rep-status" className="block text-[11px] font-semibold text-navy-900">
                  Status &amp; Priority
                </label>
                <div className="mt-1 grid grid-cols-2 gap-2">
                  <select
                    id="rep-status"
                    aria-label="Status filter"
                    value={statusFilter}
                    onChange={(e) =>
                      setStatusFilter((e.target.value as ComplaintStatus) || "")
                    }
                    className="h-9 rounded-lg border border-slate-300 bg-white px-2 text-xs text-navy-900"
                  >
                    <option value="">All Status</option>
                    {COMPLAINT_STATUS_OPTIONS.map((s) => (
                      <option key={s.value} value={s.value}>
                        {s.label}
                      </option>
                    ))}
                  </select>
                  <select
                    id="rep-prio"
                    aria-label="Priority filter"
                    value={priority}
                    onChange={(e) =>
                      setPriority((e.target.value as ComplaintPriority) || "")
                    }
                    className="h-9 rounded-lg border border-slate-300 bg-white px-2 text-xs text-navy-900"
                  >
                    <option value="">All Priority</option>
                    {COMPLAINT_PRIORITY_OPTIONS.map((p) => (
                      <option key={p.value} value={p.value}>
                        {p.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </div>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4">
              <p className="text-[11px] text-slate-500">
                Includes branded Campus360 AI header, frozen Excel columns, and paginated ReportLab PDF tables.
              </p>
              <button
                type="button"
                disabled={downloading}
                onClick={() => void handleDownload()}
                className="inline-flex h-10 items-center gap-2 rounded-lg bg-navy-900 px-5 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
              >
                {downloading ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Download className="h-4 w-4" aria-hidden="true" />
                )}
                {downloading
                  ? `Generating ${selectedFormat.toUpperCase()}...`
                  : `Download ${selectedFormat.toUpperCase()} Report`}
              </button>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-blue-700" aria-hidden="true" />
                <h3 className="text-sm font-bold text-navy-900">
                  Recent Audited Report Downloads ({audits.length})
                </h3>
              </div>
              <button
                type="button"
                onClick={() => void reloadCatalog()}
                className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700 hover:underline"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Refresh
              </button>
            </div>

            {audits.length === 0 ? (
              <p className="mt-3 text-xs text-slate-500">No reports exported yet.</p>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
                    <tr>
                      <th className="px-2.5 py-2">Report Type</th>
                      <th className="px-2.5 py-2">Format</th>
                      <th className="px-2.5 py-2">Rows</th>
                      <th className="px-2.5 py-2">Exported By</th>
                      <th className="px-2.5 py-2">Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {audits.map((a) => (
                      <tr key={a.id}>
                        <td className="px-2.5 py-2 font-medium text-navy-900">
                          {a.report_type}
                        </td>
                        <td className="px-2.5 py-2 font-mono uppercase text-blue-700">
                          {a.export_format}
                        </td>
                        <td className="px-2.5 py-2 font-mono">{a.row_count}</td>
                        <td className="px-2.5 py-2">{a.actor_display}</td>
                        <td className="px-2.5 py-2 text-[11px] text-slate-500">
                          {new Date(a.created_at).toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}

export function ManagementReportsClient() {
  return (
    <ManagementShell
      title="Reports & Privacy-Safe Exports"
      subtitle="Generate audited CSV, Excel (.xlsx), and paginated PDF reports across all institutional complaint dimensions."
    >
      {() => <ReportsContent />}
    </ManagementShell>
  );
}
