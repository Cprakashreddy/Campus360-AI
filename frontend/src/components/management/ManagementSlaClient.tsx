"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  Loader2,
  Play,
  RefreshCw,
} from "lucide-react";

import { ComplaintPriorityBadge } from "@/components/complaints/ComplaintPriorityBadge";
import { ComplaintStatusBadge } from "@/components/complaints/ComplaintStatusBadge";
import { ManagementShell } from "@/components/management/ManagementShell";
import { fetchOverdueManagementComplaints } from "@/lib/api/complaints";
import {
  fetchSlaPolicies,
  triggerEscalationCheck,
  updateSlaPolicy,
} from "@/lib/api/operations";
import type { ComplaintPriority, ManagementComplaintSummary } from "@/types/complaint";
import type { EscalationCheckResult, SLAPolicyItem } from "@/types/operations";

interface DraftPolicy {
  target_hours: number;
  escalation_step_hours: number;
  is_active: boolean;
  notes: string;
}

function SlaEscalationContent() {
  const [policies, setPolicies] = useState<SLAPolicyItem[]>([]);
  const [drafts, setDrafts] = useState<Record<string, DraftPolicy>>({});
  const [overdue, setOverdue] = useState<ManagementComplaintSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [savingPriority, setSavingPriority] = useState<ComplaintPriority | null>(null);
  const [runningEscalations, setRunningEscalations] = useState(false);
  const [lastEscalationResult, setLastEscalationResult] =
    useState<EscalationCheckResult | null>(null);
  const [feedbackMsg, setFeedbackMsg] = useState("");
  const [error, setError] = useState("");

  async function loadAll() {
    setLoading(true);
    try {
      const [slaRes, overdueRes] = await Promise.all([
        fetchSlaPolicies(),
        fetchOverdueManagementComplaints(1, 30),
      ]);
      setPolicies(slaRes);
      const nextDrafts: Record<string, DraftPolicy> = {};
      for (const p of slaRes) {
        nextDrafts[p.priority] = {
          target_hours: p.target_hours,
          escalation_step_hours: p.escalation_step_hours,
          is_active: p.is_active,
          notes: p.notes ?? "",
        };
      }
      setDrafts(nextDrafts);
      setOverdue(overdueRes.items);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load SLA settings.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    Promise.all([fetchSlaPolicies(), fetchOverdueManagementComplaints(1, 30)])
      .then(([slaRes, overdueRes]) => {
        if (!active) return;
        setPolicies(slaRes);
        const nextDrafts: Record<string, DraftPolicy> = {};
        for (const p of slaRes) {
          nextDrafts[p.priority] = {
            target_hours: p.target_hours,
            escalation_step_hours: p.escalation_step_hours,
            is_active: p.is_active,
            notes: p.notes ?? "",
          };
        }
        setDrafts(nextDrafts);
        setOverdue(overdueRes.items);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load SLA settings.");
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleSavePolicy(priority: ComplaintPriority) {
    const draft = drafts[priority];
    if (!draft || savingPriority) return;
    setSavingPriority(priority);
    setError("");
    setFeedbackMsg("");
    try {
      await updateSlaPolicy(priority, {
        target_hours: Number(draft.target_hours),
        escalation_step_hours: Number(draft.escalation_step_hours),
        is_active: draft.is_active,
        notes: draft.notes.trim() || null,
      });
      setFeedbackMsg(
        `Saved ${priority.toUpperCase()} SLA policy (${draft.target_hours} elapsed hours).`
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update SLA policy.");
    } finally {
      setSavingPriority(null);
    }
  }

  async function handleTriggerEscalations() {
    if (runningEscalations) return;
    setRunningEscalations(true);
    setError("");
    setFeedbackMsg("");
    try {
      const result = await triggerEscalationCheck();
      setLastEscalationResult(result);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Escalation check failed.");
    } finally {
      setRunningEscalations(false);
    }
  }

  return (
    <div className="space-y-8">
      <div className="flex items-start gap-2.5 rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-xs leading-relaxed text-blue-950">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
        <span>
          <strong>Configurable Demonstration Targets (Elapsed Hours):</strong>{" "}
          Default SLA windows (CRITICAL 2h, HIGH 24h, MEDIUM 48h, LOW 72h) are computed in UTC elapsed hours and are configurable operational targets—not institutional guarantees. Priority changes never silently reset original deadlines unless Management enters a documented adjustment reason.
        </span>
      </div>

      {feedbackMsg && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-900"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
          <span>{feedbackMsg}</span>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-900"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
          <div>
            <h2 className="text-base font-bold text-navy-900">
              Priority SLA & Escalation Policies
            </h2>
            <p className="text-xs text-slate-500">
              Configure target resolution hours and post-deadline escalation intervals per priority level.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadAll()}
            disabled={loading}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-2.5 pr-4">Priority Tier</th>
                <th className="px-3 py-2.5">Target Hours</th>
                <th className="px-3 py-2.5">Escalation Interval (hrs)</th>
                <th className="px-3 py-2.5">Policy Status</th>
                <th className="px-3 py-2.5">Policy Notes</th>
                <th className="pl-3 py-2.5 text-right">Save</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {policies.map((policy) => {
                const draft = drafts[policy.priority];
                if (!draft) return null;
                return (
                  <tr key={policy.priority}>
                    <td className="py-3 pr-4">
                      <ComplaintPriorityBadge
                        priority={policy.priority}
                        label={policy.priority_label}
                      />
                    </td>
                    <td className="px-3 py-3">
                      <input
                        type="number"
                        min={1}
                        max={720}
                        aria-label={`${policy.priority} target hours`}
                        value={draft.target_hours}
                        onChange={(e) =>
                          setDrafts((prev) => ({
                            ...prev,
                            [policy.priority]: {
                              ...draft,
                              target_hours: Number(e.target.value),
                            },
                          }))
                        }
                        className="h-9 w-24 rounded-lg border border-slate-300 px-2.5 font-mono text-xs text-navy-900"
                      />
                    </td>
                    <td className="px-3 py-3">
                      <input
                        type="number"
                        min={1}
                        max={240}
                        aria-label={`${policy.priority} escalation interval hours`}
                        value={draft.escalation_step_hours}
                        onChange={(e) =>
                          setDrafts((prev) => ({
                            ...prev,
                            [policy.priority]: {
                              ...draft,
                              escalation_step_hours: Number(e.target.value),
                            },
                          }))
                        }
                        className="h-9 w-24 rounded-lg border border-slate-300 px-2.5 font-mono text-xs text-navy-900"
                      />
                    </td>
                    <td className="px-3 py-3">
                      <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                        <input
                          type="checkbox"
                          checked={draft.is_active}
                          onChange={(e) =>
                            setDrafts((prev) => ({
                              ...prev,
                              [policy.priority]: {
                                ...draft,
                                is_active: e.target.checked,
                              },
                            }))
                          }
                          className="h-4 w-4 rounded border-slate-300 text-blue-700"
                        />
                        {draft.is_active ? "Active" : "Paused"}
                      </label>
                    </td>
                    <td className="px-3 py-3">
                      <input
                        type="text"
                        maxLength={255}
                        value={draft.notes}
                        onChange={(e) =>
                          setDrafts((prev) => ({
                            ...prev,
                            [policy.priority]: {
                              ...draft,
                              notes: e.target.value,
                            },
                          }))
                        }
                        className="h-9 w-full min-w-[200px] rounded-lg border border-slate-300 px-2.5 text-xs text-navy-900"
                      />
                    </td>
                    <td className="pl-3 py-3 text-right">
                      <button
                        type="button"
                        disabled={savingPriority === policy.priority}
                        onClick={() => void handleSavePolicy(policy.priority)}
                        className="inline-flex h-8 items-center rounded-lg bg-navy-900 px-3 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
                      >
                        {savingPriority === policy.priority ? "Saving..." : "Save"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col justify-between gap-4 border-b border-slate-200 pb-4 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-base font-bold text-navy-900">
              Smart Escalation Engine & Live Overdue Queue
            </h2>
            <p className="text-xs text-slate-500">
              Overdue tickets display immediately from database timestamps. Escalation checks are idempotent and exclude Resolved, Closed, and Rejected complaints.
            </p>
          </div>
          <button
            type="button"
            disabled={runningEscalations}
            onClick={() => void handleTriggerEscalations()}
            className="inline-flex h-10 shrink-0 items-center gap-1.5 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
          >
            {runningEscalations ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Play className="h-4 w-4" aria-hidden="true" />
            )}
            Run Escalation Check Now
          </button>
        </div>

        {lastEscalationResult && (
          <div className="mt-4 rounded-lg border border-blue-200 bg-blue-50/70 p-4 text-xs text-navy-900">
            <p className="font-bold">
              Escalation Run Completed ({new Date(lastEscalationResult.checked_at).toLocaleString()}):
            </p>
            <p className="mt-1">
              Checked <strong>{lastEscalationResult.checked_complaints}</strong> open complaints &bull; Newly escalated:{" "}
              <strong>{lastEscalationResult.newly_escalated_count}</strong> (L1:{" "}
              {lastEscalationResult.level1_triggered}, L2: {lastEscalationResult.level2_triggered}, L3:{" "}
              {lastEscalationResult.level3_triggered})
            </p>
          </div>
        )}

        <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
          <Clock className="mr-1.5 inline h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
          <strong>Scheduled Background Check (Windows Task Scheduler):</strong> Run{" "}
          <code className="rounded bg-white px-1.5 py-0.5 font-mono text-navy-900">
            .\.venv\Scripts\python.exe -m app.jobs.check_escalations
          </code>{" "}
          inside <code className="font-mono">backend/</code> every 15 minutes instead of spawning uncontrolled schedulers inside Uvicorn.
        </div>

        <div className="mt-5">
          {overdue.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 py-10 text-center text-xs text-slate-500">
              No active complaints have exceeded their SLA deadline right now.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <th className="py-2.5 pr-4">Complaint</th>
                    <th className="px-3 py-2.5">Priority & Escalation</th>
                    <th className="px-3 py-2.5">Department</th>
                    <th className="px-3 py-2.5">SLA Deadline</th>
                    <th className="pl-3 py-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {overdue.map((item) => (
                    <tr key={item.complaint_reference} className="hover:bg-red-50/30">
                      <td className="py-3 pr-4">
                        <span className="font-mono text-xs font-bold text-blue-800">
                          {item.complaint_reference}
                        </span>
                        <p className="font-semibold text-navy-900">{item.title}</p>
                        <div className="mt-1">
                          <ComplaintStatusBadge
                            status={item.status}
                            label={item.status_label}
                          />
                        </div>
                      </td>
                      <td className="px-3 py-3">
                        <div className="flex flex-col items-start gap-1">
                          <ComplaintPriorityBadge
                            priority={item.priority}
                            label={item.priority_label}
                          />
                          <span className="inline-flex items-center gap-1 rounded border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] font-semibold text-red-900">
                            <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                            Overdue &bull; Level {item.escalation_level}
                          </span>
                        </div>
                      </td>
                      <td className="px-3 py-3 text-xs text-slate-700">
                        {item.assigned_department || "Unassigned"}
                      </td>
                      <td className="px-3 py-3 text-xs font-medium text-red-800">
                        {item.due_at ? new Date(item.due_at).toLocaleString() : "—"}
                      </td>
                      <td className="pl-3 py-3 text-right">
                        <Link
                          href={`/management/complaints/${encodeURIComponent(item.complaint_reference)}`}
                          className="inline-flex h-8 items-center rounded-lg bg-navy-900 px-3 text-xs font-semibold text-white hover:bg-navy-800"
                        >
                          Manage
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

export function ManagementSlaClient() {
  return (
    <ManagementShell
      title="SLA Targets & Escalations"
      subtitle="Configure demonstration SLA resolution targets, review overdue complaints, and trigger idempotent escalation checks."
    >
      {() => <SlaEscalationContent />}
    </ManagementShell>
  );
}
