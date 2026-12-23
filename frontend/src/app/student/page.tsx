import type { Metadata } from "next";

import { StudentDashboardClient } from "@/components/student/StudentDashboardClient";

export const metadata: Metadata = {
  title: "Student Dashboard | Campus360 AI",
  description: "Authenticated student portal for Campus360 AI.",
};

export default function StudentDashboardPage() {
  return <StudentDashboardClient />;
}
