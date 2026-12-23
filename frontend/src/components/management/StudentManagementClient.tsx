"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Edit3,
  KeyRound,
  Loader2,
  Plus,
  Search,
  ToggleLeft,
  ToggleRight,
  Upload,
  Users,
} from "lucide-react";

import { DemoPinModal } from "@/components/management/DemoPinModal";
import { ManagementShell } from "@/components/management/ManagementShell";
import { StudentFormModal } from "@/components/management/StudentFormModal";
import { StudentImportModal } from "@/components/management/StudentImportModal";
import { ApiClientError } from "@/lib/api/client";
import { fetchStudents, updateStudentStatus } from "@/lib/api/management";
import type { AuthSessionResponse } from "@/types/auth";
import type { StudentListResponse, StudentRecordItem } from "@/types/student";

function StudentDirectoryWorkspace({ session }: { session: AuthSessionResponse }) {
  const [search, setSearch] = useState("");
  const [department, setDepartment] = useState("all");
  const [academicYear, setAcademicYear] = useState("all");
  const [statusFilter, setStatusFilter] = useState<"all" | "active" | "inactive">("all");
  const [page, setPage] = useState(1);
  const [reloadTick, setReloadTick] = useState(0);

  const [data, setData] = useState<StudentListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");
  const [togglingId, setTogglingId] = useState<number | null>(null);

  const [formModal, setFormModal] = useState<{
    mode: "create" | "edit";
    student: StudentRecordItem | null;
  } | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [pinStudent, setPinStudent] = useState<StudentRecordItem | null>(null);

  const refreshList = useCallback(() => {
    setReloadTick((t) => t + 1);
  }, []);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      fetchStudents({
        search,
        department,
        academicYear,
        status: statusFilter,
        page,
        pageSize: 12,
      })
        .then((res) => {
          if (!active) return;
          setData(res);
          setError("");
          setLoading(false);
        })
        .catch((err) => {
          if (!active) return;
          setError(
            err instanceof ApiClientError ? err.message : "Unable to load students."
          );
          setLoading(false);
        });
    }, 150);

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [search, department, academicYear, statusFilter, page, reloadTick]);

  async function handleToggleStatus(student: StudentRecordItem) {
    setTogglingId(student.id);
    setError("");
    setBanner("");
    try {
      const updated = await updateStudentStatus(student.id, !student.is_active);
      setBanner(
        `${updated.roll_number} (${updated.full_name}) marked as ${
          updated.is_active ? "Active" : "Inactive"
        }.`
      );
      refreshList();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to update student status."
      );
    } finally {
      setTogglingId(null);
    }
  }

  function clearFilters() {
    setSearch("");
    setDepartment("all");
    setAcademicYear("all");
    setStatusFilter("all");
    setPage(1);
  }

  const departments = data?.departments ?? ["AI & DS", "CSE", "ECE", "EEE", "MECH", "CIVIL"];
  const students = data?.items ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <p className="text-sm text-slate-600">
          Add, edit, search, filter, deactivate, or bulk-import college student records.
        </p>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => setImportOpen(true)}
            className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-navy-900 hover:bg-slate-50"
          >
            <Upload className="h-4 w-4 text-blue-700" aria-hidden="true" />
            Bulk Import (CSV / XLSX)
          </button>
          <button
            type="button"
            onClick={() => setFormModal({ mode: "create", student: null })}
            className="inline-flex h-10 items-center gap-2 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            Add Student
          </button>
        </div>
      </div>

      {banner && (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-900"
        >
          <span className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-700" />
            {banner}
          </span>
          <button
            type="button"
            onClick={() => setBanner("")}
            className="text-emerald-700 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs font-medium text-red-900"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-red-700" />
          <span>{error}</span>
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search
              className="pointer-events-none absolute top-3 left-3 h-4 w-4 text-slate-400"
              aria-hidden="true"
            />
            <label htmlFor="student-search" className="sr-only">
              Search by roll number or name
            </label>
            <input
              id="student-search"
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search by roll number or student name..."
              className="h-10 w-full rounded-lg border border-slate-300 bg-white pr-3 pl-9 text-sm text-navy-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none"
            />
          </div>

          <div className="md:col-span-3">
            <label htmlFor="filter-department" className="sr-only">
              Filter by department
            </label>
            <select
              id="filter-department"
              value={department}
              onChange={(e) => {
                setDepartment(e.target.value);
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="all">All Departments</option>
              {departments.map((dept) => (
                <option key={dept} value={dept}>
                  {dept}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="filter-year" className="sr-only">
              Filter by academic year
            </label>
            <select
              id="filter-year"
              value={academicYear}
              onChange={(e) => {
                setAcademicYear(e.target.value);
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="all">All Years</option>
              {[1, 2, 3, 4].map((yr) => (
                <option key={yr} value={yr}>
                  Year {yr}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="filter-status" className="sr-only">
              Filter by status
            </label>
            <select
              id="filter-status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value as "all" | "active" | "inactive");
                setPage(1);
              }}
              className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            >
              <option value="all">All Status</option>
              <option value="active">Active Only</option>
              <option value="inactive">Inactive Only</option>
            </select>
          </div>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        {loading && !data ? (
          <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-600">
            <Loader2 className="h-4 w-4 animate-spin text-blue-700" />
            Loading student records...
          </div>
        ) : students.length === 0 ? (
          <div className="flex flex-col items-center justify-center px-4 py-14 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-500">
              <Users className="h-6 w-6" aria-hidden="true" />
            </div>
            <h3 className="mt-4 text-sm font-bold text-navy-900">
              No matching student records
            </h3>
            <p className="mt-1 max-w-sm text-xs text-slate-500">
              Adjust your search query or filters, or add/import new student records.
            </p>
            <button
              type="button"
              onClick={clearFilters}
              className="mt-4 h-9 rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-navy-900 hover:bg-slate-50"
            >
              Reset Filters
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Roll No</th>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Department</th>
                  <th className="px-4 py-3">Year / Sec</th>
                  <th className="px-4 py-3">Status</th>
                  {session.auth_mode === "demo" && (
                    <th className="px-4 py-3">Demo PIN</th>
                  )}
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {students.map((stu) => (
                  <tr key={stu.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3.5 font-mono text-xs font-bold text-navy-900">
                      {stu.roll_number}
                    </td>
                    <td className="px-4 py-3.5">
                      <p className="font-semibold text-navy-900">{stu.full_name}</p>
                      <p className="text-xs text-slate-500">
                        {stu.institutional_email || "No email"}
                      </p>
                    </td>
                    <td className="px-4 py-3.5 font-medium text-slate-700">
                      {stu.department}
                    </td>
                    <td className="px-4 py-3.5 text-slate-700">
                      Year {stu.academic_year} • Sec {stu.section}
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          stu.is_active
                            ? "bg-emerald-50 text-emerald-800"
                            : "bg-amber-50 text-amber-800"
                        }`}
                      >
                        {stu.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    {session.auth_mode === "demo" && (
                      <td className="px-4 py-3.5">
                        <span
                          className={`inline-flex items-center rounded px-2 py-0.5 text-[11px] font-semibold ${
                            stu.has_demo_pin
                              ? "bg-blue-50 text-blue-800"
                              : "bg-slate-100 text-slate-600"
                          }`}
                        >
                          {stu.has_demo_pin ? "Provisioned" : "Not Set"}
                        </span>
                      </td>
                    )}
                    <td className="px-4 py-3.5">
                      <div className="flex items-center justify-end gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            setFormModal({ mode: "edit", student: stu })
                          }
                          title="Edit student"
                          className="inline-flex h-8 items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                        >
                          <Edit3 className="h-3.5 w-3.5 text-blue-700" />
                          Edit
                        </button>
                        {session.auth_mode === "demo" && (
                          <button
                            type="button"
                            onClick={() => setPinStudent(stu)}
                            title="Provision demo PIN"
                            className="inline-flex h-8 items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                          >
                            <KeyRound className="h-3.5 w-3.5 text-slate-600" />
                            PIN
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => void handleToggleStatus(stu)}
                          disabled={togglingId === stu.id}
                          className={`inline-flex h-8 items-center gap-1 rounded-md border px-2.5 text-xs font-semibold disabled:opacity-60 ${
                            stu.is_active
                              ? "border-amber-200 bg-amber-50 text-amber-900 hover:bg-amber-100"
                              : "border-emerald-200 bg-emerald-50 text-emerald-900 hover:bg-emerald-100"
                          }`}
                        >
                          {stu.is_active ? (
                            <>
                              <ToggleRight className="h-3.5 w-3.5" />
                              Deactivate
                            </>
                          ) : (
                            <>
                              <ToggleLeft className="h-3.5 w-3.5" />
                              Activate
                            </>
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {data && data.total > 0 && (
          <div className="flex flex-col items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600 sm:flex-row">
            <span>
              Showing page <strong>{data.page}</strong> of{" "}
              <strong>{data.total_pages}</strong> ({data.total} total student
              {data.total === 1 ? "" : "s"})
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="h-8 rounded-md border border-slate-300 bg-white px-3 font-semibold text-navy-900 hover:bg-slate-100 disabled:opacity-50"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="h-8 rounded-md border border-slate-300 bg-white px-3 font-semibold text-navy-900 hover:bg-slate-100 disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>

      {formModal && (
        <StudentFormModal
          mode={formModal.mode}
          initialStudent={formModal.student}
          departments={departments}
          onClose={() => setFormModal(null)}
          onSaved={(msg) => {
            setFormModal(null);
            setBanner(msg);
            refreshList();
          }}
        />
      )}

      {importOpen && (
        <StudentImportModal
          onClose={() => setImportOpen(false)}
          onImported={(msg) => {
            setBanner(msg);
            refreshList();
          }}
        />
      )}

      {pinStudent && (
        <DemoPinModal
          student={pinStudent}
          onClose={() => setPinStudent(null)}
          onProvisioned={(msg) => {
            setPinStudent(null);
            setBanner(msg);
            refreshList();
          }}
        />
      )}
    </div>
  );
}

export function StudentManagementClient() {
  return (
    <ManagementShell
      title="Student Management"
      subtitle="Manage college student directory records, status activation, and bulk CSV/XLSX imports."
    >
      {(session) => <StudentDirectoryWorkspace session={session} />}
    </ManagementShell>
  );
}
