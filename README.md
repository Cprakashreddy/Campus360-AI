# Campus360 AI – QR-Based Online Complaint System

**Tagline:** *Scan. Report. Resolve.*

**Campus360 AI** is an open-source, full-stack web application connecting **Students** and **College Management** through room-specific QR labels, two-step identity verification, private EXIF-stripped photo evidence, SLA tracking, local CPU multilingual AI assistance, Recharts infrastructure intelligence, in-app notifications, and formula-safe CSV/Excel/PDF reporting.

> **Project Status:** **Phases 1–8 Complete (`v1.0.0`)**  
> **Permitted Roles:** Strictly **Student** and **Management** (no Faculty or Maintenance Staff portals; departments exist as organizational units inside Management).

---

## Core Architecture & Stack
- **Frontend:** Next.js 16 (App Router, standalone build), React 19, TypeScript, Tailwind CSS v4, Recharts, Lucide React (22 App Router paths + same-origin `/api/v1/*` proxy).
- **Backend:** Python 3.11+ FastAPI, Uvicorn, SQLAlchemy 2.0, Alembic (7 revisions: `0001_phase1`–`0007_phase7_phase8`, 20 domain ORM tables), Pydantic v2.
- **Database:** SQLite for single-node local development; PostgreSQL 16 (`psycopg 3`) ready via Alembic and transactional `backend/scripts/migrate_sqlite_to_postgres.py`.
- **AI & NLP (100% Free Local CPU):** Scikit-learn (`LogisticRegression` 12-category + `CalibratedClassifierCV(LinearSVC)` 4-priority classifiers), multilingual word + `char_wb` TF-IDF (`en`, `te` Telugu Unicode, `te_rom` Romanized Telugu, `mixed`), deterministic emergency/safety rules, optional cached Apache-2.0 `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` duplicate engine with lightweight TF-IDF fallback (`~164 MB` RSS), feature-weight explainability, extractive summary, and bounded 10-node orchestrator.
- **Reports & Media:** ReportLab PDFs, `openpyxl` `.xlsx` workbooks, formula-safe CSVs, `qrcode[pil]`, and Pillow EXIF metadata stripping.
- **Security:** Argon2id hashing, HttpOnly `SameSite=Lax` JWT cookies, server `token_version` logout revocation, double-submit CSRF tokens, optimistic concurrency (`version`), Redis ZSET or memory sliding-window rate limiting, conditional HTTPS HSTS, fail-closed `InstitutionalOIDCProvider` interface, and `can_handle_sensitive` case isolation.

---

## Quick Start (Windows PowerShell)

### Option A — Automated Expo / Local Demo Launcher
```powershell
Set-Location C:\Users\reddy\Campus360-AI
.\scripts\start-demo.ps1 -SeedExpoDemo
```
Stops cleanly anytime with:
```powershell
.\scripts\stop-demo.ps1
```

### Option B — Manual Step-by-Step Setup & Startup
1. **Configure Environment Files:**
   ```powershell
   Copy-Item backend\.env.example backend\.env
   Copy-Item frontend\.env.example frontend\.env.local
   ```
   Update strong secrets (`JWT_SECRET_KEY`, `CSRF_SECRET_KEY`, `SEED_DEV_MANAGEMENT_PASSWORD`, `SEED_DEV_STUDENT_DEFAULT_PIN`) and set your active laptop LAN IPv4 inside `backend\.env` (`PUBLIC_APP_BASE_URL="http://<YOUR_LAN_IP>:3000"`) before generating QR labels for smartphone scanning.

2. **Initialize Database & Synthetic Seed:**
   ```powershell
   Set-Location C:\Users\reddy\Campus360-AI\backend
   .\.venv\Scripts\python.exe -m app.db.migrate
   .\.venv\Scripts\python.exe -m app.db.seed
   # Optional: populate ~100 synthetic demo tickets for analytics & charts showcase
   .\.venv\Scripts\python.exe -m scripts.seed_expo_demo
   ```

3. **Start Backend (`127.0.0.1:8000`) & Frontend (`0.0.0.0:3000`):**
   ```powershell
   # Terminal 1 (Backend on loopback)
   Set-Location C:\Users\reddy\Campus360-AI\backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

   # Terminal 2 (Frontend reachable from smartphone on same LAN)
   Set-Location C:\Users\reddy\Campus360-AI\frontend
   npm run build
   npx next start -H 0.0.0.0 -p 3000
   ```

---

## Containerized Deployment (Docker Compose)
- **Local/Staging (`docker-compose.yml`):**
  ```powershell
  $env:SEED_DEV_MANAGEMENT_PASSWORD="SetDevContainerPassword#2026"
  docker-compose -f docker-compose.yml up --build -d
  ```
- **Production (`docker-compose.production.yml`):** Uses PostgreSQL 16 + Redis 7 on an isolated internal network, `APP_ENV=production`, `AUTH_MODE=production`, fail-closed rate limiting, HTTPS HSTS, and `InstitutionalOIDCProvider` environment checks. See [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md).

---

## Scheduled Background Jobs (Run Outside Uvicorn)
```powershell
.\backend\.venv\Scripts\python.exe -m app.jobs.check_escalations
.\backend\.venv\Scripts\python.exe -m app.jobs.process_notifications
.\backend\.venv\Scripts\python.exe -m app.jobs.retry_ai_analyses
```

---

## Offline AI Training, Benchmarking & Evaluation
```powershell
Set-Location C:\Users\reddy\Campus360-AI\backend
.\.venv\Scripts\python.exe -m scripts.generate_training_data
.\.venv\Scripts\python.exe -m scripts.train_models
.\.venv\Scripts\python.exe -m scripts.generate_locked_eval
.\.venv\Scripts\python.exe -m scripts.evaluate_models
```
All reported metrics (`61.96%` category held-out test accuracy, `80.83%` independent synthetic accuracy, `86.11%` locked final eval accuracy, and `0.9375` dense MiniLM duplicate F1 at `0.60` threshold vs `0.7852` TF-IDF F1 at `0.28`) come strictly from **synthetic benchmarks** in [backend/ml/evaluation/metrics_report.json](backend/ml/evaluation/metrics_report.json) and must not be represented as real-world college accuracy.

---

## Verification & Documentation
- **Backend Automated Tests (`pytest -q`):** **55/55 passed** across Phases 1–8 (`test_health.py` through `test_phase7_phase8.py`).
- **Frontend Verification:** `npx tsc --noEmit`, `npm run lint` (0 errors, 0 warnings), `npm run build` (22 App Router routes).
- **Playwright Chromium E2E (Desktop `1280x800` & Mobile `390x844`):** **12/12 checkpoints passed** (`0` console errors, `0` page errors, `0` 5xx responses, `0` horizontal overflow).
- **Documentation Index:** [Complete Operating Guide](docs/COMPLETE_USER_GUIDE.md) &bull; [Project Overview](docs/PROJECT_OVERVIEW.md) &bull; [System Architecture](docs/SYSTEM_ARCHITECTURE.md) &bull; [Database Schema](docs/DATABASE_SCHEMA.md) &bull; [API Reference](docs/API_REFERENCE.md) &bull; [AI Architecture](docs/AI_ARCHITECTURE.md) &bull; [Model Card](docs/MODEL_CARD.md) &bull; [Model Evaluation](docs/MODEL_EVALUATION.md) &bull; [Security Guide](docs/SECURITY_GUIDE.md) &bull; [User Manual](docs/USER_MANUAL.md) &bull; [Admin Manual](docs/ADMIN_MANUAL.md) &bull; [Deployment Guide](docs/DEPLOYMENT_GUIDE.md) &bull; [Test Report](docs/TEST_REPORT.md) &bull; [Expo Demo Guide](docs/EXPO_DEMO_GUIDE.md) &bull; [Final Project Report](docs/FINAL_PROJECT_REPORT.md) &bull; [Expo Assets](docs/expo/ABSTRACT.md).
