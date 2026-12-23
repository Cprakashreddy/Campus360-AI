"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bell, CheckCheck, ExternalLink, Loader2 } from "lucide-react";

import {
  fetchPortalNotifications,
  markAllPortalNotificationsRead,
  markPortalNotificationRead,
} from "@/lib/api/platform";
import type { NotificationItem } from "@/types/platform";

interface NotificationBellProps {
  role: "student" | "management";
}

export function NotificationBell({ role }: NotificationBellProps) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const loadNotifications = useCallback(async () => {
    try {
      const res = await fetchPortalNotifications(role, { page: 1, page_size: 8 });
      setItems(res.items);
      setUnreadCount(res.unread_count);
    } catch {
      // Quietly tolerate transient polling failures without interrupting portal navigation
    }
  }, [role]);

  useEffect(() => {
    let active = true;
    const poll = () => {
      if (!active || document.visibilityState !== "visible") return;
      void fetchPortalNotifications(role, { page: 1, page_size: 8 })
        .then((res) => {
          if (!active) return;
          setItems(res.items);
          setUnreadCount(res.unread_count);
        })
        .catch(() => {});
    };

    const initialTimer = setTimeout(poll, 50);
    const intervalId = setInterval(poll, 30000);
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        poll();
      }
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      active = false;
      clearTimeout(initialTimer);
      clearInterval(intervalId);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [role]);

  useEffect(() => {
    if (!open) return;
    function handleOutsideClick(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, [open]);

  async function handleToggleOpen() {
    const next = !open;
    setOpen(next);
    if (next) {
      setLoading(true);
      await loadNotifications();
      setLoading(false);
    }
  }

  async function handleMarkRead(id: number) {
    try {
      const res = await markPortalNotificationRead(role, id);
      setUnreadCount(res.unread_count);
      setItems((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
    } catch {
      // Ignore quietly
    }
  }

  async function handleMarkAllRead() {
    try {
      const res = await markAllPortalNotificationsRead(role);
      setUnreadCount(res.unread_count);
      setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {
      // Ignore quietly
    }
  }

  const allPageHref =
    role === "student" ? "/student/notifications" : "/management/notifications";

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => void handleToggleOpen()}
        aria-label={`Notifications (${unreadCount} unread)`}
        aria-expanded={open}
        className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-300 bg-white text-navy-900 hover:bg-slate-50"
      >
        <Bell className="h-4 w-4" aria-hidden="true" />
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-80 rounded-xl border border-slate-200 bg-white shadow-lg sm:w-96">
          <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
            <div>
              <p className="text-xs font-bold text-navy-900">Notifications</p>
              <p className="text-[11px] text-slate-500">
                {unreadCount} unread notification{unreadCount === 1 ? "" : "s"}
              </p>
            </div>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={() => void handleMarkAllRead()}
                className="inline-flex items-center gap-1 rounded px-2 py-1 text-[11px] font-semibold text-blue-700 hover:bg-blue-50"
              >
                <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Mark all read
              </button>
            )}
          </div>

          <div className="max-h-80 overflow-y-auto">
            {loading && items.length === 0 ? (
              <div className="flex items-center justify-center gap-2 py-6 text-xs text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
                Loading alerts...
              </div>
            ) : items.length === 0 ? (
              <p className="px-4 py-6 text-center text-xs text-slate-500">
                No notifications yet.
              </p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {items.map((item) => {
                  const detailHref = item.complaint_reference
                    ? role === "student"
                      ? `/student/complaints/${encodeURIComponent(item.complaint_reference)}`
                      : `/management/complaints/${encodeURIComponent(item.complaint_reference)}`
                    : null;
                  return (
                    <li
                      key={item.id}
                      className={`px-4 py-3 text-xs ${
                        item.is_read ? "bg-white" : "bg-blue-50/40"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="font-semibold text-navy-900">{item.title}</p>
                        {!item.is_read && (
                          <button
                            type="button"
                            onClick={() => void handleMarkRead(item.id)}
                            className="shrink-0 text-[10px] font-semibold text-blue-700 hover:underline"
                          >
                            Mark read
                          </button>
                        )}
                      </div>
                      <p className="mt-0.5 text-[11px] leading-snug text-slate-600">
                        {item.message}
                      </p>
                      <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-400">
                        <span>{new Date(item.created_at).toLocaleString()}</span>
                        {detailHref && (
                          <Link
                            href={detailHref}
                            onClick={() => {
                              setOpen(false);
                              if (!item.is_read) {
                                void handleMarkRead(item.id);
                              }
                            }}
                            className="inline-flex items-center gap-1 font-semibold text-blue-700 hover:underline"
                          >
                            View Ticket
                            <ExternalLink className="h-3 w-3" aria-hidden="true" />
                          </Link>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          <div className="border-t border-slate-200 px-4 py-2.5 text-center">
            <Link
              href={allPageHref}
              onClick={() => setOpen(false)}
              className="text-xs font-semibold text-blue-700 hover:underline"
            >
              Open Full Notifications Center
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
