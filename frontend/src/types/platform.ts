import type { ComplaintPriority, ComplaintStatus } from "@/types/complaint";

export type RangePreset =
  | "today"
  | "7d"
  | "30d"
  | "90d"
  | "academic_period"
  | "custom"
  | "all";

export type ReportType =
  | "complete_summary"
  | "department_performance"
  | "building_facility"
  | "sla_compliance"
  | "overdue_complaints"
  | "student_satisfaction"
  | "monthly_management"
  | "ai_performance";

export type ReportFormat = "csv" | "xlsx" | "pdf";

export interface AnalyticsKPI {
  total_complaints: number;
  open_complaints: number;
  new_complaints: number;
  under_review_complaints: number;
  in_progress_complaints: number;
  resolved_complaints: number;
  closed_complaints: number;
  student_confirmed_closures: number;
  administrative_closures: number;
  reopened_complaints: number;
  rejected_complaints: number;
  overdue_complaints: number;
  critical_complaints: number;
  resolution_rate_percent: number | null;
  avg_resolution_hours: number | null;
  median_resolution_hours: number | null;
  sla_compliance_rate_percent: number | null;
  avg_satisfaction_rating: number | null;
  feedback_count: number;
}

export interface TrendPoint {
  bucket_label: string;
  reported: number;
  resolved: number;
}

export interface LabelCountPoint {
  label: string;
  count: number;
}

export interface DepartmentPerfPoint {
  department: string;
  assigned: number;
  resolved: number;
  pending: number;
  overdue: number;
}

export interface SlaComplianceBreakdown {
  resolved_within_sla: number;
  resolved_after_sla: number;
  open_within_sla: number;
  open_overdue: number;
  no_sla_policy: number;
}

export interface ResolutionBucket {
  bucket: string;
  count: number;
}

export interface StarRatingPoint {
  stars: number;
  label: string;
  count: number;
}

export interface ReopenBreakdownPoint {
  category: string;
  reopened_tickets: number;
  total_reopen_events: number;
}

export interface FacilityHealthItem {
  facility_id: number;
  facility_code: string;
  facility_name: string;
  block_name: string;
  floor_label: string;
  room_number: string;
  facility_type: string;
  total_complaints: number;
  open_complaints: number;
  overdue_complaints: number;
  critical_open: number;
  electrical_issues: number;
  internet_issues: number;
  lab_equipment_issues: number;
  avg_resolution_hours: number | null;
  health_status: "good" | "attention_required" | "high_maintenance_workload";
  health_label: string;
}

export interface BuildingIntensityItem {
  block_name: string;
  total_complaints: number;
  open_complaints: number;
  overdue_complaints: number;
  electrical_issues: number;
  internet_issues: number;
  lab_equipment_issues: number;
  health_status: "good" | "attention_required" | "high_maintenance_workload";
}

export interface CampusInfrastructureIntelligence {
  health_formula_explanation: string;
  top_reported_locations: FacilityHealthItem[];
  buildings: BuildingIntensityItem[];
  recurring_electrical_locations: FacilityHealthItem[];
  recurring_internet_locations: FacilityHealthItem[];
  recurring_lab_equipment_locations: FacilityHealthItem[];
  repeated_complaint_facilities: FacilityHealthItem[];
  locations_needing_attention: FacilityHealthItem[];
}

export interface AnalyticsFilterOptions {
  buildings: string[];
  categories: string[];
  departments: Array<{ id: number; name: string }>;
  facilities: Array<{ id: number; label: string; block_name: string }>;
  academic_period_label: string;
  academic_period_start: string | null;
  academic_period_end: string | null;
}

export interface AnalyticsDashboardResponse {
  range_preset: RangePreset;
  effective_from: string | null;
  effective_to: string | null;
  granularity: "day" | "week" | "month";
  empty_data: boolean;
  sensitive_excluded_notice: string;
  kpis: AnalyticsKPI;
  trends: TrendPoint[];
  categories: LabelCountPoint[];
  statuses: LabelCountPoint[];
  departments: DepartmentPerfPoint[];
  buildings: LabelCountPoint[];
  priorities: LabelCountPoint[];
  sla_compliance: SlaComplianceBreakdown;
  resolution_distribution: ResolutionBucket[];
  satisfaction_distribution: StarRatingPoint[];
  reopen_analysis: ReopenBreakdownPoint[];
  infrastructure: CampusInfrastructureIntelligence;
  filter_options: AnalyticsFilterOptions;
}

export interface NotificationItem {
  id: number;
  notification_type: string;
  title: string;
  message: string;
  complaint_reference: string | null;
  is_sensitive_complaint: boolean;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  unread_count: number;
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: NotificationItem[];
}

export interface NotificationMarkReadResponse {
  updated_count: number;
  unread_count: number;
}

export interface EmailDeliveryLogItem {
  id: number;
  recipient_role: string;
  recipient_email_masked: string;
  event_type: string;
  subject: string;
  body_preview: string;
  complaint_reference: string | null;
  delivery_mode: string;
  status: string;
  attempts: number;
  last_error: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface EmailLogListResponse {
  smtp_enabled: boolean;
  smtp_delivery_mode: string;
  total: number;
  items: EmailDeliveryLogItem[];
}

export interface PlatformSettings {
  institution_name: string;
  institution_short_code: string;
  institution_logo_url: string | null;
  academic_period_label: string;
  academic_period_start: string | null;
  academic_period_end: string | null;
  enable_in_app_notifications: boolean;
  enable_email_notifications: boolean;
  sla_warning_hours_before: number;
  ai_confidence_threshold: number;
  ai_duplicate_threshold: number;
  ai_fallback_duplicate_threshold: number;
  updated_at: string;
  smtp_enabled: boolean;
  smtp_real_delivery_allowed: boolean;
  rate_limit_backend: string;
  redis_configured: boolean;
  oidc_configured: boolean;
  security_headers_enabled: boolean;
  hsts_enabled: boolean;
}

export interface PlatformSettingsUpdateRequest {
  institution_name: string;
  institution_short_code: string;
  institution_logo_url: string | null;
  academic_period_label: string;
  academic_period_start: string | null;
  academic_period_end: string | null;
  enable_in_app_notifications: boolean;
  enable_email_notifications: boolean;
  sla_warning_hours_before: number;
  ai_confidence_threshold: number;
  ai_duplicate_threshold: number;
  ai_fallback_duplicate_threshold: number;
}

export interface SettingsAuditLogItem {
  id: number;
  actor_display: string;
  changed_fields: Record<string, unknown> | null;
  summary: string;
  created_at: string;
}

export interface ReportCatalogItem {
  report_type: ReportType;
  title: string;
  description: string;
  privacy_note: string;
}

export interface ReportAuditLogItem {
  id: number;
  actor_display: string;
  report_type: string;
  export_format: string;
  filters: Record<string, unknown> | null;
  row_count: number;
  filename: string;
  created_at: string;
}

export interface ReportsCatalogResponse {
  report_types: ReportCatalogItem[];
  recent_report_audits: ReportAuditLogItem[];
}

export interface StudentHelpStep {
  step: number;
  title: string;
  detail: string;
}

export interface AnalyticsFilterQuery {
  range_preset?: RangePreset;
  date_from?: string;
  date_to?: string;
  category?: string;
  building?: string;
  facility_id?: number;
  department_id?: number;
  status?: ComplaintStatus;
  priority?: ComplaintPriority;
  sla_compliance?: "all" | "within_sla" | "overdue";
  escalation_level?: number;
}
