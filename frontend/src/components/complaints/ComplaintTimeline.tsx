import { CheckCircle2, Clock, UserCheck } from "lucide-react";

import { ComplaintStatusBadge } from "@/components/complaints/ComplaintStatusBadge";
import type { ComplaintStatusLog } from "@/types/complaint";

export function ComplaintTimeline({ history }: { history: ComplaintStatusLog[] }) {
  if (history.length === 0) {
    return (
      <p className="text-xs text-slate-500">
        No status updates recorded yet.
      </p>
    );
  }

  return (
    <ol className="relative space-y-5 border-l border-slate-200 pl-5">
      {history.map((entry, idx) => {
        const isLatest = idx === history.length - 1;
        return (
          <li key={entry.id} className="relative">
            <span
              className={`absolute -left-[25px] flex h-4 w-4 items-center justify-center rounded-full border ${
                isLatest
                  ? "border-blue-700 bg-blue-700 text-white"
                  : "border-slate-300 bg-white text-slate-500"
              }`}
            >
              {isLatest ? (
                <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
              ) : (
                <Clock className="h-2.5 w-2.5" aria-hidden="true" />
              )}
            </span>

            <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  {entry.from_status ? (
                    <>
                      <ComplaintStatusBadge
                        status={entry.from_status}
                        label={entry.from_status_label || undefined}
                      />
                      <span className="text-xs font-semibold text-slate-400">
                        &rarr;
                      </span>
                    </>
                  ) : null}
                  <ComplaintStatusBadge
                    status={entry.to_status}
                    label={entry.to_status_label}
                  />
                </div>
                <time
                  dateTime={entry.created_at}
                  className="text-[11px] font-medium text-slate-500"
                >
                  {new Date(entry.created_at).toLocaleString()}
                </time>
              </div>

              {entry.comment && (
                <p className="mt-2 text-xs leading-relaxed text-slate-700">
                  {entry.comment}
                </p>
              )}

              <p className="mt-2 flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                <UserCheck className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                <span>
                  {entry.actor_display || entry.actor_role} ({entry.actor_role})
                </span>
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
