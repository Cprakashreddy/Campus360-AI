import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowLeft, Lock, ShieldCheck, UserCheck } from "lucide-react";

import { CampusBrandMark } from "@/components/shared/CampusBrandMark";
import { INSTITUTION_BRAND } from "@/lib/branding";

interface AuthPortalShellProps {
  role: "student" | "management";
  title: string;
  subtitle: string;
  highlights: readonly string[];
  children: ReactNode;
}

export function AuthPortalShell({
  role,
  title,
  subtitle,
  highlights,
  children,
}: AuthPortalShellProps) {
  const isStudent = role === "student";

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link
            href="/"
            className="inline-flex items-center hover:opacity-90"
          >
            <CampusBrandMark size="sm" subtitle={INSTITUTION_BRAND.shortName} />
          </Link>

          <div className="flex items-center gap-3">
            <Link
              href={isStudent ? "/login/management" : "/login/student"}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
            >
              {isStudent ? (
                <>
                  <ShieldCheck className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                  Switch to Management
                </>
              ) : (
                <>
                  <UserCheck className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                  Switch to Student
                </>
              )}
            </Link>
            <Link
              href="/"
              className="hidden items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-navy-900 sm:inline-flex"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Home
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-6xl flex-1 items-center px-4 py-8 sm:px-6 lg:px-8 lg:py-12">
        <div className="grid w-full grid-cols-1 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm lg:grid-cols-12">
          <aside className="flex flex-col justify-between bg-navy-900 p-7 text-white sm:p-10 lg:col-span-5">
            <div>
              <div className="mb-5 flex items-center gap-3 rounded-xl border border-navy-800 bg-navy-950/60 p-3">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={INSTITUTION_BRAND.logoPath}
                  alt={`${INSTITUTION_BRAND.fullName} crest`}
                  className="h-11 w-11 shrink-0 rounded-full bg-white p-0.5 object-contain"
                />
                <div>
                  <p className="text-xs font-bold text-white">
                    {INSTITUTION_BRAND.fullName}
                  </p>
                  <p className="text-[11px] text-blue-200">
                    {INSTITUTION_BRAND.motto}
                  </p>
                </div>
              </div>

              <div className="inline-flex items-center gap-2 rounded-full border border-navy-700 bg-navy-800 px-3 py-1 text-xs font-semibold text-blue-200">
                {isStudent ? (
                  <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                {isStudent ? "Student Portal" : "Management Portal"}
              </div>

              <h1 className="mt-5 text-2xl font-bold tracking-tight sm:text-3xl">
                {title}
              </h1>
              <p className="mt-3 text-sm leading-relaxed text-slate-300">
                {subtitle}
              </p>

              <ul className="mt-8 space-y-3 border-t border-navy-800 pt-6">
                {highlights.map((item) => (
                  <li key={item} className="flex items-start gap-2.5 text-xs leading-relaxed text-slate-200">
                    <Lock
                      className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-300"
                      aria-hidden="true"
                    />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-8 rounded-lg border border-navy-800 bg-navy-950/80 p-4 text-xs text-slate-300">
              <p className="font-semibold text-white">Two-Role Policy</p>
              <p className="mt-1 leading-relaxed text-slate-400">
                Campus360 AI strictly provisions Student and Management access only.
                No faculty portal exists in this system.
              </p>
            </div>
          </aside>

          <section className="p-6 sm:p-10 lg:col-span-7">{children}</section>
        </div>
      </main>
    </div>
  );
}
