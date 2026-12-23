import Link from "next/link";
import { ArrowRight, Check, ShieldCheck, UserCheck } from "lucide-react";

const STUDENT_CAPABILITIES = [
  "Scan facility QR code to auto-populate block, floor, and room",
  "Authenticate using college roll number plus secondary PIN/OTP",
  "Submit structured issue reports with optional photo evidence",
  "Receive instant duplicate alerts if a peer already reported the issue",
  "Track complaint progress and submit post-resolution feedback",
] as const;

const MANAGEMENT_CAPABILITIES = [
  "Manage campus facilities and generate printable non-localhost QR posters",
  "Review AI-classified complaints with suggested priority and department",
  "Inspect suspected duplicates and consolidate maintenance tasks",
  "Transition ticket status with immutable audit logs and notes",
  "Monitor resolution trends and block hotspots via Recharts analytics",
] as const;

export function RolesSection() {
  return (
    <section id="portals" className="border-b border-slate-200 bg-white py-16 sm:py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
              Focused Two-Role Architecture
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
              Dedicated Student & Management Portals
            </h2>
          </div>
          <p className="rounded-lg border border-blue-200 bg-blue-50 px-3.5 py-2 text-xs font-medium text-blue-900">
            Role Policy: Strictly Student and Management roles only (no faculty portal).
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
            <div>
              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                  <UserCheck className="h-5 w-5" aria-hidden="true" />
                </div>
                <div>
                  <span className="text-xs font-semibold uppercase tracking-wider text-blue-700">
                    Role 01
                  </span>
                  <h3 className="text-xl font-bold text-navy-900">Student Portal</h3>
                </div>
              </div>

              <p className="mt-4 text-sm leading-relaxed text-slate-600">
                Mobile-first reporting experience designed for rapid smartphone scanning
                inside classrooms, labs, and hostels with protected student records.
              </p>

              <ul className="mt-6 space-y-3">
                {STUDENT_CAPABILITIES.map((item) => (
                  <li key={item} className="flex items-start gap-2.5 text-sm text-slate-700">
                    <Check
                      className="mt-0.5 h-4 w-4 shrink-0 text-blue-700"
                      aria-hidden="true"
                    />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-8 border-t border-slate-100 pt-5">
              <Link
                href="/login/student"
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg border border-blue-700 bg-white px-5 text-sm font-semibold text-blue-700 transition-colors hover:bg-blue-50 sm:w-auto"
              >
                Open Student Login Layout
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          </div>

          <div className="flex flex-col justify-between rounded-xl border border-navy-800 bg-navy-900 p-6 text-white shadow-xs sm:p-8">
            <div>
              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-navy-800 text-blue-300">
                  <ShieldCheck className="h-5 w-5" aria-hidden="true" />
                </div>
                <div>
                  <span className="text-xs font-semibold uppercase tracking-wider text-blue-300">
                    Role 02
                  </span>
                  <h3 className="text-xl font-bold text-white">Management Portal</h3>
                </div>
              </div>

              <p className="mt-4 text-sm leading-relaxed text-slate-300">
                Centralized operations console empowering college administrators and
                maintenance leads to triage, resolve, and audit campus infrastructure issues.
              </p>

              <ul className="mt-6 space-y-3">
                {MANAGEMENT_CAPABILITIES.map((item) => (
                  <li key={item} className="flex items-start gap-2.5 text-sm text-slate-200">
                    <Check
                      className="mt-0.5 h-4 w-4 shrink-0 text-blue-300"
                      aria-hidden="true"
                    />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-8 border-t border-navy-800 pt-5">
              <Link
                href="/login/management"
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-5 text-sm font-semibold text-white transition-colors hover:bg-blue-500 sm:w-auto"
              >
                Open Management Login Layout
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
