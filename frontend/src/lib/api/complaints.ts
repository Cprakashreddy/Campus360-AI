import { apiFetch, fetchApiBlob } from "@/lib/api/client";
import type {
  ComplaintCategory,
  ComplaintPriority,
  ComplaintStatus,
  ComplaintStatusLog,
  ComplaintSubmissionResponse,
  ManagementComplaintDetail,
  ManagementComplaintListResponse,
  ManagementComplaintQuery,
  ManagementComplaintStats,
  StudentComplaintDetail,
  StudentComplaintListResponse,
  StudentComplaintQuery,
  StudentComplaintStats,
} from "@/types/complaint";

export async function submitStudentComplaint(payload: {
  facilityCode: string;
  category: ComplaintCategory;
  title: string;
  description: string;
  idempotencyKey: string;
  files: File[];
}): Promise<ComplaintSubmissionResponse> {
  const form = new FormData();
  form.append("facility_code", payload.facilityCode);
  form.append("category", payload.category);
  form.append("title", payload.title);
  form.append("description", payload.description);
  form.append("idempotency_key", payload.idempotencyKey);
  for (const file of payload.files) {
    form.append("files", file, file.name);
  }

  return apiFetch<ComplaintSubmissionResponse>("/api/v1/student/complaints", {
    method: "POST",
    body: form,
    timeoutMs: 30000,
  });
}

export async function fetchStudentComplaintStats(): Promise<StudentComplaintStats> {
  return apiFetch<StudentComplaintStats>("/api/v1/student/complaints/stats");
}

export async function fetchStudentComplaints(
  query: StudentComplaintQuery = {}
): Promise<StudentComplaintListResponse> {
  const params = new URLSearchParams();
  if (query.search?.trim()) params.set("search", query.search.trim());
  if (query.category && query.category !== "all") params.set("category", query.category);
  if (query.status) params.set("status", query.status);
  if (query.page) params.set("page", String(query.page));
  if (query.page_size) params.set("page_size", String(query.page_size));
  const qs = params.toString();
  return apiFetch<StudentComplaintListResponse>(
    `/api/v1/student/complaints${qs ? `?${qs}` : ""}`
  );
}

export async function fetchStudentComplaintDetail(
  complaintReference: string
): Promise<StudentComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<StudentComplaintDetail>(`/api/v1/student/complaints/${encoded}`);
}

export async function fetchStudentComplaintHistory(
  complaintReference: string
): Promise<ComplaintStatusLog[]> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<ComplaintStatusLog[]>(
    `/api/v1/student/complaints/${encoded}/history`
  );
}

export async function confirmStudentComplaintResolution(
  complaintReference: string,
  payload: { rating: number; comments?: string; expected_version?: number }
): Promise<StudentComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<StudentComplaintDetail>(
    `/api/v1/student/complaints/${encoded}/confirm`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function reopenStudentComplaint(
  complaintReference: string,
  payload: { reason: string; expected_version?: number }
): Promise<StudentComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<StudentComplaintDetail>(
    `/api/v1/student/complaints/${encoded}/reopen`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function fetchManagementComplaintStats(): Promise<ManagementComplaintStats> {
  return apiFetch<ManagementComplaintStats>("/api/v1/management/complaints/stats");
}

export async function fetchOverdueManagementComplaints(
  page = 1,
  pageSize = 25
): Promise<ManagementComplaintListResponse> {
  return apiFetch<ManagementComplaintListResponse>(
    `/api/v1/management/complaints/overdue?page=${page}&page_size=${pageSize}`
  );
}

export async function fetchManagementComplaints(
  query: ManagementComplaintQuery = {}
): Promise<ManagementComplaintListResponse> {
  const params = new URLSearchParams();
  if (query.search?.trim()) params.set("search", query.search.trim());
  if (query.category && query.category !== "all") params.set("category", query.category);
  if (query.status) params.set("status", query.status);
  if (query.priority) params.set("priority", query.priority);
  if (query.department_id) params.set("department_id", String(query.department_id));
  if (query.building && query.building !== "all") params.set("building", query.building);
  if (query.facility_id) params.set("facility_id", String(query.facility_id));
  if (query.date_from) params.set("date_from", query.date_from);
  if (query.date_to) params.set("date_to", query.date_to);
  if (query.due_before) params.set("due_before", query.due_before);
  if (query.overdue_only) params.set("overdue_only", "true");
  if (query.escalation_level) {
    params.set("escalation_level", String(query.escalation_level));
  }
  if (query.sort_by) params.set("sort_by", query.sort_by);
  if (query.page) params.set("page", String(query.page));
  if (query.page_size) params.set("page_size", String(query.page_size));
  const qs = params.toString();
  return apiFetch<ManagementComplaintListResponse>(
    `/api/v1/management/complaints${qs ? `?${qs}` : ""}`
  );
}

export async function fetchManagementComplaintDetail(
  complaintReference: string
): Promise<ManagementComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<ManagementComplaintDetail>(
    `/api/v1/management/complaints/${encoded}`
  );
}

export async function reviewManagementComplaint(
  complaintReference: string,
  payload: {
    target_status: ComplaintStatus;
    comment?: string;
    expected_version?: number;
  }
): Promise<ManagementComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<ManagementComplaintDetail>(
    `/api/v1/management/complaints/${encoded}/review`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function updateManagementComplaintCategory(
  complaintReference: string,
  payload: { category: ComplaintCategory; comment?: string; expected_version?: number }
): Promise<ManagementComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<ManagementComplaintDetail>(
    `/api/v1/management/complaints/${encoded}/category`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function updateManagementComplaintPriority(
  complaintReference: string,
  payload: {
    priority: ComplaintPriority;
    reason: string;
    adjust_due_date_to_policy?: boolean;
    deadline_adjustment_reason?: string;
    expected_version?: number;
  }
): Promise<ManagementComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<ManagementComplaintDetail>(
    `/api/v1/management/complaints/${encoded}/priority`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function assignManagementComplaintDepartment(
  complaintReference: string,
  payload: { department_id: number; reason?: string; expected_version?: number }
): Promise<ManagementComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<ManagementComplaintDetail>(
    `/api/v1/management/complaints/${encoded}/assign`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function startManagementComplaintWork(
  complaintReference: string,
  payload: { comment?: string; expected_version?: number }
): Promise<ManagementComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<ManagementComplaintDetail>(
    `/api/v1/management/complaints/${encoded}/start`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function postManagementComplaintProgressNote(
  complaintReference: string,
  payload: { note: string; is_internal: boolean; expected_version?: number }
): Promise<ManagementComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<ManagementComplaintDetail>(
    `/api/v1/management/complaints/${encoded}/progress`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function resolveManagementComplaint(
  complaintReference: string,
  payload: {
    resolution_notes: string;
    expected_version?: number;
    files?: File[];
  }
): Promise<ManagementComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  const form = new FormData();
  form.append("resolution_notes", payload.resolution_notes);
  if (payload.expected_version !== undefined) {
    form.append("expected_version", String(payload.expected_version));
  }
  for (const file of payload.files ?? []) {
    form.append("files", file, file.name);
  }
  return apiFetch<ManagementComplaintDetail>(
    `/api/v1/management/complaints/${encoded}/resolve`,
    {
      method: "POST",
      body: form,
      timeoutMs: 30000,
    }
  );
}

export async function rejectManagementComplaint(
  complaintReference: string,
  payload: { reason: string; expected_version?: number }
): Promise<ManagementComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<ManagementComplaintDetail>(
    `/api/v1/management/complaints/${encoded}/reject`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function adminCloseManagementComplaint(
  complaintReference: string,
  payload: { reason: string; expected_version?: number }
): Promise<ManagementComplaintDetail> {
  const encoded = encodeURIComponent(complaintReference.trim().toUpperCase());
  return apiFetch<ManagementComplaintDetail>(
    `/api/v1/management/complaints/${encoded}/admin-close`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function fetchProtectedAttachmentBlob(
  downloadUrl: string
): Promise<{ blob: Blob; filename: string | null }> {
  return fetchApiBlob(downloadUrl);
}
