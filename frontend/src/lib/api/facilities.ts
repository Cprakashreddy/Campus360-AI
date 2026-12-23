import {
  apiFetch,
  downloadApiFile,
  downloadApiPostFile,
  fetchApiBlob,
} from "@/lib/api/client";
import type {
  FacilityCreatePayload,
  FacilityImportSummary,
  FacilityListResponse,
  FacilityRecordItem,
  FacilityStatsResponse,
  FacilityUpdatePayload,
  PrintSheetResponse,
  StudentFacilityOut,
} from "@/types/facility";

export interface FacilityQueryParams {
  search?: string;
  facilityType?: string;
  blockName?: string;
  status?: "all" | "active" | "inactive";
  page?: number;
  pageSize?: number;
}

export async function fetchFacilityStats(): Promise<FacilityStatsResponse> {
  return apiFetch<FacilityStatsResponse>("/api/v1/management/facilities/stats");
}

export async function fetchFacilities(
  params: FacilityQueryParams = {}
): Promise<FacilityListResponse> {
  const query = new URLSearchParams();
  if (params.search?.trim()) query.set("search", params.search.trim());
  if (params.facilityType && params.facilityType !== "all") {
    query.set("facility_type", params.facilityType);
  }
  if (params.blockName && params.blockName !== "all") {
    query.set("block_name", params.blockName);
  }
  if (params.status) query.set("status", params.status);
  query.set("page", String(params.page || 1));
  query.set("page_size", String(params.pageSize || 15));

  return apiFetch<FacilityListResponse>(
    `/api/v1/management/facilities?${query.toString()}`
  );
}

export async function createFacilityRecord(
  payload: FacilityCreatePayload
): Promise<FacilityRecordItem> {
  return apiFetch<FacilityRecordItem>("/api/v1/management/facilities", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateFacilityRecord(
  facilityId: number,
  payload: FacilityUpdatePayload
): Promise<FacilityRecordItem> {
  return apiFetch<FacilityRecordItem>(`/api/v1/management/facilities/${facilityId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function updateFacilityStatus(
  facilityId: number,
  isActive: boolean
): Promise<FacilityRecordItem> {
  return apiFetch<FacilityRecordItem>(
    `/api/v1/management/facilities/${facilityId}/status`,
    {
      method: "PATCH",
      body: JSON.stringify({ is_active: isActive }),
    }
  );
}

export async function uploadFacilityImportFile(
  file: File,
  dryRun: boolean
): Promise<FacilityImportSummary> {
  const formData = new FormData();
  formData.append("file", file);
  return apiFetch<FacilityImportSummary>(
    `/api/v1/management/facilities/import?dry_run=${dryRun ? "true" : "false"}`,
    {
      method: "POST",
      body: formData,
      timeoutMs: 25000,
    }
  );
}

export async function downloadFacilityTemplate(format: "csv" | "xlsx"): Promise<void> {
  const fallback =
    format === "xlsx"
      ? "campus360_facility_import_template.xlsx"
      : "campus360_facility_import_template.csv";
  await downloadApiFile(
    `/api/v1/management/facilities/import-template?format=${format}`,
    fallback
  );
}

export async function fetchFacilityQrBlobUrl(
  facilityId: number,
  format: "png" | "svg" = "png"
): Promise<string> {
  const { blob } = await fetchApiBlob(
    `/api/v1/management/facilities/${facilityId}/qr?format=${format}&download=false`
  );
  return URL.createObjectURL(blob);
}

export async function downloadFacilityQrFile(
  facilityId: number,
  facilityCode: string,
  format: "png" | "svg"
): Promise<void> {
  await downloadApiFile(
    `/api/v1/management/facilities/${facilityId}/qr?format=${format}&download=true`,
    `campus360-qr-${facilityCode}.${format}`
  );
}

export async function downloadBulkFacilityQrZip(
  facilityIds: number[],
  format: "png" | "svg" = "png"
): Promise<void> {
  await downloadApiPostFile(
    "/api/v1/management/facilities/qr/bulk",
    { facility_ids: facilityIds, format },
    `campus360_facility_qr_codes_${format}.zip`
  );
}

export async function fetchFacilityPrintSheet(
  facilityIds: number[]
): Promise<PrintSheetResponse> {
  return apiFetch<PrintSheetResponse>("/api/v1/management/facilities/qr/print-sheet", {
    method: "POST",
    body: JSON.stringify({ facility_ids: facilityIds, format: "svg" }),
    timeoutMs: 20000,
  });
}

export async function fetchStudentFacilityByCode(
  facilityCode: string
): Promise<StudentFacilityOut> {
  return apiFetch<StudentFacilityOut>(
    `/api/v1/student/facilities/${encodeURIComponent(facilityCode)}`
  );
}
