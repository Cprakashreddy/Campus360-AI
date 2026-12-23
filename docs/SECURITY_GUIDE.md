# Campus360 AI – Security Architecture & Hardening Guide

## 1. Authentication & Session Controls
- **Password & PIN Hashing:** Argon2id via `argon2-cffi` (`backend/app/core/security.py`). Never stores plaintext secrets; minimum entropy & lockout after consecutive failed login attempts.
- **Session Storage:** `HttpOnly`, `SameSite=Lax` JWT cookies (`campus360_access_token`). Tokens are never placed in `localStorage`.
- **Immediate Revocation:** `StudentRecord.token_version` and `ManagementUser.token_version` increment on logout so leaked prior cookies invalidate immediately server-side.
- **CSRF Protection:** Double-submit cookie (`campus360_csrf`) verified cleanly against the `X-CSRF-Token` request header on all mutating endpoints.

## 2. Demo vs Production Fail-Closed Separation
- Startup validates settings cleanly (`backend/app/core/config.py::validate_security_separation()`):
  - Rejects `DEMO_AUTH_ENABLED=True` or `AUTH_MODE=demo` when `APP_ENV=production`.
  - Requires explicit `JWT_SECRET_KEY` and `CSRF_SECRET_KEY` (`>= 32` characters) outside dev defaults.
  - Requires `COOKIE_SECURE=True` and explicit HTTPS `CORS_ORIGINS` / `PUBLIC_APP_BASE_URL` in production.
- **Institutional OIDC Interface (`backend/app/core/oidc.py`):** Verifies JWKS RS256/ES256 signatures, `iss`, `aud`, `exp`, nonce, and CSRF state. Fails closed with `HTTP 503` until `PRODUCTION_AUTH_PROVIDER_CONFIGURED=true` and valid institutional IDP settings exist.

## 3. Input Validation, Rate Limiting & Privacy Isolation
- **Rate Limiting (`backend/app/core/rate_limit.py`):** Sliding window limits on login (`AUTH_RATE_LIMIT_*`), complaint submission (`COMPLAINT_RATE_LIMIT_*`), and report exports. Supports local thread-safe memory (dev) or atomic Redis ZSET pipelines (`RATE_LIMIT_BACKEND=redis`), failing closed (`HTTP 503`) in production when `RATE_LIMIT_FAIL_CLOSED_ON_REDIS_ERROR=true`.
- **Upload & Image Hardening (`backend/app/services/evidence_service.py`):** Validates MIME magic bytes + Pillow `Image.verify()`, strips EXIF metadata, caps pixel dimensions (`MAX_IMAGE_PIXELS` decompression bomb guard), stores under random UUID filenames outside public web folders, and rejects SVG/executable payloads.
- **Spreadsheet Formula Neutralization (`backend/app/services/import_utils.py`):** Escapes leading `=`, `+`, `-`, `@`, `\t`, `\r` characters across both bulk imports and generated CSV/XLSX management reports.
- **Sensitive Case Isolation:** Complaints containing safety/harassment keywords automatically flag `is_sensitive=True`. General analytics, public operational dashboards, non-cleared management notifications, general duplicate searches, and CSV/XLSX/PDF report exports exclude sensitive complaints and student PII.

## 4. HTTP Transport & Browser Security Headers
Implemented consistently in FastAPI (`backend/app/main.py`) and Next.js (`frontend/next.config.ts`):
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy: camera=(self), microphone=(), geolocation=()`
- `Content-Security-Policy` restricting `frame-ancestors 'none'` and `img-src 'self' data: blob:`
- Conditional `Strict-Transport-Security` enabled **strictly** when `APP_ENV=production` / `ENABLE_HSTS=true` over HTTPS (omitted cleanly in local LAN HTTP testing so smartphone HTTP demonstrations work smoothly).
