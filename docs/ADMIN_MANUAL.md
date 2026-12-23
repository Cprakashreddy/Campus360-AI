# Campus360 AI – College Management User Manual

**Role Scope:** Authorized College Management (`/management/*`).

## 1. Overview & Navigation
After signing in at `/login/management`, access every operational module cleanly from the Management sidebar:
- **Overview (`/management`):** Live database counts of students, facilities, complaints, overdue items, SLA adherence, and star ratings.
- **Analytics & Health (`/management/analytics`):** Interactive Recharts visualizations across time presets (`Today`, `7d`, `30d`, `90d`, configurable `Academic Period`, `Custom Range`) and multi-filters plus rule-based **Campus Infrastructure Intelligence** (`Good`, `Attention Required`, `High Maintenance Workload`).
- **Complaints Inbox (`/management/complaints`):** Server-filtered triage inbox highlighting safety flags, SLA deadlines, and escalation levels.
- **AI & Model Insights (`/management/ai-insights`):** Live AI acceptance/override telemetry, duplicate engine telemetry, and synthetic model evaluation benchmarks.
- **Reports (`/management/reports`):** Download 8 privacy-safe CSV, Excel (`.xlsx`), and PDF operational reports (excludes student PII and sensitive cases; formula-safe; audited automatically).
- **Notifications (`/management/notifications`):** In-app alert feed and optional SMTP outbox logs (`/management/notifications` & bell dropdown).
- **Locations (`/management/locations`) & Students (`/management/students`):** Add/edit/import synthetic or institutional records, preview QR codes, bulk download QR ZIP bundles, or print A4 QR sheets.
- **Departments (`/management/departments`) & SLA Policies (`/management/sla`):** Manage organizational maintenance units, deterministic category mappings, and priority target durations (`CRITICAL=2h`, `HIGH=24h`, `MEDIUM=48h`, `LOW=72h`).
- **Settings (`/management/settings`):** Configure institution name, short code, safe logo URL, academic period dates, notification toggles, and AI confidence/duplicate thresholds with full `SettingsAuditLog` tracking.

## 2. AI Triage & Duplicate Review Workflow
1. Open a complaint at `/management/complaints/<REFERENCE>`.
2. Review the **AI Triage Suggestions** panel (shows ML category + calibrated confidence + contributing keywords + extractive summary + safety rule flags + rule/facility-combined department suggestion).
3. Click **Accept AI Recommendations** or **Override with Reason** (every override is stored in `AIReviewFeedback` for future offline retraining—AI never silently alters statuses).
4. Review same-facility **Potential Duplicates**: link `confirm` or `reject` non-destructively without merging/deleting student tickets.
5. Progress the complaint (`Under Review -> Assigned -> In Progress -> Resolved` with mandatory resolution notes and up to 3 repair photos). Overdue items escalate automatically (`Level 1–3`) when `app.jobs.check_escalations` runs or via manual trigger.
6. **Sensitive Cases:** Complaints flagged `is_sensitive=True` require `can_handle_sensitive=True` permission and remain strictly isolated from unauthorized staff views and exports.
