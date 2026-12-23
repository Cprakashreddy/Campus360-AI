"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Loader2,
} from "lucide-react";

import { useProtectedSession } from "@/components/auth/useProtectedSession";
import { CampusBrandMark } from "@/components/shared/CampusBrandMark";
import { NotificationBell } from "@/components/shared/NotificationBell";
import { fetchStudentHelpSteps } from "@/lib/api/platform";
import type { StudentHelpStep } from "@/types/platform";

export default function StudentHelpPage() {
  const { ready, session } = useProtectedSession("student");
  const [steps, setSteps] = useState<StudentHelpStep[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!ready) return;
    let active = true;
    fetchStudentHelpSteps()
      .then((res) => {
        if (!active) return;
        setSteps(res);
        setLoading(false);
      })
      .catch(() => {
        if (!active) return;
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [ready]);

  if (!ready || !session?.student) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-6 py-4 text-sm font-medium text-navy-900 shadow-xs">
          <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
          Loading help guide...
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6">
          <Link href="/student" className="flex items-center">
            <CampusBrandMark size="sm" subtitle="Annamacharya Univ • Help" />
          </Link>

          <div className="flex items-center gap-2.5">
            <NotificationBell role="student" />
            <Link
              href="/student"
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Dashboard
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-4xl flex-1 space-y-6 px-4 py-8 sm:px-6">
        <div className="rounded-xl border border-navy-800 bg-navy-900 p-6 text-white shadow-xs">
          <div className="flex items-center gap-2 text-blue-200">
            <BookOpen className="h-5 w-5" aria-hidden="true" />
            <span className="text-xs font-semibold uppercase tracking-wider">
              Student Workflow Instructions
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-bold">How to Scan, Report &amp; Resolve</h1>
          <p className="mt-1 text-sm text-slate-300">
            Follow these steps to report campus issues securely from your smartphone or desktop browser.
          </p>
        </div>

        <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
          <div>
            <p className="font-bold">Emergency Notice</p>
            <p className="mt-0.5 leading-relaxed">
              Campus360 AI is not a substitute for immediate emergency assistance. For fires, electrical sparks/shock, gas leaks, medical emergencies, or active safety threats, contact campus security or emergency responders immediately.
            </p>
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white py-12 text-xs font-medium text-slate-600">
            <Loader2 className="h-4 w-4 animate-spin text-blue-700" aria-hidden="true" />
            Loading guide...
          </div>
        ) : (
          <ol className="space-y-3">
            {steps.map((s) => (
              <li
                key={s.step}
                className="flex items-start gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
              >
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-blue-700 font-mono text-xs font-bold text-white">
                  {s.step}
                </span>
                <div>
                  <h2 className="flex items-center gap-2 text-sm font-bold text-navy-900">
                    {s.title}
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                  </h2>
                  <p className="mt-1 text-xs leading-relaxed text-slate-600">{s.detail}</p>
                </div>
              </li>
            ))}
          </ol>
        )}
      </main>
    </div>
  );
}
