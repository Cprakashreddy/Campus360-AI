import type { ComplaintPriority } from "@/types/complaint";

export interface DepartmentItem {
  id: number;
  department_name: string;
  department_code: string;
  description: string | null;
  contact_name: string | null;
  contact_email: string | null;
  is_active: boolean;
  assigned_complaints_count: number;
  active_complaints_count: number;
  created_at: string;
  updated_at: string;
}

export interface CategoryMappingItem {
  id: number;
  category: string;
  department_id: number;
  department_name: string;
  department_code: string;
  department_is_active: boolean;
  rule_notes: string | null;
  is_active: boolean;
  updated_at: string;
}

export interface DepartmentListResponse {
  items: DepartmentItem[];
  total: number;
  mappings: CategoryMappingItem[];
}

export interface SLAPolicyItem {
  id: number;
  priority: ComplaintPriority;
  priority_label: string;
  target_hours: number;
  escalation_step_hours: number;
  is_active: boolean;
  notes: string | null;
  updated_at: string;
}

export interface EscalationCheckResult {
  checked_complaints: number;
  newly_escalated_count: number;
  level1_triggered: number;
  level2_triggered: number;
  level3_triggered: number;
  checked_at: string;
}
