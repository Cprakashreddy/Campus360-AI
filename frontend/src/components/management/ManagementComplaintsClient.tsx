"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Clock,
  Flame,
  MapPin,
  Paperclip,
  RotateCcw,
  Search,
  ShieldAlert,
  UserCheck,
} from "lucide-react";

import { ComplaintPriorityBadge } from "@/components/complaints/ComplaintPriorityBadge";
import { ComplaintStatusBadge } from "@/components/complaints/ComplaintStatusBadge";
import { ManagementShell } from "@/components/management/ManagementShell";
import { fetchManagementComplaints } from "@/lib/api/complaints";
import {
  COMPLAINT_CATEGORIES,
  COMPLAINT_PRIORITY_OPTIONS,
  COMPLAINT_STATUS_OPTIONS,
  type ComplaintPriority,
  type ComplaintSortBy,
  type ComplaintStatus,
  type ManagementComplaintListResponse,
} from "@/types/complaint";

function ManagementInboxContent() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [statusFilter, setStatusFilter] = useState<ComplaintStatus | "">("");
  const [priorityFilter, setPriorityFilter] = useState<ComplaintPriority | "">("");
  const [departmentId, setDepartmentId] = useState<number | "">("");
  const [building, setBuilding] = useState("all");
  const [facilityId, setFacilityId] = useState<number | "">("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [dueBefore, setDueBefore] = useState("");
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [escalationLevel, setEscalationLevel] = useState<number | "">(() => {
    if (typeof window !== "undefined") {
      const param = new URLSearchParams(window.location.search).get("escalation_level");
      if (param && Number(param) >= 1) return Number(param);
    }
    return "";
  });
  const [sortBy, setSortBy] = useState<ComplaintSortBy>("newest");
  const [page, setPage] = useState(1);

  const [data, setData] = useState<ManagementComplaintListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) setLoading(true);
    });

    fetchManagementComplaints({
      search,
      category,
      status: statusFilter,
      priority: priorityFilter,
      department_id: departmentId,
      building,
      facility_id: facilityId,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      due_before: dueBefore || undefined,
      overdue_only: overdueOnly,
      escalation_level: escalationLevel,
      sort_by: sortBy,
      page,
      page_size: 15,
    })
      .then((res) => {
        if (!active) return;
        setData(res);
        setError("");
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load complaints.");
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [
    search,
    category,
    statusFilter,
    priorityFilter,
    departmentId,
    building,
    facilityId,
    dateFrom,
    dateTo,
    dueBefore,
    overdueOnly,
    escalationLevel,
    sortBy,
    page,
  ]);

  function resetFilters() {
    setSearch("");
    setCategory("all");
    setStatusFilter("");
    setPriorityFilter("");
    setDepartmentId("");
    setBuilding("all");
    setFacilityId("");
    setDateFrom("");
    setDateTo("");
    setDueBefore("");
    setOverdueOnly(false);
    setEscalationLevel("");
    setSortBy("newest");
    setPage(1);
  }

  const buildingOptions = data?.buildings ?? [];
  const departmentOptions = data?.departments ?? [];
  const facilityOptions =
    data?.facilities.filter((f) => building === "all" || f.block_name === building) ?? [];

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-4">
            <Search
              className="pointer-events-none absolute top-3 left-3 h-4 w-4 text-slate-400"
              aria-hidden="true"
            />
            <label htmlFor="mgr-complaint-search" className="sr-only">
              Search complaints by reference or title
            </label>
            <input
              id="mgr-complaint-search"
              type="search"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search Complaint ID or title..."
              className="h-10 w-full rounded-lg border border-slate-300 bg-white pr-3 pl-9 text-sm text-navy-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none"
            />
          </div>

          <div className="md:col-span-2">
            <label htmlFor="mgr-complaint-status" className="sr-only">
              Filter by status
            </label>
            <select
              id="mgr-complaint-status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value as ComplaintStatus | "");
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="">All Statuses</option>
              {COMPLAINT_STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="mgr-complaint-priority" className="sr-only">
              Filter by priority
            </label>
            <select
              id="mgr-complaint-priority"
              value={priorityFilter}
              onChange={(e) => {
                setPriorityFilter(e.target.value as ComplaintPriority | "");
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="">All Priorities</option>
              {COMPLAINT_PRIORITY_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="mgr-complaint-category" className="sr-only">
              Filter by category
            </label>
            <select
              id="mgr-complaint-category"
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="all">All Categories</option>
              {COMPLAINT_CATEGORIES.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="mgr-complaint-department" className="sr-only">
              Filter by assigned department
            </label>
            <select
              id="mgr-complaint-department"
              value={departmentId}
              onChange={(e) => {
                setDepartmentId(e.target.value ? Number(e.target.value) : "");
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="">All Departments</option>
              {departmentOptions.map((dept) => (
                <option key={dept.id} value={dept.id}>
                  {dept.department_name}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-3">
            <label htmlFor="mgr-complaint-building" className="sr-only">
              Filter by building
            </label>
            <select
              id="mgr-complaint-building"
              value={building}
              onChange={(e) => {
                setBuilding(e.target.value);
                setFacilityId("");
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="all">All Buildings / Blocks</option>
              {buildingOptions.map((blk) => (
                <option key={blk} value={blk}>
                  {blk}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-3">
            <label htmlFor="mgr-complaint-facility" className="sr-only">
              Filter by facility
            </label>
            <select
              id="mgr-complaint-facility"
              value={facilityId}
              onChange={(e) => {
                setFacilityId(e.target.value ? Number(e.target.value) : "");
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="">All Registered Facilities</option>
              {facilityOptions.map((fac) => (
                <option key={fac.id} value={fac.id}>
                  {fac.facility_name} ({fac.facility_code})
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-3">
            <label htmlFor="mgr-complaint-escalation" className="sr-only">
              Filter by escalation level
            </label>
            <select
              id="mgr-complaint-escalation"
              value={escalationLevel}
              onChange={(e) => {
                setEscalationLevel(e.target.value ? Number(e.target.value) : "");
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="">Any Escalation Level</option>
              <option value="1">Escalation Level &ge; 1</option>
              <option value="2">Escalation Level &ge; 2</option>
              <option value="3">Escalation Level 3 (Urgent)</option>
            </select>
          </div>

          <div className="md:col-span-3">
            <label htmlFor="mgr-complaint-sort" className="sr-only">
              Sort complaints
            </label>
            <select
              id="mgr-complaint-sort"
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value as ComplaintSortBy);
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-medium text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="newest">Sort: Newest First</option>
              <option value="oldest">Sort: Oldest First</option>
              <option value="highest_priority">Sort: Highest Priority</option>
              <option value="nearest_deadline">Sort: Nearest SLA Deadline</option>
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="mgr-date-from" className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Submitted From
            </label>
            <input
              id="mgr-date-from"
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              className="mt-0.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900 focus:border-blue-600 focus:outline-none"
            />
          </div>

          <div className="md:col-span-2">
            <label htmlFor="mgr-date-to" className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Submitted To
            </label>
            <input
              id="mgr-date-to"
              type="date"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setPage(1);
              }}
              className="mt-0.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900 focus:border-blue-600 focus:outline-none"
            />
          </div>

          <div className="md:col-span-3">
            <label htmlFor="mgr-due-before" className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              SLA Due On/Before
            </label>
            <input
              id="mgr-due-before"
              type="date"
              value={dueBefore}
              onChange={(e) => {
                setDueBefore(e.target.value);
                setPage(1);
              }}
              className="mt-0.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900 focus:border-blue-600 focus:outline-none"
            />
          </div>

          <div className="flex items-end md:col-span-3">
            <label className="flex h-9 w-full cursor-pointer items-center gap-2 rounded-lg border border-slate-300 bg-slate-50 px-3 text-xs font-semibold text-navy-900">
              <input
                type="checkbox"
                checked={overdueOnly}
                onChange={(e) => {
                  setOverdueOnly(e.target.checked);
                  setPage(1);
                }}
                className="h-4 w-4 rounded border-slate-300 text-red-700"
              />
              Overdue SLA Only
            </label>
          </div>

          <div className="flex items-end md:col-span-2">
            <button
              type="button"
              onClick={resetFilters}
              className="inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 text-xs font-semibold text-navy-900 hover:bg-slate-100"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reset
            </button>
          </div>
        </div>
      </section>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
        >
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          {[1, 2, 3, 4].map((row) => (
            <div key={row} className="h-16 animate-pulse rounded-lg bg-slate-100" />
          ))}
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-16 text-center shadow-xs">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
            <ClipboardList className="h-6 w-6" aria-hidden="true" />
          </div>
          <h2 className="mt-4 text-base font-bold text-navy-900">
            No Complaints Found
          </h2>
          <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-slate-600">
            No student complaints match the active filters, or no complaints have been submitted yet.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <th className="px-4 py-3">Complaint</th>
                    <th className="px-4 py-3">Priority & Status</th>
                    <th className="px-4 py-3">Department & SLA</th>
                    <th className="px-4 py-3">Facility & Reporter</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((item) => (
                    <tr
                      key={item.complaint_reference}
                      className={
                        item.requires_immediate_attention || item.is_overdue
                          ? "bg-red-50/25 hover:bg-red-50/50"
                          : "hover:bg-slate-50/70"
                      }
                    >
                      <td className="max-w-xs px-4 py-3.5 align-top">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-mono text-xs font-bold text-blue-800">
                            {item.complaint_reference}
                          </span>
                          {item.requires_immediate_attention && (
                            <span className="inline-flex items-center gap-1 rounded border border-red-300 bg-red-100 px-1.5 py-0.5 text-[10px] font-bold text-red-900">
                              <Flame className="h-3 w-3" aria-hidden="true" />
                              Urgent Attention
                            </span>
                          )}
                          {item.attachment_count > 0 && (
                            <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">
                              <Paperclip className="h-3 w-3" aria-hidden="true" />
                              {item.attachment_count}
                            </span>
                          )}
                        </div>
                        <p className="mt-1 line-clamp-2 font-semibold text-navy-900">
                          {item.title}
                        </p>
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          {item.category} &bull; {new Date(item.created_at).toLocaleDateString()}
                        </p>
                      </td>

                      <td className="px-4 py-3.5 align-top">
                        <div className="flex flex-col items-start gap-1.5">
                          <ComplaintStatusBadge
                            status={item.status}
                            label={item.status_label}
                          />
                          <ComplaintPriorityBadge
                            priority={item.priority}
                            label={item.priority_label}
                          />
                          {item.is_sensitive && (
                            <span className="inline-flex items-center gap-1 rounded border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-900">
                              <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                              Sensitive
                            </span>
                          )}
                        </div>
                      </td>

                      <td className="px-4 py-3.5 align-top text-xs">
                        <p className="font-semibold text-navy-900">
                          {item.assigned_department || "Unassigned"}
                        </p>
                        {item.due_at && (
                          <p
                            className={`mt-1 flex items-center gap-1 text-[11px] ${
                              item.is_overdue
                                ? "font-bold text-red-700"
                                : "text-slate-600"
                            }`}
                          >
                            <Clock className="h-3 w-3 shrink-0" aria-hidden="true" />
                            Due {new Date(item.due_at).toLocaleString()}
                          </p>
                        )}
                        {(item.is_overdue || item.escalation_level > 0) && (
                          <p className="mt-1 inline-flex items-center gap-1 rounded border border-red-200 bg-red-50 px-1.5 py-0.5 text-[10px] font-semibold text-red-900">
                            <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                            {item.is_overdue ? "Overdue" : "SLA"} &bull; Level{" "}
                            {item.escalation_level}
                          </p>
                        )}
                      </td>

                      <td className="px-4 py-3.5 align-top text-xs">
                        <p className="flex items-center gap-1 font-semibold text-navy-900">
                          <MapPin className="h-3.5 w-3.5 shrink-0 text-blue-700" aria-hidden="true" />
                          <span>{item.location.facility_name}</span>
                        </p>
                        <p className="mt-0.5 text-slate-600">
                          {item.location.block_name} &bull; Room{" "}
                          <span className="font-mono">{item.location.room_number}</span>
                        </p>
                        <p className="mt-1 flex items-center gap-1 text-[11px] text-slate-600">
                          <UserCheck className="h-3 w-3 text-blue-700" aria-hidden="true" />
                          {item.student.full_name} ({item.student.roll_number})
                        </p>
                      </td>

                      <td className="px-4 py-3.5 text-right align-top">
                        <Link
                          href={`/management/complaints/${encodeURIComponent(item.complaint_reference)}`}
                          className="inline-flex h-8 items-center rounded-lg bg-navy-900 px-3 text-xs font-semibold text-white hover:bg-navy-800"
                        >
                          Manage
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600">
            <span>
              Page <strong>{data.page}</strong> of <strong>{data.total_pages}</strong> (
              {data.total} total complaints)
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={data.page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex h-8 items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Prev
              </button>
              <button
                type="button"
                disabled={data.page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="inline-flex h-8 items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export function ManagementComplaintsClient() {
  return (
    <ManagementShell
      title="Complaint Inbox"
      subtitle="Search, prioritize, route to organizational departments, track SLA deadlines, and resolve campus complaints."
    >
      {() => <ManagementInboxContent />}
    </ManagementShell>
  );
}
