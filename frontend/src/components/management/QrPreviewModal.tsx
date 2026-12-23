"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  Download,
  ExternalLink,
  Loader2,
  Printer,
  QrCode,
  X,
} from "lucide-react";

import { ApiClientError } from "@/lib/api/client";
import {
  downloadFacilityQrFile,
  fetchFacilityQrBlobUrl,
} from "@/lib/api/facilities";
import type { FacilityRecordItem } from "@/types/facility";

interface QrPreviewModalProps {
  facility: FacilityRecordItem;
  onClose: () => void;
  onOpenPrintSheet: (facilityIds: number[]) => void;
}

export function QrPreviewModal({
  facility,
  onClose,
  onOpenPrintSheet,
}: QrPreviewModalProps) {
  const [imageUrl, setImageUrl] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState<"" | "png" | "svg">("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    let createdObjectUrl = "";

    fetchFacilityQrBlobUrl(facility.id, "png")
      .then((url) => {
        if (!active) {
          URL.revokeObjectURL(url);
          return;
        }
        createdObjectUrl = url;
        setImageUrl(url);
        setError("");
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to generate facility QR preview."
        );
        setLoading(false);
      });

    return () => {
      active = false;
      if (createdObjectUrl) {
        URL.revokeObjectURL(createdObjectUrl);
      }
    };
  }, [facility.id]);

  async function handleDownload(format: "png" | "svg") {
    setDownloading(format);
    setError("");
    try {
      await downloadFacilityQrFile(facility.id, facility.facility_code, format);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : `Failed to download ${format.toUpperCase()}.`
      );
    } finally {
      setDownloading("");
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/60 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="qr-preview-title"
    >
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <QrCode className="h-5 w-5 text-blue-700" aria-hidden="true" />
            <div>
              <h2 id="qr-preview-title" className="text-base font-bold text-navy-900">
                Facility QR Preview
              </h2>
              <p className="font-mono text-xs text-slate-500">
                {facility.facility_code}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close QR preview"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-4 p-6">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-center">
            <p className="text-sm font-bold text-navy-900">{facility.facility_name}</p>
            <p className="mt-0.5 text-xs font-medium text-slate-600">
              {facility.block_name} | {facility.floor_label} | {facility.room_number}
            </p>
            <p className="mt-1 text-[11px] font-semibold text-blue-700">
              {facility.facility_type}
              {facility.department ? ` • ${facility.department}` : ""}
            </p>
          </div>

          <div className="flex min-h-60 items-center justify-center rounded-xl border border-slate-200 bg-white p-4">
            {loading ? (
              <div className="flex items-center gap-2 text-xs font-medium text-slate-600">
                <Loader2 className="h-4 w-4 animate-spin text-blue-700" />
                Generating high-contrast QR...
              </div>
            ) : error ? (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-left text-xs text-red-900"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" />
                <span>{error}</span>
              </div>
            ) : (
              /* eslint-disable-next-line @next/next/no-img-element */
              <img
                src={imageUrl}
                alt={`QR code for ${facility.facility_name}`}
                className="h-52 w-52 object-contain"
              />
            )}
          </div>

          {facility.qr_target_url && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
              <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                Encoded Smartphone URL
              </span>
              <div className="mt-0.5 flex items-center justify-between gap-2">
                <code className="truncate font-mono text-[11px] text-navy-900">
                  {facility.qr_target_url}
                </code>
                <a
                  href={`/report/${facility.facility_code}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="shrink-0 text-blue-700 hover:text-blue-800"
                  title="Open local test route"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            </div>
          )}

          <div className="grid grid-cols-3 gap-2 pt-1">
            <button
              type="button"
              disabled={Boolean(error) || downloading !== ""}
              onClick={() => void handleDownload("png")}
              className="inline-flex h-10 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5 text-blue-700" />
              {downloading === "png" ? "..." : "PNG"}
            </button>
            <button
              type="button"
              disabled={Boolean(error) || downloading !== ""}
              onClick={() => void handleDownload("svg")}
              className="inline-flex h-10 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5 text-blue-700" />
              {downloading === "svg" ? "..." : "SVG"}
            </button>
            <button
              type="button"
              disabled={Boolean(error)}
              onClick={() => onOpenPrintSheet([facility.id])}
              className="inline-flex h-10 items-center justify-center gap-1.5 rounded-lg bg-navy-900 px-3 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-50"
            >
              <Printer className="h-3.5 w-3.5" />
              Print
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
