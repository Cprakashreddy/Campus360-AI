# Campus360 AI – Project Overview

**Project Title:** Campus360 AI – QR-Based Online Complaint System  
**Tagline:** *Scan. Report. Resolve.*  
**Permitted User Roles:** Strictly **Student** and **Management** (no Faculty or Maintenance Staff login portals).  
**License:** MIT (`LICENSE`) — Built 100% with free, open-source runtime technologies.

---

## 1. Problem Statement
Educational institutions manage classrooms, laboratories, washrooms, hostels, drinking water stations, and seminar halls where equipment or infrastructure faults frequently go unreported, get duplicated across departments without tracking, lack photo evidence or location accuracy, and offer little resolution feedback back to students.

## 2. Solution Summary
**Campus360 AI** binds physical campus spaces to immutable QR labels (`{PUBLIC_APP_BASE_URL}/report/{facility_code}`). Students scan a location QR with any smartphone camera, authenticate securely, submit a categorized complaint with optional EXIF-stripped photo evidence, receive optional local CPU AI category suggestions, and track every stage from review through department assignment, resolution confirmation, and feedback.

College Management monitors SLA compliance, priority safety flags, rule-based and ML-assisted routing explanations, non-destructive semantic duplicate suggestions, infrastructure hotspot health indicators, real-time in-app notifications, and downloadable privacy-preserving CSV/Excel/PDF reports.

## 3. Complete Feature Scope (Phases 1–8)
- **Foundation & Responsive UI (`Phase 1`):** Next.js App Router + React + TypeScript + Tailwind CSS navy/blue/white enterprise portal integrated with Python FastAPI + SQLAlchemy + Alembic via same-origin proxy rewrites (`/api/v1/*`).
- **Dual-Mode Authentication & Student Registry (`Phase 2`):** Two-step student login (normalized roll number + personal PIN hash via Argon2id), management credential login, HttpOnly JWT cookies with server-side `token_version` revocation, double-submit CSRF headers, strict demo vs fail-closed production separation, CSV/Excel student bulk import, and safe redirect preservation across QR logins.
- **QR Facility Registry & Printable Labels (`Phase 3`):** Opaque immutable facility codes (`FAC-*`), duplicate physical-location protection (`uq_facilities_location_key`), CSV/XLSX bulk facility import, on-demand PNG/SVG QR generation, bulk ZIP download, and A4 multi-label print sheets.
- **Complaint Registration & Evidence Security (`Phase 4`):** 12 supported categories, server-side student identity and immutable facility snapshot resolution, idempotency protection (`C360-YYYY-NNNNN`), Pillow-validated/re-encoded JPEG/PNG/WebP uploads stored privately outside web root (`backend/data/uploads/`), 8-state lifecycle model, and Student/Management complaint tracking portals.
- **Resolution Workflow, Departments, SLA & Feedback (`Phase 5`):** 12 organizational departments, configurable category-to-department rule mappings, 4 priority tiers (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`) with deterministic safety escalation, SLA targets (`CRITICAL=2h`, `HIGH=24h`, `MEDIUM=48h`, `LOW=72h`), idempotent escalation worker (`app.jobs.check_escalations`), student-visible vs internal progress notes, resolution photos, reopen cycles, student 1–5 star feedback, optimistic concurrency locking (`version`), and sensitive-case isolation (`can_handle_sensitive`).
- **Local CPU AI & Bounded Orchestration (`Phase 6`):** Word + character TF-IDF preprocessing preserving English & Telugu script/Romanized Telugu (`te`, `te_rom`, `mixed`), Scikit-learn calibrated category (`LogisticRegression`) & priority (`CalibratedClassifierCV(LinearSVC)`) models, local SentenceTransformer (`paraphrase-multilingual-MiniLM-L12-v2`) duplicate similarity with explicit TF-IDF cosine fallback, extractive summarization, feature-weight explainability, 10-node orchestrator, non-destructive duplicate linking, and audited human approval/override recording (`AIReviewFeedback`).
- **Analytics, Notifications & Reports (`Phase 7`):** Recharts executive KPIs & 10 interactive charts, rule-based Campus Infrastructure Intelligence (`good`, `attention_required`, `high_maintenance_workload`), AI model/benchmark telemetry, deduplicated Student & Management in-app notifications with sensitive-case scoping, optional TLS SMTP outbox (simulated by default in dev), and CSV/Excel/PDF downloads across 8 privacy-safe report types.
- **Optimization & Deployment Readiness (`Phase 8`):** Dynamic CSP/Security Headers (`nosniff`, `DENY`, optional HTTPS HSTS), Redis ZSET distributed rate limiter with fail-closed production option, `InstitutionalOIDCProvider` verification interface, transactional SQLite-to-PostgreSQL migration CLI, Docker Compose dev/prod stacks, Windows local Expo scripts, CI workflow, and automated Chromium Playwright E2E verification.
