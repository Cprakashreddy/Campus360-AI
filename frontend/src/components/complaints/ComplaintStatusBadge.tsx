import type { ComplaintStatus } from "@/types/complaint";

const STATUS_STYLES: Record<ComplaintStatus, string> = {
  submitted: "border-blue-200 bg-blue-50 text-blue-800",
  under_review: "border-indigo-200 bg-indigo-50 text-indigo-800",
  assigned: "border-sky-200 bg-sky-50 text-sky-800",
  in_progress: "border-amber-200 bg-amber-50 text-amber-800",
  resolved: "border-emerald-200 bg-emerald-50 text-emerald-800",
  reopened: "border-orange-200 bg-orange-50 text-orange-800",
  closed: "border-slate-200 bg-slate-100 text-slate-700",
  rejected: "border-red-200 bg-red-50 text-red-800",
};

const DEFAULT_LABELS: Record<ComplaintStatus, string> = {
  submitted: "Submitted",
  under_review: "Under Review",
  assigned: "Assigned",
  in_progress: "In Progress",
  resolved: "Resolved",
  reopened: "Reopened",
  closed: "Closed",
  rejected: "Rejected",
};

export function ComplaintStatusBadge({
  status,
  label,
}: {
  status: ComplaintStatus;
  label?: string;
}) {
  const styleClass =
    STATUS_STYLES[status] ?? "border-slate-200 bg-slate-100 text-slate-700";
  const text = label || DEFAULT_LABELS[status] || status;
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${styleClass}`}
    >
      {text}
    </span>
  );
}
