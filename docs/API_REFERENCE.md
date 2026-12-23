# Campus360 AI – Backend API v1 Reference

Base Prefix: `/api/v1` (proxied cleanly via Next.js same-origin rewrites).  
Interactive OpenAPI / Swagger UI (development only): `http://127.0.0.1:8000/docs`.  
Authentication uses HttpOnly cookies (`campus360_access_token`) plus `X-CSRF-Token` matching cookie `campus360_csrf` on every mutating `POST`/`PATCH` endpoint (except login).

---

## 1. Health & Authentication (`/api/v1`)
| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | DB health, active dialect/table count, safe security posture flags |
| `POST` | `/api/v1/auth/student/login` | Public | Verify roll number + Argon2id PIN; sets HttpOnly JWT + CSRF cookies |
| `POST` | `/api/v1/auth/management/login` | Public | Verify management email/username + password; sets HttpOnly JWT + CSRF |
| `GET` | `/api/v1/auth/me` | Authenticated | Return active Student or Management session profile |
| `POST` | `/api/v1/auth/logout` | Auth + CSRF | Increment server `token_version` and clear cookies |
| `GET` | `/api/v1/auth/sso/status` | Public | Report non-secret OIDC/SSO readiness & checklist |

---

## 2. Student Portal & Complaints (`/api/v1/student`)
| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/student/overview` | Student | Authenticated profile summary, real complaint stats, unread notification count, recent tickets |
| `GET` | `/api/v1/student/help` | Student | Non-blocking step-by-step student guidance |
| `GET` | `/api/v1/student/facilities/{facility_code}` | Student | Resolve active facility details server-side (403/404 if inactive/unknown) |
| `GET` | `/api/v1/student/complaints/stats` | Student | Student-scoped aggregate status counts |
| `GET` | `/api/v1/student/complaints` | Student | Paginated search & filter (`category`, `status`, `search`) strictly for caller |
| `POST` | `/api/v1/student/complaints` | Student + CSRF | Multipart complaint submission (`<=3` JPEG/PNG/WebP `<=5MB`), idempotency key, post-commit AI analysis |
| `GET` | `/api/v1/student/complaints/{complaint_reference}` | Owner Student | Detailed status, snapshots, public progress notes, resolution & feedback state |
| `GET` | `/api/v1/student/complaints/{complaint_reference}/history` | Owner Student | Auditable status timeline |
| `POST` | `/api/v1/student/complaints/{complaint_reference}/confirm` | Owner Student + CSRF | Confirm resolved issue with mandatory 1–5 rating and optional comments -> `CLOSED` |
| `POST` | `/api/v1/student/complaints/{complaint_reference}/reopen` | Owner Student + CSRF | Reopen resolved issue with mandatory reason -> `REOPENED` |
| `POST` | `/api/v1/student/ai/suggest-category` | Student + CSRF | Advisory local CPU category suggestion during ticket entry |
| `GET` | `/api/v1/student/notifications` | Student | Paginated unread/all notifications strictly scoped to caller |
| `POST` | `/api/v1/student/notifications/{notification_id}/read` | Student + CSRF | Mark caller's notification read (`404` on non-owned IDs) |
| `POST` | `/api/v1/student/notifications/read-all` | Student + CSRF | Mark all caller notifications read |

---

## 3. Protected Evidence Delivery
| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/complaints/{complaint_reference}/attachments/{attachment_id}` | Owner Student or Authorized Management | Stream private EXIF-stripped image with `X-Content-Type-Options: nosniff` |

---

## 4. Management Students, Locations & QR (`/api/v1/management`)
| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/management/stats` | Management | Overview dashboard database counts (students, facilities, complaints, SLA/feedback) |
| `GET/POST` | `/api/v1/management/students` | Management (+CSRF on POST) | Search/filter student directory; create synthetic/institutional student |
| `GET` | `/api/v1/management/students/import-template` | Management | Download CSV/XLSX import template (without PINs/passwords) |
| `POST` | `/api/v1/management/students/import` | Management + CSRF | Formula-safe dry-run & commit bulk student upload |
| `PATCH` | `/api/v1/management/students/{student_id}` | Management + CSRF | Edit profile metadata |
| `PATCH` | `/api/v1/management/students/{student_id}/status` | Management + CSRF | Activate/deactivate student |
| `POST` | `/api/v1/management/students/{student_id}/provision-demo-pin` | Management + CSRF | Demo mode only: provision new Argon2id PIN |
| `GET/POST` | `/api/v1/management/facilities` | Management (+CSRF on POST) | Facility registry search/pagination & creation (`FAC-*`) |
| `GET` | `/api/v1/management/facilities/stats` | Management | Active/inactive/building/type counts |
| `GET` | `/api/v1/management/facilities/import-template` | Management | CSV/XLSX template download |
| `POST` | `/api/v1/management/facilities/import` | Management + CSRF | Formula-safe dry-run & commit location upload |
| `GET` | `/api/v1/management/facilities/{facility_id}` & `PATCH` | Management (+CSRF) | Inspect/edit display name/type/description (code immutable) |
| `PATCH` | `/api/v1/management/facilities/{facility_id}/status` | Management + CSRF | Activate/deactivate location |
| `GET` | `/api/v1/management/facilities/{facility_id}/qr` | Management | On-demand high-contrast PNG or SVG QR label |
| `POST` | `/api/v1/management/facilities/qr/bulk` | Management + CSRF | Selected facility QR ZIP bundle |
| `POST` | `/api/v1/management/facilities/qr/print-sheet` | Management + CSRF | Structured A4 printable QR metadata |

---

## 5. Management Complaints, Departments, SLA, AI, Analytics & Reports (`/api/v1/management`)
- **Complaints:** `GET /complaints/stats`, `GET /complaints/overdue`, `GET /complaints`, `GET /complaints/{ref}`, `PATCH .../review`, `PATCH .../category`, `PATCH .../priority`, `PATCH .../assign`, `PATCH .../start`, `POST .../progress`, `POST .../resolve` (multipart notes + optional 3 resolution photos), `POST .../reject`, `POST .../admin-close` (all guarded by optimistic `expected_version` & `can_handle_sensitive`).
- **Operations:** `GET/POST /departments`, `PATCH /departments/{id}`, `PATCH /departments/{id}/status`, `PATCH /departments/mappings/{category}`, `GET /sla-policies`, `PATCH /sla-policies/{priority}`, `POST /escalations/check`.
- **AI Triage & Evaluation:** `GET /ai/models`, `GET /ai/metrics`, `GET /ai/stats`, `GET /ai/feedback-export`, `GET /complaints/{ref}/ai-analysis`, `POST /complaints/{ref}/ai-analysis/run`, `POST /complaints/{ref}/ai-analysis/review`, `GET/POST /complaints/{ref}/duplicates`.
- **Analytics, Reports & Settings (Phase 7–8):**
  - `GET /api/v1/management/analytics` — Real database KPIs, 10 chart series, Infrastructure Intelligence, multi-filter & range preset queries.
  - `GET /api/v1/management/reports/catalog` — Catalog + recent `ReportAuditLog` rows.
  - `GET /api/v1/management/reports/export` — Formula-sanitized CSV, Excel (`.xlsx`), or ReportLab PDF (`complete_summary`, `department_performance`, `building_facility`, `sla_compliance`, `overdue_complaints`, `student_satisfaction`, `monthly_management`, `ai_performance`). Rate-limited & audited.
  - `GET/PATCH /api/v1/management/settings` & `GET /settings/audits` — Safe institutional/academic period/notification/AI threshold updates (never exposes secrets).
  - `GET /api/v1/management/notifications`, `POST .../read`, `POST .../read-all`, `GET /notifications/email-logs`, `POST /notifications/process`.
