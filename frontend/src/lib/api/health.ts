import { apiFetch } from "@/lib/api/client";
import type { HealthResponse } from "@/types/health";

export async function fetchBackendHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/api/v1/health");
}
