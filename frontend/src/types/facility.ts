export const SUPPORTED_FACILITY_TYPES = [
  "Classroom",
  "Computer Laboratory",
  "Engineering Laboratory",
  "Library",
  "Washroom",
  "Seminar Hall",
  "Canteen",
  "Hostel",
  "Auditorium",
  "Sports Facility",
  "Drinking Water Facility",
  "Parking Area",
  "Administrative Office",
  "Other",
] as const;

export type FacilityTypeName = (typeof SUPPORTED_FACILITY_TYPES)[number];

export interface FacilityRecordItem {
  id: number;
  facility_code: string;
  facility_name: string;
  block_name: string;
  floor_label: string;
  room_number: string;
  facility_type: string;
  department: string | null;
  description: string | null;
  is_active: boolean;
  qr_target_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface FacilityListResponse {
  items: FacilityRecordItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  blocks: string[];
  facility_types: string[];
}

export interface FacilityTypeStat {
  facility_type: string;
  total: number;
  active: number;
  inactive: number;
}

export interface FacilityStatsResponse {
  total_facilities: number;
  active_facilities: number;
  inactive_facilities: number;
  total_buildings: number;
  classrooms_count: number;
  laboratories_count: number;
  type_breakdown: FacilityTypeStat[];
}

export interface FacilityCreatePayload {
  facility_name: string;
  block_name: string;
  floor_label: string;
  room_number: string;
  facility_type: string;
  department?: string | null;
  description?: string | null;
  is_active: boolean;
}

export interface FacilityUpdatePayload {
  facility_name?: string;
  block_name?: string;
  floor_label?: string;
  room_number?: string;
  facility_type?: string;
  department?: string | null;
  description?: string | null;
  is_active?: boolean;
}

export interface FacilityImportPreviewRow {
  row_number: number;
  facility_name: string;
  block_name: string;
  floor_label: string;
  room_number: string;
  facility_type: string;
  department: string | null;
  description: string | null;
  is_active: boolean;
  status: "valid" | "duplicate" | "error";
  error_message: string | null;
}

export interface FacilityImportSummary {
  dry_run: boolean;
  file_type: "csv" | "xlsx";
  total_rows: number;
  valid_rows: number;
  imported_count: number;
  skipped_count: number;
  error_count: number;
  errors: Array<{
    row_number: number;
    roll_number: string | null;
    field: string;
    message: string;
  }>;
  preview_rows: FacilityImportPreviewRow[];
}

export interface PrintLabelItem {
  facility: FacilityRecordItem;
  target_url: string;
  svg_markup: string;
}

export interface PrintSheetResponse {
  items: PrintLabelItem[];
}

export interface StudentFacilityOut {
  facility_code: string;
  facility_name: string;
  block_name: string;
  floor_label: string;
  room_number: string;
  facility_type: string;
  department: string | null;
  description: string | null;
  is_active: boolean;
}
