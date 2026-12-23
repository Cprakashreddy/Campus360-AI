"use client";

import { useState, type FormEvent } from "react";
import { AlertCircle, KeyRound, Loader2, X } from "lucide-react";

import { ApiClientError } from "@/lib/api/client";
import { provisionStudentDemoPin } from "@/lib/api/management";
import type { StudentRecordItem } from "@/types/student";

interface DemoPinModalProps {
  student: StudentRecordItem;
  onClose: () => void;
  onProvisioned: (message: string) => void;
}

export function DemoPinModal({ student, onClose, onProvisioned }: DemoPinModalProps) {
  const [pin, setPin] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    if (pin.length < 4 || pin.length > 32 || /\s/.test(pin)) {
      setError("Demo PIN must be 4–32 characters with no spaces.");
      return;
    }

    setSubmitting(true);
    try {
      await provisionStudentDemoPin(student.id, pin);
      onProvisioned(
        `Demo PIN securely hashed (Argon2id) and provisioned for ${student.roll_number}.`
      );
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to provision demo PIN."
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
      aria-labelledby="demo-pin-title"
    >
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <h2 id="demo-pin-title" className="text-base font-bold text-navy-900">
              Provision Demo PIN
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close PIN modal"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6" noValidate>
          <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-950">
            <strong>Development Demo Only:</strong> Sets an Argon2id-hashed personal PIN
            for{" "}
            <span className="font-mono font-bold">{student.roll_number}</span> (
            {student.full_name}). Disabled in production environments.
          </div>

          <div>
            <label
              htmlFor="provision-demo-pin"
              className="block text-xs font-semibold text-navy-900"
            >
              New Demo Verification PIN
            </label>
            <input
              id="provision-demo-pin"
              type="password"
              value={pin}
              onChange={(e) => setPin(e.target.value)}
              placeholder="4–32 characters (avoid DOB)"
              className="mt-1.5 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            />
          </div>

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex justify-end gap-3 border-t border-slate-200 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="h-9 rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex h-9 items-center gap-2 rounded-lg bg-navy-900 px-4 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Save Demo PIN
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
