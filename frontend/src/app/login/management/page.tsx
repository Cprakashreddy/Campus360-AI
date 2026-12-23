import { Suspense } from "react";
import type { Metadata } from "next";

import { AuthPortalShell } from "@/components/auth/AuthPortalShell";
import { ManagementLoginForm } from "@/components/auth/ManagementLoginForm";

export const metadata: Metadata = {
  title: "Management Login | Annamacharya University, Rajampet",
  description:
    "Annamacharya University, Rajampet management sign-in for student directory and campus operations.",
};

const MANAGEMENT_HIGHLIGHTS = [
  "Strict server-side role checks ensure only authorized management accounts enter.",
  "Demo credentials remain isolated and cannot run in production environments.",
  "Protected by Argon2id hashing, HttpOnly session cookies, CSRF tokens, and rate limiting.",
] as const;

export default function ManagementLoginPage() {
  return (
    <AuthPortalShell
      role="management"
      title="Management Console Access"
      subtitle="Sign in with your institutional management email or username to manage student records and monitor campus readiness."
      highlights={MANAGEMENT_HIGHLIGHTS}
    >
      <Suspense fallback={<div className="h-64 animate-pulse rounded-lg bg-slate-100" />}>
        <ManagementLoginForm />
      </Suspense>
    </AuthPortalShell>
  );
}
