import { apiFetch } from "@/lib/api/client";
import type { ComplaintPriority } from "@/types/complaint";
import type {
  CategoryMappingItem,
  DepartmentItem,
  DepartmentListResponse,
  EscalationCheckResult,
  SLAPolicyItem,
} from "@/types/operations";

export async function fetchDepartments(
  params: { search?: string; status?: "all" | "active" | "inactive" } = {}
): Promise<DepartmentListResponse> {
  const qs = new URLSearchParams();
  if (params.search?.trim()) qs.set("search", params.search.trim());
  if (params.status && params.status !== "all") qs.set("status", params.status);
  const suffix = qs.toString();
  return apiFetch<DepartmentListResponse>(
    `/api/v1/management/departments${suffix ? `?${suffix}` : ""}`
  );
}

export async function createDepartment(payload: {
  department_name: string;
  department_code: string;
  description?: string | null;
  contact_name?: string | null;
  contact_email?: string | null;
  is_active?: boolean;
}): Promise<DepartmentItem> {
  return apiFetch<DepartmentItem>("/api/v1/management/departments", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateDepartment(
  departmentId: number,
  payload: {
    department_name?: string;
    department_code?: string;
    description?: string | null;
    contact_name?: string | null;
    contact_email?: string | null;
  }
): Promise<DepartmentItem> {
  return apiFetch<DepartmentItem>(`/api/v1/management/departments/${departmentId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function updateDepartmentStatus(
  departmentId: number,
  isActive: boolean
): Promise<DepartmentItem> {
  return apiFetch<DepartmentItem>(
    `/api/v1/management/departments/${departmentId}/status`,
    {
      method: "PATCH",
      body: JSON.stringify({ is_active: isActive }),
    }
  );
}

export async function updateCategoryMapping(
  category: string,
  payload: {
    department_id: number;
    rule_notes?: string | null;
    is_active?: boolean;
  }
): Promise<CategoryMappingItem> {
  const encoded = encodeURIComponent(category);
  return apiFetch<CategoryMappingItem>(
    `/api/v1/management/departments/mappings/${encoded}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function fetchSlaPolicies(): Promise<SLAPolicyItem[]> {
  return apiFetch<SLAPolicyItem[]>("/api/v1/management/sla-policies");
}

export async function updateSlaPolicy(
  priority: ComplaintPriority,
  payload: {
    target_hours: number;
    escalation_step_hours: number;
    is_active: boolean;
    notes?: string | null;
  }
): Promise<SLAPolicyItem> {
  return apiFetch<SLAPolicyItem>(`/api/v1/management/sla-policies/${priority}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function triggerEscalationCheck(): Promise<EscalationCheckResult> {
  return apiFetch<EscalationCheckResult>("/api/v1/management/escalations/check", {
    method: "POST",
  });
}
