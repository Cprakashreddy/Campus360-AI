"use client";

import { useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  Eye,
  EyeOff,
  Info,
  KeyRound,
  Loader2,
  Mail,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

import { ApiClientError } from "@/lib/api/client";
import { loginManagement } from "@/lib/api/auth";
import { sanitizeRedirectPath } from "@/lib/auth/redirect";
import { APP_CONFIG } from "@/lib/config";

type AuthModeView = "demo" | "production";

export function ManagementLoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [authMode, setAuthMode] = useState<AuthModeView>(APP_CONFIG.authMode);
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const hasEdgeSpaces = password.length > 0 && password !== password.trim();

  const safeNext = sanitizeRedirectPath(
    searchParams.get("next"),
    "/management",
    ["/management"]
  );

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");

    if (authMode === "production" && APP_CONFIG.authMode !== "production") {
      setFormError(
        "Production management SSO is disabled while this environment is configured for Demo mode."
      );
      return;
    }

    const trimmedIdentifier = identifier.trim();
    if (trimmedIdentifier.length < 3) {
      setFormError("Enter your institutional email address or username.");
      return;
    }

    if (password.length < 6) {
      setFormError("Enter your management password (minimum 6 characters).");
      return;
    }

    setIsSubmitting(true);
    try {
      await loginManagement(trimmedIdentifier, password);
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
          <h2 className="text-xl font-bold text-navy-900">Management Sign In</h2>
          <p className="mt-1 text-sm text-slate-600">
            Authorized campus operations and maintenance administrators only.
          </p>
        </div>

        <div
          className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-1"
          role="group"
          aria-label="Management authentication mode selector"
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
              <span className="font-semibold">Demo Management Mode:</span> Uses the
              seeded development management account configured via environment
              variables. Disabled in production.
            </div>
          </div>
        ) : (
          <div className="flex items-start gap-2.5">
            <ShieldAlert
              className="mt-0.5 h-4 w-4 shrink-0 text-navy-900"
              aria-hidden="true"
            />
            <div>
              <span className="font-semibold">Production Management Auth:</span>{" "}
              Fails closed until college SSO / institutional directory credentials are
              configured on the server.
            </div>
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="mt-6 space-y-5" noValidate>
        <div>
          <label
            htmlFor="management-identifier"
            className="block text-sm font-semibold text-navy-900"
          >
            Email or Username
          </label>
          <div className="relative mt-1.5">
            <Mail
              className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-slate-400"
              aria-hidden="true"
            />
            <input
              id="management-identifier"
              name="identifier"
              type="text"
              autoComplete="username"
              placeholder="admin.dev@demo.campus360.edu or campus_admin"
              value={identifier}
              onChange={(e) => setIdentifier(e.target.value)}
              className="h-11 w-full rounded-lg border border-slate-300 bg-white pr-3.5 pl-10 text-sm text-navy-900 placeholder:text-slate-400 focus:border-blue-600 focus:ring-2 focus:ring-blue-100 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="management-password"
            className="block text-sm font-semibold text-navy-900"
          >
            Password
          </label>
          <div className="relative mt-1.5">
            <KeyRound
              className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-slate-400"
              aria-hidden="true"
            />
            <input
              id="management-password"
              name="password"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              placeholder="Enter management password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="h-11 w-full rounded-lg border border-slate-300 bg-white pr-11 pl-10 text-sm text-navy-900 placeholder:text-slate-400 focus:border-blue-600 focus:ring-2 focus:ring-blue-100 focus:outline-none"
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="absolute top-2.5 right-2.5 rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-navy-900"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
          {hasEdgeSpaces && (
            <div
              role="status"
              className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900"
            >
              <span>
                Your password begins or ends with spaces (often added when copying
                and pasting).
              </span>
              <button
                type="button"
                onClick={() => setPassword((prev) => prev.trim())}
                className="font-semibold text-blue-700 underline underline-offset-2 hover:text-blue-900"
              >
                Remove extra spaces
              </button>
            </div>
          )}
          <p className="mt-1.5 text-xs text-slate-500">
            Role permissions and session tokens are verified server-side via HttpOnly
            cookies and CSRF tokens.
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
          className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-navy-900 px-5 text-sm font-semibold text-white transition-colors hover:bg-navy-800 focus:ring-2 focus:ring-blue-200 focus:outline-none disabled:opacity-60"
        >
          {isSubmitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              Signing In...
            </>
          ) : (
            <>
              <ShieldCheck className="h-4 w-4 text-blue-300" aria-hidden="true" />
              Sign In to Management Console
            </>
          )}
        </button>
      </form>
    </div>
  );
}
