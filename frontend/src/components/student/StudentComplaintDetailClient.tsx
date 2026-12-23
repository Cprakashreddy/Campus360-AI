"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  ClipboardList,
  Clock,
  Layers,
  Loader2,
  LogOut,
  MapPin,
  RotateCcw,
  ShieldAlert,
  XCircle,
} from "lucide-react";

import { useProtectedSession } from "@/components/auth/useProtectedSession";
import { CampusBrandMark } from "@/components/shared/CampusBrandMark";
import { NotificationBell } from "@/components/shared/NotificationBell";
import { ComplaintPriorityBadge } from "@/components/complaints/ComplaintPriorityBadge";
import { ComplaintStatusBadge } from "@/components/complaints/ComplaintStatusBadge";
import { ComplaintTimeline } from "@/components/complaints/ComplaintTimeline";
import { ProtectedAttachmentGallery } from "@/components/complaints/ProtectedAttachmentGallery";
import { StarRatingInput } from "@/components/complaints/StarRatingInput";
import { logoutSession } from "@/lib/api/auth";
import {
  confirmStudentComplaintResolution,
  fetchStudentComplaintDetail,
  reopenStudentComplaint,
} from "@/lib/api/complaints";
import type { StudentComplaintDetail } from "@/types/complaint";

export function StudentComplaintDetailClient({
  complaintReference,
}: {
  complaintReference: string;
}) {
  const router = useRouter();
  const { ready, session } = useProtectedSession("student");
  const [complaint, setComplaint] = useState<StudentComplaintDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const [activeActionMode, setActiveActionMode] = useState<
    "none" | "confirm" | "reopen"
  >("none");
  const [rating, setRating] = useState<number>(5);
  const [feedbackComments, setFeedbackComments] = useState("");
  const [reopenReason, setReopenReason] = useState("");
  const [submittingAction, setSubmittingAction] = useState(false);
  const [actionMessage, setActionMessage] = useState("");
  const [actionError, setActionError] = useState("");

  useEffect(() => {
    if (!ready) return;
    let active = true;

    fetchStudentComplaintDetail(complaintReference)
      .then((res) => {
        if (!active) return;
        setComplaint(res);
        setError("");
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Complaint not found.");
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [ready, complaintReference]);

  async function handleLogout() {
    setIsLoggingOut(true);
    try {
      await logoutSession();
    } finally {
      router.replace("/login/student");
      router.refresh();
    }
  }

  async function handleConfirmSubmit(event: FormEvent) {
    event.preventDefault();
    if (!complaint || submittingAction) return;
    setSubmittingAction(true);
    setActionError("");
    setActionMessage("");
    try {
      const updated = await confirmStudentComplaintResolution(
        complaint.complaint_reference,
        {
          rating,
          comments: feedbackComments.trim() || undefined,
          expected_version: complaint.version,
        }
      );
      setComplaint(updated);
      setActiveActionMode("none");
      setActionMessage(
        "Thank you! Resolution confirmed, feedback saved, and complaint closed."
      );
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to confirm resolution."
      );
    } finally {
      setSubmittingAction(false);
    }
  }

  async function handleReopenSubmit(event: FormEvent) {
    event.preventDefault();
    if (!complaint || submittingAction) return;
    setSubmittingAction(true);
    setActionError("");
    setActionMessage("");
    try {
      const updated = await reopenStudentComplaint(complaint.complaint_reference, {
        reason: reopenReason.trim(),
        expected_version: complaint.version,
      });
      setComplaint(updated);
      setActiveActionMode("none");
      setReopenReason("");
      setActionMessage(
        "Complaint reopened and returned to Management for follow-up."
      );
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to reopen complaint."
      );
    } finally {
      setSubmittingAction(false);
    }
  }

  if (!ready || !session?.student) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-6 py-4 text-sm font-medium text-navy-900 shadow-xs">
          <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
          Loading complaint details...
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6">
          <Link href="/student" className="flex items-center">
            <CampusBrandMark size="sm" subtitle="Annamacharya Univ • Tracking" />
          </Link>

          <div className="flex items-center gap-2">
            <NotificationBell role="student" />
            <Link
              href="/student/complaints"
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              My Complaints
            </Link>
            <button
              type="button"
              onClick={() => void handleLogout()}
              disabled={isLoggingOut}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-60"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Logout
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 space-y-6 px-4 py-8 sm:px-6">
        {loading ? (
          <div className="flex items-center justify-center gap-3 rounded-xl border border-slate-200 bg-white py-16 text-sm font-medium text-navy-900 shadow-xs">
            <Loader2 className="h-5 w-5 animate-spin text-blue-700" aria-hidden="true" />
            Loading complaint {complaintReference}...
          </div>
        ) : error || !complaint ? (
          <section
            role="alert"
            className="rounded-xl border border-red-200 bg-white p-6 shadow-xs sm:p-8"
          >
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-red-50 text-red-700">
                <XCircle className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <h1 className="text-lg font-bold text-red-900">
                  Complaint Not Accessible
                </h1>
                <p className="mt-1 text-sm text-red-800">
                  {error || "This complaint reference could not be found in your account."}
                </p>
                <Link
                  href="/student/complaints"
                  className="mt-4 inline-flex h-10 items-center gap-2 rounded-lg bg-navy-900 px-4 text-xs font-semibold text-white hover:bg-navy-800"
                >
                  <ArrowLeft className="h-4 w-4" />
                  Back to My Complaints
                </Link>
              </div>
            </div>
          </section>
        ) : (
          <>
            {actionMessage && (
              <div
                role="status"
                className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-900"
              >
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
                <span>{actionMessage}</span>
              </div>
            )}

            {actionError && (
              <div
                role="alert"
                className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-900"
              >
                <AlertCircle className="h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
                <span>{actionError}</span>
              </div>
            )}

            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md bg-navy-900 px-3 py-1 font-mono text-xs font-bold text-white">
                    {complaint.complaint_reference}
                  </span>
                  <ComplaintStatusBadge
                    status={complaint.status}
                    label={complaint.status_label}
                  />
                  <ComplaintPriorityBadge
                    priority={complaint.priority}
                    label={complaint.priority_label}
                  />
                  <span className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">
                    {complaint.category}
                  </span>
                  {complaint.is_sensitive && (
                    <span className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-900">
                      <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                      Privacy Protected Safety Report
                    </span>
                  )}
                </div>
                <span className="text-xs text-slate-500">
                  Submitted {new Date(complaint.created_at).toLocaleString()}
                </span>
              </div>

              <h1 className="mt-4 text-xl font-bold text-navy-900 sm:text-2xl">
                {complaint.title}
              </h1>

              <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed whitespace-pre-wrap text-slate-800">
                {complaint.description}
              </div>

              <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <Building2 className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                    Facility (Snapshot)
                  </span>
                  <p className="mt-1 text-sm font-bold text-navy-900">
                    {complaint.location.facility_name}
                  </p>
                  <p className="font-mono text-[11px] text-slate-500">
                    {complaint.location.facility_code}
                  </p>
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <Layers className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                    Location Details
                  </span>
                  <p className="mt-1 text-sm font-bold text-navy-900">
                    {complaint.location.block_name}
                  </p>
                  <p className="text-xs text-slate-600">
                    {complaint.location.floor_label} &bull; Room {complaint.location.room_number}
                  </p>
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <MapPin className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                    Responsible Unit
                  </span>
                  <p className="mt-1 text-sm font-bold text-navy-900">
                    {complaint.assigned_department || "Pending Assignment"}
                  </p>
                  {complaint.assigned_at && (
                    <p className="text-[11px] text-slate-500">
                      Assigned {new Date(complaint.assigned_at).toLocaleDateString()}
                    </p>
                  )}
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <Clock className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                    SLA Target
                  </span>
                  <p
                    className={`mt-1 text-xs font-bold ${
                      complaint.is_overdue ? "text-red-700" : "text-navy-900"
                    }`}
                  >
                    {complaint.due_at
                      ? new Date(complaint.due_at).toLocaleString()
                      : "Standard Review"}
                  </p>
                  <p className="text-[11px] text-slate-500">
                    {complaint.is_overdue
                      ? `Overdue (Escalation Level ${complaint.escalation_level})`
                      : "Configurable demo SLA target"}
                  </p>
                </div>
              </div>
            </section>

            {complaint.status === "resolved" && (
              <section className="rounded-xl border-2 border-emerald-300 bg-white p-6 shadow-xs">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-emerald-100 pb-4">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                      <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <div>
                      <h2 className="text-base font-bold text-navy-900">
                        Resolution Submitted — Student Confirmation Needed
                      </h2>
                      <p className="text-xs text-slate-600">
                        Resolved by{" "}
                        <strong>
                          {complaint.assigned_department || "College Management"}
                        </strong>{" "}
                        {complaint.resolved_at
                          ? `on ${new Date(complaint.resolved_at).toLocaleString()}`
                          : ""}
                      </p>
                    </div>
                  </div>
                </div>

                {complaint.resolution_notes && (
                  <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50/50 p-4 text-sm whitespace-pre-wrap text-slate-800">
                    <p className="mb-1 text-xs font-bold uppercase tracking-wider text-emerald-900">
                      Resolution Notes
                    </p>
                    {complaint.resolution_notes}
                  </div>
                )}

                {complaint.resolution_attachments.length > 0 && (
                  <div className="mt-5">
                    <h3 className="mb-3 text-sm font-bold text-navy-900">
                      Resolution Evidence Photographs ({complaint.resolution_attachments.length})
                    </h3>
                    <ProtectedAttachmentGallery
                      attachments={complaint.resolution_attachments}
                    />
                  </div>
                )}

                <div className="mt-6 flex flex-col gap-3 border-t border-slate-200 pt-5 sm:flex-row">
                  <button
                    type="button"
                    onClick={() =>
                      setActiveActionMode(
                        activeActionMode === "confirm" ? "none" : "confirm"
                      )
                    }
                    className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-emerald-700 px-5 text-xs font-semibold text-white hover:bg-emerald-800"
                  >
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    Confirm Resolution
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setActiveActionMode(
                        activeActionMode === "reopen" ? "none" : "reopen"
                      )
                    }
                    className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-orange-300 bg-orange-50 px-5 text-xs font-semibold text-orange-950 hover:bg-orange-100"
                  >
                    <RotateCcw className="h-4 w-4" aria-hidden="true" />
                    Issue Not Resolved (Reopen)
                  </button>
                </div>

                {activeActionMode === "confirm" && (
                  <form
                    onSubmit={(e) => void handleConfirmSubmit(e)}
                    className="mt-5 space-y-4 rounded-xl border border-emerald-200 bg-emerald-50/40 p-5"
                  >
                    <div>
                      <h3 className="text-sm font-bold text-navy-900">
                        Rate Resolution & Close Complaint
                      </h3>
                      <p className="mt-0.5 text-xs text-slate-600">
                        Submitting your confirmation closes the complaint and records your satisfaction rating.
                      </p>
                    </div>

                    <div>
                      <label className="mb-1.5 block text-xs font-semibold text-navy-900">
                        Satisfaction Rating (1 to 5 Stars) <span className="text-red-600">*</span>
                      </label>
                      <StarRatingInput value={rating} onChange={setRating} />
                    </div>

                    <div>
                      <label
                        htmlFor="student-feedback-comments"
                        className="block text-xs font-semibold text-navy-900"
                      >
                        Feedback Comment (Optional)
                      </label>
                      <textarea
                        id="student-feedback-comments"
                        rows={3}
                        maxLength={1500}
                        value={feedbackComments}
                        onChange={(e) => setFeedbackComments(e.target.value)}
                        placeholder="Share feedback about resolution quality or timeliness..."
                        className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-navy-900"
                      />
                    </div>

                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setActiveActionMode("none")}
                        className="inline-flex h-9 items-center rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                      >
                        Cancel
                      </button>
                      <button
                        type="submit"
                        disabled={submittingAction}
                        className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-emerald-700 px-4 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-60"
                      >
                        {submittingAction ? "Submitting..." : "Confirm & Submit Feedback"}
                      </button>
                    </div>
                  </form>
                )}

                {activeActionMode === "reopen" && (
                  <form
                    onSubmit={(e) => void handleReopenSubmit(e)}
                    className="mt-5 space-y-4 rounded-xl border border-orange-200 bg-orange-50/50 p-5"
                  >
                    <div className="flex items-start gap-2">
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-orange-700" />
                      <div>
                        <h3 className="text-sm font-bold text-navy-900">
                          Reopen Unresolved Issue
                        </h3>
                        <p className="mt-0.5 text-xs text-slate-600">
                          Previous resolution records remain preserved while Management investigates again under a new SLA cycle.
                        </p>
                      </div>
                    </div>

                    <div>
                      <label
                        htmlFor="student-reopen-reason"
                        className="block text-xs font-semibold text-navy-900"
                      >
                        Why is the issue still unresolved? <span className="text-red-600">*</span>
                      </label>
                      <textarea
                        id="student-reopen-reason"
                        required
                        minLength={5}
                        maxLength={1000}
                        rows={3}
                        value={reopenReason}
                        onChange={(e) => setReopenReason(e.target.value)}
                        placeholder="Describe what still fails or recurred after repair..."
                        className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-navy-900"
                      />
                    </div>

                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setActiveActionMode("none")}
                        className="inline-flex h-9 items-center rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                      >
                        Cancel
                      </button>
                      <button
                        type="submit"
                        disabled={submittingAction}
                        className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-orange-700 px-4 text-xs font-semibold text-white hover:bg-orange-800 disabled:opacity-60"
                      >
                        {submittingAction ? "Reopening..." : "Reopen Complaint"}
                      </button>
                    </div>
                  </form>
                )}
              </section>
            )}

            {complaint.status === "closed" && (
              <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
                {complaint.is_admin_closed ? (
                  <div>
                    <h2 className="text-base font-bold text-navy-900">
                      Administrative Closure
                    </h2>
                    <p className="mt-1 text-xs text-slate-600">
                      Closed by College Management (distinct from student confirmation).
                    </p>
                    {complaint.admin_closed_reason && (
                      <p className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                        {complaint.admin_closed_reason}
                      </p>
                    )}
                  </div>
                ) : (
                  <div>
                    <h2 className="text-base font-bold text-navy-900">
                      Resolution Confirmed & Closed
                    </h2>
                    {complaint.student_confirmed_at && (
                      <p className="mt-0.5 text-xs text-slate-500">
                        Confirmed on {new Date(complaint.student_confirmed_at).toLocaleString()}
                      </p>
                    )}
                    {complaint.feedback && (
                      <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50/40 p-4">
                        <div className="flex items-center gap-3">
                          <StarRatingInput value={complaint.feedback.rating} readOnly />
                          <span className="text-xs font-semibold text-navy-900">
                            {complaint.feedback.rating}/5 Submitted Rating
                          </span>
                        </div>
                        {complaint.feedback.comments && (
                          <p className="mt-2 text-xs text-slate-700">
                            {complaint.feedback.comments}
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </section>
            )}

            {complaint.status === "rejected" && complaint.rejected_reason && (
              <section className="rounded-xl border border-red-200 bg-red-50/40 p-6 shadow-xs">
                <h2 className="text-base font-bold text-red-900">
                  Complaint Rejected During Review
                </h2>
                <p className="mt-1.5 text-sm text-red-900">{complaint.rejected_reason}</p>
              </section>
            )}

            {complaint.student_updates.length > 0 && (
              <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
                <h2 className="mb-3 text-base font-bold text-navy-900">
                  Management Progress Updates ({complaint.student_updates.length})
                </h2>
                <ul className="space-y-2.5">
                  {complaint.student_updates.map((upd) => (
                    <li
                      key={upd.id}
                      className="rounded-lg border border-blue-100 bg-blue-50/40 p-3.5 text-xs"
                    >
                      <p className="text-slate-800">{upd.note}</p>
                      <p className="mt-1 text-[11px] text-slate-500">
                        {upd.author_display} &bull; {new Date(upd.created_at).toLocaleString()}
                      </p>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
              <h2 className="mb-4 text-base font-bold text-navy-900">
                Your Submitted Evidence Photos ({complaint.attachments.length})
              </h2>
              <ProtectedAttachmentGallery attachments={complaint.attachments} />
            </section>

            {complaint.status !== "resolved" && complaint.resolution_attachments.length > 0 && (
              <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
                <h2 className="mb-4 text-base font-bold text-navy-900">
                  Management Resolution Photographs ({complaint.resolution_attachments.length})
                </h2>
                <ProtectedAttachmentGallery
                  attachments={complaint.resolution_attachments}
                />
              </section>
            )}

            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="mb-4 flex items-center gap-2">
                <ClipboardList className="h-4 w-4 text-blue-700" aria-hidden="true" />
                <h2 className="text-base font-bold text-navy-900">
                  Complaint Status History
                </h2>
              </div>
              <ComplaintTimeline history={complaint.status_history} />
            </section>
          </>
        )}
      </main>
    </div>
  );
}
