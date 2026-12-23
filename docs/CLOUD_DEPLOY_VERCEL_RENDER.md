# Campus360 AI – Cloud Deployment Guide (Vercel + Render / Railway)

This guide deploys **Campus360 AI (Annamacharya University, Rajampet)** for 24/7 public HTTPS access:
- **Frontend:** Next.js on **Vercel** (`https://<your-app>.vercel.app`)
- **Backend & PostgreSQL:** Python FastAPI + PostgreSQL on **Render** *(via [render.yaml](../render.yaml))* or **Railway**

> **Why split Vercel + Render/Railway?**  
> FastAPI runs Python ML pipelines (`Scikit-learn`), image/QR verification (`Pillow`, `OpenCV`), and PDF exports cleanly inside a persistent Python container, while Vercel serves Next.js globally and rewrites `/api/v1/*` **same-origin** to your backend (`BACKEND_INTERNAL_URL`) so `HttpOnly` auth cookies work on iOS Safari, Android Chrome, and laptops.

---

## Step 1: Push Your Code Safely to GitHub

Your `.gitignore` already excludes `backend/.env`, `backend/data/campus360.db`, and `backend/data/uploads/` so no local secrets or database files are exposed publicly.

From PowerShell inside `C:\Users\reddy\Campus360-AI`:

```powershell
Set-Location C:\Users\reddy\Campus360-AI
git init
git add .
git status   # Confirm NO .env or *.db files appear!
git commit -m "Initial Campus360 AI Annamacharya University deployment build"
```

Create a **private or public GitHub repository** (e.g. `campus360-ai`), add its remote, and push:

```powershell
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
git push -u origin main
```

---

## Step 2: Deploy Backend + PostgreSQL on Render (Recommended Free Blueprint)

1. Open https://dashboard.render.com -> **New + -> Blueprint**.
2. Connect your GitHub repository (`render.yaml` in the repo root is detected automatically).
3. Render prompts for the environment variables marked `sync: false`:
   - `PUBLIC_APP_BASE_URL`: temporarily enter `https://placeholder.vercel.app` (you will replace this with your real Vercel URL right after Step 4)
   - `CORS_ORIGINS`: temporarily enter `https://placeholder.vercel.app`
   - `SEED_DEV_MANAGEMENT_PASSWORD`: set a strong demo admin password (e.g. `SetStrongShowcaseAdminPassword#2026`)
   - `SEED_DEV_STUDENT_DEFAULT_PIN`: e.g. `246810`
4. Click **Apply**. Render builds [backend/Dockerfile](../backend/Dockerfile), creates PostgreSQL (`campus360-db`), and runs `python -m app.db.migrate` automatically.
5. Once live, copy your Render backend URL, e.g. `https://campus360-backend.onrender.com`, and verify `https://campus360-backend.onrender.com/api/v1/health` returns `"status": "healthy"`.

*(Note: `render.yaml` sets `APP_ENV="staging"`, `AUTH_MODE="demo"`, `DEMO_AUTH_ENABLED="true"`, `COOKIE_SECURE="true"`, and `AI_ALLOW_LOCAL_EMBEDDINGS="false"` so Roll Number + Password logins work over HTTPS for your showcase cleanly within Render Free's 512 MB RAM.)*

### Alternative: Deploy Backend on Railway
1. Open https://railway.app -> **New Project -> Deploy from GitHub repo**.
2. Set the service **Root Directory** to `backend` (Railway automatically builds `backend/Dockerfile` and respects `$PORT`).
3. Add a **PostgreSQL** service in the same Railway project and link `DATABASE_URL`.
4. Add the environment variables from `render.yaml` (`APP_ENV=staging`, `DEBUG=false`, `AUTH_MODE=demo`, `DEMO_AUTH_ENABLED=true`, `COOKIE_SECURE=true`, `AI_ALLOW_LOCAL_EMBEDDINGS=false`, `JWT_SECRET_KEY`, `QR_SIGNING_SECRET`, `PUBLIC_APP_BASE_URL`, `CORS_ORIGINS`).

---

## Step 3: Push Your Local 72 Students (`24AFCSM...`), Class Passwords & Annamacharya Settings to Cloud PostgreSQL

Copy the **External Database URL** from your Render `campus360-db` dashboard (or Railway PostgreSQL **Connect -> Public Network**).

From PowerShell on your laptop (`C:\Users\reddy\Campus360-AI\backend`):

```powershell
Set-Location C:\Users\reddy\Campus360-AI\backend

# 1. Dry-run verification first
.\.venv\Scripts\python.exe -m scripts.migrate_sqlite_to_postgres --source-sqlite sqlite:///./data/campus360.db --dry-run

# 2. Transfer all 72 students (including 48 class profiles + @au.edu.in emails), facilities, departments, SLAs, and Annamacharya settings
.\.venv\Scripts\python.exe -m scripts.migrate_sqlite_to_postgres --source-sqlite sqlite:///./data/campus360.db --target-postgres "<YOUR_EXTERNAL_POSTGRES_URL>"
```

*(Never commit the External Postgres URL to Git! If your Render DB already ran `app.db.seed`, pass `--truncate-target --confirm-truncate` only on a fresh empty cloud DB before showcase.)*

---

## Step 4: Deploy Frontend on Vercel

1. Open https://vercel.com/new -> import the same GitHub repository.
2. Under **Root Directory**, click **Edit** and select **`frontend`**.
3. Under **Environment Variables**, add:
   - `BACKEND_INTERNAL_URL` = `https://campus360-backend.onrender.com` *(your exact Render or Railway URL from Step 2, without trailing slash)*
   - `NEXT_PUBLIC_API_BASE_URL` = *(leave empty / blank so Vercel proxies `/api/v1/*` same-origin)*
   - `NEXT_PUBLIC_AUTH_MODE` = `demo`
   - `ENABLE_HSTS` = `true`
4. Click **Deploy**.
5. Once live, copy your Vercel URL (for example `https://campus360-au.vercel.app`).

---

## Step 5: Link Vercel HTTPS Domain Back to Render / Railway (For QR Codes)

1. Go back to your Render (`campus360-backend`) or Railway service **Environment Variables**.
2. Set:
   - `PUBLIC_APP_BASE_URL` = `https://<YOUR-VERCEL-APP>.vercel.app`
   - `CORS_ORIGINS` = `https://<YOUR-VERCEL-APP>.vercel.app`
3. Trigger a quick restart / manual redeploy on Render or Railway so the backend loads your Vercel domain.
4. **Result:** Every generated QR code now encodes `https://<YOUR-VERCEL-APP>.vercel.app/report/FAC-...` and **Browser Camera** live QR scanning works directly on smartphones because the site runs over HTTPS!

---

## Important Cloud Notes & Limitations
- **Free Tier Cold Starts (Render Free):** Free Render web services sleep after 15 minutes of inactivity and take ~30–50 seconds on the very first wakeup request. Open your `/api/v1/health` URL 1 minute before presenting.
- **Uploaded Complaint Photos on Ephemeral Containers:** PostgreSQL stores all database records persistently, whereas image files uploaded to `/app/data/uploads` inside a free stateless container reset on container redeploy unless you mount a persistent Disk/Volume (`/app/data/uploads`) on Render Starter (`$7/mo`) or Railway Volume.
- **Moving to Strict Institutional Production Later:** Switch `APP_ENV=production`, `AUTH_MODE=production`, `DEMO_AUTH_ENABLED=false`, add Redis (`RATE_LIMIT_BACKEND=redis`), and configure college `OIDC_*` credentials per [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md).
