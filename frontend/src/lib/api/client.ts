import { APP_CONFIG } from "@/lib/config";

export class ApiClientError extends Error {
  status: number;

  constructor(message: string, status = 0) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
  }
}

let inMemoryCsrfToken = "";

export function setClientCsrfToken(token: string): void {
  inMemoryCsrfToken = token || "";
}

function readCookie(name: string): string {
  if (typeof document === "undefined") {
    return "";
  }
  const prefix = `${encodeURIComponent(name)}=`;
  const parts = document.cookie.split(";");
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return "";
}

export function getActiveCsrfToken(): string {
  return readCookie("campus360_csrf") || inMemoryCsrfToken;
}

export function buildApiUrl(path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${APP_CONFIG.apiBaseUrl}${normalizedPath}`;
}

async function extractErrorDetail(response: Response): Promise<string> {
  const data = await response.json().catch(() => null);
  let detail = `Request failed with status ${response.status}`;
  if (data && typeof data === "object" && "detail" in data) {
    const rawDetail = (data as { detail: unknown }).detail;
    if (typeof rawDetail === "string") {
      detail = rawDetail;
    } else if (Array.isArray(rawDetail) && rawDetail.length > 0) {
      const first = rawDetail[0] as { msg?: string };
      if (first?.msg) {
        detail = first.msg;
      }
    }
  }
  return detail;
}

function buildRequestHeaders(
  headers: HeadersInit | undefined,
  method: string,
  body: BodyInit | null | undefined,
  accept: string
): Headers {
  const isMutating = !["GET", "HEAD", "OPTIONS"].includes(method);
  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
  const requestHeaders = new Headers(headers);

  if (!requestHeaders.has("Accept")) {
    requestHeaders.set("Accept", accept);
  }
  if (!isFormData && body !== undefined && !requestHeaders.has("Content-Type")) {
    requestHeaders.set("Content-Type", "application/json");
  }
  if (isMutating) {
    const csrfToken = getActiveCsrfToken();
    if (csrfToken && !requestHeaders.has("X-CSRF-Token")) {
      requestHeaders.set("X-CSRF-Token", csrfToken);
    }
  }
  return requestHeaders;
}

function triggerBrowserDownload(blob: Blob, filename: string): void {
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1500);
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { timeoutMs?: number } = {}
): Promise<T> {
  const { timeoutMs = 10000, headers, method = "GET", body, ...rest } = options;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
  const upperMethod = method.toUpperCase();

  try {
    const response = await fetch(buildApiUrl(path), {
      ...rest,
      method: upperMethod,
      body,
      credentials: "include",
      signal: controller.signal,
      headers: buildRequestHeaders(headers, upperMethod, body, "application/json"),
      cache: "no-store",
    });

    if (!response.ok) {
      throw new ApiClientError(await extractErrorDetail(response), response.status);
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    if (error instanceof Error && error.name === "AbortError") {
      throw new ApiClientError("Backend request timed out.", 408);
    }
    throw new ApiClientError("Unable to reach FastAPI backend.", 0);
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function fetchApiBlob(
  path: string,
  options: RequestInit & { timeoutMs?: number } = {}
): Promise<{ blob: Blob; filename: string | null }> {
  const { timeoutMs = 15000, headers, method = "GET", body, ...rest } = options;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
  const upperMethod = method.toUpperCase();

  try {
    const response = await fetch(buildApiUrl(path), {
      ...rest,
      method: upperMethod,
      body,
      credentials: "include",
      signal: controller.signal,
      headers: buildRequestHeaders(headers, upperMethod, body, "*/*"),
      cache: "no-store",
    });

    if (!response.ok) {
      throw new ApiClientError(await extractErrorDetail(response), response.status);
    }

    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition") || "";
    const match = /filename="?([^";]+)"?/i.exec(disposition);
    return { blob, filename: match?.[1] || null };
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    if (error instanceof Error && error.name === "AbortError") {
      throw new ApiClientError("Download request timed out.", 408);
    }
    throw new ApiClientError("Unable to reach FastAPI backend.", 0);
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function downloadApiFile(path: string, fallbackFilename: string): Promise<void> {
  const { blob, filename } = await fetchApiBlob(path, { method: "GET" });
  triggerBrowserDownload(blob, filename || fallbackFilename);
}

export async function downloadApiPostFile(
  path: string,
  payload: unknown,
  fallbackFilename: string
): Promise<void> {
  const { blob, filename } = await fetchApiBlob(path, {
    method: "POST",
    body: JSON.stringify(payload),
    timeoutMs: 25000,
  });
  triggerBrowserDownload(blob, filename || fallbackFilename);
}
