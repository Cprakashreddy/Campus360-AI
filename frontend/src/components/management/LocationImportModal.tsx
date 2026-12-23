"use client";

import { useState, type ChangeEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Loader2,
  Upload,
  X,
} from "lucide-react";

import { ApiClientError } from "@/lib/api/client";
import {
  downloadFacilityTemplate,
  uploadFacilityImportFile,
} from "@/lib/api/facilities";
import type { FacilityImportSummary } from "@/types/facility";

interface LocationImportModalProps {
  onClose: () => void;
  onImported: (message: string) => void;
}

export function LocationImportModal({ onClose, onImported }: LocationImportModalProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [summary, setSummary] = useState<FacilityImportSummary | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] || null;
    setSelectedFile(file);
    setSummary(null);
    setError("");
    if (!file) return;

    setLoading(true);
    try {
      const preview = await uploadFacilityImportFile(file, true);
      setSummary(preview);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to validate import file."
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleConfirmImport() {
    if (!selectedFile) return;
    setLoading(true);
    setError("");
    try {
      const result = await uploadFacilityImportFile(selectedFile, false);
      setSummary(result);
      onImported(
        `Bulk location import completed: ${result.imported_count} added, ${result.skipped_count} skipped.`
      );
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Bulk location import failed."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="location-import-title"
    >
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h2 id="location-import-title" className="text-lg font-bold text-navy-900">
              Bulk Import Campus Locations (CSV / Excel .xlsx)
            </h2>
            <p className="text-xs text-slate-500">
              Unique opaque facility codes are auto-assigned to every valid imported
              location.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close bulk location import modal"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center gap-2.5 text-xs text-slate-700">
              <FileSpreadsheet className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <span>
                Template headers: facility_name, building, floor, room_number,
                facility_type, department, description
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void downloadFacilityTemplate("csv")}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-100"
              >
                <Download className="h-3.5 w-3.5 text-blue-700" />
                CSV Template
              </button>
              <button
                type="button"
                onClick={() => void downloadFacilityTemplate("xlsx")}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-100"
              >
                <Download className="h-3.5 w-3.5 text-blue-700" />
                Excel (.xlsx)
              </button>
            </div>
          </div>

          <div>
            <label
              htmlFor="bulk-location-file"
              className="block text-xs font-semibold text-navy-900"
            >
              Select CSV or Excel (.xlsx) File (Max 2 MB)
            </label>
            <label
              htmlFor="bulk-location-file"
              className="mt-2 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/50 px-4 py-6 text-center transition-colors hover:border-blue-600 hover:bg-blue-50/30"
            >
              <Upload className="h-6 w-6 text-blue-700" aria-hidden="true" />
              <span className="mt-2 text-sm font-semibold text-navy-900">
                {selectedFile ? selectedFile.name : "Choose .csv or .xlsx file"}
              </span>
              <span className="mt-1 text-xs text-slate-500">
                Validates required fields, facility types, and duplicate physical locations
              </span>
              <input
                id="bulk-location-file"
                type="file"
                accept=".csv,.xlsx"
                onChange={(e) => void handleFileChange(e)}
                className="sr-only"
              />
            </label>
          </div>

          {loading && (
            <div className="flex items-center gap-2 text-xs font-semibold text-blue-700">
              <Loader2 className="h-4 w-4 animate-spin" />
              Validating location rows...
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-900"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" />
              <span>{error}</span>
            </div>
          )}

          {summary && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <span className="block text-[11px] font-semibold text-slate-500">
                    Total Rows
                  </span>
                  <span className="font-mono text-lg font-bold text-navy-900">
                    {summary.total_rows}
                  </span>
                </div>
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3">
                  <span className="block text-[11px] font-semibold text-emerald-700">
                    Valid Rows
                  </span>
                  <span className="font-mono text-lg font-bold text-emerald-900">
                    {summary.valid_rows}
                  </span>
                </div>
                <div className="rounded-lg border border-blue-200 bg-blue-50 p-3">
                  <span className="block text-[11px] font-semibold text-blue-700">
                    Imported
                  </span>
                  <span className="font-mono text-lg font-bold text-blue-900">
                    {summary.imported_count}
                  </span>
                </div>
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
                  <span className="block text-[11px] font-semibold text-amber-700">
                    Errors / Duplicates
                  </span>
                  <span className="font-mono text-lg font-bold text-amber-900">
                    {summary.error_count}
                  </span>
                </div>
              </div>

              {summary.errors.length > 0 && (
                <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
                  <p className="text-xs font-bold text-amber-950">
                    Validation Errors & Duplicate Locations ({summary.errors.length})
                  </p>
                  <div className="mt-2 max-h-40 overflow-y-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-amber-200 text-amber-900">
                          <th className="py-1.5 pr-3">Row</th>
                          <th className="px-2 py-1.5">Room</th>
                          <th className="px-2 py-1.5">Field</th>
                          <th className="pl-2 py-1.5">Message</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-amber-200/70 text-amber-950">
                        {summary.errors.map((errItem, idx) => (
                          <tr key={`${errItem.row_number}-${idx}`}>
                            <td className="py-1.5 pr-3 font-mono">{errItem.row_number}</td>
                            <td className="px-2 py-1.5 font-mono">
                              {errItem.roll_number || "—"}
                            </td>
                            <td className="px-2 py-1.5 font-medium">{errItem.field}</td>
                            <td className="pl-2 py-1.5">{errItem.message}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {!summary.dry_run && (
                <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs font-semibold text-emerald-900">
                  <CheckCircle2 className="h-4 w-4 text-emerald-700" />
                  Successfully imported {summary.imported_count} campus location(s).
                </div>
              )}
            </div>
          )}

          <div className="flex items-center justify-end gap-3 border-t border-slate-200 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="h-10 rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Close
            </button>
            {summary && summary.dry_run && summary.valid_rows > 0 && (
              <button
                type="button"
                onClick={() => void handleConfirmImport()}
                disabled={loading}
                className="inline-flex h-10 items-center gap-2 rounded-lg bg-blue-700 px-5 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
              >
                {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Confirm Import ({summary.valid_rows} Valid Row{summary.valid_rows === 1 ? "" : "s"})
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
