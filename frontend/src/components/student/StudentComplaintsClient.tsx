"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Loader2,
  LogOut,
  MapPin,
  Paperclip,
  QrCode,
  Search,
  ShieldAlert,
} from "lucide-react";

import { useProtectedSession } from "@/components/auth/useProtectedSession";
import { CampusBrandMark } from "@/components/shared/CampusBrandMark";
import { NotificationBell } from "@/components/shared/NotificationBell";
import { ComplaintPriorityBadge } from "@/components/complaints/ComplaintPriorityBadge";
import { ComplaintStatusBadge } from "@/components/complaints/ComplaintStatusBadge";
import { logoutSession } from "@/lib/api/auth";
import { fetchStudentComplaints } from "@/lib/api/complaints";
import {
  COMPLAINT_CATEGORIES,
  COMPLAINT_STATUS_OPTIONS,
  type ComplaintStatus,
  type StudentComplaintListResponse,
} from "@/types/complaint";

export function StudentComplaintsClient() {
  const router = useRouter();
  const { ready, session } = useProtectedSession("student");
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [statusFilter, setStatusFilter] = useState<ComplaintStatus | "">("");
  const [page, setPage] = useState(1);

  const [data, setData] = useState<StudentComplaintListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!ready) return;
    let active = true;
    Promise.resolve().then(() => {
      if (active) setLoading(true);
    });

    fetchStudentComplaints({
      search,
      category,
      status: statusFilter,
      page,
      page_size: 10,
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
  }, [ready, search, category, statusFilter, page]);

  async function handleLogout() {
    setIsLoggingOut(true);
    try {
      await logoutSession();
    } finally {
      router.replace("/login/student");
      router.refresh();
    }
  }

  if (!ready || !session?.student) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-6 py-4 text-sm font-medium text-navy-900 shadow-xs">
          <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
          Loading student session...
        </div>
      </div>
    );
  }

  const student = session.student;

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/student" className="flex items-center">
            <CampusBrandMark
              size="sm"
              subtitle={`Annamacharya Univ (${student.roll_number})`}
            />
          </Link>

          <div className="flex items-center gap-2.5">
            <NotificationBell role="student" />
            <Link
              href="/student"
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Dashboard
            </Link>
            <button
              type="button"
              onClick={() => void handleLogout()}
              disabled={isLoggingOut}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-60"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Logout
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-navy-900">
              My Complaints
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Showing complaints submitted by {student.full_name} ({student.roll_number}).
            </p>
          </div>
          <Link
            href="/student"
            className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800"
          >
            <QrCode className="h-4 w-4" aria-hidden="true" />
            Scan Location to Report New Issue
          </Link>
        </div>

        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            <div className="relative md:col-span-6">
              <Search
                className="pointer-events-none absolute top-3 left-3 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <label htmlFor="stu-complaint-search" className="sr-only">
                Search complaints by reference or title
              </label>
              <input
                id="stu-complaint-search"
                type="search"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search by Complaint ID (e.g. C360-2026-00001) or title..."
                className="h-10 w-full rounded-lg border border-slate-300 bg-white pr-3 pl-9 text-sm text-navy-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none"
              />
            </div>

            <div className="md:col-span-3">
              <label htmlFor="stu-complaint-category" className="sr-only">
                Filter by category
              </label>
              <select
                id="stu-complaint-category"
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

            <div className="md:col-span-3">
              <label htmlFor="stu-complaint-status" className="sr-only">
                Filter by status
              </label>
              <select
                id="stu-complaint-status"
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
            {[1, 2, 3].map((row) => (
              <div
                key={row}
                className="h-16 animate-pulse rounded-lg bg-slate-100"
              />
            ))}
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="rounded-xl border border-slate-200 bg-white px-6 py-14 text-center shadow-xs">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
              <ClipboardList className="h-6 w-6" aria-hidden="true" />
            </div>
            <h2 className="mt-4 text-base font-bold text-navy-900">
              No Complaints Found
            </h2>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-slate-600">
              {search || category !== "all" || statusFilter
                ? "No complaints match your current search or filter criteria."
                : "You have not submitted any complaints yet. Scan a classroom or campus facility QR label to report an issue."}
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
              <ul className="divide-y divide-slate-200">
                {data.items.map((item) => (
                  <li key={item.complaint_reference}>
                    <Link
                      href={`/student/complaints/${encodeURIComponent(item.complaint_reference)}`}
                      className="flex flex-col justify-between gap-4 p-5 transition-colors hover:bg-slate-50/80 sm:flex-row sm:items-center"
                    >
                      <div className="min-w-0 space-y-1.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-bold text-blue-800">
                            {item.complaint_reference}
                          </span>
                          <ComplaintStatusBadge
                            status={item.status}
                            label={item.status_label}
                          />
                          <ComplaintPriorityBadge
                            priority={item.priority}
                            label={item.priority_label}
                          />
                          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                            {item.category}
                          </span>
                          {item.assigned_department && (
                            <span className="rounded-md border border-blue-200 bg-blue-50 px-2 py-0.5 text-[11px] font-semibold text-blue-800">
                              {item.assigned_department}
                            </span>
                          )}
                          {item.is_sensitive && (
                            <span className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-900">
                              <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                              Private Safety Report
                            </span>
                          )}
                        </div>

                        <p className="truncate text-sm font-bold text-navy-900">
                          {item.title}
                        </p>

                        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                            {item.location.facility_name} ({item.location.block_name},{" "}
                            {item.location.floor_label}, Room{" "}
                            {item.location.room_number})
                          </span>
                          {item.attachment_count > 0 && (
                            <span className="inline-flex items-center gap-1 font-medium text-slate-700">
                              <Paperclip className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                              {item.attachment_count} photo(s)
                            </span>
                          )}
                        </div>
                      </div>

                      <div className="shrink-0 text-left sm:text-right">
                        <p className="text-xs font-medium text-slate-500">
                          {new Date(item.created_at).toLocaleDateString()}
                        </p>
                        <span className="mt-1 inline-block text-xs font-semibold text-blue-700">
                          Track Complaint &rarr;
                        </span>
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>

            <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600">
              <span>
                Showing page <strong>{data.page}</strong> of{" "}
                <strong>{data.total_pages}</strong> ({data.total} total)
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
      </main>
    </div>
  );
}
