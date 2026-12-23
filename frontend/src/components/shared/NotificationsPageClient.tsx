"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Bell,
  CheckCheck,
  ExternalLink,
  Loader2,
  Mail,
  RefreshCw,
} from "lucide-react";

import { ManagementShell } from "@/components/management/ManagementShell";
import {
  fetchEmailDeliveryLogs,
  fetchPortalNotifications,
  markAllPortalNotificationsRead,
  markPortalNotificationRead,
  processNotificationsAndEmails,
} from "@/lib/api/platform";
import type { EmailLogListResponse, NotificationItem } from "@/types/platform";

interface NotificationsCenterProps {
  role: "student" | "management";
}

export function NotificationsCenterContent({ role }: NotificationsCenterProps) {
  const [filterMode, setFilterMode] = useState<"all" | "unread" | "read">("all");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [unreadCount, setUnreadCount] = useState(0);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [emailLogs, setEmailLogs] = useState<EmailLogListResponse | null>(null);
  const [processingJob, setProcessingJob] = useState(false);

  const loadData = useCallback(
    async (targetPage: number, mode: "all" | "unread" | "read") => {
      setLoading(true);
      setError("");
      try {
        const unreadParam =
          mode === "unread" ? true : mode === "read" ? false : undefined;
        const res = await fetchPortalNotifications(role, {
          unread_only: unreadParam,
          page: targetPage,
          page_size: 20,
        });
        setItems(res.items);
        setUnreadCount(res.unread_count);
        setTotal(res.total);
        setPage(res.page);
        setTotalPages(res.total_pages);
        if (role === "management") {
          const mailRes = await fetchEmailDeliveryLogs();
          setEmailLogs(mailRes);
        }
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Unable to load notifications."
        );
      } finally {
        setLoading(false);
      }
    },
    [role]
  );

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadData(page, filterMode);
    }, 0);
    return () => clearTimeout(timer);
  }, [loadData, page, filterMode]);

  async function handleMarkRead(id: number) {
    await markPortalNotificationRead(role, id);
    await loadData(page, filterMode);
  }

  async function handleMarkAllRead() {
    await markAllPortalNotificationsRead(role);
    await loadData(page, filterMode);
  }

  async function handleProcessQueue() {
    if (role !== "management") return;
    setProcessingJob(true);
    try {
      await processNotificationsAndEmails();
      await loadData(page, filterMode);
    } finally {
      setProcessingJob(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {(["all", "unread", "read"] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => {
                setFilterMode(m);
                setPage(1);
              }}
              className={`h-9 rounded-lg px-3.5 text-xs font-semibold capitalize ${
                filterMode === m
                  ? "bg-navy-900 text-white"
                  : "border border-slate-300 bg-white text-navy-900 hover:bg-slate-50"
              }`}
            >
              {m === "all"
                ? `All (${total})`
                : m === "unread"
                  ? `Unread (${unreadCount})`
                  : "Read"}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void loadData(page, filterMode)}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </button>
          {unreadCount > 0 && (
            <button
              type="button"
              onClick={() => void handleMarkAllRead()}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-blue-700 px-3.5 text-xs font-semibold text-white hover:bg-blue-800"
            >
              <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Mark All Read
            </button>
          )}
          {role === "management" && (
            <button
              type="button"
              disabled={processingJob}
              onClick={() => void handleProcessQueue()}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3.5 text-xs font-semibold text-blue-900 hover:bg-blue-100 disabled:opacity-60"
            >
              {processingJob ? "Running..." : "Evaluate SLA Warnings & Outbox"}
            </button>
          )}
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-900"
        >
          {error}
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
        {loading ? (
          <div className="flex items-center justify-center gap-2 py-12 text-xs font-medium text-slate-600">
            <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
            Loading persistent notifications...
          </div>
        ) : items.length === 0 ? (
          <div className="px-6 py-12 text-center">
            <Bell className="mx-auto h-8 w-8 text-slate-300" aria-hidden="true" />
            <p className="mt-2 text-sm font-semibold text-navy-900">
              No notifications matching this filter
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Deduplicated real-time event alerts appear here automatically as complaints progress.
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-slate-100">
            {items.map((n) => {
              const targetHref = n.complaint_reference
                ? role === "student"
                  ? `/student/complaints/${encodeURIComponent(n.complaint_reference)}`
                  : `/management/complaints/${encodeURIComponent(n.complaint_reference)}`
                : null;
              return (
                <li
                  key={n.id}
                  className={`flex flex-col justify-between gap-3 px-5 py-4 sm:flex-row sm:items-center ${
                    n.is_read ? "bg-white" : "bg-blue-50/40"
                  }`}
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      {!n.is_read && (
                        <span className="h-2 w-2 rounded-full bg-blue-700" aria-label="Unread" />
                      )}
                      <span className="text-sm font-bold text-navy-900">{n.title}</span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-semibold text-slate-600">
                        {n.notification_type}
                      </span>
                    </div>
                    <p className="text-xs text-slate-700">{n.message}</p>
                    <p className="text-[11px] text-slate-400">
                      {new Date(n.created_at).toLocaleString()}
                      {n.read_at ? ` • Read ${new Date(n.read_at).toLocaleString()}` : ""}
                    </p>
                  </div>
                  <div className="flex shrink-0 flex-wrap items-center gap-2">
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => void handleMarkRead(n.id)}
                        className="h-8 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                      >
                        Mark Read
                      </button>
                    )}
                    {targetHref && (
                      <Link
                        href={targetHref}
                        className="inline-flex h-8 items-center gap-1 rounded-lg bg-navy-900 px-3 text-xs font-semibold text-white hover:bg-navy-800"
                      >
                        Open Ticket
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}

        {totalPages > 1 && (
          <div className="flex items-center justify-between border-t border-slate-200 px-5 py-3 text-xs">
            <span className="text-slate-600">
              Page {page} of {totalPages}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="h-8 rounded border border-slate-300 px-3 font-semibold text-navy-900 disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="h-8 rounded border border-slate-300 px-3 font-semibold text-navy-900 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </section>

      {role === "management" && emailLogs && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
            <div className="flex items-center gap-2">
              <Mail className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h2 className="text-sm font-bold text-navy-900">
                Optional Email Delivery Audit Log ({emailLogs.total})
              </h2>
            </div>
            <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-700">
              Mode: {emailLogs.smtp_delivery_mode} (No raw PII or complaint secrets transmitted)
            </span>
          </div>
          {emailLogs.items.length === 0 ? (
            <p className="mt-3 text-xs text-slate-500">
              No email notifications queued or simulated yet.
            </p>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Recipient (Masked)</th>
                    <th className="px-3 py-2">Event</th>
                    <th className="px-3 py-2">Subject</th>
                    <th className="px-3 py-2">Mode / Status</th>
                    <th className="px-3 py-2">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {emailLogs.items.map((log) => (
                    <tr key={log.id}>
                      <td className="px-3 py-2 font-mono">{log.recipient_email_masked}</td>
                      <td className="px-3 py-2 font-mono text-[11px]">{log.event_type}</td>
                      <td className="px-3 py-2 text-navy-900">{log.subject}</td>
                      <td className="px-3 py-2">
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-slate-700">
                          {log.delivery_mode} / {log.status}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-[11px] text-slate-500">
                        {new Date(log.created_at).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </div>
  );
}

export function ManagementNotificationsClient() {
  return (
    <ManagementShell
      title="Management Notifications Center"
      subtitle="Deduplicated operational alerts, SLA deadline warnings, escalations, reopened tickets, and optional email delivery logs."
    >
      {() => <NotificationsCenterContent role="management" />}
    </ManagementShell>
  );
}
