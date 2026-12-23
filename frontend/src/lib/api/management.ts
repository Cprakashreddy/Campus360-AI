import { apiFetch, downloadApiFile } from "@/lib/api/client";
import type {
  ManagementStatsResponse,
  StudentCreatePayload,
  StudentImportSummary,
  StudentListResponse,
  StudentRecordItem,
  StudentUpdatePayload,
} from "@/types/student";

export interface StudentQueryParams {
  search?: string;
  department?: string;
  academicYear?: string;
  status?: "all" | "active" | "inactive";
  page?: number;
  pageSize?: number;
}

export async function fetchManagementStats(): Promise<ManagementStatsResponse> {
  return apiFetch<ManagementStatsResponse>("/api/v1/management/stats");
}

export async function fetchStudents(
  params: StudentQueryParams = {}
): Promise<StudentListResponse> {
  const query = new URLSearchParams();
  if (params.search?.trim()) query.set("search", params.search.trim());
  if (params.department && params.department !== "all") {
    query.set("department", params.department);
  }
  if (params.academicYear && params.academicYear !== "all") {
    query.set("academic_year", params.academicYear);
  }
  if (params.status) query.set("status", params.status);
  query.set("page", String(params.page || 1));
  query.set("page_size", String(params.pageSize || 15));

  return apiFetch<StudentListResponse>(`/api/v1/management/students?${query.toString()}`);
}

export async function createStudentRecord(
  payload: StudentCreatePayload
): Promise<StudentRecordItem> {
  return apiFetch<StudentRecordItem>("/api/v1/management/students", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateStudentRecord(
  studentId: number,
  payload: StudentUpdatePayload
): Promise<StudentRecordItem> {
  return apiFetch<StudentRecordItem>(`/api/v1/management/students/${studentId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function updateStudentStatus(
  studentId: number,
  isActive: boolean
): Promise<StudentRecordItem> {
  return apiFetch<StudentRecordItem>(`/api/v1/management/students/${studentId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ is_active: isActive }),
  });
}

export async function provisionStudentDemoPin(
  studentId: number,
  pin: string
): Promise<StudentRecordItem> {
  return apiFetch<StudentRecordItem>(
    `/api/v1/management/students/${studentId}/provision-demo-pin`,
    {
      method: "POST",
      body: JSON.stringify({ pin }),
    }
  );
}

export async function uploadStudentImportFile(
  file: File,
  dryRun: boolean
): Promise<StudentImportSummary> {
  const formData = new FormData();
  formData.append("file", file);
  return apiFetch<StudentImportSummary>(
    `/api/v1/management/students/import?dry_run=${dryRun ? "true" : "false"}`,
    {
      method: "POST",
      body: formData,
      timeoutMs: 25000,
    }
  );
}

export async function downloadStudentTemplate(format: "csv" | "xlsx"): Promise<void> {
  const fallback =
    format === "xlsx"
      ? "campus360_student_import_template.xlsx"
      : "campus360_student_import_template.csv";
  await downloadApiFile(
    `/api/v1/management/students/import-template?format=${format}`,
    fallback
  );
}
