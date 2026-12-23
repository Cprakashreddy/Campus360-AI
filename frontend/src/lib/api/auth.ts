import { apiFetch, setClientCsrfToken } from "@/lib/api/client";
import type { AuthSessionResponse } from "@/types/auth";

export async function loginStudent(
  rollNumber: string,
  pin: string
): Promise<AuthSessionResponse> {
  const data = await apiFetch<AuthSessionResponse>("/api/v1/auth/student/login", {
    method: "POST",
    body: JSON.stringify({ roll_number: rollNumber, pin }),
  });
  setClientCsrfToken(data.csrf_token);
  return data;
}

export async function loginManagement(
  identifier: string,
  password: string
): Promise<AuthSessionResponse> {
  const data = await apiFetch<AuthSessionResponse>("/api/v1/auth/management/login", {
    method: "POST",
    body: JSON.stringify({ identifier, password }),
  });
  setClientCsrfToken(data.csrf_token);
  return data;
}

export async function fetchCurrentSession(): Promise<AuthSessionResponse> {
  const data = await apiFetch<AuthSessionResponse>("/api/v1/auth/me");
  setClientCsrfToken(data.csrf_token);
  return data;
}

export async function logoutSession(): Promise<void> {
  try {
    await apiFetch<{ message: string }>("/api/v1/auth/logout", {
      method: "POST",
    });
  } finally {
    setClientCsrfToken("");
  }
}
