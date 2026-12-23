"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Database,
  RefreshCw,
  Server,
  ShieldCheck,
} from "lucide-react";

import { ApiClientError } from "@/lib/api/client";
import { fetchBackendHealth } from "@/lib/api/health";
import { APP_CONFIG } from "@/lib/config";
import type { HealthResponse } from "@/types/health";

type LoadState = "loading" | "connected" | "error";

interface HealthSnapshot {
  state: LoadState;
  health: HealthResponse | null;
  errorMessage: string;
  lastChecked: string;
}

async function fetchHealthOutcome(): Promise<HealthSnapshot> {
  try {
    const data = await fetchBackendHealth();
    return {
      state: "connected",
      health: data,
      errorMessage: "",
      lastChecked: new Date().toLocaleTimeString(),
    };
  } catch (err) {
    const msg =
      err instanceof ApiClientError
        ? err.message
        : "Unable to connect to the FastAPI backend.";
    return {
      state: "error",
      health: null,
      errorMessage: msg,
      lastChecked: new Date().toLocaleTimeString(),
    };
  }
}

export function BackendStatusCard() {
  const [snapshot, setSnapshot] = useState<HealthSnapshot>({
    state: "loading",
    health: null,
    errorMessage: "",
    lastChecked: "",
  });

  useEffect(() => {
    let active = true;
    void fetchHealthOutcome().then((outcome) => {
      if (active) {
        setSnapshot(outcome);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const handleRefresh = async () => {
    setSnapshot((prev) => ({ ...prev, state: "loading", errorMessage: "" }));
    const outcome = await fetchHealthOutcome();
    setSnapshot(outcome);
  };

  const { state, health, errorMessage, lastChecked } = snapshot;

  return (
    <section
      id="system-status"
      className="border-t border-slate-200 bg-slate-50 py-14 sm:py-16"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
          <div className="flex flex-col gap-4 border-b border-slate-200 pb-6 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-blue-700">
                <Activity className="h-4 w-4" aria-hidden="true" />
                Live Frontend–Backend Connectivity
              </div>
              <h2 className="mt-1 text-xl font-bold text-navy-900 sm:text-2xl">
                System Health Diagnostics
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Real-time verification against{" "}
                <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-navy-900">
                  {APP_CONFIG.apiBaseUrl ? `${APP_CONFIG.apiBaseUrl}/api/v1/health` : "/api/v1/health (proxied to FastAPI)"}
                </code>
              </p>
            </div>

            <div className="flex items-center gap-3">
              {state === "connected" && health && (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  API Healthy
                </span>
              )}
              {state === "error" && (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
                  <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                  Backend Offline
                </span>
              )}
              {state === "loading" && (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-800">
                  Checking API...
                </span>
              )}

              <button
                type="button"
                onClick={() => void handleRefresh()}
                disabled={state === "loading"}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 transition-colors hover:bg-slate-50 disabled:opacity-60"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${state === "loading" ? "animate-spin" : ""}`}
                  aria-hidden="true"
                />
                Re-check
              </button>
            </div>
          </div>

          {state === "connected" && health ? (
            <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-3">
              <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-4">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <Server className="h-4 w-4 text-blue-700" aria-hidden="true" />
                  FastAPI Service
                </div>
                <p className="mt-2 text-base font-bold text-navy-900">{health.service}</p>
                <p className="mt-1 text-xs text-slate-600">
                  Phase: <span className="font-medium text-slate-800">{health.phase}</span>
                </p>
                <p className="mt-0.5 text-xs text-slate-600">
                  Environment:{" "}
                  <span className="font-mono font-medium text-slate-800">
                    {health.environment}
                  </span>{" "}
                  (v{health.version})
                </p>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-4">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <Database className="h-4 w-4 text-blue-700" aria-hidden="true" />
                  SQLAlchemy Persistence
                </div>
                <p className="mt-2 text-base font-bold text-navy-900">
                  {health.database.status === "connected" ? "Connected" : "Error"}
                </p>
                <p className="mt-1 text-xs text-slate-600">
                  Dialect:{" "}
                  <span className="font-mono font-medium uppercase text-slate-800">
                    {health.database.dialect}
                  </span>
                </p>
                <p className="mt-0.5 text-xs text-slate-600">
                  Initialized Schema Tables:{" "}
                  <span className="font-mono font-semibold text-navy-900">
                    {health.database.tables_count}
                  </span>
                </p>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-4">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <ShieldCheck className="h-4 w-4 text-blue-700" aria-hidden="true" />
                  Security Posture
                </div>
                <p className="mt-2 text-base font-bold text-navy-900">
                  Auth Mode:{" "}
                  <span className="uppercase text-blue-700">
                    {health.security.auth_mode}
                  </span>
                </p>
                <p className="mt-1 text-xs text-slate-600">
                  Supported Roles:{" "}
                  <span className="font-medium text-slate-800">
                    {health.security.supported_roles.join(", ")}
                  </span>
                </p>
                <p className="mt-0.5 text-xs text-slate-600">
                  Roll-Only Login:{" "}
                  <span className="font-semibold text-slate-800">
                    {health.security.roll_number_only_login_allowed ? "Allowed" : "Disabled"}
                  </span>{" "}
                  • Mobile QR Base:{" "}
                  <span className="font-semibold text-slate-800">
                    {health.security.qr_base_url_mobile_ready ? "Configured" : "Needs LAN IP"}
                  </span>
                </p>
              </div>
            </div>
          ) : state === "error" ? (
            <div className="mt-6 rounded-lg border border-amber-200 bg-amber-50/70 p-4 text-sm text-amber-950">
              <p className="font-semibold">FastAPI backend did not respond cleanly.</p>
              <p className="mt-1 text-xs text-amber-900">{errorMessage}</p>
              <p className="mt-2 text-xs text-amber-800">
                Start the backend in PowerShell from{" "}
                <code className="rounded bg-amber-100 px-1 py-0.5 font-mono">backend/</code>:{" "}
                <code className="rounded bg-amber-100 px-1.5 py-0.5 font-mono">
                  .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
                </code>
              </p>
            </div>
          ) : (
            <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-3">
              {[1, 2, 3].map((slot) => (
                <div
                  key={slot}
                  className="h-28 rounded-lg border border-slate-200 bg-slate-100/70 p-4"
                />
              ))}
            </div>
          )}

          {lastChecked && (
            <p className="mt-4 text-right text-xs text-slate-500">
              Last diagnostic check: {lastChecked}
            </p>
          )}
        </div>
      </div>
    </section>
  );
}
