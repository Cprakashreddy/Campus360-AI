import type { ComplaintSummary } from "@/types/complaint";

export type UserRole = "student" | "management";

export interface StudentSessionUser {
  id: number;
  roll_number: string;
  full_name: string;
  department: string;
  academic_year: number;
  section: string;
  institutional_email: string | null;
  is_active: boolean;
  is_demo_record: boolean;
}

export interface ManagementSessionUser {
  id: number;
  staff_id: string;
  username: string | null;
  email: string;
  full_name: string;
  department: string;
  role_title: string;
  is_active: boolean;
  is_demo_record: boolean;
}

export interface AuthSessionResponse {
  authenticated: boolean;
  role: UserRole;
  auth_mode: "demo" | "production";
  csrf_token: string;
  expires_at: string;
  student: StudentSessionUser | null;
  management: ManagementSessionUser | null;
}

export interface UpcomingFeatureInfo {
  key: string;
  title: string;
  phase: string;
  description: string;
}

export interface StudentComplaintStatsSummary {
  total_complaints: number;
  pending_complaints: number;
  in_progress_complaints: number;
  resolved_complaints: number;
}

export interface StudentDashboardResponse {
  student: StudentSessionUser;
  stats?: StudentComplaintStatsSummary;
  unread_notifications_count?: number;
  recent_complaints?: ComplaintSummary[];
  upcoming_modules: UpcomingFeatureInfo[];
}
