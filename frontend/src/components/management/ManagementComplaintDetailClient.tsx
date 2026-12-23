"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Flame,
  GraduationCap,
  Info,
  Layers,
  Loader2,
  Lock,
  MapPin,
  MessageSquarePlus,
  Play,
  ShieldAlert,
  Tag,
  UserCheck,
  XCircle,
} from "lucide-react";

import {
  PhotoEvidencePicker,
  type SelectedPhotoPreview,
} from "@/components/complaints/PhotoEvidencePicker";
import { ComplaintPriorityBadge } from "@/components/complaints/ComplaintPriorityBadge";
import { ComplaintStatusBadge } from "@/components/complaints/ComplaintStatusBadge";
import { ComplaintTimeline } from "@/components/complaints/ComplaintTimeline";
import { ProtectedAttachmentGallery } from "@/components/complaints/ProtectedAttachmentGallery";
import { StarRatingInput } from "@/components/complaints/StarRatingInput";
import { ComplaintAiTriagePanel } from "@/components/management/ComplaintAiTriagePanel";
import { ManagementShell } from "@/components/management/ManagementShell";
import {
  adminCloseManagementComplaint,
  assignManagementComplaintDepartment,
  fetchManagementComplaintDetail,
  postManagementComplaintProgressNote,
  rejectManagementComplaint,
  resolveManagementComplaint,
  reviewManagementComplaint,
  startManagementComplaintWork,
  updateManagementComplaintCategory,
  updateManagementComplaintPriority,
} from "@/lib/api/complaints";
import { fetchDepartments } from "@/lib/api/operations";
import {
  COMPLAINT_CATEGORIES,
  COMPLAINT_PRIORITY_OPTIONS,
  type ComplaintCategory,
  type ComplaintPriority,
  type ManagementComplaintDetail,
} from "@/types/complaint";
import type { DepartmentItem } from "@/types/operations";

function ManagementComplaintDetailContent({
  complaintReference,
}: {
  complaintReference: string;
}) {
  const [complaint, setComplaint] = useState<ManagementComplaintDetail | null>(null);
  const [departments, setDepartments] = useState<DepartmentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [reviewComment, setReviewComment] = useState("");
  const [selectedDepartmentId, setSelectedDepartmentId] = useState<number | "">("");
  const [assignReason, setAssignReason] = useState("");
  const [startComment, setStartComment] = useState("");

  const [selectedPriority, setSelectedPriority] = useState<ComplaintPriority>("medium");
  const [priorityReason, setPriorityReason] = useState("");
  const [recalcDeadline, setRecalcDeadline] = useState(false);
  const [deadlineReason, setDeadlineReason] = useState("");

  const [selectedCategory, setSelectedCategory] = useState<ComplaintCategory>("Other");
  const [categoryComment, setCategoryComment] = useState("");

  const [noteText, setNoteText] = useState("");
  const [noteIsInternal, setNoteIsInternal] = useState(false);

  const [resolutionNotes, setResolutionNotes] = useState("");
  const [resPhotos, setResPhotos] = useState<SelectedPhotoPreview[]>([]);
  const [resPhotoError, setResPhotoError] = useState("");
  const [confirmResolveChecked, setConfirmResolveChecked] = useState(false);
  const resPhotosRef = useRef<SelectedPhotoPreview[]>([]);

  const [rejectReason, setRejectReason] = useState("");
  const [confirmRejectChecked, setConfirmRejectChecked] = useState(false);
  const [adminCloseReason, setAdminCloseReason] = useState("");
  const [confirmAdminCloseChecked, setConfirmAdminCloseChecked] = useState(false);

  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState("");
  const [actionError, setActionError] = useState("");

  useEffect(() => {
    resPhotosRef.current = resPhotos;
  }, [resPhotos]);

  useEffect(() => {
    return () => {
      for (const item of resPhotosRef.current) {
        URL.revokeObjectURL(item.previewUrl);
      }
    };
  }, []);

  function syncFromComplaint(res: ManagementComplaintDetail) {
    setComplaint(res);
    setSelectedCategory(res.category as ComplaintCategory);
    setSelectedPriority(res.priority);
    if (res.assigned_department_id) {
      setSelectedDepartmentId(res.assigned_department_id);
    } else if (res.department_recommendation.department_id) {
      setSelectedDepartmentId(res.department_recommendation.department_id);
    }
  }

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchManagementComplaintDetail(complaintReference),
      fetchDepartments({ status: "active" }),
    ])
      .then(([detailRes, deptRes]) => {
        if (!active) return;
        syncFromComplaint(detailRes);
        setDepartments(deptRes.items);
        setError("");
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load complaint.");
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [complaintReference]);

  async function runAction(
    name: string,
    fn: () => Promise<ManagementComplaintDetail>,
    successText: string
  ) {
    if (busyAction) return;
    setBusyAction(name);
    setActionError("");
    setActionSuccess("");
    try {
      const updated = await fn();
      syncFromComplaint(updated);
      setActionSuccess(successText);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Operation failed.");
    } finally {
      setBusyAction(null);
    }
  }

  function removeResPhoto(photoId: string) {
    setResPhotos((prev) => {
      const target = prev.find((i) => i.id === photoId);
      if (target) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((i) => i.id !== photoId);
    });
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-3 rounded-xl border border-slate-200 bg-white py-16 text-sm font-medium text-navy-900 shadow-xs">
        <Loader2 className="h-5 w-5 animate-spin text-blue-700" aria-hidden="true" />
        Loading complaint {complaintReference}...
      </div>
    );
  }

  if (error || !complaint) {
    return (
      <section role="alert" className="rounded-xl border border-red-200 bg-white p-6 shadow-xs sm:p-8">
        <div className="flex items-start gap-3">
          <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-700" aria-hidden="true" />
          <div>
            <h2 className="text-base font-bold text-red-900">Complaint Not Accessible</h2>
            <p className="mt-1 text-sm text-red-800">{error}</p>
            <Link
              href="/management/complaints"
              className="mt-4 inline-flex h-9 items-center gap-1.5 rounded-lg bg-navy-900 px-4 text-xs font-semibold text-white hover:bg-navy-800"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Complaint Inbox
            </Link>
          </div>
        </div>
      </section>
    );
  }

  const canReview = complaint.allowed_next_statuses.includes("under_review");
  const isReassignment =
    complaint.status === "assigned" || complaint.status === "in_progress";
  const isClosedOrRejected =
    complaint.status === "closed" || complaint.status === "rejected";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/management/complaints"
          className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to Complaint Inbox
        </Link>
        <div className="flex items-center gap-3 text-xs text-slate-500">
          <span>Version v{complaint.version}</span>
          <span>&bull;</span>
          <span>SLA Cycle #{complaint.sla_cycle}</span>
          <span>&bull;</span>
          <span>Updated {new Date(complaint.updated_at).toLocaleString()}</span>
        </div>
      </div>

      {actionSuccess && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-900"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
          <span>{actionSuccess}</span>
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

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-8">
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
                {complaint.requires_immediate_attention && (
                  <span className="inline-flex items-center gap-1 rounded-md border border-red-300 bg-red-100 px-2.5 py-1 text-xs font-bold text-red-900">
                    <Flame className="h-3.5 w-3.5" aria-hidden="true" />
                    Immediate Attention
                  </span>
                )}
                {complaint.is_sensitive && (
                  <span className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-900">
                    <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                    Restricted Safety Complaint
                  </span>
                )}
              </div>
              <span className="text-xs text-slate-500">
                Submitted {new Date(complaint.created_at).toLocaleString()}
              </span>
            </div>

            <h2 className="mt-4 text-xl font-bold text-navy-900">{complaint.title}</h2>
            <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed whitespace-pre-wrap text-slate-800">
              {complaint.description}
            </div>

            <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <Building2 className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                  Facility Snapshot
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
                  Building & Floor
                </span>
                <p className="mt-1 text-sm font-bold text-navy-900">
                  {complaint.location.block_name}
                </p>
                <p className="text-xs text-slate-600">{complaint.location.floor_label}</p>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <MapPin className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                  Room & Assignment
                </span>
                <p className="mt-1 font-mono text-sm font-bold text-navy-900">
                  Room {complaint.location.room_number}
                </p>
                <p className="text-[11px] text-slate-600">
                  Dept: {complaint.assigned_department || "Unassigned"}
                </p>
              </div>
            </div>

            {complaint.resolution_notes && (
              <div className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50/60 p-4">
                <p className="text-xs font-bold uppercase tracking-wider text-emerald-900">
                  Latest Resolution Summary
                  {complaint.resolved_at
                    ? ` (${new Date(complaint.resolved_at).toLocaleString()})`
                    : ""}
                </p>
                <p className="mt-1.5 text-sm whitespace-pre-wrap text-slate-800">
                  {complaint.resolution_notes}
                </p>
              </div>
            )}

            {complaint.is_admin_closed && complaint.admin_closed_reason && (
              <div className="mt-4 rounded-xl border border-slate-300 bg-slate-100 p-4 text-xs text-slate-800">
                <strong>Administrative Closure (Non-Student Confirmed):</strong>{" "}
                {complaint.admin_closed_reason}
              </div>
            )}

            {complaint.rejected_reason && (
              <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-900">
                <strong>Rejection Reason:</strong> {complaint.rejected_reason}
              </div>
            )}
          </section>

          <ComplaintAiTriagePanel
            complaintReference={complaint.complaint_reference}
            complaintStatus={complaint.status}
            complaintVersion={complaint.version}
            currentCategory={complaint.category}
            currentPriority={complaint.priority}
            currentDepartmentId={complaint.assigned_department_id}
            departments={departments}
            onComplaintUpdated={async () => {
              const latest = await fetchManagementComplaintDetail(
                complaint.complaint_reference
              );
              syncFromComplaint(latest);
            }}
          />

          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <h3 className="mb-4 text-base font-bold text-navy-900">
              Original Student Complaint Evidence ({complaint.attachments.length})
            </h3>
            <ProtectedAttachmentGallery attachments={complaint.attachments} />
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <h3 className="mb-4 text-base font-bold text-navy-900">
              Management Resolution Evidence ({complaint.resolution_attachments.length})
            </h3>
            <ProtectedAttachmentGallery attachments={complaint.resolution_attachments} />
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="mb-4 flex items-center gap-2">
              <MessageSquarePlus className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h3 className="text-base font-bold text-navy-900">
                Progress Updates & Internal Notes
              </h3>
            </div>

            <form
              onSubmit={(e: FormEvent) => {
                e.preventDefault();
                void runAction(
                  "progress",
                  async () => {
                    const updated = await postManagementComplaintProgressNote(
                      complaint.complaint_reference,
                      {
                        note: noteText.trim(),
                        is_internal: noteIsInternal,
                        expected_version: complaint.version,
                      }
                    );
                    setNoteText("");
                    return updated;
                  },
                  noteIsInternal
                    ? "Internal management note recorded (hidden from student)."
                    : "Student-visible progress update published."
                );
              }}
              className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4"
            >
              <div className="flex flex-wrap gap-3 text-xs">
                <label className="inline-flex cursor-pointer items-center gap-2 font-semibold text-navy-900">
                  <input
                    type="radio"
                    name="noteVisibility"
                    checked={!noteIsInternal}
                    onChange={() => setNoteIsInternal(false)}
                  />
                  Student-Visible Progress Update
                </label>
                <label className="inline-flex cursor-pointer items-center gap-2 font-semibold text-amber-900">
                  <input
                    type="radio"
                    name="noteVisibility"
                    checked={noteIsInternal}
                    onChange={() => setNoteIsInternal(true)}
                  />
                  <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                  Internal Management Note (Hidden from Student)
                </label>
              </div>
              <textarea
                rows={2}
                required
                minLength={3}
                maxLength={1500}
                value={noteText}
                onChange={(e) => setNoteText(e.target.value)}
                placeholder={
                  noteIsInternal
                    ? "Internal inspection or staffing note..."
                    : "Share repair schedule or progress update visible to the student..."
                }
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-navy-900"
              />
              <button
                type="submit"
                disabled={busyAction !== null}
                className="inline-flex h-8 items-center rounded-lg bg-navy-900 px-3 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
              >
                {busyAction === "progress" ? "Posting..." : "Post Note"}
              </button>
            </form>

            <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <h4 className="mb-2 text-xs font-bold uppercase tracking-wider text-blue-800">
                  Student-Visible Updates ({complaint.student_updates.length})
                </h4>
                {complaint.student_updates.length === 0 ? (
                  <p className="text-xs text-slate-500">No student updates yet.</p>
                ) : (
                  <ul className="space-y-2">
                    {complaint.student_updates.map((u) => (
                      <li
                        key={u.id}
                        className="rounded-lg border border-blue-100 bg-blue-50/40 p-3 text-xs"
                      >
                        <p className="text-slate-800">{u.note}</p>
                        <p className="mt-1 text-[10px] text-slate-500">
                          {u.author_display} &bull; {new Date(u.created_at).toLocaleString()}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div>
                <h4 className="mb-2 text-xs font-bold uppercase tracking-wider text-amber-900">
                  Internal Management Notes ({complaint.internal_notes.length})
                </h4>
                {complaint.internal_notes.length === 0 ? (
                  <p className="text-xs text-slate-500">No internal notes recorded.</p>
                ) : (
                  <ul className="space-y-2">
                    {complaint.internal_notes.map((u) => (
                      <li
                        key={u.id}
                        className="rounded-lg border border-amber-200 bg-amber-50/50 p-3 text-xs"
                      >
                        <p className="text-slate-800">{u.note}</p>
                        <p className="mt-1 text-[10px] text-slate-500">
                          {u.author_display} &bull; {new Date(u.created_at).toLocaleString()}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </section>

          {complaint.feedback && (
            <section className="rounded-xl border border-emerald-200 bg-white p-6 shadow-xs">
              <h3 className="text-base font-bold text-navy-900">
                Student Confirmation Feedback
              </h3>
              <div className="mt-3 flex items-center gap-3">
                <StarRatingInput value={complaint.feedback.rating} readOnly />
                <span className="text-xs font-semibold text-slate-600">
                  {complaint.feedback.rating}/5 &bull; Confirmed{" "}
                  {new Date(complaint.feedback.created_at).toLocaleString()}
                </span>
              </div>
              {complaint.feedback.comments && (
                <p className="mt-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700">
                  {complaint.feedback.comments}
                </p>
              )}
            </section>
          )}

          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <h3 className="mb-4 text-base font-bold text-navy-900">
              Complete Audit & Assignment Timeline
            </h3>
            <ComplaintTimeline history={complaint.status_history} />
          </section>
        </div>

        <div className="space-y-5 lg:col-span-4">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
              <Clock className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h3 className="text-sm font-bold text-navy-900">SLA & Escalation Status</h3>
            </div>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Current SLA Due</dt>
                <dd
                  className={`text-right font-semibold ${
                    complaint.is_overdue ? "text-red-700" : "text-navy-900"
                  }`}
                >
                  {complaint.due_at
                    ? new Date(complaint.due_at).toLocaleString()
                    : "No active policy"}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Original SLA Due</dt>
                <dd className="text-right font-medium text-slate-700">
                  {complaint.original_due_at
                    ? new Date(complaint.original_due_at).toLocaleString()
                    : "—"}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Escalation Level</dt>
                <dd className="font-mono font-bold text-navy-900">
                  Level {complaint.escalation_level}
                  {complaint.is_overdue ? " (OVERDUE)" : ""}
                </dd>
              </div>
              {complaint.reopened_count > 0 && (
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-500">Reopened Count</dt>
                  <dd className="font-mono font-bold text-orange-700">
                    {complaint.reopened_count}
                  </dd>
                </div>
              )}
            </dl>
            {complaint.deadline_adjustment_reason && (
              <p className="mt-2.5 rounded bg-slate-50 p-2 text-[11px] text-slate-600">
                <strong>SLA Note:</strong> {complaint.deadline_adjustment_reason}
              </p>
            )}
            {complaint.escalations.length > 0 && (
              <ul className="mt-3 space-y-1.5 border-t border-slate-200 pt-3">
                {complaint.escalations.map((esc) => (
                  <li
                    key={esc.id}
                    className="rounded border border-red-200 bg-red-50 px-2.5 py-2 text-[11px] text-red-900"
                  >
                    <span className="font-bold">
                      Cycle #{esc.sla_cycle} Level {esc.escalation_level}:
                    </span>{" "}
                    {esc.reason}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
              <UserCheck className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h3 className="text-sm font-bold text-navy-900">Authorized Reporter</h3>
            </div>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Full Name</dt>
                <dd className="font-semibold text-navy-900">{complaint.student.full_name}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Roll Number</dt>
                <dd className="font-mono font-semibold text-navy-900">
                  {complaint.student.roll_number}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="flex items-center gap-1 text-slate-500">
                  <GraduationCap className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                  Cohort
                </dt>
                <dd className="text-right text-slate-800">
                  {complaint.student.department} &bull; Yr {complaint.student.academic_year}{" "}
                  (Sec {complaint.student.section})
                </dd>
              </div>
            </dl>
          </section>

          {canReview && (
            <section className="rounded-xl border border-blue-200 bg-white p-5 shadow-xs">
              <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
                <ClipboardCheck className="h-4 w-4 text-blue-700" aria-hidden="true" />
                <h3 className="text-sm font-bold text-navy-900">
                  {complaint.status === "reopened"
                    ? "Acknowledge Reopened Ticket"
                    : "Review Submission"}
                </h3>
              </div>
              <form
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  void runAction(
                    "review",
                    async () => {
                      const updated = await reviewManagementComplaint(
                        complaint.complaint_reference,
                        {
                          target_status: "under_review",
                          comment: reviewComment.trim() || undefined,
                          expected_version: complaint.version,
                        }
                      );
                      setReviewComment("");
                      return updated;
                    },
                    "Moved complaint to Under Review."
                  );
                }}
                className="mt-3 space-y-3"
              >
                <textarea
                  rows={2}
                  maxLength={500}
                  value={reviewComment}
                  onChange={(e) => setReviewComment(e.target.value)}
                  placeholder="Optional acknowledgement comment..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-navy-900"
                />
                <button
                  type="submit"
                  disabled={busyAction !== null}
                  className="inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
                >
                  {busyAction === "review" ? "Updating..." : "Move to Under Review"}
                </button>
              </form>
            </section>
          )}

          {complaint.can_assign_department && (
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
                <Building2 className="h-4 w-4 text-blue-700" aria-hidden="true" />
                <h3 className="text-sm font-bold text-navy-900">
                  {isReassignment ? "Reassign Department" : "Assign Department"}
                </h3>
              </div>

              <div className="mt-3 rounded-lg border border-blue-200 bg-blue-50/70 p-3 text-xs text-blue-950">
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1 font-bold">
                    <Info className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                    Rule-Based Suggestion (Non-AI)
                  </span>
                  {complaint.department_recommendation.department_id && (
                    <button
                      type="button"
                      onClick={() =>
                        setSelectedDepartmentId(
                          complaint.department_recommendation.department_id ?? ""
                        )
                      }
                      className="font-semibold text-blue-700 hover:underline"
                    >
                      Apply Suggestion
                    </button>
                  )}
                </div>
                <p className="mt-1 font-semibold">
                  {complaint.department_recommendation.department_name}
                </p>
                <p className="mt-0.5 text-[11px] text-slate-600">
                  {complaint.department_recommendation.explanation}
                </p>
              </div>

              <form
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  if (!selectedDepartmentId) return;
                  void runAction(
                    "assign",
                    async () => {
                      const updated = await assignManagementComplaintDepartment(
                        complaint.complaint_reference,
                        {
                          department_id: Number(selectedDepartmentId),
                          reason: assignReason.trim() || undefined,
                          expected_version: complaint.version,
                        }
                      );
                      setAssignReason("");
                      return updated;
                    },
                    isReassignment
                      ? "Department reassigned with audit record."
                      : "Complaint assigned to responsible department."
                  );
                }}
                className="mt-3 space-y-3"
              >
                <div>
                  <label className="block text-xs font-semibold text-navy-900">
                    Responsible Department (Active Units Only)
                  </label>
                  <select
                    required
                    value={selectedDepartmentId}
                    onChange={(e) =>
                      setSelectedDepartmentId(
                        e.target.value ? Number(e.target.value) : ""
                      )
                    }
                    className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
                  >
                    <option value="">Choose active department...</option>
                    {departments
                      .filter(
                        (d) =>
                          !complaint.is_sensitive || d.department_code === "DEPT-SAFETY"
                      )
                      .map((dept) => (
                        <option key={dept.id} value={dept.id}>
                          {dept.department_name} ({dept.department_code})
                        </option>
                      ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-navy-900">
                    {isReassignment
                      ? "Reassignment Reason (Required)"
                      : "Assignment Note (Optional)"}
                  </label>
                  <input
                    type="text"
                    required={isReassignment}
                    minLength={isReassignment ? 3 : 0}
                    maxLength={500}
                    value={assignReason}
                    onChange={(e) => setAssignReason(e.target.value)}
                    placeholder={
                      isReassignment
                        ? "Mandatory reason for reassignment..."
                        : "Optional routing instruction..."
                    }
                    className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-3 text-xs text-navy-900"
                  />
                </div>
                <button
                  type="submit"
                  disabled={busyAction !== null || !selectedDepartmentId}
                  className="inline-flex h-9 w-full items-center justify-center rounded-lg bg-navy-900 px-4 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
                >
                  {busyAction === "assign"
                    ? "Saving..."
                    : isReassignment
                      ? "Confirm Reassignment"
                      : "Assign Department"}
                </button>
              </form>
            </section>
          )}

          {complaint.can_start_work && (
            <section className="rounded-xl border border-sky-200 bg-white p-5 shadow-xs">
              <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
                <Play className="h-4 w-4 text-blue-700" aria-hidden="true" />
                <h3 className="text-sm font-bold text-navy-900">Start Maintenance Work</h3>
              </div>
              <form
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  void runAction(
                    "start",
                    async () => {
                      const updated = await startManagementComplaintWork(
                        complaint.complaint_reference,
                        {
                          comment: startComment.trim() || undefined,
                          expected_version: complaint.version,
                        }
                      );
                      setStartComment("");
                      return updated;
                    },
                    "Maintenance work started (status: In Progress)."
                  );
                }}
                className="mt-3 space-y-3"
              >
                <input
                  type="text"
                  maxLength={500}
                  value={startComment}
                  onChange={(e) => setStartComment(e.target.value)}
                  placeholder="Optional work start note..."
                  className="h-9 w-full rounded-lg border border-slate-300 px-3 text-xs text-navy-900"
                />
                <button
                  type="submit"
                  disabled={busyAction !== null}
                  className="inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
                >
                  {busyAction === "start" ? "Starting..." : "Start Maintenance (In Progress)"}
                </button>
              </form>
            </section>
          )}

          {complaint.can_resolve && (
            <section className="rounded-xl border border-emerald-300 bg-white p-5 shadow-xs">
              <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
                <CheckCircle2 className="h-4 w-4 text-emerald-700" aria-hidden="true" />
                <h3 className="text-sm font-bold text-navy-900">Resolve Complaint</h3>
              </div>
              <form
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  if (!confirmResolveChecked) return;
                  void runAction(
                    "resolve",
                    async () => {
                      const updated = await resolveManagementComplaint(
                        complaint.complaint_reference,
                        {
                          resolution_notes: resolutionNotes.trim(),
                          expected_version: complaint.version,
                          files: resPhotos.map((p) => p.file),
                        }
                      );
                      setResolutionNotes("");
                      setConfirmResolveChecked(false);
                      for (const p of resPhotos) URL.revokeObjectURL(p.previewUrl);
                      setResPhotos([]);
                      return updated;
                    },
                    "Complaint marked as Resolved. Awaiting student confirmation."
                  );
                }}
                className="mt-3 space-y-3"
              >
                <div>
                  <label className="block text-xs font-semibold text-navy-900">
                    Resolution Notes <span className="text-red-600">*</span>
                  </label>
                  <textarea
                    rows={3}
                    required
                    minLength={5}
                    maxLength={2000}
                    value={resolutionNotes}
                    onChange={(e) => setResolutionNotes(e.target.value)}
                    placeholder="Document repair completed, replaced parts, and inspection result..."
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-navy-900"
                  />
                </div>

                <PhotoEvidencePicker
                  inputId="resolution-evidence-input"
                  title="Resolution Photos (Optional)"
                  subtitle="Max 3 images • ≤5 MB each • JPEG, PNG, or WebP"
                  photos={resPhotos}
                  maxPhotos={3}
                  disabled={busyAction !== null}
                  error={resPhotoError}
                  compact
                  onAddPhotos={(next) => setResPhotos((prev) => [...prev, ...next])}
                  onRemovePhoto={removeResPhoto}
                  onErrorChange={setResPhotoError}
                />

                <label className="flex items-start gap-2 text-[11px] text-slate-700">
                  <input
                    type="checkbox"
                    required
                    checked={confirmResolveChecked}
                    onChange={(e) => setConfirmResolveChecked(e.target.checked)}
                    className="mt-0.5 h-3.5 w-3.5 rounded border-slate-300"
                  />
                  <span>
                    I confirm work is complete and ready for student verification.
                  </span>
                </label>

                <button
                  type="submit"
                  disabled={busyAction !== null || !confirmResolveChecked}
                  className="inline-flex h-9 w-full items-center justify-center rounded-lg bg-emerald-700 px-4 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-60"
                >
                  {busyAction === "resolve" ? "Resolving..." : "Mark Resolved"}
                </button>
              </form>
            </section>
          )}

          {!isClosedOrRejected && (
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
                <AlertTriangle className="h-4 w-4 text-amber-700" aria-hidden="true" />
                <h3 className="text-sm font-bold text-navy-900">Priority Management</h3>
              </div>
              <form
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  void runAction(
                    "priority",
                    async () => {
                      const updated = await updateManagementComplaintPriority(
                        complaint.complaint_reference,
                        {
                          priority: selectedPriority,
                          reason: priorityReason.trim(),
                          adjust_due_date_to_policy: recalcDeadline,
                          deadline_adjustment_reason: recalcDeadline
                            ? deadlineReason.trim()
                            : undefined,
                          expected_version: complaint.version,
                        }
                      );
                      setPriorityReason("");
                      setRecalcDeadline(false);
                      setDeadlineReason("");
                      return updated;
                    },
                    `Priority updated to ${selectedPriority.toUpperCase()} with audit entry.`
                  );
                }}
                className="mt-3 space-y-2.5"
              >
                <select
                  value={selectedPriority}
                  onChange={(e) =>
                    setSelectedPriority(e.target.value as ComplaintPriority)
                  }
                  className="h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
                >
                  {COMPLAINT_PRIORITY_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  required
                  minLength={3}
                  maxLength={500}
                  value={priorityReason}
                  onChange={(e) => setPriorityReason(e.target.value)}
                  placeholder="Mandatory reason for priority change..."
                  className="h-9 w-full rounded-lg border border-slate-300 px-3 text-xs text-navy-900"
                />
                <label className="flex items-start gap-2 text-[11px] text-slate-600">
                  <input
                    type="checkbox"
                    checked={recalcDeadline}
                    onChange={(e) => setRecalcDeadline(e.target.checked)}
                    className="mt-0.5"
                  />
                  Explicitly adjust SLA deadline to match new priority policy
                </label>
                {recalcDeadline && (
                  <input
                    type="text"
                    required
                    minLength={3}
                    maxLength={300}
                    value={deadlineReason}
                    onChange={(e) => setDeadlineReason(e.target.value)}
                    placeholder="Reason for adjusting SLA deadline..."
                    className="h-9 w-full rounded-lg border border-slate-300 px-3 text-xs text-navy-900"
                  />
                )}
                <button
                  type="submit"
                  disabled={busyAction !== null}
                  className="inline-flex h-9 w-full items-center justify-center rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
                >
                  {busyAction === "priority" ? "Saving..." : "Update Priority"}
                </button>
              </form>
            </section>
          )}

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
              <Tag className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h3 className="text-sm font-bold text-navy-900">
                Correct Complaint Category
              </h3>
            </div>
            <form
              onSubmit={(e: FormEvent) => {
                e.preventDefault();
                void runAction(
                  "category",
                  async () => {
                    const updated = await updateManagementComplaintCategory(
                      complaint.complaint_reference,
                      {
                        category: selectedCategory,
                        comment: categoryComment.trim() || undefined,
                        expected_version: complaint.version,
                      }
                    );
                    setCategoryComment("");
                    return updated;
                  },
                  `Category updated to "${selectedCategory}".`
                );
              }}
              className="mt-3 space-y-2.5"
            >
              <select
                value={selectedCategory}
                onChange={(e) =>
                  setSelectedCategory(e.target.value as ComplaintCategory)
                }
                className="h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-navy-900"
              >
                {COMPLAINT_CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
              <input
                type="text"
                maxLength={500}
                value={categoryComment}
                onChange={(e) => setCategoryComment(e.target.value)}
                placeholder="Optional reason for recategorizing..."
                className="h-9 w-full rounded-lg border border-slate-300 px-3 text-xs text-navy-900"
              />
              <button
                type="submit"
                disabled={busyAction !== null || selectedCategory === complaint.category}
                className="inline-flex h-9 w-full items-center justify-center rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
              >
                {busyAction === "category" ? "Saving..." : "Save Category Change"}
              </button>
            </form>
          </section>

          {complaint.can_reject && (
            <section className="rounded-xl border border-red-200 bg-white p-5 shadow-xs">
              <div className="flex items-center gap-2 border-b border-red-100 pb-3">
                <XCircle className="h-4 w-4 text-red-700" aria-hidden="true" />
                <h3 className="text-sm font-bold text-red-900">Reject Complaint</h3>
              </div>
              <form
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  if (!confirmRejectChecked) return;
                  void runAction(
                    "reject",
                    async () => {
                      const updated = await rejectManagementComplaint(
                        complaint.complaint_reference,
                        {
                          reason: rejectReason.trim(),
                          expected_version: complaint.version,
                        }
                      );
                      setRejectReason("");
                      setConfirmRejectChecked(false);
                      return updated;
                    },
                    "Complaint rejected with documented reason."
                  );
                }}
                className="mt-3 space-y-2.5"
              >
                <textarea
                  rows={2}
                  required
                  minLength={5}
                  maxLength={1000}
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  placeholder="Mandatory documented rejection reason..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-navy-900"
                />
                <label className="flex items-start gap-2 text-[11px] text-red-900">
                  <input
                    type="checkbox"
                    required
                    checked={confirmRejectChecked}
                    onChange={(e) => setConfirmRejectChecked(e.target.checked)}
                    className="mt-0.5"
                  />
                  Confirm permanent rejection (cannot proceed to assignment)
                </label>
                <button
                  type="submit"
                  disabled={busyAction !== null || !confirmRejectChecked}
                  className="inline-flex h-9 w-full items-center justify-center rounded-lg bg-red-700 px-3 text-xs font-semibold text-white hover:bg-red-800 disabled:opacity-50"
                >
                  {busyAction === "reject" ? "Rejecting..." : "Reject Complaint"}
                </button>
              </form>
            </section>
          )}

          {complaint.can_admin_close && (
            <section className="rounded-xl border border-slate-300 bg-slate-50 p-5 shadow-xs">
              <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
                <Lock className="h-4 w-4 text-slate-700" aria-hidden="true" />
                <h3 className="text-sm font-bold text-navy-900">
                  Exceptional Administrative Closure
                </h3>
              </div>
              <form
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  if (!confirmAdminCloseChecked) return;
                  void runAction(
                    "adminClose",
                    async () => {
                      const updated = await adminCloseManagementComplaint(
                        complaint.complaint_reference,
                        {
                          reason: adminCloseReason.trim(),
                          expected_version: complaint.version,
                        }
                      );
                      setAdminCloseReason("");
                      setConfirmAdminCloseChecked(false);
                      return updated;
                    },
                    "Administrative closure recorded separately from student confirmation."
                  );
                }}
                className="mt-3 space-y-2.5"
              >
                <p className="text-[11px] text-slate-600">
                  Use only when exceptional administrative closure is required (for instance duplicate administrative consolidation). Clearly audited separately from student confirmation.
                </p>
                <textarea
                  rows={2}
                  required
                  minLength={5}
                  maxLength={1000}
                  value={adminCloseReason}
                  onChange={(e) => setAdminCloseReason(e.target.value)}
                  placeholder="Mandatory administrative closure justification..."
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-navy-900"
                />
                <label className="flex items-start gap-2 text-[11px] text-slate-700">
                  <input
                    type="checkbox"
                    required
                    checked={confirmAdminCloseChecked}
                    onChange={(e) => setConfirmAdminCloseChecked(e.target.checked)}
                    className="mt-0.5"
                  />
                  Confirm exceptional administrative closure
                </label>
                <button
                  type="submit"
                  disabled={busyAction !== null || !confirmAdminCloseChecked}
                  className="inline-flex h-9 w-full items-center justify-center rounded-lg border border-slate-400 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-100 disabled:opacity-50"
                >
                  {busyAction === "adminClose"
                    ? "Closing..."
                    : "Perform Administrative Closure"}
                </button>
              </form>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}

export function ManagementComplaintDetailClient({
  complaintReference,
}: {
  complaintReference: string;
}) {
  return (
    <ManagementShell
      title={`Complaint ${complaintReference}`}
      subtitle="Priority controls, rule-based routing, maintenance progress, resolution evidence, SLA tracking, and complete audit history."
    >
      {() => (
        <ManagementComplaintDetailContent complaintReference={complaintReference} />
      )}
    </ManagementShell>
  );
}
