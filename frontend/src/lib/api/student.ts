import { apiFetch } from "@/lib/api/client";
import type { StudentDashboardResponse } from "@/types/auth";
import type { StudentFacilityOut } from "@/types/facility";

export async function fetchStudentOverview(): Promise<StudentDashboardResponse> {
  return apiFetch<StudentDashboardResponse>("/api/v1/student/overview");
}

export async function decodeStudentQrPhoto(file: File): Promise<StudentFacilityOut> {
  const formData = new FormData();
  formData.append("file", file);
  return apiFetch<StudentFacilityOut>("/api/v1/student/qr/decode", {
    method: "POST",
    body: formData,
    timeoutMs: 15000,
  });
}
