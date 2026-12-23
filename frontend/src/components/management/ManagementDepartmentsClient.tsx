"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  Building2,
  CheckCircle2,
  Edit3,
  Info,
  Loader2,
  Plus,
  Search,
  ToggleLeft,
  ToggleRight,
  X,
} from "lucide-react";

import { ManagementShell } from "@/components/management/ManagementShell";
import {
  createDepartment,
  fetchDepartments,
  updateCategoryMapping,
  updateDepartment,
  updateDepartmentStatus,
} from "@/lib/api/operations";
import type { CategoryMappingItem, DepartmentItem } from "@/types/operations";

function DepartmentsContent() {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "active" | "inactive">("all");
  const [departments, setDepartments] = useState<DepartmentItem[]>([]);
  const [mappings, setMappings] = useState<CategoryMappingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [feedbackMsg, setFeedbackMsg] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editingDept, setEditingDept] = useState<DepartmentItem | null>(null);
  const [deptName, setDeptName] = useState("");
  const [deptCode, setDeptCode] = useState("");
  const [deptDesc, setDeptDesc] = useState("");
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [saving, setSaving] = useState(false);

  const [confirmToggleDept, setConfirmToggleDept] = useState<DepartmentItem | null>(null);
  const [toggling, setToggling] = useState(false);

  const [savingCategory, setSavingCategory] = useState<string | null>(null);

  async function reloadData(activeSearch = search, activeStatus = statusFilter) {
    setLoading(true);
    try {
      const res = await fetchDepartments({ search: activeSearch, status: activeStatus });
      setDepartments(res.items);
      setMappings(res.mappings);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load departments.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    fetchDepartments({ search, status: statusFilter })
      .then((res) => {
        if (!active) return;
        setDepartments(res.items);
        setMappings(res.mappings);
        setError("");
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Unable to load departments.");
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [search, statusFilter]);

  function openCreateModal() {
    setEditingDept(null);
    setDeptName("");
    setDeptCode("");
    setDeptDesc("");
    setContactName("");
    setContactEmail("");
    setModalOpen(true);
  }

  function openEditModal(dept: DepartmentItem) {
    setEditingDept(dept);
    setDeptName(dept.department_name);
    setDeptCode(dept.department_code);
    setDeptDesc(dept.description ?? "");
    setContactName(dept.contact_name ?? "");
    setContactEmail(dept.contact_email ?? "");
    setModalOpen(true);
  }

  async function handleSaveDepartment(event: FormEvent) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    setError("");
    setFeedbackMsg("");
    try {
      if (editingDept) {
        await updateDepartment(editingDept.id, {
          department_name: deptName.trim(),
          department_code: deptCode.trim().toUpperCase(),
          description: deptDesc.trim() || null,
          contact_name: contactName.trim() || null,
          contact_email: contactEmail.trim() || null,
        });
        setFeedbackMsg(`Updated department "${deptName.trim()}".`);
      } else {
        await createDepartment({
          department_name: deptName.trim(),
          department_code: deptCode.trim().toUpperCase(),
          description: deptDesc.trim() || null,
          contact_name: contactName.trim() || null,
          contact_email: contactEmail.trim() || null,
          is_active: true,
        });
        setFeedbackMsg(`Added new department "${deptName.trim()}".`);
      }
      setModalOpen(false);
      await reloadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save department.");
    } finally {
      setSaving(false);
    }
  }

  async function handleConfirmStatusToggle() {
    if (!confirmToggleDept || toggling) return;
    setToggling(true);
    setError("");
    setFeedbackMsg("");
    try {
      const nextState = !confirmToggleDept.is_active;
      await updateDepartmentStatus(confirmToggleDept.id, nextState);
      setFeedbackMsg(
        `Department "${confirmToggleDept.department_name}" marked ${
          nextState ? "Active" : "Inactive"
        }. Historical complaint assignments remain preserved.`
      );
      setConfirmToggleDept(null);
      await reloadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to change department status.");
    } finally {
      setToggling(false);
    }
  }

  async function handleMappingChange(category: string, departmentId: number) {
    setSavingCategory(category);
    setError("");
    setFeedbackMsg("");
    try {
      await updateCategoryMapping(category, {
        department_id: departmentId,
        is_active: true,
      });
      setFeedbackMsg(`Updated rule-based routing for category "${category}".`);
      await reloadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update category mapping.");
    } finally {
      setSavingCategory(null);
    }
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div className="flex items-start gap-2.5 rounded-lg border border-blue-200 bg-blue-50 px-3.5 py-2.5 text-xs text-blue-950">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
          <span>
            Departments are organizational maintenance units managed by Management (no separate Technician or Department portals). Deactivating a department prevents new assignments while preserving historical tickets.
          </span>
        </div>
        <button
          type="button"
          onClick={openCreateModal}
          className="inline-flex h-10 shrink-0 items-center justify-center gap-1.5 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add Department
        </button>
      </div>

      {feedbackMsg && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-900"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
          <span>{feedbackMsg}</span>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-900"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative flex-1">
            <Search
              className="pointer-events-none absolute top-3 left-3 h-4 w-4 text-slate-400"
              aria-hidden="true"
            />
            <label htmlFor="dept-search" className="sr-only">
              Search departments
            </label>
            <input
              id="dept-search"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by department name, code, or contact..."
              className="h-10 w-full rounded-lg border border-slate-300 bg-white pr-3 pl-9 text-sm text-navy-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none"
            />
          </div>
          <select
            aria-label="Filter departments by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as "all" | "active" | "inactive")}
            className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
          >
            <option value="all">All Statuses</option>
            <option value="active">Active Only</option>
            <option value="inactive">Inactive Only</option>
          </select>
        </div>

        <div className="mt-5 overflow-x-auto">
          {loading ? (
            <div className="py-12 text-center text-sm text-slate-500">
              <Loader2 className="mx-auto mb-2 h-5 w-5 animate-spin text-blue-700" />
              Loading departments...
            </div>
          ) : departments.length === 0 ? (
            <div className="py-12 text-center text-sm text-slate-500">
              No departments found matching the current search filter.
            </div>
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-2.5 pr-4">Department</th>
                  <th className="px-3 py-2.5">Contact</th>
                  <th className="px-3 py-2.5 text-right">Assigned Total</th>
                  <th className="px-3 py-2.5 text-right">Active Open</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="pl-3 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {departments.map((dept) => (
                  <tr key={dept.id} className="hover:bg-slate-50/70">
                    <td className="py-3 pr-4 align-top">
                      <div className="flex items-center gap-2">
                        <Building2 className="h-4 w-4 text-blue-700" aria-hidden="true" />
                        <span className="font-bold text-navy-900">
                          {dept.department_name}
                        </span>
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                          {dept.department_code}
                        </span>
                      </div>
                      {dept.description && (
                        <p className="mt-1 max-w-md text-xs text-slate-600">
                          {dept.description}
                        </p>
                      )}
                    </td>
                    <td className="px-3 py-3 align-top text-xs text-slate-700">
                      <p className="font-medium">{dept.contact_name || "—"}</p>
                      <p className="text-slate-500">{dept.contact_email || "No email set"}</p>
                    </td>
                    <td className="px-3 py-3 text-right align-top font-mono font-semibold text-navy-900">
                      {dept.assigned_complaints_count}
                    </td>
                    <td className="px-3 py-3 text-right align-top font-mono font-semibold text-blue-800">
                      {dept.active_complaints_count}
                    </td>
                    <td className="px-3 py-3 align-top">
                      <span
                        className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                          dept.is_active
                            ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                            : "border-slate-200 bg-slate-100 text-slate-600"
                        }`}
                      >
                        {dept.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="pl-3 py-3 text-right align-top">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => openEditModal(dept)}
                          className="inline-flex h-8 items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                        >
                          <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmToggleDept(dept)}
                          className="inline-flex h-8 items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                        >
                          {dept.is_active ? (
                            <>
                              <ToggleRight className="h-4 w-4 text-emerald-700" aria-hidden="true" />
                              Deactivate
                            </>
                          ) : (
                            <>
                              <ToggleLeft className="h-4 w-4 text-slate-500" aria-hidden="true" />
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
          )}
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-4">
          <div>
            <h2 className="text-base font-bold text-navy-900">
              Configurable Category-to-Department Rules
            </h2>
            <p className="text-xs text-slate-500">
              Deterministic rule-based recommendations shown during Management triage (not AI-generated; AI classification arrives in Phase 6).
            </p>
          </div>
          <span className="rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-800">
            Rule-Based Routing (Non-AI)
          </span>
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-2.5 pr-4">Complaint Category</th>
                <th className="px-3 py-2.5">Recommended Department</th>
                <th className="pl-3 py-2.5">Rule Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {mappings.map((mapping) => (
                <tr key={mapping.id}>
                  <td className="py-3 pr-4 font-semibold text-navy-900">
                    {mapping.category}
                  </td>
                  <td className="px-3 py-3">
                    <select
                      aria-label={`Recommended department for ${mapping.category}`}
                      disabled={savingCategory === mapping.category}
                      value={mapping.department_id}
                      onChange={(e) =>
                        void handleMappingChange(mapping.category, Number(e.target.value))
                      }
                      className="h-9 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-navy-900 focus:border-blue-600 focus:outline-none disabled:opacity-60"
                    >
                      {departments.map((dept) => (
                        <option key={dept.id} value={dept.id}>
                          {dept.department_name}
                          {!dept.is_active ? " (Inactive)" : ""}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="pl-3 py-3 text-xs text-slate-600">
                    {savingCategory === mapping.category
                      ? "Saving rule..."
                      : mapping.rule_notes || "Rule-based category mapping."}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {modalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-base font-bold text-navy-900">
                {editingDept ? "Edit Department" : "Add New Department"}
              </h3>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
                aria-label="Close modal"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={(e) => void handleSaveDepartment(e)} className="mt-4 space-y-3.5">
              <div>
                <label className="block text-xs font-semibold text-navy-900">
                  Department Name <span className="text-red-600">*</span>
                </label>
                <input
                  type="text"
                  required
                  minLength={2}
                  maxLength={120}
                  value={deptName}
                  onChange={(e) => setDeptName(e.target.value)}
                  className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-navy-900">
                  Department Code <span className="text-red-600">*</span>
                </label>
                <input
                  type="text"
                  required
                  minLength={2}
                  maxLength={32}
                  value={deptCode}
                  onChange={(e) => setDeptCode(e.target.value)}
                  placeholder="e.g. DEPT-AUDIO"
                  className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 font-mono text-sm uppercase text-navy-900 focus:border-blue-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-navy-900">
                  Responsible Contact Name (Optional)
                </label>
                <input
                  type="text"
                  maxLength={120}
                  value={contactName}
                  onChange={(e) => setContactName(e.target.value)}
                  className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-navy-900">
                  Official Contact Email (Optional)
                </label>
                <input
                  type="email"
                  maxLength={255}
                  value={contactEmail}
                  onChange={(e) => setContactEmail(e.target.value)}
                  className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-navy-900">
                  Description (Optional)
                </label>
                <textarea
                  rows={3}
                  maxLength={1000}
                  value={deptDesc}
                  onChange={(e) => setDeptDesc(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="inline-flex h-9 items-center rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
                >
                  {saving ? "Saving..." : editingDept ? "Save Changes" : "Create Department"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {confirmToggleDept && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <h3 className="text-base font-bold text-navy-900">
              {confirmToggleDept.is_active
                ? "Deactivate Department?"
                : "Activate Department?"}
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">
              {confirmToggleDept.is_active
                ? `Deactivating "${confirmToggleDept.department_name}" prevents assigning new complaints to it while keeping historical assignments intact.`
                : `Re-activating "${confirmToggleDept.department_name}" allows Management to assign new complaints to this unit again.`}
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmToggleDept(null)}
                className="inline-flex h-9 items-center rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-navy-900 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={toggling}
                onClick={() => void handleConfirmStatusToggle()}
                className="inline-flex h-9 items-center rounded-lg bg-navy-900 px-4 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
              >
                {toggling ? "Updating..." : "Confirm"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export function ManagementDepartmentsClient() {
  return (
    <ManagementShell
      title="Department Management"
      subtitle="Manage organizational maintenance units and configure rule-based category routing."
    >
      {() => <DepartmentsContent />}
    </ManagementShell>
  );
}
