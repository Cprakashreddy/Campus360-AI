"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Building2,
  CheckCircle2,
  ClipboardList,
  Info,
  Layers,
  Loader2,
  LogOut,
  MapPin,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  UserCheck,
  XCircle,
} from "lucide-react";

import { useProtectedSession } from "@/components/auth/useProtectedSession";
import { CampusBrandMark } from "@/components/shared/CampusBrandMark";
import {
  PhotoEvidencePicker,
  type SelectedPhotoPreview,
} from "@/components/complaints/PhotoEvidencePicker";
import { NotificationBell } from "@/components/shared/NotificationBell";
import { ComplaintStatusBadge } from "@/components/complaints/ComplaintStatusBadge";
import { FacilityTypeIcon } from "@/components/management/FacilityTypeIcon";
import { logoutSession } from "@/lib/api/auth";
import { suggestStudentCategory } from "@/lib/api/ai";
import { ApiClientError } from "@/lib/api/client";
import { submitStudentComplaint } from "@/lib/api/complaints";
import { fetchStudentFacilityByCode } from "@/lib/api/facilities";
import type { StudentAISuggestCategoryResponse } from "@/types/ai";
import {
  COMPLAINT_CATEGORIES,
  type ComplaintCategory,
  type StudentComplaintDetail,
} from "@/types/complaint";
import type { StudentFacilityOut } from "@/types/facility";

interface FacilityLookupState {
  status: "loading" | "ready" | "inactive" | "invalid";
  facility: StudentFacilityOut | null;
  errorMessage: string;
}

const MAX_EVIDENCE_IMAGES = 3;
const MAX_EVIDENCE_BYTES = 5 * 1024 * 1024;

function generateIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `c360-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
}

export function ReportFacilityClient({ facilityCode }: { facilityCode: string }) {
  const router = useRouter();
  const { ready, session } = useProtectedSession("student");
  const [isLoggingOut, setIsLoggingOut] = useState(false);
  const [lookup, setLookup] = useState<FacilityLookupState>({
    status: "loading",
    facility: null,
    errorMessage: "",
  });

  const [category, setCategory] = useState<ComplaintCategory | "">("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [photos, setPhotos] = useState<SelectedPhotoPreview[]>([]);
  const [idempotencyKey, setIdempotencyKey] = useState<string>(() =>
    generateIdempotencyKey()
  );
  const [formError, setFormError] = useState("");
  const [photoError, setPhotoError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submittedComplaint, setSubmittedComplaint] =
    useState<StudentComplaintDetail | null>(null);
  const [suggestingAi, setSuggestingAi] = useState(false);
  const [aiSuggestion, setAiSuggestion] =
    useState<StudentAISuggestCategoryResponse | null>(null);
  const [aiSuggestError, setAiSuggestError] = useState("");

  const photosRef = useRef<SelectedPhotoPreview[]>([]);

  useEffect(() => {
    photosRef.current = photos;
  }, [photos]);

  useEffect(() => {
    return () => {
      for (const item of photosRef.current) {
        URL.revokeObjectURL(item.previewUrl);
      }
    };
  }, []);

  useEffect(() => {
    if (!ready) return;
    let active = true;

    fetchStudentFacilityByCode(facilityCode)
      .then((facility) => {
        if (!active) return;
        setLookup({
          status: "ready",
          facility,
          errorMessage: "",
        });
      })
      .catch((err) => {
        if (!active) return;
        const apiErr = err instanceof ApiClientError ? err : null;
        const isInactive = apiErr?.status === 403;
        setLookup({
          status: isInactive ? "inactive" : "invalid",
          facility: null,
          errorMessage:
            apiErr?.message ||
            "Unable to verify this location QR code against the campus registry.",
        });
      });

    return () => {
      active = false;
    };
  }, [ready, facilityCode]);

  async function handleLogout() {
    setIsLoggingOut(true);
    try {
      await logoutSession();
    } finally {
      router.replace("/login/student");
      router.refresh();
    }
  }

  function removePhoto(photoId: string) {
    setPhotoError("");
    setPhotos((prev) => {
      const target = prev.find((item) => item.id === photoId);
      if (target) {
        URL.revokeObjectURL(target.previewUrl);
      }
      return prev.filter((item) => item.id !== photoId);
    });
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!lookup.facility || submitting) return;

    setFormError("");
    const trimmedTitle = title.trim().replace(/\s+/g, " ");
    const trimmedDescription = description.trim();

    if (!category) {
      setFormError("Please select a complaint category.");
      return;
    }
    if (trimmedTitle.length < 5 || trimmedTitle.length > 120) {
      setFormError("Complaint title must be between 5 and 120 characters.");
      return;
    }
    if (trimmedDescription.length < 10 || trimmedDescription.length > 2000) {
      setFormError("Complaint description must be between 10 and 2000 characters.");
      return;
    }

    setSubmitting(true);
    try {
      const result = await submitStudentComplaint({
        facilityCode: lookup.facility.facility_code,
        category,
        title: trimmedTitle,
        description: trimmedDescription,
        idempotencyKey,
        files: photos.map((item) => item.file),
      });
      setSubmittedComplaint(result.complaint);
    } catch (err) {
      setFormError(
        err instanceof Error
          ? err.message
          : "Unable to submit your complaint right now. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  function handleResetForAnotherIssue() {
    for (const item of photos) {
      URL.revokeObjectURL(item.previewUrl);
    }
    setSubmittedComplaint(null);
    setCategory("");
    setTitle("");
    setDescription("");
    setPhotos([]);
    setFormError("");
    setPhotoError("");
    setAiSuggestion(null);
    setAiSuggestError("");
    setIdempotencyKey(generateIdempotencyKey());
  }

  async function handleSuggestCategory() {
    setAiSuggestError("");
    if (title.trim().length < 3) {
      setAiSuggestError(
        "Enter at least a short complaint title before requesting a category suggestion."
      );
      return;
    }
    setSuggestingAi(true);
    try {
      const suggestion = await suggestStudentCategory({
        title: title.trim(),
        description: description.trim(),
        facility_code: facilityCode,
      });
      setAiSuggestion(suggestion);
      if (
        suggestion.available &&
        suggestion.predicted_category &&
        !category &&
        COMPLAINT_CATEGORIES.includes(
          suggestion.predicted_category as ComplaintCategory
        )
      ) {
        setCategory(suggestion.predicted_category as ComplaintCategory);
      }
    } catch (err) {
      setAiSuggestError(
        err instanceof Error
          ? err.message
          : "Category suggestion unavailable right now. Please select a category manually."
      );
    } finally {
      setSuggestingAi(false);
    }
  }

  if (!ready || !session?.student) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-6 py-4 text-sm font-medium text-navy-900 shadow-xs">
          <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
          Verifying student session before resolving location...
        </div>
      </div>
    );
  }

  const student = session.student;

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6">
          <Link href="/student" className="flex items-center">
            <CampusBrandMark size="sm" subtitle="Annamacharya Univ • Report" />
          </Link>

          <div className="flex items-center gap-2">
            <NotificationBell role="student" />
            <Link
              href="/student/complaints"
              className="hidden h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 sm:inline-flex"
            >
              <ClipboardList className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
              My Complaints
            </Link>
            <Link
              href="/student"
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Dashboard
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

      <main className="mx-auto w-full max-w-5xl flex-1 space-y-6 px-4 py-6 sm:px-6 sm:py-8">
        <section className="rounded-xl border border-navy-800 bg-navy-900 p-5 text-white shadow-xs sm:p-6">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-800 text-blue-300">
                <UserCheck className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-blue-200">
                  Verified Student Identity (Locked)
                </p>
                <p className="text-base font-bold">
                  {student.full_name}{" "}
                  <span className="font-mono text-sm font-semibold text-blue-200">
                    ({student.roll_number})
                  </span>
                </p>
                <p className="text-xs text-slate-300">
                  {student.department} • Year {student.academic_year} • Section{" "}
                  {student.section}
                </p>
              </div>
            </div>

            <span className="inline-flex items-center gap-1.5 self-start rounded-full border border-emerald-400/30 bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-200">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Session Authenticated
            </span>
          </div>
        </section>

        {lookup.status === "loading" && (
          <div className="flex items-center justify-center gap-3 rounded-xl border border-slate-200 bg-white py-14 text-sm font-medium text-navy-900 shadow-xs">
            <Loader2 className="h-5 w-5 animate-spin text-blue-700" aria-hidden="true" />
            Resolving registered campus facility{" "}
            <span className="font-mono font-bold">{facilityCode}</span>...
          </div>
        )}

        {lookup.status === "invalid" && (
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
                  Invalid or Unregistered Campus QR Code
                </h1>
                <p className="mt-1 text-sm text-red-800">{lookup.errorMessage}</p>
                <p className="mt-2 text-xs text-slate-600">
                  Scanned code:{" "}
                  <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono font-semibold text-navy-900">
                    {facilityCode}
                  </code>
                  . Complaint registration is blocked for unregistered codes.
                </p>
                <Link
                  href="/student"
                  className="mt-5 inline-flex h-10 items-center gap-2 rounded-lg bg-navy-900 px-4 text-xs font-semibold text-white hover:bg-navy-800"
                >
                  <ArrowLeft className="h-4 w-4" />
                  Return to Student Dashboard
                </Link>
              </div>
            </div>
          </section>
        )}

        {lookup.status === "inactive" && (
          <section
            role="alert"
            className="rounded-xl border border-amber-200 bg-white p-6 shadow-xs sm:p-8"
          >
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-amber-50 text-amber-700">
                <AlertTriangle className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <h1 className="text-lg font-bold text-amber-950">
                  Campus Location Currently Inactive
                </h1>
                <p className="mt-1 text-sm text-amber-900">{lookup.errorMessage}</p>
                <p className="mt-2 text-xs text-slate-600">
                  Facility code{" "}
                  <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono font-semibold text-navy-900">
                    {facilityCode}
                  </code>{" "}
                  has been deactivated by College Management (for example, during
                  renovation or closure). New complaints cannot be registered here.
                </p>
                <Link
                  href="/student"
                  className="mt-5 inline-flex h-10 items-center gap-2 rounded-lg bg-navy-900 px-4 text-xs font-semibold text-white hover:bg-navy-800"
                >
                  <ArrowLeft className="h-4 w-4" />
                  Return to Student Dashboard
                </Link>
              </div>
            </div>
          </section>
        )}

        {lookup.status === "ready" && lookup.facility && submittedComplaint && (
          <section
            aria-live="polite"
            className="rounded-xl border border-emerald-200 bg-white p-6 shadow-xs sm:p-8"
          >
            <div className="flex flex-col gap-4 border-b border-slate-200 pb-6 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-start gap-3.5">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
                  <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
                </div>
                <div>
                  <span className="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                    Submission Confirmed
                  </span>
                  <h1 className="mt-1.5 text-xl font-bold text-navy-900 sm:text-2xl">
                    Complaint Registered Successfully
                  </h1>
                  <p className="mt-0.5 text-xs text-slate-600">
                    Your complaint has been recorded against the verified facility and queued for Management review.
                  </p>
                </div>
              </div>
              <ComplaintStatusBadge
                status={submittedComplaint.status}
                label={submittedComplaint.status_label}
              />
            </div>

            <dl className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <dt className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Complaint ID
                </dt>
                <dd className="mt-1 font-mono text-base font-bold text-navy-900">
                  {submittedComplaint.complaint_reference}
                </dd>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <dt className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Category
                </dt>
                <dd className="mt-1 text-sm font-bold text-navy-900">
                  {submittedComplaint.category}
                </dd>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <dt className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Current Status
                </dt>
                <dd className="mt-1.5">
                  <ComplaintStatusBadge
                    status={submittedComplaint.status}
                    label={submittedComplaint.status_label}
                  />
                </dd>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 sm:col-span-2">
                <dt className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Complaint Title
                </dt>
                <dd className="mt-1 text-sm font-semibold text-navy-900">
                  {submittedComplaint.title}
                </dd>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <dt className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Registered Facility
                </dt>
                <dd className="mt-1 text-sm font-semibold text-navy-900">
                  {submittedComplaint.location.facility_name}
                </dd>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <dt className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Submission Timestamp
                </dt>
                <dd className="mt-1 text-xs font-semibold text-navy-900">
                  {new Date(submittedComplaint.created_at).toLocaleString()}
                </dd>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 sm:col-span-2">
                <dt className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Location Details & Evidence
                </dt>
                <dd className="mt-1 text-xs text-slate-700">
                  {submittedComplaint.location.block_name} &bull;{" "}
                  {submittedComplaint.location.floor_label} &bull; Room{" "}
                  {submittedComplaint.location.room_number} &bull;{" "}
                  {submittedComplaint.attachment_count} evidence photo(s) uploaded
                </dd>
              </div>
            </dl>

            <div className="mt-6 flex flex-col gap-3 border-t border-slate-200 pt-6 sm:flex-row sm:flex-wrap sm:items-center">
              <Link
                href={`/student/complaints/${encodeURIComponent(submittedComplaint.complaint_reference)}`}
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800"
              >
                Track Complaint
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                href="/student/complaints"
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-navy-900 hover:bg-slate-50"
              >
                <ClipboardList className="h-4 w-4 text-blue-700" aria-hidden="true" />
                View My Complaints
              </Link>
              <Link
                href="/student"
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-navy-900 hover:bg-slate-50"
              >
                Return to Dashboard
              </Link>
              <button
                type="button"
                onClick={handleResetForAnotherIssue}
                className="inline-flex h-10 items-center justify-center rounded-lg px-3 text-xs font-semibold text-blue-700 hover:bg-blue-50 sm:ml-auto"
              >
                Submit Another Issue at This Location
              </button>
            </div>
          </section>
        )}

        {lookup.status === "ready" && lookup.facility && !submittedComplaint && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-4">
                <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Location Verified
                </div>
                <span className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 font-mono text-xs font-bold text-navy-900">
                  {lookup.facility.facility_code}
                </span>
              </div>

              <div className="mt-5 flex items-start gap-3">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
                  <FacilityTypeIcon
                    facilityType={lookup.facility.facility_type}
                    className="h-6 w-6"
                  />
                </div>
                <div>
                  <h1 className="text-lg font-bold text-navy-900 sm:text-xl">
                    {lookup.facility.facility_name}
                  </h1>
                  <p className="mt-0.5 text-sm font-medium text-blue-700">
                    {lookup.facility.facility_type}
                    {lookup.facility.department ? ` • ${lookup.facility.department}` : ""}
                  </p>
                </div>
              </div>

              <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3 lg:grid-cols-1">
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <Building2 className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                    Building / Block
                  </span>
                  <p className="mt-1 text-sm font-bold text-navy-900">
                    {lookup.facility.block_name}
                  </p>
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <Layers className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                    Floor
                  </span>
                  <p className="mt-1 text-sm font-bold text-navy-900">
                    {lookup.facility.floor_label}
                  </p>
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <MapPin className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                    Room Number
                  </span>
                  <p className="mt-1 font-mono text-sm font-bold text-navy-900">
                    {lookup.facility.room_number}
                  </p>
                </div>
              </div>

              {lookup.facility.description && (
                <div className="mt-4 rounded-lg border border-slate-200 bg-white p-3.5 text-xs leading-relaxed text-slate-600">
                  <strong className="text-navy-900">Facility Notes:</strong>{" "}
                  {lookup.facility.description}
                </div>
              )}

              <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
                <span>
                  Location fields are locked from the server-side Campus360 AI registry and preserved with your ticket.
                </span>
              </div>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-7">
              <div className="border-b border-slate-200 pb-4">
                <div className="flex items-center gap-2">
                  <ClipboardList className="h-5 w-5 text-blue-700" aria-hidden="true" />
                  <h2 className="text-base font-bold text-navy-900 sm:text-lg">
                    Register Facility Complaint
                  </h2>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  Select a category manually, describe the issue clearly, and attach optional photo evidence.
                </p>
              </div>

              <div
                role="note"
                className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950"
              >
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
                <span>
                  <strong>Important Notice:</strong> Campus360 AI is not a substitute
                  for immediate emergency assistance. For active fires, medical
                  emergencies, or urgent personal safety threats, contact campus
                  security or emergency services immediately.
                </span>
              </div>

              <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label
                      htmlFor="complaint-category"
                      className="block text-xs font-semibold text-navy-900"
                    >
                      Complaint Category <span className="text-red-600">*</span>
                    </label>
                    <button
                      type="button"
                      onClick={() => void handleSuggestCategory()}
                      disabled={suggestingAi || submitting}
                      className="inline-flex h-7 items-center gap-1.5 rounded-md border border-blue-200 bg-blue-50 px-2.5 text-[11px] font-semibold text-blue-800 hover:bg-blue-100 disabled:opacity-60"
                    >
                      {suggestingAi ? (
                        <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
                      ) : (
                        <Sparkles className="h-3 w-3" aria-hidden="true" />
                      )}
                      {suggestingAi ? "Suggesting..." : "Suggest Category (Local AI)"}
                    </button>
                  </div>
                  <select
                    id="complaint-category"
                    required
                    value={category}
                    onChange={(e) => setCategory(e.target.value as ComplaintCategory)}
                    className="mt-1.5 h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 focus:border-blue-600 focus:outline-none"
                  >
                    <option value="">Select issue category...</option>
                    {COMPLAINT_CATEGORIES.map((item) => (
                      <option key={item} value={item}>
                        {item}
                      </option>
                    ))}
                  </select>

                  {aiSuggestError && (
                    <p role="alert" className="mt-1.5 text-[11px] font-medium text-amber-800">
                      {aiSuggestError}
                    </p>
                  )}

                  {aiSuggestion && (
                    <div className="mt-2 rounded-lg border border-blue-200 bg-blue-50/70 p-3 text-xs text-navy-900">
                      {aiSuggestion.safety_warning && (
                        <div className="mb-2 flex items-start gap-2 rounded border border-red-200 bg-red-50 px-2.5 py-2 text-[11px] font-semibold text-red-900">
                          <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-700" aria-hidden="true" />
                          <span>{aiSuggestion.safety_warning}</span>
                        </div>
                      )}
                      {aiSuggestion.available && aiSuggestion.predicted_category ? (
                        <div className="space-y-1.5">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span>
                              Advisory suggestion:{" "}
                              <strong>{aiSuggestion.predicted_category}</strong>
                              {aiSuggestion.confidence !== null
                                ? ` (${Math.round(aiSuggestion.confidence * 100)}% confidence)`
                                : ""}
                            </span>
                            {COMPLAINT_CATEGORIES.includes(
                              aiSuggestion.predicted_category as ComplaintCategory
                            ) && (
                              <button
                                type="button"
                                onClick={() =>
                                  setCategory(
                                    aiSuggestion.predicted_category as ComplaintCategory
                                  )
                                }
                                className="rounded bg-blue-700 px-2 py-0.5 text-[11px] font-semibold text-white hover:bg-blue-800"
                              >
                                Use Suggestion
                              </button>
                            )}
                          </div>
                          {aiSuggestion.alternatives.length > 0 && (
                            <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-600">
                              <span>Alternatives:</span>
                              {aiSuggestion.alternatives.map((alt) => (
                                <button
                                  key={alt.category}
                                  type="button"
                                  onClick={() => {
                                    if (
                                      COMPLAINT_CATEGORIES.includes(
                                        alt.category as ComplaintCategory
                                      )
                                    ) {
                                      setCategory(alt.category as ComplaintCategory);
                                    }
                                  }}
                                  className="rounded border border-slate-300 bg-white px-2 py-0.5 text-[10px] font-medium text-navy-900 hover:bg-slate-50"
                                >
                                  {alt.category} ({Math.round(alt.confidence * 100)}%)
                                </button>
                              ))}
                            </div>
                          )}
                          {aiSuggestion.is_low_confidence &&
                            aiSuggestion.manual_review_message && (
                              <p className="text-[11px] font-medium text-amber-900">
                                {aiSuggestion.manual_review_message} You may choose any category manually.
                              </p>
                            )}
                        </div>
                      ) : (
                        <p className="text-[11px] text-slate-700">{aiSuggestion.message}</p>
                      )}
                    </div>
                  )}
                </div>

                <div>
                  <div className="flex items-center justify-between">
                    <label
                      htmlFor="complaint-title"
                      className="block text-xs font-semibold text-navy-900"
                    >
                      Complaint Title <span className="text-red-600">*</span>
                    </label>
                    <span className="text-[11px] text-slate-500">
                      {title.trim().length}/120
                    </span>
                  </div>
                  <input
                    id="complaint-title"
                    type="text"
                    required
                    minLength={5}
                    maxLength={120}
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. Ceiling projector power outlet sparks when switched on"
                    className="mt-1.5 h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-navy-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none"
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between">
                    <label
                      htmlFor="complaint-description"
                      className="block text-xs font-semibold text-navy-900"
                    >
                      Detailed Issue Description <span className="text-red-600">*</span>
                    </label>
                    <span className="text-[11px] text-slate-500">
                      {description.trim().length}/2000
                    </span>
                  </div>
                  <textarea
                    id="complaint-description"
                    required
                    rows={4}
                    minLength={10}
                    maxLength={2000}
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="Describe the issue, exact spot inside the room, and whether it affects safety or ongoing classes..."
                    className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-navy-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none"
                  />
                </div>

                <PhotoEvidencePicker
                  inputId="complaint-evidence-input"
                  title="Photo Evidence (Optional)"
                  subtitle={`Up to ${MAX_EVIDENCE_IMAGES} photos • Max 5 MB each • JPEG, PNG, or WebP`}
                  photos={photos}
                  maxPhotos={MAX_EVIDENCE_IMAGES}
                  maxBytes={MAX_EVIDENCE_BYTES}
                  disabled={submitting}
                  error={photoError}
                  onAddPhotos={(nextItems) => setPhotos((prev) => [...prev, ...nextItems])}
                  onRemovePhoto={removePhoto}
                  onErrorChange={setPhotoError}
                />

                {formError && (
                  <div
                    role="alert"
                    className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-900"
                  >
                    <AlertCircle className="h-4 w-4 shrink-0 text-red-700" />
                    <span>{formError}</span>
                  </div>
                )}

                <div className="flex flex-col gap-2.5 pt-2 sm:flex-row sm:items-center sm:justify-end">
                  <Link
                    href="/student"
                    className="inline-flex h-10 items-center justify-center rounded-lg border border-slate-300 bg-white px-4 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                  >
                    Cancel
                  </Link>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-blue-700 px-5 text-xs font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {submitting ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                        Submitting Complaint...
                      </>
                    ) : (
                      <>
                        <Send className="h-4 w-4" aria-hidden="true" />
                        Submit Complaint
                      </>
                    )}
                  </button>
                </div>
              </form>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
