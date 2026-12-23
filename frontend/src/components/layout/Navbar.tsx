"use client";

import { useState } from "react";
import Link from "next/link";
import { Menu, ShieldCheck, UserCheck, X } from "lucide-react";

import { CampusBrandMark } from "@/components/shared/CampusBrandMark";

const NAV_LINKS = [
  { href: "/#workflow", label: "Workflow" },
  { href: "/#portals", label: "Portals" },
  { href: "/#architecture", label: "Architecture" },
  { href: "/#system-status", label: "System Status" },
] as const;

export function Navbar() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center focus:outline-none">
          <CampusBrandMark subtitle="Annamacharya University • Rajampet" />
        </Link>

        <nav className="hidden items-center gap-7 md:flex" aria-label="Primary">
          {NAV_LINKS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="text-sm font-medium text-slate-600 transition-colors hover:text-navy-900"
            >
              {item.label}
            </Link>
          ))}
        </nav>

        <div className="hidden items-center gap-3 md:flex">
          <Link
            href="/login/student"
            className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-navy-900 transition-colors hover:border-blue-600 hover:bg-blue-50/60"
          >
            <UserCheck className="h-4 w-4 text-blue-700" aria-hidden="true" />
            Student Login
          </Link>
          <Link
            href="/login/management"
            className="inline-flex h-10 items-center gap-2 rounded-lg bg-navy-900 px-4 text-sm font-semibold text-white transition-colors hover:bg-navy-800"
          >
            <ShieldCheck className="h-4 w-4 text-blue-300" aria-hidden="true" />
            Management Login
          </Link>
        </div>

        <button
          type="button"
          onClick={() => setMobileMenuOpen((prev) => !prev)}
          aria-expanded={mobileMenuOpen}
          aria-label="Toggle navigation menu"
          className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-50 md:hidden"
        >
          {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {mobileMenuOpen && (
        <div className="border-t border-slate-200 bg-white px-4 py-4 md:hidden">
          <nav className="flex flex-col gap-2" aria-label="Mobile navigation">
            {NAV_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileMenuOpen(false)}
                className="rounded-md px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 hover:text-navy-900"
              >
                {item.label}
              </Link>
            ))}
          </nav>
          <div className="mt-4 grid grid-cols-1 gap-2.5 border-t border-slate-100 pt-4">
            <Link
              href="/login/student"
              onClick={() => setMobileMenuOpen(false)}
              className="inline-flex h-11 items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-navy-900 hover:bg-blue-50"
            >
              <UserCheck className="h-4 w-4 text-blue-700" aria-hidden="true" />
              Student Login
            </Link>
            <Link
              href="/login/management"
              onClick={() => setMobileMenuOpen(false)}
              className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-navy-900 px-4 text-sm font-semibold text-white hover:bg-navy-800"
            >
              <ShieldCheck className="h-4 w-4 text-blue-300" aria-hidden="true" />
              Management Login
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
