"use client";

import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  Bell,
  BookOpen,
  Building2,
  Camera,
  CheckCircle2,
  ClipboardList,
  FolderOpen,
  GraduationCap,
  Loader2,
  LogOut,
  Mail,
  QrCode,
  Smartphone,
  UserCheck,
  X,
} from "lucide-react";

import { useProtectedSession } from "@/components/auth/useProtectedSession";
import { ComplaintStatusBadge } from "@/components/complaints/ComplaintStatusBadge";
import { CampusBrandMark } from "@/components/shared/CampusBrandMark";
import { NotificationBell } from "@/components/shared/NotificationBell";
import { logoutSession } from "@/lib/api/auth";
import { ApiClientError } from "@/lib/api/client";
import { decodeStudentQrPhoto, fetchStudentOverview } from "@/lib/api/student";
import type { StudentDashboardResponse } from "@/types/auth";

interface BarcodeDetectorResult {
  rawValue?: string;
}

interface BarcodeDetectorLike {
  detect(source: ImageBitmapSource): Promise<BarcodeDetectorResult[]>;
}

interface BarcodeDetectorConstructor {
  new (options?: { formats?: string[] }): BarcodeDetectorLike;
}

function extractFacilityCodeFromQrValue(rawValue: string): string | null {
  const trimmed = rawValue.trim();
  if (!trimmed) return null;

  try {
    const parsed = new URL(trimmed);
    const match = /\/report\/([A-Za-z0-9_-]+)/i.exec(parsed.pathname);
    if (match?.[1]) {
      return match[1].toUpperCase();
    }
  } catch {
    const directMatch = /^([A-Z0-9][A-Z0-9_-]{2,62}[A-Z0-9])$/i.exec(trimmed);
    if (directMatch?.[1]) {
      return directMatch[1].toUpperCase();
    }
  }
  return null;
}

async function prepareQrUploadFile(file: File): Promise<File> {
  if (typeof document === "undefined" || typeof createImageBitmap !== "function") {
    return file;
  }
  try {
    const bitmap = await createImageBitmap(file);
    const maxDim = 1600;
    const largest = Math.max(bitmap.width, bitmap.height);
    if (largest <= maxDim && file.size <= 2 * 1024 * 1024) {
      bitmap.close();
      return file;
    }
    const scale = largest > maxDim ? maxDim / largest : 1;
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      bitmap.close();
      return file;
    }
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    const blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob(resolve, "image/jpeg", 0.92)
    );
    if (!blob) return file;
    return new File([blob], "campus360-qr-scan.jpg", { type: "image/jpeg" });
  } catch {
    return file;
  }
}

export function StudentDashboardClient() {
  const router = useRouter();
  const { ready, session } = useProtectedSession("student");
  const [overview, setOverview] = useState<StudentDashboardResponse | null>(null);
  const [loadError, setLoadError] = useState("");
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const [manualCode, setManualCode] = useState("");
  const [scanError, setScanError] = useState("");
  const [scannerOpen, setScannerOpen] = useState(false);
  const [liveCameraReady, setLiveCameraReady] = useState(false);
  const [isDecodingQrPhoto, setIsDecodingQrPhoto] = useState(false);
  const [scannerStatus, setScannerStatus] = useState("");
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const qrCameraInputRef = useRef<HTMLInputElement | null>(null);
  const qrGalleryInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!ready) return;
    let active = true;
    fetchStudentOverview()
      .then((data) => {
        if (active) {
          setOverview(data);
          setLoadError("");
        }
      })
      .catch((err) => {
        if (active) {
          setLoadError(
            err instanceof Error ? err.message : "Unable to load student profile."
          );
        }
      });
    return () => {
      active = false;
    };
  }, [ready]);

  useEffect(() => {
    if (!scannerOpen) return;

    let cancelled = false;
    let stream: MediaStream | null = null;
    let intervalId: ReturnType<typeof setInterval> | null = null;

    const DetectorCtor = (
      window as unknown as { BarcodeDetector?: BarcodeDetectorConstructor }
    ).BarcodeDetector;

    if (
      typeof window === "undefined" ||
      !window.isSecureContext ||
      typeof navigator === "undefined" ||
      !navigator.mediaDevices?.getUserMedia ||
      !DetectorCtor
    ) {
      Promise.resolve().then(() => {
        if (!cancelled) {
          setLiveCameraReady(false);
          setScannerStatus(
            "Live video QR scanning is disabled by browsers on non-HTTPS Wi-Fi URLs. Tap Take QR Photo below to open your phone camera right now, or use your phone's native Camera app."
          );
        }
      });
      return () => {
        cancelled = true;
      };
    }

    const detector = new DetectorCtor({ formats: ["qr_code"] });

    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: { ideal: "environment" } } })
      .then((mediaStream) => {
        if (cancelled) {
          mediaStream.getTracks().forEach((t) => t.stop());
          return;
        }
        stream = mediaStream;
        if (videoRef.current) {
          videoRef.current.srcObject = mediaStream;
          void videoRef.current.play();
        }
        setLiveCameraReady(true);
        setScannerStatus("Point camera at a Campus360 AI facility QR label...");

        intervalId = setInterval(async () => {
          if (!videoRef.current || videoRef.current.readyState < 2) return;
          try {
            const results = await detector.detect(videoRef.current);
            for (const item of results) {
              if (item.rawValue) {
                const code = extractFacilityCodeFromQrValue(item.rawValue);
                if (code) {
                  setScannerOpen(false);
                  router.push(`/report/${encodeURIComponent(code)}`);
                  return;
                }
              }
            }
          } catch {
            // Ignore transient frame decode failures.
          }
        }, 450);
      })
      .catch(() => {
        if (!cancelled) {
          setLiveCameraReady(false);
          setScannerStatus(
            "Live camera preview was blocked or unavailable. Tap Take QR Photo below to capture a QR photo with your camera, or enter the printed facility code."
          );
        }
      });

    return () => {
      cancelled = true;
      setLiveCameraReady(false);
      if (intervalId) clearInterval(intervalId);
      if (stream) {
        stream.getTracks().forEach((t) => t.stop());
      }
    };
  }, [scannerOpen, router]);

  async function handleQrPhotoChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    setScanError("");
    setScannerStatus("Decoding facility QR code...");
    setIsDecodingQrPhoto(true);
    try {
      const prepared = await prepareQrUploadFile(file);
      const facility = await decodeStudentQrPhoto(prepared);
      setScannerOpen(false);
      router.push(`/report/${encodeURIComponent(facility.facility_code)}`);
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.message
          : "Unable to read a Campus360 AI QR code from that image.";
      setScanError(msg);
      setScannerStatus(msg);
    } finally {
      setIsDecodingQrPhoto(false);
    }
  }

  async function handleLogout() {
    setIsLoggingOut(true);
    try {
      await logoutSession();
    } finally {
      router.replace("/login/student");
      router.refresh();
    }
  }

  function handleFacilityCodeLookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setScanError("");
    const cleaned = manualCode.trim().toUpperCase();
    if (!/^[A-Z0-9][A-Z0-9_-]{2,62}[A-Z0-9]$/.test(cleaned)) {
      setScanError("Enter a valid facility code (e.g. FAC-A101K9M2).");
      return;
    }
    router.push(`/report/${encodeURIComponent(cleaned)}`);
  }

  if (!ready || !session?.student) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-6 py-4 text-sm font-medium text-navy-900 shadow-xs">
          <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
          Verifying student session...
        </div>
      </div>
    );
  }

  const student = overview?.student ?? session.student;
  const openCount =
    (overview?.stats?.pending_complaints ?? 0) +
    (overview?.stats?.in_progress_complaints ?? 0);
  const unreadNotifs = overview?.unread_notifications_count ?? 0;
  const recentComplaints = overview?.recent_complaints ?? [];

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center">
            <CampusBrandMark size="sm" subtitle="Annamacharya Univ • Student" />
          </Link>

          <div className="flex items-center gap-2.5">
            <NotificationBell role="student" />
            <Link
              href="/student/help"
              className="hidden h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 sm:inline-flex"
            >
              <BookOpen className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
              Help &amp; QR Guide
            </Link>
            <Link
              href="/student/complaints"
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 text-xs font-semibold text-blue-800 hover:bg-blue-100"
            >
              <ClipboardList className="h-3.5 w-3.5" aria-hidden="true" />
              My Complaints
            </Link>
            <span className="hidden rounded-full border border-slate-200 bg-slate-100 px-3 py-1 font-mono text-xs font-semibold text-navy-900 sm:inline-flex">
              {student.roll_number}
            </span>
            <button
              type="button"
              onClick={() => void handleLogout()}
              disabled={isLoggingOut}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-navy-900 transition-colors hover:bg-slate-50 disabled:opacity-60"
            >
              {isLoggingOut ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <LogOut className="h-3.5 w-3.5 text-slate-600" aria-hidden="true" />
              )}
              Logout
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        <div className="rounded-xl border border-navy-800 bg-navy-900 p-6 text-white shadow-xs sm:p-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full border border-navy-700 bg-navy-800 px-3 py-1 text-xs font-semibold text-blue-200">
                <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Verified Student Session ({session.auth_mode.toUpperCase()} Mode)
              </div>
              <h1 className="mt-3 text-2xl font-bold tracking-tight sm:text-3xl">
                Welcome, {student.full_name}
              </h1>
              <p className="mt-1.5 text-sm text-slate-300">
                Roll Number{" "}
                <span className="font-mono font-semibold text-white">
                  {student.roll_number}
                </span>{" "}
                • {student.department} • Year {student.academic_year} (Section{" "}
                {student.section})
              </p>
            </div>

            <div className="inline-flex items-center gap-2 self-start rounded-lg border border-emerald-400/30 bg-emerald-500/15 px-3.5 py-2 text-xs font-semibold text-emerald-200">
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              Account Active
            </div>
          </div>
        </div>

        {loadError && (
          <div
            role="alert"
            className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
          >
            {loadError}
          </div>
        )}

        <section aria-label="My complaint statistics" className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Total Complaints
            </p>
            <p className="mt-1.5 font-mono text-2xl font-bold text-navy-900">
              {overview?.stats?.total_complaints ?? 0}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Open Complaints
            </p>
            <p className="mt-1.5 font-mono text-2xl font-bold text-blue-700">
              {openCount}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Resolved / Closed
            </p>
            <p className="mt-1.5 font-mono text-2xl font-bold text-emerald-700">
              {overview?.stats?.resolved_complaints ?? 0}
            </p>
          </div>
          <Link
            href="/student/notifications"
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs transition-colors hover:border-blue-300"
          >
            <p className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <span>Unread Notifications</span>
              <Bell className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
            </p>
            <p className="mt-1.5 font-mono text-2xl font-bold text-amber-700">
              {unreadNotifs}
            </p>
          </Link>
        </section>

        <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-12">
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-5">
            <div className="flex items-center justify-between border-b border-slate-200 pb-4">
              <h2 className="text-base font-bold text-navy-900">
                Student Profile
              </h2>
              {student.is_demo_record && (
                <span className="rounded bg-blue-50 px-2 py-0.5 text-[11px] font-semibold text-blue-800">
                  Synthetic Demo Record
                </span>
              )}
            </div>

            <dl className="mt-5 space-y-4 text-sm">
              <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
                <dt className="text-slate-500">Full Name</dt>
                <dd className="font-semibold text-navy-900">{student.full_name}</dd>
              </div>
              <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
                <dt className="text-slate-500">Roll Number</dt>
                <dd className="font-mono font-semibold text-navy-900">
                  {student.roll_number}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
                <dt className="flex items-center gap-1.5 text-slate-500">
                  <Building2 className="h-4 w-4 text-blue-700" aria-hidden="true" />
                  Department
                </dt>
                <dd className="font-semibold text-navy-900">{student.department}</dd>
              </div>
              <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
                <dt className="flex items-center gap-1.5 text-slate-500">
                  <GraduationCap className="h-4 w-4 text-blue-700" aria-hidden="true" />
                  Academic Year & Section
                </dt>
                <dd className="font-semibold text-navy-900">
                  Year {student.academic_year} • Section {student.section}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-4">
                <dt className="flex items-center gap-1.5 text-slate-500">
                  <Mail className="h-4 w-4 text-blue-700" aria-hidden="true" />
                  College Email
                </dt>
                <dd className="text-right font-medium text-slate-700">
                  {student.institutional_email || "Not provided"}
                </dd>
              </div>
            </dl>
          </section>

          <section className="space-y-5 lg:col-span-7">
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                    <QrCode className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <div>
                    <h2 className="text-base font-bold text-navy-900">
                      Scan Campus Location
                    </h2>
                    <p className="text-xs text-slate-500">
                      Identify a classroom, lab, or facility via QR code
                    </p>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  QR Workflow Ready
                </span>
              </div>

              <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-blue-200 bg-blue-50/70 p-3.5 text-xs leading-relaxed text-blue-950">
                <Smartphone
                  className="mt-0.5 h-4 w-4 shrink-0 text-blue-700"
                  aria-hidden="true"
                />
                <div>
                  <strong>Primary Scanning Method:</strong> Use your smartphone&apos;s
                  native camera app to scan any printed Campus360 AI facility QR label
                  and open the location page directly—no extra app required.
                </div>
              </div>

              <form
                onSubmit={handleFacilityCodeLookup}
                className="mt-4 flex flex-col gap-2.5 sm:flex-row"
                noValidate
              >
                <div className="flex-1">
                  <label htmlFor="manual-facility-code" className="sr-only">
                    Facility code printed below QR
                  </label>
                  <input
                    id="manual-facility-code"
                    type="text"
                    value={manualCode}
                    onChange={(e) => setManualCode(e.target.value)}
                    placeholder="Or enter printed Facility Code (e.g. FAC-A101K9M2)"
                    className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 font-mono text-sm text-navy-900 uppercase placeholder:font-sans placeholder:normal-case placeholder:text-slate-400 focus:border-blue-600 focus:outline-none"
                  />
                </div>
                <button
                  type="submit"
                  className="inline-flex h-10 items-center justify-center gap-1.5 rounded-lg bg-blue-700 px-4 text-xs font-semibold text-white hover:bg-blue-800"
                >
                  Open Location
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setScanError("");
                    setScannerStatus("");
                    setLiveCameraReady(false);
                    setScannerOpen((prev) => !prev);
                  }}
                  className="inline-flex h-10 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                >
                  <Camera className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                  {scannerOpen ? "Close Camera" : "Browser Camera"}
                </button>
              </form>

              <input
                ref={qrCameraInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                capture="environment"
                className="sr-only"
                onChange={(e) => void handleQrPhotoChange(e)}
                disabled={isDecodingQrPhoto}
              />
              <input
                ref={qrGalleryInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="sr-only"
                onChange={(e) => void handleQrPhotoChange(e)}
                disabled={isDecodingQrPhoto}
              />

              {scanError && (
                <div
                  role="alert"
                  className="mt-3 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900"
                >
                  <AlertCircle className="h-4 w-4 shrink-0 text-red-700" />
                  <span>{scanError}</span>
                </div>
              )}

              {scannerOpen && (
                <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <div className="flex items-center justify-between pb-2">
                    <span className="text-xs font-semibold text-navy-900">
                      QR Code Camera Scanner
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setScannerOpen(false);
                        setLiveCameraReady(false);
                      }}
                      aria-label="Close scanner"
                      className="rounded p-1 text-slate-500 hover:bg-slate-200"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                  <video
                    ref={videoRef}
                    muted
                    playsInline
                    className={
                      liveCameraReady
                        ? "mb-3 max-h-56 w-full rounded-lg bg-navy-950 object-cover"
                        : "hidden"
                    }
                  />
                  {scannerStatus && (
                    <p className="text-xs leading-relaxed text-slate-700">
                      {scannerStatus}
                    </p>
                  )}
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={isDecodingQrPhoto}
                      onClick={() => qrCameraInputRef.current?.click()}
                      className="inline-flex h-10 items-center justify-center gap-1.5 rounded-lg bg-blue-700 px-3.5 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
                    >
                      {isDecodingQrPhoto ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <Camera className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      {isDecodingQrPhoto ? "Decoding QR..." : "Take QR Photo"}
                    </button>
                    <button
                      type="button"
                      disabled={isDecodingQrPhoto}
                      onClick={() => qrGalleryInputRef.current?.click()}
                      className="inline-flex h-10 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-60"
                    >
                      <FolderOpen className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                      Upload QR Image
                    </button>
                  </div>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                    <ClipboardList className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <div>
                    <h2 className="text-base font-bold text-navy-900">
                      My Complaints & Tracking
                    </h2>
                    <p className="text-xs text-slate-500">
                      Track submitted issues, evidence photos, and status logs
                    </p>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Live Tracking
                </span>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <div className="text-xs text-slate-600">
                  <p className="font-semibold text-navy-900">
                    You have {overview?.stats?.total_complaints ?? 0} recorded complaint(s).
                  </p>
                  <p className="mt-0.5">
                    View full submission details, attached photos, resolution updates,
                    confirm completion, or submit post-resolution feedback.
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Link
                    href="/student/help"
                    className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                  >
                    <BookOpen className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                    Help Guide
                  </Link>
                  <Link
                    href="/student/complaints"
                    className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-navy-900 px-4 text-xs font-semibold text-white hover:bg-navy-800"
                  >
                    View My Complaints
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </div>
              </div>

              {recentComplaints.length > 0 && (
                <div className="mt-4 space-y-2">
                  <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Recent Complaints
                  </p>
                  <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
                    {recentComplaints.map((c) => (
                      <li key={c.complaint_reference}>
                        <Link
                          href={`/student/complaints/${encodeURIComponent(c.complaint_reference)}`}
                          className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-xs hover:bg-slate-50"
                        >
                          <div className="min-w-0">
                            <span className="font-mono font-bold text-blue-700">
                              {c.complaint_reference}
                            </span>
                            <span className="ml-2 font-medium text-navy-900">
                              {c.title}
                            </span>
                            <span className="block text-[11px] text-slate-500">
                              {c.location.facility_name} ({c.location.block_name}) &bull; {c.category}
                            </span>
                          </div>
                          <ComplaintStatusBadge status={c.status} label={c.status_label} />
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
