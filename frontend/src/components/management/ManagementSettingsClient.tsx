"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  History,
  Loader2,
  Lock,
  Save,
  Settings as SettingsIcon,
  ShieldCheck,
} from "lucide-react";

import { ManagementShell } from "@/components/management/ManagementShell";
import {
  fetchManagementSettings,
  fetchSettingsAuditLogs,
  updateManagementSettings,
} from "@/lib/api/platform";
import type {
  PlatformSettings,
  SettingsAuditLogItem,
} from "@/types/platform";

function SettingsContent() {
  const [data, setData] = useState<PlatformSettings | null>(null);
  const [audits, setAudits] = useState<SettingsAuditLogItem[]>([]);

  const [instName, setInstName] = useState("");
  const [shortCode, setShortCode] = useState("");
  const [logoUrl, setLogoUrl] = useState("");
  const [acadLabel, setAcadLabel] = useState("");
  const [acadStart, setAcadStart] = useState("");
  const [acadEnd, setAcadEnd] = useState("");
  const [inAppEnabled, setInAppEnabled] = useState(true);
  const [emailEnabled, setEmailEnabled] = useState(false);
  const [slaWarnHours, setSlaWarnHours] = useState(2);
  const [aiConfThresh, setAiConfThresh] = useState(0.55);
  const [aiDupThresh, setAiDupThresh] = useState(0.8);
  const [aiFallbackThresh, setAiFallbackThresh] = useState(0.28);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  function hydrateForm(s: PlatformSettings) {
    setData(s);
    setInstName(s.institution_name);
    setShortCode(s.institution_short_code);
    setLogoUrl(s.institution_logo_url || "");
    setAcadLabel(s.academic_period_label);
    setAcadStart(s.academic_period_start || "");
    setAcadEnd(s.academic_period_end || "");
    setInAppEnabled(s.enable_in_app_notifications);
    setEmailEnabled(s.enable_email_notifications);
    setSlaWarnHours(s.sla_warning_hours_before);
    setAiConfThresh(s.ai_confidence_threshold);
    setAiDupThresh(s.ai_duplicate_threshold);
    setAiFallbackThresh(s.ai_fallback_duplicate_threshold);
  }

  useEffect(() => {
    let active = true;
    Promise.all([fetchManagementSettings(), fetchSettingsAuditLogs()])
      .then(([sRes, aRes]) => {
        if (!active) return;
        hydrateForm(sRes);
        setAudits(aRes);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setErrorMsg(
          err instanceof Error ? err.message : "Unable to load management settings."
        );
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setStatusMsg("");
    setErrorMsg("");
    try {
      const updated = await updateManagementSettings({
        institution_name: instName.trim(),
        institution_short_code: shortCode.trim(),
        institution_logo_url: logoUrl.trim() || null,
        academic_period_label: acadLabel.trim(),
        academic_period_start: acadStart || null,
        academic_period_end: acadEnd || null,
        enable_in_app_notifications: inAppEnabled,
        enable_email_notifications: emailEnabled,
        sla_warning_hours_before: Number(slaWarnHours),
        ai_confidence_threshold: Number(aiConfThresh),
        ai_duplicate_threshold: Number(aiDupThresh),
        ai_fallback_duplicate_threshold: Number(aiFallbackThresh),
      });
      hydrateForm(updated);
      const nextAudits = await fetchSettingsAuditLogs();
      setAudits(nextAudits);
      setStatusMsg("Settings updated and recorded in audit log cleanly.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Unable to update settings.");
    } finally {
      setSaving(false);
    }
  }

  if (loading || !data) {
    return (
      <div className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white py-16 text-sm font-medium text-navy-900 shadow-xs">
        <Loader2 className="h-5 w-5 animate-spin text-blue-700" aria-hidden="true" />
        Loading platform settings...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {statusMsg && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-900"
        >
          <CheckCircle2 className="h-4 w-4 text-emerald-700" aria-hidden="true" />
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-900"
        >
          {errorMsg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form
          onSubmit={(e) => void handleSave(e)}
          className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-8"
        >
          <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
            <SettingsIcon className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <h2 className="text-base font-bold text-navy-900">
              Institutional, Academic &amp; AI Configuration
            </h2>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="set-inst" className="block text-xs font-semibold text-navy-900">
                Institution Display Name
              </label>
              <input
                id="set-inst"
                type="text"
                required
                minLength={2}
                maxLength={120}
                value={instName}
                onChange={(e) => setInstName(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-3 text-xs text-navy-900"
              />
            </div>

            <div>
              <label htmlFor="set-code" className="block text-xs font-semibold text-navy-900">
                Institution Short Code
              </label>
              <input
                id="set-code"
                type="text"
                required
                minLength={2}
                maxLength={24}
                value={shortCode}
                onChange={(e) => setShortCode(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-3 font-mono text-xs text-navy-900"
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="set-logo" className="block text-xs font-semibold text-navy-900">
                Optional Institution Logo Path / Safe HTTPS URL
              </label>
              <input
                id="set-logo"
                type="text"
                maxLength={255}
                value={logoUrl}
                onChange={(e) => setLogoUrl(e.target.value)}
                placeholder="/logo-mark.svg"
                className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-3 font-mono text-xs text-navy-900"
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="set-acad" className="block text-xs font-semibold text-navy-900">
                Configurable Academic Period Label
              </label>
              <input
                id="set-acad"
                type="text"
                required
                minLength={3}
                maxLength={80}
                value={acadLabel}
                onChange={(e) => setAcadLabel(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-3 text-xs text-navy-900"
              />
            </div>

            <div>
              <label htmlFor="set-start" className="block text-xs font-semibold text-navy-900">
                Academic Period Start Date
              </label>
              <input
                id="set-start"
                type="date"
                value={acadStart}
                onChange={(e) => setAcadStart(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-3 text-xs text-navy-900"
              />
            </div>

            <div>
              <label htmlFor="set-end" className="block text-xs font-semibold text-navy-900">
                Academic Period End Date
              </label>
              <input
                id="set-end"
                type="date"
                value={acadEnd}
                onChange={(e) => setAcadEnd(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-3 text-xs text-navy-900"
              />
            </div>
          </div>

          <div className="border-t border-slate-200 pt-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Notification Preferences &amp; SLA Warning Window
            </h3>
            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
              <label className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs font-semibold text-navy-900">
                <input
                  type="checkbox"
                  checked={inAppEnabled}
                  onChange={(e) => setInAppEnabled(e.target.checked)}
                />
                Enable In-App Notifications
              </label>
              <label className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs font-semibold text-navy-900">
                <input
                  type="checkbox"
                  checked={emailEnabled}
                  onChange={(e) => setEmailEnabled(e.target.checked)}
                />
                Queue Optional Email Outbox
              </label>
              <div>
                <label htmlFor="set-warn-h" className="block text-[11px] font-semibold text-navy-900">
                  SLA Approaching Warning (Hours)
                </label>
                <input
                  id="set-warn-h"
                  type="number"
                  min={1}
                  max={72}
                  value={slaWarnHours}
                  onChange={(e) => setSlaWarnHours(Number(e.target.value))}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-2.5 text-xs text-navy-900"
                />
              </div>
            </div>
          </div>

          <div className="border-t border-slate-200 pt-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              AI Advisory Thresholds
            </h3>
            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label htmlFor="set-aiconf" className="block text-[11px] font-semibold text-navy-900">
                  Confidence Gate (0.05-0.99)
                </label>
                <input
                  id="set-aiconf"
                  type="number"
                  step="0.01"
                  min="0.05"
                  max="0.99"
                  value={aiConfThresh}
                  onChange={(e) => setAiConfThresh(Number(e.target.value))}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-2.5 font-mono text-xs text-navy-900"
                />
              </div>
              <div>
                <label htmlFor="set-aidup" className="block text-[11px] font-semibold text-navy-900">
                  Dense Duplicate Threshold
                </label>
                <input
                  id="set-aidup"
                  type="number"
                  step="0.01"
                  min="0.10"
                  max="0.99"
                  value={aiDupThresh}
                  onChange={(e) => setAiDupThresh(Number(e.target.value))}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-2.5 font-mono text-xs text-navy-900"
                />
              </div>
              <div>
                <label htmlFor="set-aifb" className="block text-[11px] font-semibold text-navy-900">
                  TF-IDF Fallback Threshold
                </label>
                <input
                  id="set-aifb"
                  type="number"
                  step="0.01"
                  min="0.10"
                  max="0.99"
                  value={aiFallbackThresh}
                  onChange={(e) => setAiFallbackThresh(Number(e.target.value))}
                  className="mt-1 h-9 w-full rounded-lg border border-slate-300 px-2.5 font-mono text-xs text-navy-900"
                />
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4">
            <span className="text-[11px] text-slate-500">
              Last updated: {new Date(data.updated_at).toLocaleString()}
            </span>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-navy-900 px-5 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
            >
              {saving ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Save className="h-4 w-4" aria-hidden="true" />
              )}
              {saving ? "Saving..." : "Save Configuration"}
            </button>
          </div>
        </form>

        <div className="space-y-5 lg:col-span-4">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
              <Lock className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h3 className="text-sm font-bold text-navy-900">
                Security &amp; Environment Posture
              </h3>
            </div>
            <p className="mt-2 text-[11px] text-slate-600">
              Secrets, database credentials, safety rules, and environment mode cannot be weakened or viewed from UI settings.
            </p>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between">
                <dt className="text-slate-500">Rate Limit Backend</dt>
                <dd className="font-mono font-semibold uppercase text-navy-900">
                  {data.rate_limit_backend}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Redis Configured</dt>
                <dd className="font-semibold text-navy-900">
                  {data.redis_configured ? "Yes" : "In-Memory Dev Mode"}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">SMTP Live Delivery</dt>
                <dd className="font-semibold text-navy-900">
                  {data.smtp_real_delivery_allowed ? "Enabled" : "Disabled / Simulated"}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Institutional OIDC</dt>
                <dd className="font-semibold text-navy-900">
                  {data.oidc_configured ? "Configured" : "Demo Auth / Fail-Closed Prod"}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Security Headers / HSTS</dt>
                <dd className="font-semibold text-navy-900">
                  {data.security_headers_enabled ? "Active" : "Off"} /{" "}
                  {data.hsts_enabled ? "HTTPS HSTS" : "Local HTTP Safe"}
                </dd>
              </div>
            </dl>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-2.5">
            <h3 className="flex items-center gap-2 text-sm font-bold text-navy-900">
              <ShieldCheck className="h-4 w-4 text-blue-700" aria-hidden="true" />
              Related Operational Policies
            </h3>
            <Link
              href="/management/sla"
              className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs font-semibold text-navy-900 hover:bg-slate-100"
            >
              SLA Target Policies &amp; Escalation Steps
              <ArrowRight className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
            </Link>
            <Link
              href="/management/departments"
              className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs font-semibold text-navy-900 hover:bg-slate-100"
            >
              Category-to-Department Mapping Rules
              <ArrowRight className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
            </Link>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h3 className="flex items-center gap-2 text-sm font-bold text-navy-900">
              <History className="h-4 w-4 text-blue-700" aria-hidden="true" />
              Recent Settings Audits ({audits.length})
            </h3>
            {audits.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No changes audited yet.</p>
            ) : (
              <ul className="mt-3 space-y-2 text-xs">
                {audits.slice(0, 8).map((a) => (
                  <li key={a.id} className="rounded-lg border border-slate-100 bg-slate-50 p-2.5">
                    <p className="font-semibold text-navy-900">{a.summary}</p>
                    <p className="mt-0.5 text-[10px] text-slate-500">
                      {a.actor_display} &bull; {new Date(a.created_at).toLocaleString()}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}

export function ManagementSettingsClient() {
  return (
    <ManagementShell
      title="Platform Settings & Security Posture"
      subtitle="Manage institution branding, academic periods, notification toggles, SLA warning windows, and advisory AI thresholds."
    >
      {() => <SettingsContent />}
    </ManagementShell>
  );
}
