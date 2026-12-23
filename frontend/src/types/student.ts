export interface StudentRecordItem {
  id: number;
  roll_number: string;
  full_name: string;
  department: string;
  academic_year: number;
  section: string;
  institutional_email: string | null;
  is_active: boolean;
  is_demo_record: boolean;
  has_demo_pin: boolean;
  created_at: string;
  updated_at: string;
}

export interface StudentListResponse {
  items: StudentRecordItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  departments: string[];
}

export interface DepartmentStat {
  department: string;
  total: number;
  active: number;
  inactive: number;
}

export interface ManagementStatsResponse {
  total_students: number;
  active_students: number;
  inactive_students: number;
  total_departments: number;
  department_breakdown: DepartmentStat[];
}

export interface StudentCreatePayload {
  roll_number: string;
  full_name: string;
  department: string;
  academic_year: number;
  section: string;
  institutional_email?: string | null;
  is_active: boolean;
}

export interface StudentUpdatePayload {
  roll_number?: string;
  full_name?: string;
  department?: string;
  academic_year?: number;
  section?: string;
  institutional_email?: string | null;
  is_active?: boolean;
}

export interface ImportRowError {
  row_number: number;
  roll_number: string | null;
  field: string;
  message: string;
}

export interface ImportPreviewRow {
  row_number: number;
  roll_number: string;
  full_name: string;
  department: string;
  academic_year: number | null;
  section: string;
  institutional_email: string | null;
  is_active: boolean;
  status: "valid" | "duplicate" | "error";
  error_message: string | null;
}

export interface StudentImportSummary {
  dry_run: boolean;
  file_type: "csv" | "xlsx";
  total_rows: number;
  valid_rows: number;
  imported_count: number;
  skipped_count: number;
  error_count: number;
  errors: ImportRowError[];
  preview_rows: ImportPreviewRow[];
}
