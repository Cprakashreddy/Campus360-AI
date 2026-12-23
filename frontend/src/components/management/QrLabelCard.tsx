import { INSTITUTION_BRAND } from "@/lib/branding";
import type { PrintLabelItem } from "@/types/facility";

export function QrLabelCard({ item }: { item: PrintLabelItem }) {
  const { facility, svg_markup } = item;
  const svgDataUri = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg_markup)}`;

  return (
    <div className="qr-label-card flex flex-col items-center justify-between rounded-xl border-2 border-navy-900 bg-white p-5 text-center text-black shadow-none">
      <div className="w-full border-b border-slate-300 pb-3">
        <div className="flex items-center justify-center gap-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={INSTITUTION_BRAND.logoPath}
            alt={`${INSTITUTION_BRAND.fullName} crest`}
            className="h-7 w-7 rounded-full object-contain"
          />
          <p className="text-xs font-extrabold tracking-wide text-navy-900 uppercase">
            ANNAMACHARYA UNIVERSITY, RAJAMPET
          </p>
        </div>
        <p className="mt-1 text-[11px] font-bold text-blue-800 uppercase tracking-wider">
          CAMPUS360 AI &bull; QR-Based Complaint System
        </p>
      </div>

      <div className="mt-3 w-full">
        <h3 className="text-base font-bold leading-snug text-black">
          {facility.facility_name}
        </h3>
        <p className="mt-1 text-xs font-semibold text-slate-800">
          {facility.block_name} | {facility.floor_label} | {facility.room_number}
        </p>
      </div>

      <div className="my-4 rounded-lg border border-slate-200 bg-white p-2">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={svgDataUri}
          alt={`QR code for ${facility.facility_name}`}
          className="h-44 w-44 object-contain"
        />
      </div>

      <div className="w-full border-t border-slate-300 pt-3">
        <p className="text-xs font-bold text-navy-900 uppercase tracking-wide">
          Scan to Report an Issue
        </p>
        <p className="mt-0.5 text-[11px] font-semibold text-slate-700">
          Scan. Report. Resolve.
        </p>
        <p className="mt-2 inline-block rounded border border-slate-300 bg-slate-50 px-2.5 py-0.5 font-mono text-[11px] font-bold text-black">
          {facility.facility_code}
        </p>
      </div>
    </div>
  );
}
