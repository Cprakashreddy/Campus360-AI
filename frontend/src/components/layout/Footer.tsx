import Link from "next/link";

import { CampusBrandMark } from "@/components/shared/CampusBrandMark";
import { INSTITUTION_BRAND } from "@/lib/branding";

export function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-navy-950 text-slate-300">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-3">
          <div>
            <CampusBrandMark
              variant="dark"
              size="sm"
              subtitle={INSTITUTION_BRAND.shortName}
            />
            <p className="mt-3 max-w-sm text-sm leading-relaxed text-slate-400">
              QR-Based Online Complaint System for{" "}
              <span className="font-medium text-slate-200">
                {INSTITUTION_BRAND.fullName}
              </span>
              , connecting verified students and campus management with local AI
              triage and transparent resolution tracking.
            </p>
            <p className="mt-3 text-xs font-semibold uppercase tracking-wider text-blue-300">
              {INSTITUTION_BRAND.motto} &bull; {INSTITUTION_BRAND.tagline}
            </p>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-white">
              Access Portals
            </h3>
            <ul className="mt-3 space-y-2.5 text-sm">
              <li>
                <Link href="/login/student" className="hover:text-white transition-colors">
                  Student Verification & Login
                </Link>
              </li>
              <li>
                <Link href="/login/management" className="hover:text-white transition-colors">
                  Management Operations Login
                </Link>
              </li>
              <li>
                <Link href="/login" className="hover:text-white transition-colors">
                  Portal Selection Gateway
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-white">
              Platform Architecture
            </h3>
            <ul className="mt-3 space-y-2 text-sm text-slate-400">
              <li>Frontend: Next.js, React, TypeScript & Tailwind CSS</li>
              <li>Backend: Python FastAPI & SQLAlchemy (PostgreSQL-ready)</li>
              <li>AI Engine: Local NLP & Scikit-learn (Zero Paid APIs)</li>
              <li>Roles: Strictly Student & Management</li>
            </ul>
          </div>
        </div>

        <div className="mt-10 flex flex-col items-start justify-between gap-3 border-t border-navy-800 pt-6 text-xs text-slate-400 sm:flex-row sm:items-center">
          <p>
            {INSTITUTION_BRAND.platformName} &mdash; {INSTITUTION_BRAND.fullName}
          </p>
          <p>Open-source runtime architecture &bull; Synthetic development records only</p>
        </div>
      </div>
    </footer>
  );
}
