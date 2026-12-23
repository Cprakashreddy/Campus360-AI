export const APP_CONFIG = {
  appName: process.env.NEXT_PUBLIC_APP_NAME || "Campus360 AI",
  tagline: "Scan. Report. Resolve.",
  apiBaseUrl: (process.env.NEXT_PUBLIC_API_BASE_URL || "").replace(/\/+$/, ""),
  authMode: (process.env.NEXT_PUBLIC_AUTH_MODE === "production" ? "production" : "demo") as
    | "demo"
    | "production",
} as const;
