"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  AlertTriangle,
  BarChart3,
  Bell,
  Brain,
  Building2,
  ClipboardList,
  FileDown,
  LayoutDashboard,
  Loader2,
  LogOut,
  MapPin,
  Menu,
  Settings as SettingsIcon,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";

import { useProtectedSession } from "@/components/auth/useProtectedSession";
import { CampusBrandMark } from "@/components/shared/CampusBrandMark";
import { NotificationBell } from "@/components/shared/NotificationBell";
import { logoutSession } from "@/lib/api/auth";
import type { AuthSessionResponse } from "@/types/auth";

interface ManagementShellProps {
  title: string;
  subtitle: string;
  children: (session: AuthSessionResponse) => ReactNode;
}

export function ManagementShell({ title, subtitle, children }: ManagementShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { ready, session } = useProtectedSession("management");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  async function handleLogout() {
    setIsLoggingOut(true);
    try {
      await logoutSession();
    } finally {
      router.replace("/login/management");
      router.refresh();
    }
  }

  if (!ready || !session?.management) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-6 py-4 text-sm font-medium text-navy-900 shadow-xs">
          <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
          Verifying management session...
        </div>
      </div>
    );
  }

  const manager = session.management;

  const activeNav = [
    {
      href: "/management",
      label: "Overview",
      icon: LayoutDashboard,
      active: pathname === "/management",
    },
    {
      href: "/management/students",
      label: "Student Management",
      icon: Users,
      active: pathname.startsWith("/management/students"),
    },
    {
      href: "/management/locations",
      label: "Campus Locations",
      icon: MapPin,
      active: pathname.startsWith("/management/locations"),
    },
    {
      href: "/management/complaints",
      label: "Complaints",
      icon: ClipboardList,
      active: pathname.startsWith("/management/complaints"),
    },
    {
      href: "/management/departments",
      label: "Departments",
      icon: Building2,
      active: pathname.startsWith("/management/departments"),
    },
    {
      href: "/management/sla",
      label: "SLA & Escalations",
      icon: AlertTriangle,
      active: pathname.startsWith("/management/sla"),
    },
    {
      href: "/management/ai-insights",
      label: "AI Insights",
      icon: Brain,
      active: pathname.startsWith("/management/ai-insights"),
    },
    {
      href: "/management/analytics",
      label: "Analytics",
      icon: BarChart3,
      active: pathname.startsWith("/management/analytics"),
    },
    {
      href: "/management/reports",
      label: "Reports",
      icon: FileDown,
      active: pathname.startsWith("/management/reports"),
    },
    {
      href: "/management/notifications",
      label: "Notifications",
      icon: Bell,
      active: pathname.startsWith("/management/notifications"),
    },
    {
      href: "/management/settings",
      label: "Settings",
      icon: SettingsIcon,
      active: pathname.startsWith("/management/settings"),
    },
  ];

  const navContent = (
    <div className="flex h-full flex-col justify-between bg-navy-950 p-4 text-slate-200">
      <div>
        <Link href="/" className="block px-1 py-1">
          <CampusBrandMark
            variant="dark"
            size="sm"
            subtitle="Annamacharya Univ • Mgmt"
          />
        </Link>

        <nav className="mt-6 space-y-1.5" aria-label="Management navigation">
          <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Active Modules
          </p>
          {activeNav.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setSidebarOpen(false)}
                className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  item.active
                    ? "bg-blue-700 text-white"
                    : "text-slate-300 hover:bg-navy-900 hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-navy-800 pt-4">
        <div className="rounded-lg bg-navy-900/90 p-3 text-xs">
          <div className="flex items-center gap-2 font-semibold text-white">
            <ShieldCheck className="h-4 w-4 text-blue-300" aria-hidden="true" />
            {manager.full_name}
          </div>
          <p className="mt-0.5 truncate text-[11px] text-slate-400">
            {manager.email}
          </p>
          <span className="mt-2 inline-block rounded bg-navy-800 px-2 py-0.5 text-[10px] font-semibold uppercase text-blue-300">
            {session.auth_mode} Mode
          </span>
        </div>

        <button
          type="button"
          onClick={() => void handleLogout()}
          disabled={isLoggingOut}
          className="mt-3 flex h-10 w-full items-center justify-center gap-2 rounded-lg border border-navy-700 bg-navy-900 text-xs font-semibold text-slate-200 transition-colors hover:bg-navy-800 hover:text-white disabled:opacity-60"
        >
          {isLoggingOut ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          Logout
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-64 shrink-0 border-r border-navy-900 print:hidden lg:block">
        <div className="sticky top-0 h-screen">{navContent}</div>
      </aside>

      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex print:hidden lg:hidden">
          <div
            className="fixed inset-0 bg-navy-950/60"
            onClick={() => setSidebarOpen(false)}
          />
          <div className="relative z-10 w-72 max-w-full shadow-xl">
            <button
              type="button"
              onClick={() => setSidebarOpen(false)}
              aria-label="Close navigation menu"
              className="absolute top-4 right-4 rounded-md p-1 text-slate-300 hover:bg-navy-800 hover:text-white"
            >
              <X className="h-5 w-5" />
            </button>
            {navContent}
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-slate-200 bg-white print:hidden">
          <div className="flex h-16 items-center justify-between px-4 sm:px-6 lg:px-8">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open management navigation"
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-50 lg:hidden"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div>
                <h1 className="text-lg font-bold text-navy-900 sm:text-xl">{title}</h1>
                <p className="hidden text-xs text-slate-500 sm:block">{subtitle}</p>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <NotificationBell role="management" />
              <span className="hidden rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 sm:inline-flex">
                {manager.role_title}
              </span>
              <button
                type="button"
                onClick={() => void handleLogout()}
                disabled={isLoggingOut}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50 lg:hidden"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                Logout
              </button>
            </div>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">{children(session)}</main>
      </div>
    </div>
  );
}
