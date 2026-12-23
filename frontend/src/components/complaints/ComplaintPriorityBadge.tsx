import type { ComplaintPriority } from "@/types/complaint";

const PRIORITY_STYLES: Record<ComplaintPriority, string> = {
  critical: "border-red-300 bg-red-50 text-red-900",
  high: "border-amber-300 bg-amber-50 text-amber-900",
  medium: "border-blue-200 bg-blue-50 text-blue-800",
  low: "border-slate-200 bg-slate-100 text-slate-700",
};

const PRIORITY_LABELS: Record<ComplaintPriority, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
};

export function ComplaintPriorityBadge({
  priority,
  label,
}: {
  priority: ComplaintPriority;
  label?: string;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
        PRIORITY_STYLES[priority] ?? "border-slate-200 bg-slate-100 text-slate-700"
      }`}
    >
      {label || PRIORITY_LABELS[priority] || priority}
    </span>
  );
}
