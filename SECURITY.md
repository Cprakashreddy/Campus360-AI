# Security Policy — Campus360 AI

## Architecture Security Guarantees
Campus360 AI strictly enforces:
- **Two Roles Only:** Strictly `student` and `management` roles enforced server-side via HttpOnly JWT cookies (`campus360_access_token`), server-side token version revocation (`token_version`), and double-submit CSRF tokens (`X-CSRF-Token`).
- **Demo vs Production Fail-Closed Separation:** Demo PIN / demo credential authentication runs **only** when `APP_ENV=development`, `AUTH_MODE=demo`, and `DEMO_AUTH_ENABLED=true`. Production startup rejects unsafe demo flags and `InstitutionalOIDCProvider` fails closed (`HTTP 503`) unless institutional OIDC JWKS/issuer/client settings are configured.
- **QR Code Non-Presence Disclaimer:** Facility QR codes identify registered physical campus locations cleanly via opaque URLs (`{PUBLIC_APP_BASE_URL}/report/{facility_code}`). They contain zero student PII, PINs, or session secrets, and do **not** claim physical GPS verification.
- **Evidence Privacy:** Uploaded JPEG/PNG/WebP images are re-encoded via Pillow to strip EXIF metadata and enforce dimension limits, saved with random filenames outside web-public directories, and served strictly through authenticated ownership/role-authorized attachment endpoints.
- **Formula-Safe & PII-Free Exports:** General CSV/XLSX/PDF reports neutralize formula-injection prefixes (`=`, `+`, `-`, `@`, tab, CR) and exclude student names, roll numbers, and sensitive cases (`is_sensitive=True`).
- **Sensitive Case Isolation:** Complaints flagged with personal safety or harassment signals are restricted solely to authorized `ManagementUser` records with `can_handle_sensitive=True` and are excluded from general dashboards, analytics, notifications, and exports.

## Vulnerability Reporting
If you discover a security issue in Campus360 AI:
1. **Do not** disclose exploit details or private credentials on public issues.
2. Contact the project maintainers / institutional system security team privately with reproduction steps, impacted endpoint/component, and severity.
3. Verify secrets (`.env`, `*.db`, `backend/data/uploads/`) are excluded from commits and backups before opening pull requests.
