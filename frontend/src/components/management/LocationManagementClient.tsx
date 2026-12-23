"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  Edit3,
  Eye,
  Loader2,
  MapPin,
  Plus,
  Printer,
  QrCode,
  Search,
  ToggleLeft,
  ToggleRight,
  Upload,
  X,
} from "lucide-react";

import { FacilityTypeIcon } from "@/components/management/FacilityTypeIcon";
import { LocationFormModal } from "@/components/management/LocationFormModal";
import { LocationImportModal } from "@/components/management/LocationImportModal";
import { ManagementShell } from "@/components/management/ManagementShell";
import { QrLabelCard } from "@/components/management/QrLabelCard";
import { QrPreviewModal } from "@/components/management/QrPreviewModal";
import { QrPrintSheetModal } from "@/components/management/QrPrintSheetModal";
import { ApiClientError } from "@/lib/api/client";
import {
  downloadBulkFacilityQrZip,
  fetchFacilities,
  fetchFacilityPrintSheet,
  fetchFacilityStats,
  updateFacilityStatus,
} from "@/lib/api/facilities";
import {
  SUPPORTED_FACILITY_TYPES,
  type FacilityListResponse,
  type FacilityRecordItem,
  type FacilityStatsResponse,
  type PrintLabelItem,
} from "@/types/facility";

function LocationManagementWorkspace() {
  const [search, setSearch] = useState("");
  const [facilityType, setFacilityType] = useState("all");
  const [blockName, setBlockName] = useState("all");
  const [statusFilter, setStatusFilter] = useState<"all" | "active" | "inactive">("all");
  const [page, setPage] = useState(1);
  const [reloadTick, setReloadTick] = useState(0);

  const [data, setData] = useState<FacilityListResponse | null>(null);
  const [stats, setStats] = useState<FacilityStatsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");

  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [bulkBusy, setBulkBusy] = useState(false);

  const [formModal, setFormModal] = useState<{
    mode: "create" | "edit";
    facility: FacilityRecordItem | null;
  } | null>(null);
  const [detailFacility, setDetailFacility] = useState<FacilityRecordItem | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [qrPreviewFacility, setQrPreviewFacility] = useState<FacilityRecordItem | null>(
    null
  );
  const [printItems, setPrintItems] = useState<PrintLabelItem[] | null>(null);
  const [deactivateTarget, setDeactivateTarget] = useState<FacilityRecordItem | null>(
    null
  );
  const [togglingId, setTogglingId] = useState<number | null>(null);

  const refreshData = useCallback(() => {
    setReloadTick((t) => t + 1);
  }, []);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      Promise.all([
        fetchFacilities({
          search,
          facilityType,
          blockName,
          status: statusFilter,
          page,
          pageSize: 12,
        }),
        fetchFacilityStats(),
      ])
        .then(([listRes, statsRes]) => {
          if (!active) return;
          setData(listRes);
          setStats(statsRes);
          setError("");
          setLoading(false);
        })
        .catch((err) => {
          if (!active) return;
          setError(
            err instanceof ApiClientError
              ? err.message
              : "Unable to load campus locations."
          );
          setLoading(false);
        });
    }, 150);

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [search, facilityType, blockName, statusFilter, page, reloadTick]);

  const facilities = data?.items ?? [];
  const blocks = data?.blocks ?? [];
  const facilityTypes = data?.facility_types ?? [...SUPPORTED_FACILITY_TYPES];

  const allOnPageSelected =
    facilities.length > 0 && facilities.every((item) => selectedIds.includes(item.id));

  function toggleSelectAllOnPage() {
    if (allOnPageSelected) {
      const pageIds = new Set(facilities.map((item) => item.id));
      setSelectedIds((prev) => prev.filter((id) => !pageIds.has(id)));
      return;
    }
    const merged = new Set(selectedIds);
    for (const item of facilities) {
      merged.add(item.id);
    }
    setSelectedIds(Array.from(merged));
  }

  function toggleOne(id: number) {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  }

  async function applyStatusChange(facility: FacilityRecordItem, nextActive: boolean) {
    setTogglingId(facility.id);
    setError("");
    setBanner("");
    try {
      const updated = await updateFacilityStatus(facility.id, nextActive);
      setBanner(
        `${updated.facility_name} (${updated.facility_code}) is now ${
          updated.is_active ? "Active" : "Inactive"
        }.`
      );
      setDeactivateTarget(null);
      refreshData();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to update facility status."
      );
    } finally {
      setTogglingId(null);
    }
  }

  async function handleBulkZip(format: "png" | "svg") {
    if (selectedIds.length === 0) return;
    setBulkBusy(true);
    setError("");
    try {
      await downloadBulkFacilityQrZip(selectedIds, format);
      setBanner(
        `Downloaded ${selectedIds.length} QR ${format.toUpperCase()} file(s) as ZIP.`
      );
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Bulk QR ZIP download failed."
      );
    } finally {
      setBulkBusy(false);
    }
  }

  async function handleOpenPrintSheet(targetIds: number[]) {
    if (targetIds.length === 0) return;
    setBulkBusy(true);
    setError("");
    try {
      const sheet = await fetchFacilityPrintSheet(targetIds);
      setQrPreviewFacility(null);
      setPrintItems(sheet.items);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to prepare printable QR label sheet."
      );
    } finally {
      setBulkBusy(false);
    }
  }

  function clearFilters() {
    setSearch("");
    setFacilityType("all");
    setBlockName("all");
    setStatusFilter("all");
    setPage(1);
  }

  return (
    <>
      <div className={printItems ? "print:hidden" : ""}>
        <ManagementShell
          title="Campus Locations & QR Registry"
          subtitle="Manage classrooms, labs, and campus facilities with on-demand non-localhost QR labels."
        >
          {() => (
            <div className="space-y-5">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    Total Facilities
                  </span>
                  <p className="mt-1.5 font-mono text-2xl font-bold text-navy-900">
                    {stats ? stats.total_facilities : "—"}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-700">
                    Active Locations
                  </span>
                  <p className="mt-1.5 font-mono text-2xl font-bold text-emerald-800">
                    {stats ? stats.active_facilities : "—"}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-amber-700">
                    Inactive Locations
                  </span>
                  <p className="mt-1.5 font-mono text-2xl font-bold text-amber-800">
                    {stats ? stats.inactive_facilities : "—"}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    Buildings / Blocks
                  </span>
                  <p className="mt-1.5 font-mono text-2xl font-bold text-navy-900">
                    {stats ? stats.total_buildings : "—"}
                  </p>
                </div>
              </div>

              <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                <p className="text-sm text-slate-600">
                  Facilities are deactivated rather than deleted so historical complaints stay
                  linked.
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
                    onClick={() => setFormModal({ mode: "create", facility: null })}
                    className="inline-flex h-10 items-center gap-2 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800"
                  >
                    <Plus className="h-4 w-4" aria-hidden="true" />
                    Add Location
                  </button>
                </div>
              </div>

              {selectedIds.length > 0 && (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-xs">
                  <span className="font-semibold text-blue-950">
                    {selectedIds.length} location{selectedIds.length === 1 ? "" : "s"} selected
                  </span>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      disabled={bulkBusy}
                      onClick={() => void handleOpenPrintSheet(selectedIds)}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-navy-900 px-3 font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
                    >
                      <Printer className="h-3.5 w-3.5" />
                      Print A4 Labels
                    </button>
                    <button
                      type="button"
                      disabled={bulkBusy}
                      onClick={() => void handleBulkZip("png")}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-blue-300 bg-white px-3 font-semibold text-navy-900 hover:bg-blue-100/60 disabled:opacity-60"
                    >
                      <Download className="h-3.5 w-3.5 text-blue-700" />
                      Download ZIP (PNG)
                    </button>
                    <button
                      type="button"
                      disabled={bulkBusy}
                      onClick={() => void handleBulkZip("svg")}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-blue-300 bg-white px-3 font-semibold text-navy-900 hover:bg-blue-100/60 disabled:opacity-60"
                    >
                      <Download className="h-3.5 w-3.5 text-blue-700" />
                      Download ZIP (SVG)
                    </button>
                    <button
                      type="button"
                      onClick={() => setSelectedIds([])}
                      className="px-2 font-semibold text-blue-800 hover:underline"
                    >
                      Clear
                    </button>
                  </div>
                </div>
              )}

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
                    <label htmlFor="facility-search" className="sr-only">
                      Search by facility name, block, room number, or code
                    </label>
                    <input
                      id="facility-search"
                      type="text"
                      value={search}
                      onChange={(e) => {
                        setSearch(e.target.value);
                        setPage(1);
                      }}
                      placeholder="Search by facility name, block, room, or code..."
                      className="h-10 w-full rounded-lg border border-slate-300 bg-white pr-3 pl-9 text-sm text-navy-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none"
                    />
                  </div>

                  <div className="md:col-span-3">
                    <label htmlFor="filter-facility-type" className="sr-only">
                      Filter by facility type
                    </label>
                    <select
                      id="filter-facility-type"
                      value={facilityType}
                      onChange={(e) => {
                        setFacilityType(e.target.value);
                        setPage(1);
                      }}
                      className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
                    >
                      <option value="all">All Facility Types</option>
                      {facilityTypes.map((ftype) => (
                        <option key={ftype} value={ftype}>
                          {ftype}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="md:col-span-2">
                    <label htmlFor="filter-block" className="sr-only">
                      Filter by building or block
                    </label>
                    <select
                      id="filter-block"
                      value={blockName}
                      onChange={(e) => {
                        setBlockName(e.target.value);
                        setPage(1);
                      }}
                      className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
                    >
                      <option value="all">All Buildings</option>
                      {blocks.map((blk) => (
                        <option key={blk} value={blk}>
                          {blk}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="md:col-span-2">
                    <label htmlFor="filter-location-status" className="sr-only">
                      Filter by status
                    </label>
                    <select
                      id="filter-location-status"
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
                    Loading campus locations...
                  </div>
                ) : facilities.length === 0 ? (
                  <div className="flex flex-col items-center justify-center px-4 py-14 text-center">
                    <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-500">
                      <MapPin className="h-6 w-6" aria-hidden="true" />
                    </div>
                    <h3 className="mt-4 text-sm font-bold text-navy-900">
                      No matching campus locations
                    </h3>
                    <p className="mt-1 max-w-sm text-xs text-slate-500">
                      Adjust your search or filters, or register a new classroom, lab, or
                      facility.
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
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              checked={allOnPageSelected}
                              onChange={toggleSelectAllOnPage}
                              aria-label="Select all locations on page"
                              className="h-4 w-4 rounded border-slate-300 text-blue-700"
                            />
                          </th>
                          <th className="px-3 py-3">Code</th>
                          <th className="px-4 py-3">Facility</th>
                          <th className="px-4 py-3">Building / Floor / Room</th>
                          <th className="px-4 py-3">Type</th>
                          <th className="px-4 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {facilities.map((loc) => (
                          <tr key={loc.id} className="hover:bg-slate-50/70">
                            <td className="px-4 py-3.5">
                              <input
                                type="checkbox"
                                checked={selectedIds.includes(loc.id)}
                                onChange={() => toggleOne(loc.id)}
                                aria-label={`Select ${loc.facility_name}`}
                                className="h-4 w-4 rounded border-slate-300 text-blue-700"
                              />
                            </td>
                            <td className="px-3 py-3.5 font-mono text-xs font-bold text-navy-900">
                              {loc.facility_code}
                            </td>
                            <td className="px-4 py-3.5">
                              <p className="font-semibold text-navy-900">
                                {loc.facility_name}
                              </p>
                              <p className="text-xs text-slate-500">
                                {loc.department || "General Campus"}
                              </p>
                            </td>
                            <td className="px-4 py-3.5 text-xs text-slate-700">
                              <p className="font-medium text-navy-900">{loc.block_name}</p>
                              <p className="text-slate-500">
                                {loc.floor_label} • Room {loc.room_number}
                              </p>
                            </td>
                            <td className="px-4 py-3.5">
                              <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700">
                                <FacilityTypeIcon
                                  facilityType={loc.facility_type}
                                  className="h-3.5 w-3.5 text-blue-700"
                                />
                                {loc.facility_type}
                              </span>
                            </td>
                            <td className="px-4 py-3.5">
                              <span
                                className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                                  loc.is_active
                                    ? "bg-emerald-50 text-emerald-800"
                                    : "bg-amber-50 text-amber-800"
                                }`}
                              >
                                {loc.is_active ? "Active" : "Inactive"}
                              </span>
                            </td>
                            <td className="px-4 py-3.5">
                              <div className="flex items-center justify-end gap-1.5">
                                <button
                                  type="button"
                                  onClick={() => setDetailFacility(loc)}
                                  title="View facility details"
                                  className="inline-flex h-8 items-center gap-1 rounded-md border border-slate-300 bg-white px-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                                >
                                  <Eye className="h-3.5 w-3.5" />
                                  Details
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setQrPreviewFacility(loc)}
                                  title="Preview, download, or print QR code"
                                  className="inline-flex h-8 items-center gap-1 rounded-md border border-blue-200 bg-blue-50 px-2.5 text-xs font-semibold text-blue-800 hover:bg-blue-100"
                                >
                                  <QrCode className="h-3.5 w-3.5" />
                                  QR
                                </button>
                                <button
                                  type="button"
                                  onClick={() =>
                                    setFormModal({ mode: "edit", facility: loc })
                                  }
                                  title="Edit location"
                                  className="inline-flex h-8 items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                                >
                                  <Edit3 className="h-3.5 w-3.5 text-blue-700" />
                                  Edit
                                </button>
                                <button
                                  type="button"
                                  disabled={togglingId === loc.id}
                                  onClick={() => {
                                    if (loc.is_active) {
                                      setDeactivateTarget(loc);
                                    } else {
                                      void applyStatusChange(loc, true);
                                    }
                                  }}
                                  className={`inline-flex h-8 items-center gap-1 rounded-md border px-2.5 text-xs font-semibold disabled:opacity-60 ${
                                    loc.is_active
                                      ? "border-amber-200 bg-amber-50 text-amber-900 hover:bg-amber-100"
                                      : "border-emerald-200 bg-emerald-50 text-emerald-900 hover:bg-emerald-100"
                                  }`}
                                >
                                  {loc.is_active ? (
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
                      <strong>{data.total_pages}</strong> ({data.total} total location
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
            </div>
          )}
        </ManagementShell>

        {formModal && (
          <LocationFormModal
            mode={formModal.mode}
            initialFacility={formModal.facility}
            onClose={() => setFormModal(null)}
            onSaved={(msg) => {
              setFormModal(null);
              setBanner(msg);
              refreshData();
            }}
          />
        )}

        {importOpen && (
          <LocationImportModal
            onClose={() => setImportOpen(false)}
            onImported={(msg) => {
              setBanner(msg);
              refreshData();
            }}
          />
        )}

        {qrPreviewFacility && (
          <QrPreviewModal
            facility={qrPreviewFacility}
            onClose={() => setQrPreviewFacility(null)}
            onOpenPrintSheet={(ids) => void handleOpenPrintSheet(ids)}
          />
        )}

        {printItems && (
          <QrPrintSheetModal items={printItems} onClose={() => setPrintItems(null)} />
        )}

        {detailFacility && (
          <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4"
            role="dialog"
            aria-modal="true"
            aria-labelledby="detail-facility-title"
          >
            <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-xl">
              <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
                <div>
                  <h2 id="detail-facility-title" className="text-base font-bold text-navy-900">
                    {detailFacility.facility_name}
                  </h2>
                  <p className="font-mono text-xs text-slate-500">
                    {detailFacility.facility_code}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setDetailFacility(null)}
                  aria-label="Close location details"
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              <dl className="space-y-3 p-6 text-sm">
                <div className="flex justify-between gap-4 border-b border-slate-100 pb-2">
                  <dt className="text-slate-500">Building / Block</dt>
                  <dd className="font-semibold text-navy-900">{detailFacility.block_name}</dd>
                </div>
                <div className="flex justify-between gap-4 border-b border-slate-100 pb-2">
                  <dt className="text-slate-500">Floor & Room</dt>
                  <dd className="font-semibold text-navy-900">
                    {detailFacility.floor_label} • Room {detailFacility.room_number}
                  </dd>
                </div>
                <div className="flex justify-between gap-4 border-b border-slate-100 pb-2">
                  <dt className="text-slate-500">Facility Type</dt>
                  <dd className="font-semibold text-navy-900">{detailFacility.facility_type}</dd>
                </div>
                <div className="flex justify-between gap-4 border-b border-slate-100 pb-2">
                  <dt className="text-slate-500">Department</dt>
                  <dd className="font-medium text-slate-700">
                    {detailFacility.department || "General Campus"}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">Description</dt>
                  <dd className="mt-1 text-xs leading-relaxed text-slate-700">
                    {detailFacility.description || "No description provided."}
                  </dd>
                </div>
              </dl>
              <div className="flex justify-end gap-2.5 border-t border-slate-200 px-6 py-4">
                <button
                  type="button"
                  onClick={() => {
                    const target = detailFacility;
                    setDetailFacility(null);
                    setQrPreviewFacility(target);
                  }}
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800"
                >
                  <QrCode className="h-3.5 w-3.5" />
                  Preview QR
                </button>
                <button
                  type="button"
                  onClick={() => setDetailFacility(null)}
                  className="h-9 rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        )}

        {deactivateTarget && (
          <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4"
            role="dialog"
            aria-modal="true"
            aria-labelledby="confirm-deactivate-title"
          >
            <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
              <h2 id="confirm-deactivate-title" className="text-base font-bold text-navy-900">
                Deactivate Campus Location?
              </h2>
              <p className="mt-2 text-xs leading-relaxed text-slate-600">
                Students scanning QR code{" "}
                <span className="font-mono font-bold text-navy-900">
                  {deactivateTarget.facility_code}
                </span>{" "}
                ({deactivateTarget.facility_name}) will be blocked from registering new
                complaints while preserving historical records. You can reactivate it at
                any time.
              </p>
              <div className="mt-5 flex justify-end gap-2.5">
                <button
                  type="button"
                  onClick={() => setDeactivateTarget(null)}
                  className="h-9 rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={togglingId === deactivateTarget.id}
                  onClick={() => void applyStatusChange(deactivateTarget, false)}
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-amber-600 px-4 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
                >
                  {togglingId === deactivateTarget.id && (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  )}
                  Confirm Deactivation
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {printItems && (
        <div className="hidden bg-white print:block">
          <div
            className={`grid gap-6 ${
              printItems.length === 1 ? "grid-cols-1 max-w-sm mx-auto" : "grid-cols-2"
            }`}
          >
            {printItems.map((item) => (
              <QrLabelCard key={item.facility.id} item={item} />
            ))}
          </div>
        </div>
      )}
    </>
  );
}

export default LocationManagementWorkspace;
