import type { Metadata } from "next";

import { StudentManagementClient } from "@/components/management/StudentManagementClient";

export const metadata: Metadata = {
  title: "Student Management | Campus360 AI",
  description: "Management student directory CRUD, filters, and CSV/Excel bulk import.",
};

export default function ManagementStudentsPage() {
  return <StudentManagementClient />;
}
