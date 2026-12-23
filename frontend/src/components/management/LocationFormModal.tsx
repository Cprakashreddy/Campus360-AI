"use client";

import { useState, type FormEvent } from "react";
import { AlertCircle, Loader2, X } from "lucide-react";

import { ApiClientError } from "@/lib/api/client";
import { createFacilityRecord, updateFacilityRecord } from "@/lib/api/facilities";
import {
  SUPPORTED_FACILITY_TYPES,
  type FacilityRecordItem,
} from "@/types/facility";

interface LocationFormModalProps {
  mode: "create" | "edit";
  initialFacility: FacilityRecordItem | null;
  onClose: () => void;
  onSaved: (message: string) => void;
}

export function LocationFormModal({
  mode,
  initialFacility,
  onClose,
  onSaved,
}: LocationFormModalProps) {
  const [facilityName, setFacilityName] = useState(
    initialFacility?.facility_name ?? ""
  );
  const [blockName, setBlockName] = useState(initialFacility?.block_name ?? "");
  const [floorLabel, setFloorLabel] = useState(initialFacility?.floor_label ?? "");
  const [roomNumber, setRoomNumber] = useState(initialFacility?.room_number ?? "");
  const [facilityType, setFacilityType] = useState(
    initialFacility?.facility_type ?? SUPPORTED_FACILITY_TYPES[0]
  );
  const [department, setDepartment] = useState(initialFacility?.department ?? "");
  const [description, setDescription] = useState(initialFacility?.description ?? "");
  const [isActive, setIsActive] = useState(initialFacility?.is_active ?? true);

  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    if (facilityName.trim().length < 2) {
      setError("Facility name must be at least 2 characters.");
      return;
    }
    if (!blockName.trim() || !floorLabel.trim() || !roomNumber.trim()) {
      setError("Building/block, floor, and room number are required.");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        facility_name: facilityName.trim(),
        block_name: blockName.trim(),
        floor_label: floorLabel.trim(),
        room_number: roomNumber.trim(),
        facility_type: facilityType,
        department: department.trim() ? department.trim() : null,
        description: description.trim() ? description.trim() : null,
        is_active: isActive,
      };

      if (mode === "create") {
        const created = await createFacilityRecord(payload);
        onSaved(
          `Created facility ${created.facility_name} (${created.facility_code}).`
        );
      } else if (initialFacility) {
        const updated = await updateFacilityRecord(initialFacility.id, payload);
        onSaved(
          `Updated ${updated.facility_name} (${updated.facility_code} unchanged).`
        );
      }
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to save facility."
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
      aria-labelledby="location-form-title"
    >
      <div className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h2 id="location-form-title" className="text-lg font-bold text-navy-900">
              {mode === "create" ? "Add Campus Location" : "Edit Campus Location"}
            </h2>
            <p className="text-xs text-slate-500">
              {mode === "create"
                ? "A unique, immutable opaque facility code will be assigned automatically."
                : "Facility code remains permanently locked to preserve printed QR codes."}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close facility modal"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6" noValidate>
          {mode === "edit" && initialFacility && (
            <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs">
              <span className="font-semibold text-slate-600">
                Immutable Facility Code
              </span>
              <span className="font-mono font-bold text-navy-900">
                {initialFacility.facility_code}
              </span>
            </div>
          )}

          <div>
            <label
              htmlFor="facility-name-input"
              className="block text-xs font-semibold text-navy-900"
            >
              Facility Name *
            </label>
            <input
              id="facility-name-input"
              type="text"
              value={facilityName}
              onChange={(e) => setFacilityName(e.target.value)}
              placeholder="e.g. AI & DS Deep Learning Laboratory"
              className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label
                htmlFor="facility-block-input"
                className="block text-xs font-semibold text-navy-900"
              >
                Building / Block *
              </label>
              <input
                id="facility-block-input"
                type="text"
                value={blockName}
                onChange={(e) => setBlockName(e.target.value)}
                placeholder="e.g. Academic Block A"
                className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="facility-floor-input"
                className="block text-xs font-semibold text-navy-900"
              >
                Floor *
              </label>
              <input
                id="facility-floor-input"
                type="text"
                value={floorLabel}
                onChange={(e) => setFloorLabel(e.target.value)}
                placeholder="e.g. 2nd Floor"
                className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="facility-room-input"
                className="block text-xs font-semibold text-navy-900"
              >
                Room Number *
              </label>
              <input
                id="facility-room-input"
                type="text"
                value={roomNumber}
                onChange={(e) => setRoomNumber(e.target.value)}
                placeholder="e.g. 204"
                className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="facility-type-select"
                className="block text-xs font-semibold text-navy-900"
              >
                Facility Type *
              </label>
              <select
                id="facility-type-select"
                value={facilityType}
                onChange={(e) => setFacilityType(e.target.value)}
                className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
              >
                {SUPPORTED_FACILITY_TYPES.map((typeName) => (
                  <option key={typeName} value={typeName}>
                    {typeName}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="facility-dept-input"
                className="block text-xs font-semibold text-navy-900"
              >
                Department (Optional)
              </label>
              <input
                id="facility-dept-input"
                type="text"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                placeholder="e.g. AI & DS, CSE, or leave blank"
                className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="facility-desc-input"
              className="block text-xs font-semibold text-navy-900"
            >
              Description (Optional)
            </label>
            <textarea
              id="facility-desc-input"
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Equipment, capacity, or landmark notes"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
            />
          </div>

          <label className="flex items-center gap-2.5 text-sm font-medium text-navy-900">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-blue-700"
            />
            Location is active for QR scanning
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
              {mode === "create" ? "Create Location" : "Save Changes"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
