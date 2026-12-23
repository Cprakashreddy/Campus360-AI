"use client";

import Link from "next/link";
import { ArrowLeft, Bell, Loader2, LogOut } from "lucide-react";
import { useState } from "react";
import { useRouter } from "next/navigation";

import { useProtectedSession } from "@/components/auth/useProtectedSession";
import { CampusBrandMark } from "@/components/shared/CampusBrandMark";
import { NotificationBell } from "@/components/shared/NotificationBell";
import { NotificationsCenterContent } from "@/components/shared/NotificationsPageClient";
import { logoutSession } from "@/lib/api/auth";

export default function StudentNotificationsPage() {
  const router = useRouter();
  const { ready, session } = useProtectedSession("student");
  const [loggingOut, setLoggingOut] = useState(false);

  async function handleLogout() {
    setLoggingOut(true);
    try {
      await logoutSession();
    } finally {
      router.replace("/login/student");
      router.refresh();
    }
  }

  if (!ready || !session?.student) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-6 py-4 text-sm font-medium text-navy-900 shadow-xs">
          <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
          Loading student notifications...
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6">
          <Link href="/student" className="flex items-center">
            <CampusBrandMark size="sm" subtitle="Annamacharya Univ • Alerts" />
          </Link>

          <div className="flex items-center gap-2.5">
            <NotificationBell role="student" />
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
              disabled={loggingOut}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Logout
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6">
        <div className="mb-6 flex items-center gap-2.5">
          <Bell className="h-5 w-5 text-blue-700" aria-hidden="true" />
          <div>
            <h1 className="text-xl font-bold text-navy-900">
              My Complaint Notifications
            </h1>
            <p className="text-xs text-slate-500">
              Real-time status updates, department assignment notices, resolution confirmations, and progress alerts.
            </p>
          </div>
        </div>

        <NotificationsCenterContent role="student" />
      </main>
    </div>
  );
}
