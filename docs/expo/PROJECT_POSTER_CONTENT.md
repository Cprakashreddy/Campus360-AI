# Campus360 AI — Exhibition Poster Content

## Header Banner
- **Title:** **Campus360 AI – QR-Based Online Complaint System**
- **Tagline:** *Scan. Report. Resolve.*
- **Scope:** Full-Stack Web + Local CPU NLP/ML Platform Connecting Students & College Management

---

## Block 1: Problem & Motivation
- Delayed discovery of classroom/lab electrical, projector, IT, and sanitation faults
- Students lack structured status transparency or resolution confirmation
- Management receives ambiguous location descriptions and duplicate submissions

## Block 2: Core Workflow (10 Stages)
1. Unique non-localhost QR label mounted per facility (`FAC-*`)
2. Student scans via native smartphone camera
3. Redirect preserves target room across two-step roll number + PIN/OIDC login
4. Server locks verified student identity and room snapshot
5. Student uploads EXIF-stripped photo evidence + optional local AI category suggestion
6. 10-node CPU AI classifies category, estimates priority, checks safety rules & same-facility duplicates
7. Management confirms/overrides AI triage & routes to active department
8. SLA countdown (`2h/24h/48h/72h`) & idempotent escalations (`Level 1–3`) track accountability
9. Management logs repair updates & resolution photographs
10. Student confirms repair with 1–5 star rating or reopens (`REOPENED`) -> Recharts Analytics & PDF/XLSX/CSV reports

## Block 3: AI & Multilingual NLP Highlights (Zero Paid APIs)
- Supports **English**, **Telugu Unicode (`\u0c00-\u0c7f`)**, **Romanized Telugu**, & **Code-Mixed** complaints
- **Synthetic Benchmark Metrics** *(scenario-disjoint eval, not real-world production claims)*:
  - Category Classifier (`LogisticRegression`): `61.96%` held-out test, `80.83%` independent, `86.11%` locked final eval (`p50 = 1.93 ms`)
  - Priority Classifier (`CalibratedLinearSVC`): `75.19%` validation, `100%` validation `CRITICAL` recall + non-overridable deterministic safety floor
  - Semantic Duplicate Engine (`paraphrase-multilingual-MiniLM-L12-v2` @ `0.60`): **`0.9375` F1** (`p50 = 25.8 ms`, `+985.4 MB` RAM) with `0.7852` F1 lightweight **TF-IDF fallback** (`~164 MB` total RAM)

## Block 4: Security, Reliability & Verification
- **Strict Two-Role RBAC (`Student` / `Management`):** HttpOnly JWT cookies, `token_version` revocation, CSRF validation, `can_handle_sensitive` case isolation, formula-safe PII-free reports
- **Technology Stack:** Next.js 16 &bull; React 19 &bull; TypeScript &bull; Tailwind CSS &bull; Recharts &bull; FastAPI &bull; SQLAlchemy &bull; SQLite / PostgreSQL &bull; Alembic &bull; Scikit-learn &bull; ReportLab
- **Verified Engineering Quality:** `55/55` backend pytest checks &bull; `12/12` Desktop + Mobile Chromium Playwright E2E steps &bull; `22` Next.js routes (`0` TypeScript/ESLint warnings) &bull; `0` npm/PyPI audit vulnerabilities
