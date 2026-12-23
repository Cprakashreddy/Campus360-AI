import Link from "next/link";
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Cpu,
  Lock,
  MapPin,
  QrCode,
  ShieldCheck,
  UserCheck,
} from "lucide-react";

import { INSTITUTION_BRAND } from "@/lib/branding";

export function HeroSection() {
  return (
    <section className="border-b border-slate-200 bg-white">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8">
        <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
          <div className="lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-900">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={INSTITUTION_BRAND.logoPath}
                alt={`${INSTITUTION_BRAND.fullName} crest`}
                className="h-5 w-5 rounded-full bg-white object-contain"
              />
              <span>{INSTITUTION_BRAND.fullName}</span>
            </div>

            <h1 className="mt-5 text-4xl font-bold tracking-tight text-navy-900 sm:text-5xl">
              Scan. Report.{" "}
              <span className="text-blue-700">Resolve.</span>
            </h1>

            <p className="mt-2 text-xs font-semibold uppercase tracking-widest text-slate-500">
              {INSTITUTION_BRAND.motto} &bull; {INSTITUTION_BRAND.platformName}
            </p>

            <p className="mt-4 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
              Dedicated QR-based campus complaint portal for{" "}
              <span className="font-semibold text-navy-900">
                {INSTITUTION_BRAND.fullName}
              </span>
              , connecting verified students and campus management with instant room
              identification, local AI triage, and transparent resolution tracking.
            </p>

            <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
              <Link
                href="/login/student"
                className="inline-flex h-12 items-center justify-center gap-2 rounded-lg bg-blue-700 px-6 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-blue-800"
              >
                <UserCheck className="h-4 w-4" aria-hidden="true" />
                Student Portal Login
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                href="/login/management"
                className="inline-flex h-12 items-center justify-center gap-2 rounded-lg bg-navy-900 px-6 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-navy-800"
              >
                <ShieldCheck className="h-4 w-4 text-blue-300" aria-hidden="true" />
                Management Login
              </Link>
              <Link
                href="/#workflow"
                className="inline-flex h-12 items-center justify-center rounded-lg border border-slate-300 bg-white px-5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50 hover:text-navy-900"
              >
                View Workflow
              </Link>
            </div>

            <div className="mt-8 grid grid-cols-1 gap-3 border-t border-slate-200 pt-6 sm:grid-cols-3">
              <div className="flex items-center gap-2.5 text-xs font-medium text-slate-700">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
                Student & Management Roles Only
              </div>
              <div className="flex items-center gap-2.5 text-xs font-medium text-slate-700">
                <Cpu className="h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
                100% Local AI (Zero Paid APIs)
              </div>
              <div className="flex items-center gap-2.5 text-xs font-medium text-slate-700">
                <Lock className="h-4 w-4 shrink-0 text-blue-700" aria-hidden="true" />
                Verified Roll + Secondary Check
              </div>
            </div>
          </div>

          <div className="lg:col-span-6">
            <div className="overflow-hidden rounded-2xl border border-slate-200 bg-slate-50 shadow-sm">
              <div className="relative h-52 w-full overflow-hidden border-b border-slate-200 bg-navy-900 sm:h-60">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={INSTITUTION_BRAND.campusPhotoPath}
                  alt={`${INSTITUTION_BRAND.fullName} main academic building`}
                  className="h-full w-full object-cover object-center"
                />
                <div className="absolute inset-x-0 bottom-0 flex items-center justify-between gap-2 bg-navy-950/85 px-4 py-2.5 text-white">
                  <div className="flex items-center gap-2 text-xs font-semibold">
                    <MapPin className="h-3.5 w-3.5 shrink-0 text-blue-300" aria-hidden="true" />
                    <span>{INSTITUTION_BRAND.fullName}, Andhra Pradesh</span>
                  </div>
                  <span className="rounded bg-blue-700 px-2 py-0.5 font-mono text-[10px] font-bold">
                    {INSTITUTION_BRAND.shortCode}
                  </span>
                </div>
              </div>

              <div className="p-5">
                <div className="flex items-center justify-between border-b border-slate-200 pb-3.5">
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-blue-700">
                      Facility QR Context Preview
                    </p>
                    <p className="mt-0.5 text-sm font-bold text-navy-900">
                      Academic Block B · Floor 2 · Lab 204
                    </p>
                  </div>
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-blue-200 bg-white text-navy-900">
                    <QrCode className="h-5 w-5 text-blue-700" aria-hidden="true" />
                  </div>
                </div>

                <div className="mt-3.5 grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="rounded-lg border border-slate-200 bg-white p-3">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-semibold text-slate-500">1. LOCATION</span>
                      <span className="rounded bg-blue-50 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-blue-800">
                        FAC-B204AD9X
                      </span>
                    </div>
                    <p className="mt-1 flex items-center gap-1.5 text-xs font-semibold text-navy-900">
                      <Building2 className="h-3.5 w-3.5 shrink-0 text-blue-700" aria-hidden="true" />
                      AI &amp; DS Laboratory
                    </p>
                  </div>

                  <div className="rounded-lg border border-navy-800 bg-navy-900 p-3 text-white">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-semibold text-blue-200">2. LOCAL AI TRIAGE</span>
                      <span className="rounded bg-blue-700 px-1.5 py-0.5 text-[10px] font-semibold">
                        Scikit-learn
                      </span>
                    </div>
                    <p className="mt-1 text-xs font-medium text-slate-100">
                      Priority &bull; Duplicate Check &bull; Dept Routing
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
