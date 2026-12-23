# Campus360 AI – Database Schema & Migrations

Database dialect defaults to SQLite (`sqlite:///./data/campus360.db`) for single-node development and targets PostgreSQL 16 (`postgresql+psycopg://`) in production using SQLAlchemy 2.0 `NAMING_CONVENTION` rules and 7 sequential Alembic migrations (`0001_phase1` through `0007_phase7_phase8`).

Total Tables: **20 domain ORM tables** (+ `alembic_version` = **21 SQLite tables**).

---

## 1. Entity Relationship Diagram

```mermaid
erDiagram
    students ||--o{ complaints : submits
    facilities ||--o{ complaints : locates
    departments ||--o{ complaints : assigned_to
    departments ||--o{ category_department_mappings : mapped_by
    complaints ||--o{ complaint_attachments : has_evidence
    complaints ||--o{ complaint_status_logs : audits
    complaints ||--o{ complaint_progress_notes : records
    complaints ||--o{ complaint_escalations : tracks_sla
    complaints ||--o| complaint_feedback : receives
    complaints ||--o| complaint_ai_analyses : analyzed_by
    complaints ||--o{ complaint_duplicate_links : links_primary
    complaints ||--o{ ai_review_feedback : audits_override
    complaints ||--o{ notifications : triggers
    management_users ||--o{ notifications : receives_mgmt
    students ||--o{ notifications : receives_student
    management_users ||--o{ report_audit_logs : exports
    management_users ||--o{ settings_audit_logs : modifies
```

---

## 2. Migration Revision History (`backend/alembic/versions/`)

| Revision | Down Revision | Key Schema Additions |
|---|---|---|
| `0001_phase1` | Initial | `facilities`, `students`, `management_users`, `complaints`, `complaint_status_logs`, `complaint_feedback` |
| `0002_phase2` | `0001_phase1` | Auth hardening columns (`token_version`, `failed_login_attempts`, `locked_until`, `section`, `username`) |
| `0003_phase3` | `0002_phase2` | Facility location registry (`facility_name`, `location_key` unique physical guard, `qr_token`, `facility_type`) |
| `0004_phase4` | `0003_phase3` | Complaint location snapshots (`facility_code_snapshot` .. `facility_type_snapshot`), `category`, `is_sensitive`, `idempotency_key`, 8-state enum, `complaint_attachments` |
| `0005_phase5` | `0004_phase4` | `departments`, `category_department_mappings`, `sla_policies`, `complaint_progress_notes`, `complaint_escalations`, optimistic `version`, `can_handle_sensitive`, resolution attachments |
| `0006_phase6` | `0005_phase5` | `complaint_ai_analyses`, `complaint_duplicate_links` (`uq_complaint_duplicate_links_pair`), `ai_review_feedback` |
| `0007_phase7_phase8` | `0006_phase6` | `notifications` (`event_dedupe_key` unique), `email_delivery_logs`, `platform_settings`, `settings_audit_logs`, `report_audit_logs`, plus composite indexes `ix_complaints_created_status` and `ix_complaints_facility_status` |

---

## 3. Critical Constraints & Privacy Safeguards
- **Immutable History Protection:** `Facility`, `StudentRecord`, and `Department` use soft activation (`is_active`) rather than destructive deletion; `complaints` captures immutable location snapshots (`facility_code_snapshot`, `facility_name_snapshot`, `block_name_snapshot`, `floor_label_snapshot`, `room_number_snapshot`) at submission.
- **Unique Deduplication & Idempotency:**
  - `complaints.idempotency_key` (unique partial prevention against duplicate browser submission retries)
  - `complaints.ticket_code` (`C360-YYYY-NNNNN` post-flush PK sequence)
  - `complaint_escalations` (`uq_complaint_escalations_cycle_level` on `(complaint_id, sla_cycle, escalation_level)`)
  - `notifications.event_dedupe_key` and `email_delivery_logs.dedupe_key` (unique string keys preventing alert storms)
  - `complaint_feedback.complaint_id` (unique constraint guaranteeing one final student satisfaction rating per complaint)
- **Concurrency Safety:** `complaints.version` SQLAlchemy version counter rejects conflicting concurrent Management edits with HTTP `409 Conflict`.

---

## 4. Migrating SQLite to PostgreSQL (`backend/scripts/migrate_sqlite_to_postgres.py`)
1. Apply schema to target PostgreSQL using Alembic (`DATABASE_URL=postgresql+psycopg://... python -m app.db.migrate`).
2. Run dry-run audit: `python -m scripts.migrate_sqlite_to_postgres --source-sqlite sqlite:///./data/campus360.db --dry-run`.
3. Execute atomic single-transaction transfer (automatically topological-ordered across all 20 tables with row count parity checks and PostgreSQL `setval` sequence reset):
   ```powershell
   .\.venv\Scripts\python.exe -m scripts.migrate_sqlite_to_postgres `
     --source-sqlite sqlite:///./data/campus360.db `
     --target-postgres postgresql+psycopg://campus360:<PASSWORD>@localhost:5432/campus360
   ```
