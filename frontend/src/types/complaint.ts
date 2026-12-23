export const COMPLAINT_CATEGORIES = [
  "Electrical",
  "IT and Internet",
  "Laboratory Equipment",
  "Water Supply",
  "Cleanliness and Sanitation",
  "Classroom Furniture",
  "Infrastructure",
  "Canteen",
  "Hostel",
  "Library",
  "Safety and Security",
  "Other",
] as const;

export type ComplaintCategory = (typeof COMPLAINT_CATEGORIES)[number];

export type ComplaintStatus =
  | "submitted"
  | "under_review"
  | "assigned"
  | "in_progress"
  | "resolved"
  | "reopened"
  | "closed"
  | "rejected";

export type ComplaintPriority = "low" | "medium" | "high" | "critical";

export const COMPLAINT_STATUS_OPTIONS: Array<{ value: ComplaintStatus; label: string }> = [
  { value: "submitted", label: "Submitted" },
  { value: "under_review", label: "Under Review" },
  { value: "assigned", label: "Assigned" },
  { value: "in_progress", label: "In Progress" },
  { value: "resolved", label: "Resolved" },
  { value: "reopened", label: "Reopened" },
  { value: "closed", label: "Closed" },
  { value: "rejected", label: "Rejected" },
];

export const COMPLAINT_PRIORITY_OPTIONS: Array<{
  value: ComplaintPriority;
  label: string;
}> = [
  { value: "critical", label: "Critical" },
  { value: "high", label: "High" },
  { value: "medium", label: "Medium" },
  { value: "low", label: "Low" },
];

export interface ComplaintLocationSnapshot {
  facility_id: number;
  facility_code: string;
  facility_name: string;
  block_name: string;
  floor_label: string;
  room_number: string;
  facility_type: string;
}

export interface ComplaintAttachment {
  id: number;
  original_filename: string;
  mime_type: string;
  file_size: number;
  evidence_stage: string;
  uploader_role: string;
  created_at: string;
  download_url: string;
}

export interface ComplaintStatusLog {
  id: number;
  event_type: string;
  from_status: ComplaintStatus | null;
  from_status_label: string | null;
  to_status: ComplaintStatus;
  to_status_label: string;
  actor_role: string;
  actor_display: string | null;
  comment: string | null;
  created_at: string;
}

export interface ComplaintProgressNote {
  id: number;
  author_display: string;
  is_internal: boolean;
  note: string;
  created_at: string;
}

export interface ComplaintFeedback {
  id: number;
  rating: number;
  comments: string | null;
  created_at: string;
}

export interface ComplaintStudentSummary {
  id: number;
  roll_number: string;
  full_name: string;
  department: string;
  academic_year: number;
  section: string;
  institutional_email: string | null;
}

export interface DepartmentRecommendation {
  department_id: number | null;
  department_name: string;
  department_code: string | null;
  department_is_active: boolean;
  source: "rule_category_mapping" | "rule_facility_default" | "rule_sensitive_safety";
  is_ai_generated: boolean;
  explanation: string;
}

export interface ComplaintEscalationItem {
  id: number;
  sla_cycle: number;
  escalation_level: number;
  trigger_source: string;
  reason: string;
  escalated_at: string;
}

export interface ComplaintSummary {
  complaint_reference: string;
  version: number;
  title: string;
  category: string;
  status: ComplaintStatus;
  status_label: string;
  priority: ComplaintPriority;
  priority_label: string;
  is_sensitive: boolean;
  requires_immediate_attention: boolean;
  assigned_department_id: number | null;
  assigned_department: string | null;
  sla_cycle: number;
  original_due_at: string | null;
  due_at: string | null;
  is_overdue: boolean;
  escalation_level: number;
  reopened_count: number;
  is_admin_closed: boolean;
  location: ComplaintLocationSnapshot;
  attachment_count: number;
  created_at: string;
  updated_at: string;
}

export interface ManagementComplaintSummary extends ComplaintSummary {
  student: ComplaintStudentSummary;
}

export interface StudentComplaintDetail extends ComplaintSummary {
  description: string;
  student: ComplaintStudentSummary;
  attachments: ComplaintAttachment[];
  resolution_attachments: ComplaintAttachment[];
  status_history: ComplaintStatusLog[];
  student_updates: ComplaintProgressNote[];
  resolution_notes: string | null;
  assigned_at: string | null;
  started_at: string | null;
  resolved_at: string | null;
  student_confirmed_at: string | null;
  closed_at: string | null;
  deadline_adjustment_reason: string | null;
  last_escalated_at: string | null;
  reopen_reason: string | null;
  rejected_reason: string | null;
  admin_closed_reason: string | null;
  feedback: ComplaintFeedback | null;
}

export interface ManagementComplaintDetail extends StudentComplaintDetail {
  department_recommendation: DepartmentRecommendation;
  internal_notes: ComplaintProgressNote[];
  escalations: ComplaintEscalationItem[];
  allowed_next_statuses: ComplaintStatus[];
  can_assign_department: boolean;
  can_start_work: boolean;
  can_resolve: boolean;
  can_reject: boolean;
  can_admin_close: boolean;
  current_facility_is_active: boolean;
}

export interface ComplaintSubmissionResponse {
  idempotent_replay: boolean;
  complaint: StudentComplaintDetail;
}

export interface StudentComplaintStats {
  total_complaints: number;
  pending_complaints: number;
  in_progress_complaints: number;
  resolved_complaints: number;
}

export interface StudentComplaintListResponse {
  items: ComplaintSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface FacilityFilterOption {
  id: number;
  facility_code: string;
  facility_name: string;
  block_name: string;
}

export interface DepartmentFilterOption {
  id: number;
  department_code: string;
  department_name: string;
  is_active: boolean;
}

export interface ManagementComplaintListResponse {
  items: ManagementComplaintSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  buildings: string[];
  facilities: FacilityFilterOption[];
  departments: DepartmentFilterOption[];
  categories: string[];
}

export interface BreakdownCountItem {
  label: string;
  count: number;
}

export interface FacilityBreakdownCountItem {
  facility_id: number;
  facility_code: string;
  facility_name: string;
  block_name: string;
  count: number;
}

export interface DepartmentWorkloadItem {
  department_id: number;
  department_name: string;
  department_code: string;
  is_active: boolean;
  total_assigned: number;
  active_count: number;
  resolved_or_closed_count: number;
  overdue_count: number;
}

export interface ManagementFeedbackSummary {
  complaint_reference: string;
  title: string;
  category: string;
  department_name: string | null;
  rating: number;
  comments: string | null;
  created_at: string;
}

export interface ManagementComplaintStats {
  total_complaints: number;
  submitted_count: number;
  under_review_count: number;
  assigned_count: number;
  in_progress_count: number;
  resolved_count: number;
  reopened_count: number;
  closed_count: number;
  rejected_count: number;
  overdue_count: number;
  critical_count: number;
  escalated_count: number;
  average_resolution_hours: number | null;
  resolution_rate_percent: number | null;
  average_satisfaction_rating: number | null;
  feedback_count: number;
  category_breakdown: BreakdownCountItem[];
  facility_breakdown: FacilityBreakdownCountItem[];
  status_breakdown: BreakdownCountItem[];
  department_workload: DepartmentWorkloadItem[];
  recent_complaints: ComplaintSummary[];
  overdue_complaints: ManagementComplaintSummary[];
  critical_complaints: ManagementComplaintSummary[];
  recent_resolved_complaints: ManagementComplaintSummary[];
  recent_feedback: ManagementFeedbackSummary[];
}

export interface StudentComplaintQuery {
  search?: string;
  category?: string;
  status?: ComplaintStatus | "";
  page?: number;
  page_size?: number;
}

export type ComplaintSortBy =
  | "newest"
  | "oldest"
  | "highest_priority"
  | "nearest_deadline";

export interface ManagementComplaintQuery {
  search?: string;
  category?: string;
  status?: ComplaintStatus | "";
  priority?: ComplaintPriority | "";
  department_id?: number | "";
  building?: string;
  facility_id?: number | "";
  date_from?: string;
  date_to?: string;
  due_before?: string;
  overdue_only?: boolean;
  escalation_level?: number | "";
  sort_by?: ComplaintSortBy;
  page?: number;
  page_size?: number;
}
