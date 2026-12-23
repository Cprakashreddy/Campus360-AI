"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Building,
  Building2,
  CheckCircle2,
  ClipboardList,
  Cpu,
  Eye,
  Flame,
  GraduationCap,
  Inbox,
  MapPin,
  RefreshCw,
  RotateCcw,
  Star,
  UserCheck,
  UserX,
  Users,
  Wrench,
  XCircle,
} from "lucide-react";

import { ComplaintPriorityBadge } from "@/components/complaints/ComplaintPriorityBadge";
import { ComplaintStatusBadge } from "@/components/complaints/ComplaintStatusBadge";
import { StarRatingInput } from "@/components/complaints/StarRatingInput";
import { FacilityTypeIcon } from "@/components/management/FacilityTypeIcon";
import { ManagementShell } from "@/components/management/ManagementShell";
import { fetchManagementComplaintStats } from "@/lib/api/complaints";
import { fetchFacilityStats } from "@/lib/api/facilities";
import { fetchManagementStats } from "@/lib/api/management";
import type { ManagementComplaintStats } from "@/types/complaint";
import type { FacilityStatsResponse } from "@/types/facility";
import type { ManagementStatsResponse } from "@/types/student";

function OverviewContent() {
  const [studentStats, setStudentStats] = useState<ManagementStatsResponse | null>(null);
  const [facilityStats, setFacilityStats] = useState<FacilityStatsResponse | null>(null);
  const [complaintStats, setComplaintStats] = useState<ManagementComplaintStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAllStats = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [studentsRes, facilitiesRes, complaintsRes] = await Promise.all([
        fetchManagementStats(),
        fetchFacilityStats(),
        fetchManagementComplaintStats(),
      ]);
      setStudentStats(studentsRes);
      setFacilityStats(facilitiesRes);
      setComplaintStats(complaintsRes);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load management statistics."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchManagementStats(),
      fetchFacilityStats(),
      fetchManagementComplaintStats(),
    ])
      .then(([studentsRes, facilitiesRes, complaintsRes]) => {
        if (!active) return;
        setStudentStats(studentsRes);
        setFacilityStats(facilitiesRes);
        setComplaintStats(complaintsRes);
        setError("");
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Unable to load management statistics."
        );
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const complaintKpis = [
    {
      label: "Total Complaints",
      value: complaintStats?.total_complaints ?? 0,
      icon: ClipboardList,
      accent: "bg-navy-900 text-white",
    },
    {
      label: "Submitted",
      value: complaintStats?.submitted_count ?? 0,
      icon: Inbox,
      accent: "bg-blue-50 text-blue-700",
    },
    {
      label: "Under Review",
      value: complaintStats?.under_review_count ?? 0,
      icon: Eye,
      accent: "bg-indigo-50 text-indigo-700",
    },
    {
      label: "Assigned",
      value: complaintStats?.assigned_count ?? 0,
      icon: UserCheck,
      accent: "bg-sky-50 text-sky-700",
    },
    {
      label: "In Progress",
      value: complaintStats?.in_progress_count ?? 0,
      icon: Wrench,
      accent: "bg-amber-50 text-amber-700",
    },
    {
      label: "Resolved",
      value: complaintStats?.resolved_count ?? 0,
      icon: CheckCircle2,
      accent: "bg-emerald-50 text-emerald-700",
    },
    {
      label: "Reopened",
      value: complaintStats?.reopened_count ?? 0,
      icon: RotateCcw,
      accent: "bg-orange-50 text-orange-700",
    },
    {
      label: "Closed",
      value: complaintStats?.closed_count ?? 0,
      icon: CheckCircle2,
      accent: "bg-slate-100 text-slate-700",
    },
    {
      label: "Rejected",
      value: complaintStats?.rejected_count ?? 0,
      icon: XCircle,
      accent: "bg-red-50 text-red-700",
    },
    {
      label: "Overdue Open",
      value: complaintStats?.overdue_count ?? 0,
      icon: AlertTriangle,
      accent: "bg-red-100 text-red-800",
    },
    {
      label: "Critical Active",
      value: complaintStats?.critical_count ?? 0,
      icon: Flame,
      accent: "bg-red-50 text-red-900",
    },
    {
      label: "Escalated Open",
      value: complaintStats?.escalated_count ?? 0,
      icon: AlertTriangle,
      accent: "bg-amber-100 text-amber-900",
    },
  ];

  const facilityKpis = [
    {
      label: "Total Facilities",
      value: facilityStats?.total_facilities ?? 0,
      icon: MapPin,
      accent: "bg-blue-50 text-blue-700",
    },
    {
      label: "Active Facilities",
      value: facilityStats?.active_facilities ?? 0,
      icon: CheckCircle2,
      accent: "bg-emerald-50 text-emerald-700",
    },
    {
      label: "Inactive Facilities",
      value: facilityStats?.inactive_facilities ?? 0,
      icon: XCircle,
      accent: "bg-amber-50 text-amber-700",
    },
    {
      label: "Total Buildings",
      value: facilityStats?.total_buildings ?? 0,
      icon: Building,
      accent: "bg-slate-100 text-navy-900",
    },
    {
      label: "Classrooms",
      value: facilityStats?.classrooms_count ?? 0,
      icon: GraduationCap,
      accent: "bg-blue-50 text-blue-700",
    },
    {
      label: "Laboratories",
      value: facilityStats?.laboratories_count ?? 0,
      icon: Cpu,
      accent: "bg-navy-900 text-white",
    },
  ];

  const studentKpis = [
    {
      label: "Total Registered Students",
      value: studentStats?.total_students ?? 0,
      icon: Users,
      accent: "bg-blue-50 text-blue-700",
    },
    {
      label: "Active Students",
      value: studentStats?.active_students ?? 0,
      icon: UserCheck,
      accent: "bg-emerald-50 text-emerald-700",
    },
    {
      label: "Inactive Students",
      value: studentStats?.inactive_students ?? 0,
      icon: UserX,
      accent: "bg-amber-50 text-amber-700",
    },
    {
      label: "Represented Departments",
      value: studentStats?.total_departments ?? 0,
      icon: Building2,
      accent: "bg-slate-100 text-navy-900",
    },
  ];

  return (
    <div className="space-y-8">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <p className="text-sm text-slate-600">
          Real-time statistics aggregated directly from Campus360 AI complaint, facility, and student tables.
        </p>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => void loadAllStats()}
            disabled={loading}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            Refresh Stats
          </button>
          <Link
            href="/management/complaints"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-blue-700 px-3.5 text-xs font-semibold text-white hover:bg-blue-800"
          >
            Manage Complaints
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
          <Link
            href="/management/departments"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-navy-900 px-3.5 text-xs font-semibold text-white hover:bg-navy-800"
          >
            Manage Departments
          </Link>
          <Link
            href="/management/sla"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
          >
            SLA Settings
          </Link>
          <Link
            href="/management/ai-insights"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3.5 text-xs font-semibold text-blue-900 hover:bg-blue-100"
          >
            AI Insights
          </Link>
          <Link
            href="/management/complaints?escalation_level=1"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3.5 text-xs font-semibold text-amber-950 hover:bg-amber-100"
          >
            Escalated Complaints
          </Link>
          <Link
            href="/management/locations"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
          >
            Locations & QR
          </Link>
          <Link
            href="/management/students"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
          >
            Students
          </Link>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
        >
          {error}
        </div>
      )}

      <section className="space-y-3">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Complaint Lifecycle, SLA & Performance Metrics
        </h2>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
          {complaintKpis.map((kpi) => {
            const Icon = kpi.icon;
            return (
              <div
                key={kpi.label}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    {kpi.label}
                  </span>
                  <div
                    className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${kpi.accent}`}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                </div>
                <p className="mt-2.5 font-mono text-2xl font-bold text-navy-900">
                  {loading && !complaintStats ? "—" : kpi.value}
                </p>
              </div>
            );
          })}
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Average Resolution Time
            </p>
            <p className="mt-2 font-mono text-2xl font-bold text-navy-900">
              {complaintStats?.average_resolution_hours != null
                ? `${complaintStats.average_resolution_hours} hrs`
                : "No resolved data"}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Mean elapsed hours from submission to resolution across resolved tickets.
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Resolution Rate
            </p>
            <p className="mt-2 font-mono text-2xl font-bold text-emerald-700">
              {complaintStats?.resolution_rate_percent != null
                ? `${complaintStats.resolution_rate_percent}%`
                : "No complaints yet"}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Percentage of total complaints currently in Resolved or Closed status.
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Student Satisfaction Rating
            </p>
            <div className="mt-2 flex items-center gap-2">
              <Star className="h-5 w-5 fill-amber-400 text-amber-500" aria-hidden="true" />
              <p className="font-mono text-2xl font-bold text-navy-900">
                {complaintStats?.average_satisfaction_rating != null
                  ? `${complaintStats.average_satisfaction_rating} / 5`
                  : "No ratings yet"}
              </p>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Mean student rating across {complaintStats?.feedback_count ?? 0} submitted confirmation(s).
            </p>
          </div>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Campus Locations & QR Infrastructure
        </h2>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
          {facilityKpis.map((kpi) => {
            const Icon = kpi.icon;
            return (
              <div
                key={kpi.label}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    {kpi.label}
                  </span>
                  <div
                    className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${kpi.accent}`}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                </div>
                <p className="mt-2.5 font-mono text-2xl font-bold text-navy-900">
                  {loading && !facilityStats ? "—" : kpi.value}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          College Student Directory
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {studentKpis.map((kpi) => {
            const Icon = kpi.icon;
            return (
              <div
                key={kpi.label}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    {kpi.label}
                  </span>
                  <div
                    className={`flex h-9 w-9 items-center justify-center rounded-lg ${kpi.accent}`}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                </div>
                <p className="mt-3 font-mono text-3xl font-bold text-navy-900">
                  {loading && !studentStats ? "—" : kpi.value}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-6">
          <div className="flex items-center justify-between border-b border-slate-200 pb-4">
            <div>
              <h2 className="text-base font-bold text-navy-900">
                Facilities by Type
              </h2>
              <p className="text-xs text-slate-500">
                Active vs inactive campus locations per category
              </p>
            </div>
            <Link
              href="/management/locations"
              className="text-xs font-semibold text-blue-700 hover:underline"
            >
              Open Registry →
            </Link>
          </div>

          {!facilityStats || facilityStats.type_breakdown.length === 0 ? (
            <div className="py-10 text-center text-sm text-slate-500">
              {loading
                ? "Loading facility breakdown..."
                : "No campus facilities registered yet."}
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <th className="py-2.5 pr-4">Facility Type</th>
                    <th className="px-3 py-2.5 text-right">Total</th>
                    <th className="px-3 py-2.5 text-right">Active</th>
                    <th className="pl-3 py-2.5 text-right">Inactive</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {facilityStats.type_breakdown.map((row) => (
                    <tr key={row.facility_type} className="hover:bg-slate-50/70">
                      <td className="flex items-center gap-2 py-3 pr-4 font-semibold text-navy-900">
                        <FacilityTypeIcon
                          facilityType={row.facility_type}
                          className="h-4 w-4 text-blue-700"
                        />
                        {row.facility_type}
                      </td>
                      <td className="px-3 py-3 text-right font-mono font-semibold text-slate-800">
                        {row.total}
                      </td>
                      <td className="px-3 py-3 text-right font-mono font-medium text-emerald-700">
                        {row.active}
                      </td>
                      <td className="pl-3 py-3 text-right font-mono font-medium text-amber-700">
                        {row.inactive}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-6">
          <div className="flex items-center justify-between border-b border-slate-200 pb-4">
            <div>
              <h2 className="text-base font-bold text-navy-900">
                Department Student Distribution
              </h2>
              <p className="text-xs text-slate-500">
                Active vs inactive student breakdown per department
              </p>
            </div>
            <Link
              href="/management/students"
              className="text-xs font-semibold text-blue-700 hover:underline"
            >
              Open Directory →
            </Link>
          </div>

          {!studentStats || studentStats.department_breakdown.length === 0 ? (
            <div className="py-10 text-center text-sm text-slate-500">
              {loading
                ? "Loading department statistics..."
                : "No student records found in the database yet."}
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <th className="py-2.5 pr-4">Department</th>
                    <th className="px-3 py-2.5 text-right">Total</th>
                    <th className="px-3 py-2.5 text-right">Active</th>
                    <th className="pl-3 py-2.5 text-right">Inactive</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {studentStats.department_breakdown.map((row) => (
                    <tr key={row.department} className="hover:bg-slate-50/70">
                      <td className="py-3 pr-4 font-semibold text-navy-900">
                        {row.department}
                      </td>
                      <td className="px-3 py-3 text-right font-mono font-semibold text-slate-800">
                        {row.total}
                      </td>
                      <td className="px-3 py-3 text-right font-mono font-medium text-emerald-700">
                        {row.active}
                      </td>
                      <td className="pl-3 py-3 text-right font-mono font-medium text-amber-700">
                        {row.inactive}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-4">
          <div>
            <h2 className="text-base font-bold text-navy-900">
              Recent Submissions
            </h2>
            <p className="text-xs text-slate-500">
              Newest facility complaints (sensitive safety reports are handled exclusively inside Complaint Inbox)
            </p>
          </div>
          <Link
            href="/management/complaints"
            className="text-xs font-semibold text-blue-700 hover:underline"
          >
            Open Full Inbox &rarr;
          </Link>
        </div>

        {!complaintStats || complaintStats.recent_complaints.length === 0 ? (
          <div className="py-10 text-center text-sm text-slate-500">
            {loading
              ? "Loading recent submissions..."
              : "No non-sensitive complaints submitted yet."}
          </div>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-2.5 pr-4">Complaint ID</th>
                  <th className="px-3 py-2.5">Title & Category</th>
                  <th className="px-3 py-2.5">Facility</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="pl-3 py-2.5 text-right">Submitted</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {complaintStats.recent_complaints.map((row) => (
                  <tr key={row.complaint_reference} className="hover:bg-slate-50/70">
                    <td className="py-3 pr-4 font-mono text-xs font-bold text-blue-800">
                      <Link
                        href={`/management/complaints/${encodeURIComponent(row.complaint_reference)}`}
                        className="hover:underline"
                      >
                        {row.complaint_reference}
                      </Link>
                    </td>
                    <td className="px-3 py-3">
                      <p className="font-semibold text-navy-900">{row.title}</p>
                      <span className="text-xs text-slate-500">{row.category}</span>
                    </td>
                    <td className="px-3 py-3 text-xs text-slate-700">
                      {row.location.facility_name} ({row.location.block_name})
                    </td>
                    <td className="px-3 py-3">
                      <ComplaintStatusBadge status={row.status} label={row.status_label} />
                    </td>
                    <td className="pl-3 py-3 text-right text-xs text-slate-500">
                      {new Date(row.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="border-b border-slate-200 pb-3 text-sm font-bold text-navy-900">
            Complaints by Category
          </h3>
          {!complaintStats || complaintStats.category_breakdown.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-500">
              No category counts recorded yet.
            </p>
          ) : (
            <table className="mt-3 w-full text-left text-xs">
              <tbody className="divide-y divide-slate-100">
                {complaintStats.category_breakdown.map((item) => (
                  <tr key={item.label}>
                    <td className="py-2 pr-3 font-medium text-navy-900">{item.label}</td>
                    <td className="py-2 text-right font-mono font-bold text-blue-800">
                      {item.count}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="border-b border-slate-200 pb-3 text-sm font-bold text-navy-900">
            Complaints by Facility
          </h3>
          {!complaintStats || complaintStats.facility_breakdown.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-500">
              No facility complaint counts yet.
            </p>
          ) : (
            <table className="mt-3 w-full text-left text-xs">
              <tbody className="divide-y divide-slate-100">
                {complaintStats.facility_breakdown.map((item) => (
                  <tr key={`${item.facility_id}-${item.facility_code}`}>
                    <td className="py-2 pr-3">
                      <span className="block font-medium text-navy-900">
                        {item.facility_name}
                      </span>
                      <span className="text-[11px] text-slate-500">
                        {item.block_name}
                      </span>
                    </td>
                    <td className="py-2 text-right font-mono font-bold text-blue-800">
                      {item.count}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="border-b border-slate-200 pb-3 text-sm font-bold text-navy-900">
            Complaints by Status
          </h3>
          {!complaintStats || complaintStats.status_breakdown.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-500">
              No status counts recorded yet.
            </p>
          ) : (
            <table className="mt-3 w-full text-left text-xs">
              <tbody className="divide-y divide-slate-100">
                {complaintStats.status_breakdown.map((item) => (
                  <tr key={item.label}>
                    <td className="py-2 pr-3 font-medium text-navy-900">{item.label}</td>
                    <td className="py-2 text-right font-mono font-bold text-blue-800">
                      {item.count}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-200 pb-4">
            <div>
              <h2 className="text-base font-bold text-navy-900">
                Department-Wise Workload
              </h2>
              <p className="text-xs text-slate-500">
                Non-sensitive operational ticket distribution per department
              </p>
            </div>
            <Link
              href="/management/departments"
              className="text-xs font-semibold text-blue-700 hover:underline"
            >
              Manage Departments &rarr;
            </Link>
          </div>

          {!complaintStats || complaintStats.department_workload.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-500">
              No department workload data yet.
            </p>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 font-semibold uppercase tracking-wider text-slate-500">
                    <th className="py-2 pr-3">Department</th>
                    <th className="px-2 py-2 text-right">Assigned</th>
                    <th className="px-2 py-2 text-right">Active</th>
                    <th className="px-2 py-2 text-right">Resolved/Closed</th>
                    <th className="pl-2 py-2 text-right">Overdue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {complaintStats.department_workload.map((row) => (
                    <tr key={row.department_id}>
                      <td className="py-2.5 pr-3 font-semibold text-navy-900">
                        {row.department_name}
                      </td>
                      <td className="px-2 py-2.5 text-right font-mono">{row.total_assigned}</td>
                      <td className="px-2 py-2.5 text-right font-mono text-blue-700">
                        {row.active_count}
                      </td>
                      <td className="px-2 py-2.5 text-right font-mono text-emerald-700">
                        {row.resolved_or_closed_count}
                      </td>
                      <td className="pl-2 py-2.5 text-right font-mono font-bold text-red-700">
                        {row.overdue_count}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-200 pb-4">
            <div>
              <h2 className="text-base font-bold text-navy-900">
                Overdue Complaints
              </h2>
              <p className="text-xs text-slate-500">
                Active complaints past their database SLA deadline
              </p>
            </div>
            <Link
              href="/management/sla"
              className="text-xs font-semibold text-blue-700 hover:underline"
            >
              SLA & Escalations &rarr;
            </Link>
          </div>
          {!complaintStats || complaintStats.overdue_complaints.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-500">
              No overdue complaints right now.
            </p>
          ) : (
            <div className="mt-4 space-y-2.5">
              {complaintStats.overdue_complaints.map((item) => (
                <Link
                  key={item.complaint_reference}
                  href={`/management/complaints/${encodeURIComponent(item.complaint_reference)}`}
                  className="flex items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50/40 p-3 text-xs hover:bg-red-50"
                >
                  <div className="min-w-0">
                    <span className="font-mono font-bold text-blue-800">
                      {item.complaint_reference}
                    </span>
                    <p className="truncate font-semibold text-navy-900">{item.title}</p>
                    <p className="text-[11px] text-slate-600">
                      {item.assigned_department || "Unassigned"} &bull; Level{" "}
                      {item.escalation_level}
                    </p>
                  </div>
                  <ComplaintPriorityBadge
                    priority={item.priority}
                    label={item.priority_label}
                  />
                </Link>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-200 pb-4">
            <div>
              <h2 className="text-base font-bold text-navy-900">
                Critical & Immediate Attention
              </h2>
              <p className="text-xs text-slate-500">
                Safety-flagged or critical open non-sensitive complaints
              </p>
            </div>
          </div>
          {!complaintStats || complaintStats.critical_complaints.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-500">
              No active critical complaints.
            </p>
          ) : (
            <div className="mt-4 space-y-2.5">
              {complaintStats.critical_complaints.map((item) => (
                <Link
                  key={item.complaint_reference}
                  href={`/management/complaints/${encodeURIComponent(item.complaint_reference)}`}
                  className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 p-3 text-xs hover:bg-slate-50"
                >
                  <div className="min-w-0">
                    <span className="font-mono font-bold text-blue-800">
                      {item.complaint_reference}
                    </span>
                    <p className="truncate font-semibold text-navy-900">{item.title}</p>
                  </div>
                  <ComplaintStatusBadge status={item.status} label={item.status_label} />
                </Link>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-200 pb-4">
            <div>
              <h2 className="text-base font-bold text-navy-900">
                Recent Resolved & Student Feedback
              </h2>
              <p className="text-xs text-slate-500">
                Latest completed resolutions and student satisfaction ratings
              </p>
            </div>
          </div>
          {!complaintStats ||
          (complaintStats.recent_resolved_complaints.length === 0 &&
            complaintStats.recent_feedback.length === 0) ? (
            <p className="py-8 text-center text-xs text-slate-500">
              No resolved complaints or student feedback recorded yet.
            </p>
          ) : (
            <div className="mt-4 space-y-3">
              {complaintStats.recent_feedback.map((fb) => (
                <Link
                  key={fb.complaint_reference}
                  href={`/management/complaints/${encodeURIComponent(fb.complaint_reference)}`}
                  className="block rounded-lg border border-emerald-200 bg-emerald-50/40 p-3 text-xs hover:bg-emerald-50"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-bold text-blue-800">
                      {fb.complaint_reference}
                    </span>
                    <StarRatingInput value={fb.rating} readOnly size="sm" />
                  </div>
                  <p className="mt-1 font-semibold text-navy-900">{fb.title}</p>
                  {fb.comments && (
                    <p className="mt-1 italic text-slate-600">&ldquo;{fb.comments}&rdquo;</p>
                  )}
                </Link>
              ))}
              {complaintStats.recent_resolved_complaints.slice(0, 4).map((cmp) => (
                <Link
                  key={cmp.complaint_reference}
                  href={`/management/complaints/${encodeURIComponent(cmp.complaint_reference)}`}
                  className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-2.5 text-xs hover:bg-slate-50"
                >
                  <span className="truncate font-semibold text-navy-900">
                    <span className="mr-2 font-mono text-blue-800">
                      {cmp.complaint_reference}
                    </span>
                    {cmp.title}
                  </span>
                  <ComplaintStatusBadge status={cmp.status} label={cmp.status_label} />
                </Link>
              ))}
            </div>
          )}
        </section>
      </div>

      <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Link
          href="/management/analytics"
          className="rounded-xl border border-blue-200 bg-white p-5 shadow-xs transition-colors hover:border-blue-400"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <BarChart3 className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h3 className="text-sm font-bold text-navy-900">
                Interactive Recharts Analytics &amp; Reports
              </h3>
            </div>
            <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
              Active
            </span>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-slate-600">
            Real database KPIs, campus infrastructure health tables, department workload charts, and CSV / Excel / PDF exports.
          </p>
        </Link>

        <Link
          href="/management/ai-insights"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition-colors hover:border-blue-400"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <Cpu className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h3 className="text-sm font-bold text-navy-900">
                Local AI Triage &amp; Semantic Duplicate Insights
              </h3>
            </div>
            <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
              Active
            </span>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-slate-600">
            CPU Scikit-learn classifiers, multilingual embeddings/TF-IDF similarity, deterministic safety guardrails, and audited human review metrics.
          </p>
        </Link>
      </section>
    </div>
  );
}

export function ManagementOverviewClient() {
  return (
    <ManagementShell
      title="Management Overview"
      subtitle="Live campus location registry, QR infrastructure, and student directory statistics."
    >
      {() => <OverviewContent />}
    </ManagementShell>
  );
}
