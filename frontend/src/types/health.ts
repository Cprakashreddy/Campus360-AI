export interface DatabaseHealth {
  status: "connected" | "error";
  dialect: string;
  tables_count: number;
}

export interface SecurityPosture {
  auth_mode: "demo" | "production";
  demo_auth_enabled: boolean;
  supported_roles: string[];
  roll_number_only_login_allowed: boolean;
  qr_base_url_mobile_ready: boolean;
}

export interface HealthResponse {
  status: "healthy" | "degraded";
  service: string;
  tagline: string;
  version: string;
  environment: string;
  phase: string;
  timestamp_utc: string;
  database: DatabaseHealth;
  security: SecurityPosture;
}
