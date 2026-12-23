"use client";

import { useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Eye,
  EyeOff,
  Info,
  KeyRound,
  Loader2,
  QrCode,
  ShieldAlert,
  UserCheck,
} from "lucide-react";

import { ApiClientError } from "@/lib/api/client";
import { loginStudent } from "@/lib/api/auth";
import { sanitizeRedirectPath } from "@/lib/auth/redirect";
import { APP_CONFIG } from "@/lib/config";

type AuthModeView = "demo" | "production";

export function StudentLoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [authMode, setAuthMode] = useState<AuthModeView>(APP_CONFIG.authMode);
  const [step, setStep] = useState<1 | 2>(1);
  const [rollNumber, setRollNumber] = useState("");
  const [pin, setPin] = useState("");
  const [showPin, setShowPin] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const safeNext = sanitizeRedirectPath(
    searchParams.get("next"),
    "/student",
    ["/student", "/report/"]
  );
  const isReportRedirect = safeNext.startsWith("/report/");

  function handleContinueStep(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");

    const normalizedRoll = rollNumber.trim().toUpperCase();
    if (!/^[A-Z0-9][A-Z0-9-]{2,30}[A-Z0-9]$/.test(normalizedRoll)) {
      setFormError(
        "Enter a valid college roll number (4–32 alphanumeric or hyphen characters, e.g. 23AD001)."
      );
      return;
    }

    setRollNumber(normalizedRoll);
    setStep(2);
  }

  async function handleLoginSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");

    if (authMode === "production" && APP_CONFIG.authMode !== "production") {
      setFormError(
        "Production institutional verification is disabled while this environment is configured for Demo mode."
      );
      return;
    }

    const normalizedRoll = rollNumber.trim().toUpperCase();
    const trimmedPin = pin.trim();
    if (trimmedPin.length < 4) {
      setFormError(
        "Personal verification PIN is required (minimum 4 characters). Roll number alone cannot grant access."
      );
      return;
    }

    setIsSubmitting(true);
    try {
      await loginStudent(normalizedRoll, trimmedPin);
      router.replace(safeNext);
      router.refresh();
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.message
          : "Authentication failed. Please try again.";
      setFormError(msg);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div>
      <div className="flex flex-col gap-3 border-b border-slate-200 pb-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Student Sign In</h2>
          <p className="mt-1 text-sm text-slate-600">
            Two-step student verification before accessing your dashboard.
          </p>
        </div>

        <div
          className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-1"
          role="group"
          aria-label="Authentication mode selector"
        >
          <button
            type="button"
            onClick={() => {
              setAuthMode("demo");
              setFormError("");
            }}
            className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
              authMode === "demo"
                ? "bg-white text-navy-900 shadow-xs"
                : "text-slate-600 hover:text-navy-900"
            }`}
          >
            Demo Mode
          </button>
          <button
            type="button"
            onClick={() => {
              setAuthMode("production");
              setFormError("");
            }}
            className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
              authMode === "production"
                ? "bg-white text-navy-900 shadow-xs"
                : "text-slate-600 hover:text-navy-900"
            }`}
          >
            Production Mode
          </button>
        </div>
      </div>

      <div
        className={`mt-5 rounded-lg border p-3.5 text-xs leading-relaxed ${
          authMode === "demo"
            ? "border-blue-200 bg-blue-50 text-blue-950"
            : "border-slate-300 bg-slate-50 text-slate-800"
        }`}
      >
        {authMode === "demo" ? (
          <div className="flex items-start gap-2.5">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
            <div>
              <span className="font-semibold">Demo Authentication Isolated:</span>{" "}
              Verifies synthetic student records with Argon2id-hashed personal PINs.
              Never accesses real college databases and is blocked when{" "}
              <code className="font-mono">APP_ENV=production</code>.
            </div>
          </div>
        ) : (
          <div className="flex items-start gap-2.5">
            <ShieldAlert
              className="mt-0.5 h-4 w-4 shrink-0 text-navy-900"
              aria-hidden="true"
            />
            <div>
              <span className="font-semibold">Production Institutional Auth:</span>{" "}
              Fails closed until an authorized institutional identity provider (SSO/OTP)
              is configured on the server.
            </div>
          </div>
        )}
      </div>

      {isReportRedirect && (
        <div className="mt-4 flex items-center gap-2.5 rounded-lg border border-blue-200 bg-blue-50/70 px-3.5 py-2.5 text-xs text-blue-950">
          <QrCode className="h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
          <span>
            Sign in to continue to facility route{" "}
            <code className="rounded bg-white px-1.5 py-0.5 font-mono font-semibold text-navy-900">
              {safeNext}
            </code>
            .
          </span>
        </div>
      )}

      <div className="mt-5 flex items-center gap-2 text-xs font-semibold text-slate-500">
        <span
          className={`inline-flex h-6 w-6 items-center justify-center rounded-full ${
            step === 1
              ? "bg-blue-700 text-white"
              : "bg-emerald-100 text-emerald-800"
          }`}
        >
          1
        </span>
        <span className={step === 1 ? "text-navy-900" : "text-slate-600"}>
          Roll Number
        </span>
        <span className="mx-1 text-slate-300">/</span>
        <span
          className={`inline-flex h-6 w-6 items-center justify-center rounded-full ${
            step === 2
              ? "bg-blue-700 text-white"
              : "bg-slate-200 text-slate-600"
          }`}
        >
          2
        </span>
        <span className={step === 2 ? "text-navy-900" : "text-slate-500"}>
          PIN Verification
        </span>
      </div>

      {step === 1 ? (
        <form onSubmit={handleContinueStep} className="mt-5 space-y-5" noValidate>
          <div>
            <label
              htmlFor="student-roll-number"
              className="block text-sm font-semibold text-navy-900"
            >
              College Roll Number
            </label>
            <div className="relative mt-1.5">
              <UserCheck
                className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="student-roll-number"
                name="roll_number"
                type="text"
                autoComplete="username"
                placeholder="e.g. 23AD001"
                value={rollNumber}
                onChange={(e) => setRollNumber(e.target.value)}
                className="h-11 w-full rounded-lg border border-slate-300 bg-white pr-3.5 pl-10 font-mono text-sm text-navy-900 uppercase placeholder:font-sans placeholder:normal-case placeholder:text-slate-400 focus:border-blue-600 focus:ring-2 focus:ring-blue-100 focus:outline-none"
              />
            </div>
            <p className="mt-1.5 text-xs text-slate-500">
              Next step requires your personal verification PIN. Roll number alone never
              grants access.
            </p>
          </div>

          {formError && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-900"
            >
              <AlertCircle
                className="mt-0.5 h-4 w-4 shrink-0 text-red-700"
                aria-hidden="true"
              />
              <span>{formError}</span>
            </div>
          )}

          <button
            type="submit"
            className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-blue-700 px-5 text-sm font-semibold text-white transition-colors hover:bg-blue-800 focus:ring-2 focus:ring-blue-200 focus:outline-none"
          >
            Continue to PIN Verification
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </form>
      ) : (
        <form onSubmit={handleLoginSubmit} className="mt-5 space-y-5" noValidate>
          <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5">
            <div>
              <span className="block text-[11px] font-medium uppercase tracking-wider text-slate-500">
                Normalized Roll Number
              </span>
              <span className="font-mono text-sm font-bold text-navy-900">
                {rollNumber}
              </span>
            </div>
            <button
              type="button"
              onClick={() => {
                setStep(1);
                setPin("");
                setFormError("");
              }}
              className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
            >
              <ArrowLeft className="h-3 w-3" aria-hidden="true" />
              Change
            </button>
          </div>

          <div>
            <label
              htmlFor="student-verification-pin"
              className="block text-sm font-semibold text-navy-900"
            >
              {authMode === "demo"
                ? "Personal Verification PIN"
                : "Institutional Verification Secret"}
            </label>
            <div className="relative mt-1.5">
              <KeyRound
                className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="student-verification-pin"
                name="pin"
                type={showPin ? "text" : "password"}
                autoComplete="current-password"
                autoFocus
                placeholder={
                  authMode === "demo"
                    ? "Enter your personal PIN"
                    : "Institutional OTP / password"
                }
                value={pin}
                onChange={(e) => setPin(e.target.value)}
                className="h-11 w-full rounded-lg border border-slate-300 bg-white pr-11 pl-10 text-sm text-navy-900 placeholder:text-slate-400 focus:border-blue-600 focus:ring-2 focus:ring-blue-100 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPin((prev) => !prev)}
                aria-label={showPin ? "Hide PIN" : "Show PIN"}
                className="absolute top-2.5 right-2.5 rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
              >
                {showPin ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            <p className="mt-1.5 text-xs text-slate-500">
              Verified against Argon2id hash with rate limiting and failed-attempt
              protection.
            </p>
          </div>

          {formError && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-900"
            >
              <AlertCircle
                className="mt-0.5 h-4 w-4 shrink-0 text-red-700"
                aria-hidden="true"
              />
              <span>{formError}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-blue-700 px-5 text-sm font-semibold text-white transition-colors hover:bg-blue-800 focus:ring-2 focus:ring-blue-200 focus:outline-none disabled:opacity-60"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Verifying Identity...
              </>
            ) : (
              "Verify & Sign In"
            )}
          </button>
        </form>
      )}
    </div>
  );
}
