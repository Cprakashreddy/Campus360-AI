"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  CopyCheck,
  Info,
  Link2,
  Loader2,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Unlink,
  XCircle,
} from "lucide-react";

import {
  fetchComplaintAiAnalysis,
  fetchComplaintDuplicates,
  rerunComplaintAiAnalysis,
  reviewComplaintAiRecommendations,
  submitDuplicateLinkDecision,
} from "@/lib/api/ai";
import type {
  AIAnalysisDetail,
  DuplicateCenterResponse,
} from "@/types/ai";
import {
  COMPLAINT_CATEGORIES,
  COMPLAINT_PRIORITY_OPTIONS,
  type ComplaintCategory,
  type ComplaintPriority,
} from "@/types/complaint";
import type { DepartmentItem } from "@/types/operations";

interface ComplaintAiTriagePanelProps {
  complaintReference: string;
  complaintStatus: string;
  complaintVersion: number;
  currentCategory: string;
  currentPriority: ComplaintPriority;
  currentDepartmentId: number | null;
  departments: DepartmentItem[];
  onComplaintUpdated: () => Promise<void>;
}

export function ComplaintAiTriagePanel({
  complaintReference,
  complaintStatus,
  complaintVersion,
  currentCategory,
  currentPriority,
  currentDepartmentId,
  departments,
  onComplaintUpdated,
}: ComplaintAiTriagePanelProps) {
  const [analysis, setAnalysis] = useState<AIAnalysisDetail | null>(null);
  const [duplicates, setDuplicates] = useState<DuplicateCenterResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [actionStatus, setActionStatus] = useState("");
  const [actionError, setActionError] = useState("");
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [traceExpanded, setTraceExpanded] = useState(false);

  const [overrideOpen, setOverrideOpen] = useState(false);
  const [overrideCategory, setOverrideCategory] = useState<ComplaintCategory>(
    COMPLAINT_CATEGORIES.includes(currentCategory as ComplaintCategory)
      ? (currentCategory as ComplaintCategory)
      : "Other"
  );
  const [overridePriority, setOverridePriority] =
    useState<ComplaintPriority>(currentPriority);
  const [overrideDepartmentId, setOverrideDepartmentId] = useState<number | "">(
    currentDepartmentId ?? ""
  );
  const [correctionReason, setCorrectionReason] = useState("");
  const [dupNote, setDupNote] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchComplaintAiAnalysis(complaintReference),
      fetchComplaintDuplicates(complaintReference),
    ])
      .then(([aiRes, dupRes]) => {
        if (!active) return;
        setAnalysis(aiRes);
        setDuplicates(dupRes);
        if (
          aiRes.predicted_category &&
          COMPLAINT_CATEGORIES.includes(aiRes.predicted_category as ComplaintCategory)
        ) {
          setOverrideCategory(aiRes.predicted_category as ComplaintCategory);
        }
        if (aiRes.recommended_priority) {
          setOverridePriority(aiRes.recommended_priority);
        }
        if (aiRes.recommended_department_id) {
          setOverrideDepartmentId(aiRes.recommended_department_id);
        }
        setLoadError("");
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(
          err instanceof Error
            ? err.message
            : "Unable to load AI analysis and duplicate center."
        );
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [complaintReference]);

  async function refreshAiAndDuplicates() {
    const [aiRes, dupRes] = await Promise.all([
      fetchComplaintAiAnalysis(complaintReference),
      fetchComplaintDuplicates(complaintReference),
    ]);
    setAnalysis(aiRes);
    setDuplicates(dupRes);
  }

  async function handleRerun() {
    setBusyKey("rerun");
    setActionStatus("");
    setActionError("");
    try {
      const updated = await rerunComplaintAiAnalysis(complaintReference);
      setAnalysis(updated);
      const dupRes = await fetchComplaintDuplicates(complaintReference);
      setDuplicates(dupRes);
      await onComplaintUpdated();
      setActionStatus("Local AI workflow re-evaluated on current ticket record.");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Unable to re-run AI workflow.");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleAcceptAll() {
    if (!analysis) return;
    setBusyKey("accept_all");
    setActionStatus("");
    setActionError("");
    try {
      const updated = await reviewComplaintAiRecommendations(complaintReference, {
        accept_category: true,
        accept_priority: true,
        accept_department: true,
        apply_to_complaint: true,
        expected_version: complaintVersion,
      });
      setAnalysis(updated);
      await onComplaintUpdated();
      const deptHint =
        complaintStatus === "submitted" || complaintStatus === "reopened"
          ? " Move status to Under Review to apply department assignment."
          : "";
      setActionStatus(`Recorded Management approval of AI recommendations.${deptHint}`);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Unable to record AI approval."
      );
    } finally {
      setBusyKey(null);
    }
  }

  async function handleSubmitOverride(event: FormEvent) {
    event.preventDefault();
    if (!correctionReason.trim() || correctionReason.trim().length < 3) {
      setActionError("Please enter a concise reason for adjusting AI recommendations.");
      return;
    }
    setBusyKey("override");
    setActionStatus("");
    setActionError("");
    try {
      const updated = await reviewComplaintAiRecommendations(complaintReference, {
        override_category: overrideCategory,
        override_priority: overridePriority,
        override_department_id:
          typeof overrideDepartmentId === "number" ? overrideDepartmentId : undefined,
        apply_to_complaint: true,
        correction_reason: correctionReason.trim(),
        expected_version: complaintVersion,
      });
      setAnalysis(updated);
      setOverrideOpen(false);
      setCorrectionReason("");
      await onComplaintUpdated();
      setActionStatus(
        "Recorded Management override feedback cleanly (saved for future offline model audit)."
      );
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Unable to record AI override feedback."
      );
    } finally {
      setBusyKey(null);
    }
  }

  async function handleDuplicateDecision(
    relatedRef: string,
    action: "confirm" | "reject" | "unlink",
    similarityScore?: number
  ) {
    setBusyKey(`${action}:${relatedRef}`);
    setActionStatus("");
    setActionError("");
    try {
      const updated = await submitDuplicateLinkDecision(complaintReference, {
        related_complaint_reference: relatedRef,
        action,
        similarity_score: similarityScore,
        notes: dupNote.trim() || undefined,
      });
      setDuplicates(updated);
      setDupNote("");
      setActionStatus(
        action === "confirm"
          ? `Linked ${relatedRef} non-destructively (both tickets remain independently tracked).`
          : action === "reject"
            ? `Dismissed duplicate suggestion ${relatedRef}.`
            : `Unlinked relationship with ${relatedRef}.`
      );
      await Promise.all([refreshAiAndDuplicates(), onComplaintUpdated()]);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Unable to update duplicate relationship."
      );
    } finally {
      setBusyKey(null);
    }
  }

  const isClosedOrRejected =
    complaintStatus === "closed" || complaintStatus === "rejected";
  const activeDepartments = departments.filter((d) => d.is_active);
  const matchedTriggers = Array.isArray(analysis?.safety_flags?.matched_triggers)
    ? (analysis.safety_flags.matched_triggers as string[])
    : [];

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
              <Brain className="h-4 w-4" aria-hidden="true" />
            </div>
            <div>
              <h3 className="text-base font-bold text-navy-900">
                Local AI Triage &amp; Explainable Review
              </h3>
              <p className="text-xs text-slate-500">
                Advisory CPU ML predictions + deterministic safety rules (Management review is authoritative)
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {analysis?.human_reviewed && (
              <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-800">
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                Human Reviewed ({analysis.human_decision})
              </span>
            )}
            <button
              type="button"
              onClick={() => void handleRerun()}
              disabled={busyKey !== null || loading}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-60"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${busyKey === "rerun" ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
              Re-run Analysis
            </button>
          </div>
        </div>

        {loading && (
          <div className="flex items-center gap-2 py-8 text-xs font-medium text-slate-600">
            <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
            Evaluating local ML models and workflow trace...
          </div>
        )}

        {loadError && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-900"
          >
            {loadError}
          </div>
        )}

        {actionStatus && (
          <div
            role="status"
            className="mt-4 flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-semibold text-emerald-900"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
            <span>{actionStatus}</span>
          </div>
        )}

        {actionError && (
          <div
            role="alert"
            className="mt-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-semibold text-red-900"
          >
            <XCircle className="h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
            <span>{actionError}</span>
          </div>
        )}

        {analysis && !loading && (
          <div className="mt-4 space-y-4">
            {analysis.is_low_confidence && analysis.manual_review_message && (
              <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-950">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
                <div>
                  <span className="font-bold">Confidence Notice: </span>
                  {analysis.manual_review_message}
                </div>
              </div>
            )}

            {(analysis.safety_flags?.requires_immediate_attention ||
              analysis.safety_flags?.is_sensitive) && (
              <div className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-900">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
                <div className="space-y-1">
                  <p className="font-bold">
                    Deterministic Safety Rule Override Active (Non-ML Guardrail)
                  </p>
                  <p>{String(analysis.safety_flags?.rule_reason || "")}</p>
                  {matchedTriggers.length > 0 && (
                    <p className="text-[11px] font-medium">
                      Matched cues:{" "}
                      {matchedTriggers.map((t) => (
                        <code
                          key={t}
                          className="mr-1 rounded bg-white px-1.5 py-0.5 font-mono text-red-900"
                        >
                          {t}
                        </code>
                      ))}
                    </p>
                  )}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    ML Predicted Category
                  </span>
                  <span className="rounded bg-blue-100 px-1.5 py-0.5 text-[10px] font-semibold text-blue-800">
                    ML Prediction
                  </span>
                </div>
                <p className="mt-1.5 text-sm font-bold text-navy-900">
                  {analysis.predicted_category || "Unavailable"}
                </p>
                <p className="mt-0.5 text-xs text-slate-600">
                  Confidence:{" "}
                  {analysis.category_confidence !== null
                    ? `${Math.round(analysis.category_confidence * 100)}%`
                    : "N/A"}
                </p>
                {analysis.alternative_categories.length > 0 && (
                  <p className="mt-1 text-[11px] text-slate-500">
                    Alternatives:{" "}
                    {analysis.alternative_categories
                      .map((alt) => `${alt.category} (${Math.round(alt.confidence * 100)}%)`)
                      .join(", ")}
                  </p>
                )}
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    Recommended Priority
                  </span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                      analysis.safety_flags?.requires_immediate_attention
                        ? "bg-red-100 text-red-900"
                        : "bg-blue-100 text-blue-800"
                    }`}
                  >
                    {analysis.safety_flags?.requires_immediate_attention
                      ? "Rule + ML"
                      : "ML Prediction"}
                  </span>
                </div>
                <p className="mt-1.5 text-sm font-bold uppercase text-navy-900">
                  {analysis.recommended_priority || "Unavailable"}
                </p>
                <p className="mt-0.5 text-xs text-slate-600">
                  Model Confidence:{" "}
                  {analysis.priority_confidence !== null
                    ? `${Math.round(analysis.priority_confidence * 100)}%`
                    : "Safety floor / N/A"}
                </p>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    Intelligent Routing
                  </span>
                  <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-navy-900">
                    ML + Rule
                  </span>
                </div>
                <p className="mt-1.5 text-sm font-bold text-navy-900">
                  {analysis.recommended_department_name || "Unresolved"}
                </p>
                <p className="mt-0.5 text-[11px] leading-snug text-slate-600">
                  {analysis.department_explanation}
                </p>
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-bold text-navy-900">
                  <Sparkles className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                  Local Extractive Summary (Verbatim Key Sentences)
                </span>
                <span className="font-mono text-[11px] text-slate-500">
                  {analysis.model_version || "fallback"} &bull;{" "}
                  {analysis.inference_latency_ms !== null
                    ? `${analysis.inference_latency_ms.toFixed(1)} ms CPU`
                    : "N/A"}
                </span>
              </div>
              <p className="mt-2 rounded border border-slate-100 bg-slate-50 p-3 text-xs leading-relaxed text-slate-800">
                {analysis.extractive_summary || "No summary available."}
              </p>

              {analysis.contributing_features.length > 0 && (
                <div className="mt-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    Faithful Top Model Features (TF-IDF &times; Linear Weight)
                  </p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {analysis.contributing_features.map((feat) => (
                      <span
                        key={feat.feature}
                        className="inline-flex items-center gap-1 rounded-md border border-blue-200 bg-blue-50/70 px-2 py-0.5 text-[11px] font-medium text-navy-900"
                      >
                        <span>{feat.feature}</span>
                        <span className="font-mono text-[10px] text-blue-700">
                          {feat.weight >= 0 ? `+${feat.weight.toFixed(2)}` : feat.weight.toFixed(2)}
                        </span>
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {!isClosedOrRejected && (
              <div className="rounded-lg border border-blue-200 bg-blue-50/50 p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-start gap-2 text-xs text-blue-950">
                    <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
                    <div>
                      <p className="font-bold">Human-in-the-Loop Management Decision</p>
                      <p className="text-[11px] text-slate-600">
                        Accepting applies category, priority, and active department (once Under Review) and logs audited feedback.
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => void handleAcceptAll()}
                      disabled={busyKey !== null}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-navy-900 px-3 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      {busyKey === "accept_all" ? "Applying..." : "Accept AI Recommendations"}
                    </button>
                    <button
                      type="button"
                      onClick={() => setOverrideOpen((v) => !v)}
                      className="inline-flex h-8 items-center rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                    >
                      {overrideOpen ? "Close Override Form" : "Override with Reason"}
                    </button>
                  </div>
                </div>

                {overrideOpen && (
                  <form
                    onSubmit={(e) => void handleSubmitOverride(e)}
                    className="mt-4 grid grid-cols-1 gap-3 border-t border-blue-200 pt-4 sm:grid-cols-3"
                  >
                    <div>
                      <label
                        htmlFor="ai-override-cat"
                        className="block text-[11px] font-semibold text-navy-900"
                      >
                        Verified Category
                      </label>
                      <select
                        id="ai-override-cat"
                        value={overrideCategory}
                        onChange={(e) =>
                          setOverrideCategory(e.target.value as ComplaintCategory)
                        }
                        className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
                      >
                        {COMPLAINT_CATEGORIES.map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label
                        htmlFor="ai-override-prio"
                        className="block text-[11px] font-semibold text-navy-900"
                      >
                        Verified Priority
                      </label>
                      <select
                        id="ai-override-prio"
                        value={overridePriority}
                        onChange={(e) =>
                          setOverridePriority(e.target.value as ComplaintPriority)
                        }
                        className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
                      >
                        {COMPLAINT_PRIORITY_OPTIONS.map((p) => (
                          <option key={p.value} value={p.value}>
                            {p.label}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label
                        htmlFor="ai-override-dept"
                        className="block text-[11px] font-semibold text-navy-900"
                      >
                        Verified Department
                      </label>
                      <select
                        id="ai-override-dept"
                        value={overrideDepartmentId}
                        onChange={(e) =>
                          setOverrideDepartmentId(
                            e.target.value ? Number(e.target.value) : ""
                          )
                        }
                        className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
                      >
                        <option value="">Keep current / assign later</option>
                        {activeDepartments.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.department_name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="sm:col-span-3">
                      <label
                        htmlFor="ai-override-reason"
                        className="block text-[11px] font-semibold text-navy-900"
                      >
                        Correction / Review Reason <span className="text-red-600">*</span>
                      </label>
                      <input
                        id="ai-override-reason"
                        type="text"
                        required
                        minLength={3}
                        maxLength={500}
                        value={correctionReason}
                        onChange={(e) => setCorrectionReason(e.target.value)}
                        placeholder="Explain why category, priority, or department was adjusted..."
                        className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-xs text-navy-900"
                      />
                    </div>
                    <div className="sm:col-span-3">
                      <button
                        type="submit"
                        disabled={busyKey !== null}
                        className="inline-flex h-9 items-center rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
                      >
                        {busyKey === "override" ? "Saving Feedback..." : "Save Override & Apply"}
                      </button>
                    </div>
                  </form>
                )}
              </div>
            )}

            {analysis.execution_trace.length > 0 && (
              <div className="border-t border-slate-200 pt-3">
                <button
                  type="button"
                  onClick={() => setTraceExpanded((v) => !v)}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-navy-900"
                >
                  {traceExpanded ? (
                    <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  Bounded 10-Node AI Pipeline Trace ({analysis.execution_trace.length} steps)
                </button>
                {traceExpanded && (
                  <ol className="mt-2.5 grid grid-cols-1 gap-1.5 text-[11px] sm:grid-cols-2">
                    {analysis.execution_trace.map((step, idx) => (
                      <li
                        key={`${step.node}-${idx}`}
                        className="flex items-start justify-between gap-2 rounded border border-slate-200 bg-slate-50 px-2.5 py-1.5"
                      >
                        <div>
                          <span className="font-mono font-bold text-navy-900">
                            {idx + 1}. {step.node}
                          </span>
                          <p className="text-[10px] text-slate-600">{step.detail}</p>
                        </div>
                        <span className="shrink-0 font-mono text-[10px] text-slate-500">
                          {step.status} ({step.duration_ms.toFixed(1)}ms)
                        </span>
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            )}
          </div>
        )}
      </section>

      {duplicates && !loading && (
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-4">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-navy-900">
                <CopyCheck className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <h3 className="text-base font-bold text-navy-900">
                  Same-Facility Duplicate Detection &amp; Linking
                </h3>
                <p className="text-xs text-slate-500">
                  Engine: <span className="font-mono">{duplicates.engine}</span> &bull; Threshold{" "}
                  <span className="font-mono">{duplicates.threshold_used.toFixed(2)}</span> (cosine similarity, non-destructive)
                </p>
              </div>
            </div>
          </div>

          <p className="mt-3 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs text-slate-700">
            {duplicates.note} Confirming a duplicate never deletes or automatically closes any student&apos;s ticket.
          </p>

          {!duplicates.is_sensitive_excluded && (
            <div className="mt-4 space-y-4">
              {duplicates.candidates.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No unresolved same-facility duplicate candidates exceeded the similarity threshold.
                </p>
              ) : (
                <div className="space-y-2.5">
                  <div>
                    <label
                      htmlFor="dup-decision-note"
                      className="block text-[11px] font-semibold text-navy-900"
                    >
                      Optional Duplicate Decision Note
                    </label>
                    <input
                      id="dup-decision-note"
                      type="text"
                      maxLength={300}
                      value={dupNote}
                      onChange={(e) => setDupNote(e.target.value)}
                      placeholder="Optional inspection note when confirming or dismissing..."
                      className="mt-1 h-8 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
                    />
                  </div>
                  <ul className="space-y-2">
                    {duplicates.candidates.map((cand) => (
                      <li
                        key={cand.complaint_reference}
                        className="flex flex-col justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 sm:flex-row sm:items-center"
                      >
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <Link
                              href={`/management/complaints/${encodeURIComponent(cand.complaint_reference)}`}
                              className="font-mono text-xs font-bold text-blue-700 hover:underline"
                            >
                              {cand.complaint_reference}
                            </Link>
                            <span className="rounded bg-blue-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-blue-900">
                              Cosine {cand.similarity_score.toFixed(2)}
                            </span>
                            <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-700">
                              {cand.status}
                            </span>
                          </div>
                          <p className="mt-1 text-xs font-medium text-navy-900">
                            {cand.title}
                          </p>
                        </div>
                        <div className="flex shrink-0 flex-wrap gap-1.5">
                          <button
                            type="button"
                            disabled={busyKey !== null}
                            onClick={() =>
                              void handleDuplicateDecision(
                                cand.complaint_reference,
                                "confirm",
                                cand.similarity_score
                              )
                            }
                            className="inline-flex h-7 items-center gap-1 rounded bg-navy-900 px-2.5 text-[11px] font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
                          >
                            <Link2 className="h-3 w-3" aria-hidden="true" />
                            Confirm
                          </button>
                          <button
                            type="button"
                            disabled={busyKey !== null}
                            onClick={() =>
                              void handleDuplicateDecision(
                                cand.complaint_reference,
                                "reject",
                                cand.similarity_score
                              )
                            }
                            className="inline-flex h-7 items-center rounded border border-slate-300 bg-white px-2.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60"
                          >
                            Dismiss
                          </button>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {duplicates.links.length > 0 && (
                <div className="border-t border-slate-200 pt-3">
                  <h4 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                    Recorded Duplicate Relationships ({duplicates.links.length})
                  </h4>
                  <ul className="space-y-2">
                    {duplicates.links.map((link) => {
                      const peerRef =
                        link.primary_complaint_reference === complaintReference
                          ? link.related_complaint_reference
                          : link.primary_complaint_reference;
                      return (
                        <li
                          key={link.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
                        >
                          <div>
                            <Link
                              href={`/management/complaints/${encodeURIComponent(peerRef)}`}
                              className="font-mono font-bold text-blue-700 hover:underline"
                            >
                              {peerRef}
                            </Link>
                            <span className="ml-2 text-slate-700">{link.related_title}</span>
                            <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-700">
                              {link.relationship_status}
                            </span>
                            {link.decision_notes && (
                              <p className="mt-0.5 text-[11px] text-slate-500">
                                {link.decision_notes}
                              </p>
                            )}
                          </div>
                          {link.relationship_status !== "unlinked" && (
                            <button
                              type="button"
                              disabled={busyKey !== null}
                              onClick={() => void handleDuplicateDecision(peerRef, "unlink")}
                              className="inline-flex h-7 items-center gap-1 rounded border border-slate-300 bg-white px-2.5 text-[11px] font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-60"
                            >
                              <Unlink className="h-3 w-3" aria-hidden="true" />
                              Unlink
                            </button>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
