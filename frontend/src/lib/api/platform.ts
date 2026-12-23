import { apiFetch, downloadApiFile } from "@/lib/api/client";
import type {
  AnalyticsDashboardResponse,
  AnalyticsFilterQuery,
  EmailLogListResponse,
  NotificationListResponse,
  NotificationMarkReadResponse,
  PlatformSettings,
  PlatformSettingsUpdateRequest,
  ReportFormat,
  ReportsCatalogResponse,
  ReportType,
  SettingsAuditLogItem,
  StudentHelpStep,
} from "@/types/platform";

function buildQueryParams(filters: AnalyticsFilterQuery): URLSearchParams {
  const qs = new URLSearchParams();
  if (filters.range_preset) qs.set("range_preset", filters.range_preset);
  if (filters.date_from) qs.set("date_from", filters.date_from);
  if (filters.date_to) qs.set("date_to", filters.date_to);
  if (filters.category) qs.set("category", filters.category);
  if (filters.building) qs.set("building", filters.building);
  if (filters.facility_id) qs.set("facility_id", String(filters.facility_id));
  if (filters.department_id) qs.set("department_id", String(filters.department_id));
  if (filters.status) qs.set("status", filters.status);
  if (filters.priority) qs.set("priority", filters.priority);
  if (filters.sla_compliance) qs.set("sla_compliance", filters.sla_compliance);
  if (filters.escalation_level !== undefined) {
    qs.set("escalation_level", String(filters.escalation_level));
  }
  return qs;
}

export function fetchManagementAnalytics(
  filters: AnalyticsFilterQuery = {}
): Promise<AnalyticsDashboardResponse> {
  const qs = buildQueryParams(filters);
  const query = qs.toString();
  return apiFetch<AnalyticsDashboardResponse>(
    `/api/v1/management/analytics${query ? `?${query}` : ""}`
  );
}

export function fetchReportsCatalog(): Promise<ReportsCatalogResponse> {
  return apiFetch<ReportsCatalogResponse>("/api/v1/management/reports/catalog");
}

export async function downloadManagementReport(
  reportType: ReportType,
  exportFormat: ReportFormat,
  filters: AnalyticsFilterQuery = {}
): Promise<void> {
  const qs = buildQueryParams(filters);
  qs.set("report_type", reportType);
  qs.set("export_format", exportFormat);
  await downloadApiFile(
    `/api/v1/management/reports/export?${qs.toString()}`,
    `campus360_${reportType}.${exportFormat}`
  );
}

export function fetchManagementSettings(): Promise<PlatformSettings> {
  return apiFetch<PlatformSettings>("/api/v1/management/settings");
}

export function updateManagementSettings(
  payload: PlatformSettingsUpdateRequest
): Promise<PlatformSettings> {
  return apiFetch<PlatformSettings>("/api/v1/management/settings", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchSettingsAuditLogs(): Promise<SettingsAuditLogItem[]> {
  return apiFetch<SettingsAuditLogItem[]>("/api/v1/management/settings/audits");
}

export function fetchPortalNotifications(
  role: "student" | "management",
  options: { unread_only?: boolean; page?: number; page_size?: number } = {}
): Promise<NotificationListResponse> {
  const qs = new URLSearchParams();
  if (options.unread_only !== undefined) qs.set("unread_only", String(options.unread_only));
  if (options.page) qs.set("page", String(options.page));
  if (options.page_size) qs.set("page_size", String(options.page_size));
  const q = qs.toString();
  return apiFetch<NotificationListResponse>(
    `/api/v1/${role}/notifications${q ? `?${q}` : ""}`
  );
}

export function markPortalNotificationRead(
  role: "student" | "management",
  notificationId: number
): Promise<NotificationMarkReadResponse> {
  return apiFetch<NotificationMarkReadResponse>(
    `/api/v1/${role}/notifications/${notificationId}/read`,
    { method: "POST", body: JSON.stringify({}) }
  );
}

export function markAllPortalNotificationsRead(
  role: "student" | "management"
): Promise<NotificationMarkReadResponse> {
  return apiFetch<NotificationMarkReadResponse>(
    `/api/v1/${role}/notifications/read-all`,
    { method: "POST", body: JSON.stringify({}) }
  );
}

export function fetchEmailDeliveryLogs(): Promise<EmailLogListResponse> {
  return apiFetch<EmailLogListResponse>("/api/v1/management/notifications/email-logs");
}

export function processNotificationsAndEmails(): Promise<Record<string, number>> {
  return apiFetch<Record<string, number>>(
    "/api/v1/management/notifications/process",
    { method: "POST", body: JSON.stringify({}) }
  );
}

export function fetchStudentHelpSteps(): Promise<StudentHelpStep[]> {
  return apiFetch<StudentHelpStep[]>("/api/v1/student/help");
}
