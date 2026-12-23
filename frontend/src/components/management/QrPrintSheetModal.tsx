"use client";

import { Printer, X } from "lucide-react";

import { QrLabelCard } from "@/components/management/QrLabelCard";
import type { PrintLabelItem } from "@/types/facility";

interface QrPrintSheetModalProps {
  items: PrintLabelItem[];
  onClose: () => void;
}

export function QrPrintSheetModal({ items, onClose }: QrPrintSheetModalProps) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/65 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="print-sheet-title"
    >
      <div className="flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h2 id="print-sheet-title" className="text-lg font-bold text-navy-900">
              A4 Printable QR Label Sheet ({items.length} Label{items.length === 1 ? "" : "s"})
            </h2>
            <p className="text-xs text-slate-500">
              Navigation and buttons are hidden automatically when printing on A4 paper.
            </p>
          </div>
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800"
            >
              <Printer className="h-3.5 w-3.5" aria-hidden="true" />
              Print A4 Labels
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close print preview"
              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto bg-slate-100 p-6">
          <div
            className={`mx-auto grid max-w-3xl gap-5 ${
              items.length === 1 ? "max-w-sm grid-cols-1" : "grid-cols-1 sm:grid-cols-2"
            }`}
          >
            {items.map((item) => (
              <QrLabelCard key={item.facility.id} item={item} />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
