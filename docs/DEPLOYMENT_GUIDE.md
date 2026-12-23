# Campus360 AI – Deployment & Production Operations Guide

## 1. Local Windows Development & Expo Setup
Refer to [EXPO_DEMO_GUIDE.md](./EXPO_DEMO_GUIDE.md) or run the automated PowerShell launcher:
```powershell
Set-Location C:\Users\reddy\Campus360-AI
.\scripts\start-demo.ps1 -SeedExpoDemo
```
To tear down managed local processes:
```powershell
.\scripts\stop-demo.ps1
```

---

## 2. Docker Compose (Containerized Local / Staging)
`docker-compose.yml` provisions `backend` (`python:3.11-slim`), `frontend` (Next.js standalone `node:22-alpine`), and `redis:7-alpine`:
```powershell
$env:SEED_DEV_MANAGEMENT_PASSWORD="SetStrongDevPasswordHere#2026"
docker-compose -f docker-compose.yml up --build -d
```
- **Frontend:** `http://localhost:3000` (proxies `/api/v1/*` internally to `http://backend:8000` via `BACKEND_INTERNAL_URL`).
- **Lightweight Container Footprint:** `docker-compose.yml` disables dense PyTorch embeddings by default (`AI_ALLOW_LOCAL_EMBEDDINGS="false"`) so container memory remains ~164 MB via TF-IDF duplicate fallback; install `backend/requirements-optional-ai.txt` in a larger worker image if MiniLM embeddings are desired.

---

## 3. Production Deployment Architecture (`docker-compose.production.yml`)
Production requires strict security hygiene before boot (`validate_security_separation()`):
1. Configure **PostgreSQL 16** (`DATABASE_URL=postgresql+psycopg://...`) and **Redis 7** (`RATE_LIMIT_BACKEND=redis`, `RATE_LIMIT_FAIL_CLOSED_ON_REDIS_ERROR=true`).
2. Set `APP_ENV=production`, `AUTH_MODE=production`, `DEMO_AUTH_ENABLED=false`, `COOKIE_SECURE=true`, `ENABLE_HSTS=true`, and unique `>=32`-byte secrets for `JWT_SECRET_KEY` and `CSRF_SECRET_KEY`.
3. Terminate TLS 1.2/1.3 at an upstream institutional reverse proxy (Nginx / Caddy / Azure App Gateway) forwarding `X-Forwarded-Proto: https` to Next.js `127.0.0.1:3000` and setting `PUBLIC_APP_BASE_URL` and `CORS_ORIGINS` strictly to the institutional `https://` domain.
4. Configure institutional OIDC/SSO (`PRODUCTION_AUTH_PROVIDER_CONFIGURED=true`, `OIDC_ISSUER_URL`, `OIDC_CLIENT_ID`, `OIDC_AUDIENCE`, `OIDC_JWKS_URL`, `OIDC_REDIRECT_URI`). Until configured, `GET /api/v1/auth/sso/status` reports pending requirements and token verification fails closed (`HTTP 503`).
5. Never expose `backend/data/uploads/` publicly; persist it on a private encrypted volume (`campus360_uploads`).

---

## 4. Background Task Scheduling (Outside Web Workers)
Schedule standalone jobs once per interval via **Windows Task Scheduler**, **cron**, or a dedicated sidecar container:
```powershell
# Every 5–15 minutes: SLA escalations
C:\Users\reddy\Campus360-AI\backend\.venv\Scripts\python.exe -m app.jobs.check_escalations

# Every 5 minutes: Approaching/overdue notification alerts + SMTP retries
C:\Users\reddy\Campus360-AI\backend\.venv\Scripts\python.exe -m app.jobs.process_notifications

# Hourly: Retry any failed/pending local AI analyses
C:\Users\reddy\Campus360-AI\backend\.venv\Scripts\python.exe -m app.jobs.retry_ai_analyses
```

---

## 5. SQLite-to-PostgreSQL Data Migration
```powershell
Set-Location C:\Users\reddy\Campus360-AI\backend
.\.venv\Scripts\python.exe -m scripts.migrate_sqlite_to_postgres --source-sqlite sqlite:///./data/campus360.db --dry-run
.\.venv\Scripts\python.exe -m scripts.migrate_sqlite_to_postgres --source-sqlite sqlite:///./data/campus360.db --target-postgres postgresql+psycopg://user:pass@host:5432/campus360
```
The utility copies all 20 domain tables inside a single atomic transaction, validates row parity, and resets PostgreSQL serial ID sequences cleanly.
