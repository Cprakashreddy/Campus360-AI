import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, ShieldCheck, UserCheck } from "lucide-react";

import { Footer } from "@/components/layout/Footer";
import { Navbar } from "@/components/layout/Navbar";

export const metadata: Metadata = {
  title: "Portal Login | Annamacharya University, Rajampet — Campus360 AI",
  description:
    "Select Student Portal or Management Portal for Annamacharya University, Rajampet Campus360 AI.",
};

export default function LoginGatewayPage() {
  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <Navbar />
      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center px-4 py-14 sm:px-6 lg:px-8">
        <div className="text-center">
          <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
            Annamacharya University, Rajampet &bull; Campus360 AI
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-navy-900">
            Choose Your Portal
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Strictly separated authentication portals for Students and College Management.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-2">
          <Link
            href="/login/student"
            className="group flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-7 shadow-xs transition-colors hover:border-blue-600"
          >
            <div>
              <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                <UserCheck className="h-5 w-5" aria-hidden="true" />
              </div>
              <h2 className="mt-5 text-xl font-bold text-navy-900">Student Portal</h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                Verify your roll number and secondary credential to report campus
                facility issues and track resolution updates.
              </p>
            </div>
            <span className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-blue-700 group-hover:underline">
              Continue to Student Login
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </span>
          </Link>

          <Link
            href="/login/management"
            className="group flex flex-col justify-between rounded-xl border border-navy-800 bg-navy-900 p-7 text-white shadow-xs transition-colors hover:bg-navy-800"
          >
            <div>
              <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-navy-800 text-blue-300">
                <ShieldCheck className="h-5 w-5" aria-hidden="true" />
              </div>
              <h2 className="mt-5 text-xl font-bold">Management Portal</h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-300">
                Review AI-triaged campus complaints, manage facility QR codes, and update
                maintenance resolution progress.
              </p>
            </div>
            <span className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-blue-300 group-hover:underline">
              Continue to Management Login
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </span>
          </Link>
        </div>
      </main>
      <Footer />
    </div>
  );
}
