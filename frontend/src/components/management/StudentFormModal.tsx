"use client";

import { useState, type FormEvent } from "react";
import { AlertCircle, Loader2, X } from "lucide-react";

import { ApiClientError } from "@/lib/api/client";
import { createStudentRecord, updateStudentRecord } from "@/lib/api/management";
import type { StudentRecordItem } from "@/types/student";

const DEFAULT_DEPARTMENTS = ["AI & DS", "CSE", "ECE", "EEE", "MECH", "CIVIL"];

interface StudentFormModalProps {
  mode: "create" | "edit";
  initialStudent: StudentRecordItem | null;
  departments: string[];
  onClose: () => void;
  onSaved: (message: string) => void;
}

export function StudentFormModal({
  mode,
  initialStudent,
  departments,
  onClose,
  onSaved,
}: StudentFormModalProps) {
  const deptOptions = Array.from(new Set([...DEFAULT_DEPARTMENTS, ...departments]));

  const [rollNumber, setRollNumber] = useState(initialStudent?.roll_number ?? "");
  const [fullName, setFullName] = useState(initialStudent?.full_name ?? "");
  const [department, setDepartment] = useState(
    initialStudent?.department ?? deptOptions[0] ?? "CSE"
  );
  const [academicYear, setAcademicYear] = useState(
    String(initialStudent?.academic_year ?? 1)
  );
  const [section, setSection] = useState(initialStudent?.section ?? "A");
  const [email, setEmail] = useState(initialStudent?.institutional_email ?? "");
  const [isActive, setIsActive] = useState(initialStudent?.is_active ?? true);

  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    const normalizedRoll = rollNumber.trim().toUpperCase();
    if (!/^[A-Z0-9][A-Z0-9-]{2,30}[A-Z0-9]$/.test(normalizedRoll)) {
      setError("Roll number must be 4–32 alphanumeric or hyphen characters.");
      return;
    }
    if (fullName.trim().length < 2) {
      setError("Full name must be at least 2 characters.");
      return;
    }
    if (!section.trim()) {
      setError("Section is required.");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        roll_number: normalizedRoll,
        full_name: fullName.trim(),
        department: department.trim(),
        academic_year: Number(academicYear),
        section: section.trim().toUpperCase(),
        institutional_email: email.trim() ? email.trim().toLowerCase() : null,
        is_active: isActive,
      };

      if (mode === "create") {
        const created = await createStudentRecord(payload);
        onSaved(`Added student ${created.roll_number} (${created.full_name}).`);
      } else if (initialStudent) {
        const updated = await updateStudentRecord(initialStudent.id, payload);
        onSaved(`Updated student ${updated.roll_number} (${updated.full_name}).`);
      }
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to save student record."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="student-form-title"
    >
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h2 id="student-form-title" className="text-lg font-bold text-navy-900">
              {mode === "create" ? "Add Student Record" : "Edit Student Record"}
            </h2>
            <p className="text-xs text-slate-500">
              Passwords and PINs are excluded here; provision demo PINs separately.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6" noValidate>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="modal-roll-number"
                className="block text-xs font-semibold text-navy-900"
              >
                Roll Number *
              </label>
              <input
                id="modal-roll-number"
                type="text"
                value={rollNumber}
                onChange={(e) => setRollNumber(e.target.value)}
                placeholder="e.g. 25CS101"
                className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 font-mono text-sm text-navy-900 uppercase focus:border-blue-600 focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="modal-full-name"
                className="block text-xs font-semibold text-navy-900"
              >
                Full Name *
              </label>
              <input
                id="modal-full-name"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Student full name"
                className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label
                htmlFor="modal-department"
                className="block text-xs font-semibold text-navy-900"
              >
                Department *
              </label>
              <select
                id="modal-department"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
              >
                {deptOptions.map((dept) => (
                  <option key={dept} value={dept}>
                    {dept}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="modal-year"
                className="block text-xs font-semibold text-navy-900"
              >
                Academic Year *
              </label>
              <select
                id="modal-year"
                value={academicYear}
                onChange={(e) => setAcademicYear(e.target.value)}
                className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
              >
                {[1, 2, 3, 4, 5, 6].map((yr) => (
                  <option key={yr} value={yr}>
                    Year {yr}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="modal-section"
                className="block text-xs font-semibold text-navy-900"
              >
                Section *
              </label>
              <input
                id="modal-section"
                type="text"
                maxLength={20}
                value={section}
                onChange={(e) => setSection(e.target.value)}
                placeholder="A"
                className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 uppercase focus:border-blue-600 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="modal-email"
              className="block text-xs font-semibold text-navy-900"
            >
              College Email (Optional)
            </label>
            <input
              id="modal-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="student@demo.campus360.edu"
              className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            />
          </div>

          <label className="flex items-center gap-2.5 text-sm font-medium text-navy-900">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-blue-700"
            />
            Student account is active
          </label>

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-900"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-3 border-t border-slate-200 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="h-10 rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-blue-700 px-5 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              {mode === "create" ? "Save Student" : "Update Student"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
