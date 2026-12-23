import { Suspense } from "react";
import type { Metadata } from "next";

import { AuthPortalShell } from "@/components/auth/AuthPortalShell";
import { StudentLoginForm } from "@/components/auth/StudentLoginForm";

export const metadata: Metadata = {
  title: "Student Login | Annamacharya University, Rajampet",
  description:
    "Two-step student identity verification for Annamacharya University, Rajampet Campus360 AI.",
};

const STUDENT_HIGHLIGHTS = [
  "Roll number alone never grants portal access—personal PIN verification is enforced.",
  "Student directory records are protected and synthetic in development.",
  "QR scans retrieve block, floor, and room automatically before complaint submission.",
] as const;

export default function StudentLoginPage() {
  return (
    <AuthPortalShell
      role="student"
      title="Verified Student Access"
      subtitle="Authenticate with your college roll number and personal verification credential to access your student dashboard."
      highlights={STUDENT_HIGHLIGHTS}
    >
      <Suspense fallback={<div className="h-64 animate-pulse rounded-lg bg-slate-100" />}>
        <StudentLoginForm />
      </Suspense>
    </AuthPortalShell>
  );
}
