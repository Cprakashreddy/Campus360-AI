# Campus360 AI – Complete Step-by-Step Operating Guide

**Project Title:** Campus360 AI – QR-Based Online Complaint System  
**Tagline:** *Scan. Report. Resolve.*  
**Workspace Folder:** `c:\Users\reddy\Campus360-AI`  
**User Roles:** Strictly **Student** and **Management** (no Faculty or Maintenance Staff login portals exist).

This practical guide walks you through running, demonstrating, configuring, capturing camera evidence on, connecting your smartphone to, and troubleshooting **Campus360 AI** using the actual commands, URLs, files, and UI buttons verified in this repository.

---

## 1. PROJECT STARTUP

### Option A: Single-Command Automated Demo Startup (Recommended)
From **Windows PowerShell** inside the project root (`c:\Users\reddy\Campus360-AI`):

```powershell
Set-Location c:\Users\reddy\Campus360-AI
.\scripts\start-demo.ps1
```

To also seed **~100 realistic synthetic showcase complaints** (so Analytics charts, SLA alerts, notifications, and reports have immediate demo data):

```powershell
.\scripts\start-demo.ps1 -SeedExpoDemo
```

**What `scripts/start-demo.ps1` does automatically:**
1. Verifies Python `.venv`, Node.js, and trained ML artifacts (`backend/ml/artifacts/manifest.json`).
2. Checks your laptop's active LAN IPv4 address (`Get-NetIPAddress`) and warns you if `PUBLIC_APP_BASE_URL` in `backend/.env` still says `localhost` or an outdated IP.
3. Applies Alembic migrations (`python -m app.db.migrate`) and baseline synthetic seeding (`python -m app.db.seed`).
4. Builds the Next.js production bundle if `.next` is missing (`-BuildFrontend` forces rebuild; `-DevFrontend` uses `npm run dev`).
5. Starts **FastAPI Backend** safely on loopback `127.0.0.1:8000` and waits until `/api/v1/health` returns `200 OK`.
6. Starts **Next.js Frontend** on `0.0.0.0:3000` (proxies `/api/v1/*` internally to port `8000`).
7. Saves process IDs cleanly to `logs/demo-pids.json`.

To stop both servers cleanly anytime:
```powershell
.\scripts\stop-demo.ps1
```

---

### Option B: Manual Two-Terminal Windows PowerShell Startup
Use **two separate PowerShell terminals** if you want to watch live server logs directly.

#### Terminal 1 — Database Initialization & FastAPI Backend (`127.0.0.1:8000`)
```powershell
Set-Location c:\Users\reddy\Campus360-AI\backend

# 1. Initialize / upgrade SQLite database schema cleanly (21 tables)
.\.venv\Scripts\python.exe -m app.db.migrate

# 2. Seed synthetic Management user, 24 students, 18 facilities, 12 departments, 4 SLAs
.\.venv\Scripts\python.exe -m app.db.seed

# 3. (Optional) Add ~100 synthetic showcase complaints across 12 categories & all statuses
.\.venv\Scripts\python.exe -m scripts.seed_expo_demo

# 4. Start FastAPI backend on loopback
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

#### Terminal 2 — Next.js Frontend (`0.0.0.0:3000`)
```powershell
Set-Location c:\Users\reddy\Campus360-AI\frontend

# Development hot-reload mode (great while editing code):
npm run dev -- --hostname 0.0.0.0 --port 3000

# OR production bundle mode (faster page navigation):
npm run build
npm run start -- --hostname 0.0.0.0 --port 3000
```

---

### How Are Database & AI Models Initialized and Loaded?
- **Database Initialization:** SQLite (`c:\Users\reddy\Campus360-AI\backend\data\campus360.db`) is configured in `backend/.env` (`DATABASE_URL="sqlite:///./data/campus360.db"`). Running `python -m app.db.migrate` applies all 7 Alembic revisions (`0001_phase1` to `0007_phase7_phase8`) without erasing existing records.
- **How AI Models Load:** You do **not** run a separate AI server. Pre-trained CPU Scikit-learn pipelines already live inside `backend/ml/artifacts/` (`category_pipeline.joblib`, `priority_pipeline.joblib`, `duplicate_vectorizer.joblib`, `manifest.json`). On the first complaint suggestion or triage call, `backend/app/ai/model_registry.py` (`get_ai_artifacts()`) loads and caches them once per Uvicorn worker. If `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` is cached locally (`AI_ALLOW_LOCAL_EMBEDDINGS="true"`), dense embeddings load cleanly via `local_files_only=True`; otherwise, the app automatically falls back to lightweight TF-IDF cosine (`tfidf_fallback`) with zero runtime downloads.
- *(Only needed if retraining models from scratch offline:)*
  ```powershell
  Set-Location c:\Users\reddy\Campus360-AI\backend
  .\.venv\Scripts\python.exe -m scripts.generate_training_data
  .\.venv\Scripts\python.exe -m scripts.train_models
  .\.venv\Scripts\python.exe -m scripts.generate_locked_eval
  .\.venv\Scripts\python.exe -m scripts.evaluate_models
  ```

### URLs to Open
- **Main Landing Page (Laptop):** http://localhost:3000
- **Student Login / Portal:** http://localhost:3000/login/student
- **Management Login / Console:** http://localhost:3000/login/management
- **Smartphone LAN Access (Same Wi-Fi):** `http://<YOUR_CURRENT_LAN_IP>:3000` *(see Section 6)*
- **FastAPI Swagger API Docs (Dev only):** http://127.0.0.1:8000/docs

---

## 2. DEMO LOGIN CREDENTIALS (LOCAL DEVELOPMENT ONLY)

> **Security Warning:** Demo authentication works **only** when `APP_ENV="development"`, `AUTH_MODE="demo"`, and `DEMO_AUTH_ENABLED="true"`. Setting `APP_ENV="production"` strictly blocks demo PIN/password logins.

### Where Credentials Are Configured
Open `c:\Users\reddy\Campus360-AI\backend\.env` (never commit `.env` to Git; production hosts use environment secrets instead of `.env` demo values):
- Management seed variables: `SEED_DEV_MANAGEMENT_USERNAME`, `SEED_DEV_MANAGEMENT_EMAIL`, `SEED_DEV_MANAGEMENT_PASSWORD`
- Shared Student demo PIN variable: `SEED_DEV_STUDENT_DEFAULT_PIN`

### Active Local Development Management Account
- **Login Page:** http://localhost:3000/login/management
- **Username:** `campus_admin` *(or **Email:** `admin.dev@demo.campus360.edu`)*
- **Password:** Configured in `backend/.env` under `SEED_DEV_MANAGEMENT_PASSWORD` (currently set in local dev `.env` to `CampusAdmin#2026`).

### Sample Synthetic Student Accounts (`24` Seeded Total)
- **Login Page:** http://localhost:3000/login/student
- **Shared Demo PIN:** Configured in `backend/.env` under `SEED_DEV_STUDENT_DEFAULT_PIN` (currently `246810` across all seeded synthetic students; stored as Argon2id hashes inside `students.verification_hash`).
- **Active Student Roll Numbers:**
  - **AI & DS:** `23AD001` (Aarav Sharma), `23AD002` (Diya Nair), `22AD003` (Rohan Kulkarni), `21AD004` (Meera Krishnan)
  - **CSE:** `24CS001` (Kabir Verma), `23CS002` (Ananya Iyer), `22CS003` (Siddharth Rao)
  - **ECE:** `24EC001` (Vikram Menon), `23EC002` (Priya Subramanian), `22EC003` (Arjun Chatterjee)
  - **EEE:** `24EE001` (Karthik Reddy), `23EE002` (Sneha Joshi), `22EE003` (Manish Tiwari), `21EE004` (Pooja Bansal)
  - **MECH:** `24ME001` (Rahul Mishra), `23ME002` (Nikhil Patil), `22ME003` (Tanvi Kulkarni)
  - **CIVIL:** `24CE001` (Aditi Kapoor), `23CE002` (Pranav Hegde), `22CE003` (Shreya Sen), `21CE004` (Devansh Malhotra)
- **Inactive Roll Numbers (for testing account-inactive login rejection):** `21CS004`, `21EC004`, `21ME004`

### Creating Additional Student Accounts
There is no public student signup page. Management creates student records in two ways:
1. Manually via **Management -> Students (`/management/students`) -> Add Student** -> fill Roll Number, Full Name, Department, Year, Section, Optional Email -> Save.
2. In Demo mode, click the **PIN** button on that student's table row (`DemoPinModal`) to hash and store a 4–32 character personal verification PIN (no spaces; never included in Excel/CSV import files).

### Resetting Demo Credentials Securely
- **Option 1 (Single Student PIN via UI):** Log in as Management -> go to `/management/students` -> locate the student row -> click **PIN** -> enter a new demo PIN (hashed immediately with Argon2id).
- **Option 2 (Rotate / Reset All Demo Credentials + Unlock Locked Accounts):**
  1. Edit `SEED_DEV_MANAGEMENT_PASSWORD` and/or `SEED_DEV_STUDENT_DEFAULT_PIN` inside `backend/.env`.
  2. Run the guarded CLI rotation utility (refuses to run in production, updates strictly `is_demo_record=True` rows, clears brute-force lockouts, and increments `token_version` so prior sessions expire immediately):
     ```powershell
     Set-Location c:\Users\reddy\Campus360-AI\backend
     .\.venv\Scripts\python.exe -m scripts.reset_demo_credentials --confirm
     ```

---

## 3. MANAGEMENT PORTAL WALKTHROUGH

### Login & Overview
1. Open http://localhost:3000/login/management.
2. Ensure **Demo Mode** tab is selected (default in development).
3. Enter `campus_admin` (or `admin.dev@demo.campus360.edu`) and the password from `backend/.env`, then click **Sign In**.
4. You land on `/management` showing live DB KPIs (Total Students, Active Locations, Complaint lifecycle counts, Overdue/Critical counts, Average Satisfaction, Department Workload, Overdue/Critical tables, and Recent Feedback).

### Student Directory (`/management/students`)
- **Add Manually:** Click **Add Student** -> enter unique Roll Number, Full Name, Department, Academic Year (`1–4`), Section, Optional College Email, Active toggle -> Submit. Then click **PIN** on the row to assign their demo login PIN.
- **Bulk Import from Excel (`.xlsx`) or CSV:**
  1. Click **Bulk Import (CSV / XLSX)**.
  2. Click **Excel (.xlsx)** or **CSV Template** to download the template (`roll_number`, `full_name`, `department`, `academic_year`, `section`, optional `institutional_email` — no PINs/passwords allowed).
  3. Fill rows in Excel and drop/choose the `.xlsx` file (`<= 2 MB`, formula prefixes stripped safely).
  4. Review the automatic **Dry-Run Validation** summary (created vs duplicate/row errors) -> click **Confirm Import**.
- **Search / Filter / Deactivate:** Filter by department, year, active/inactive, or search roll number/name. Click **Deactivate** instead of deleting so historical complaints preserve reporter records.

### Campus Locations & QR Codes (`/management/locations`)
- **Add Classrooms & Buildings:** Click **Add Location** -> fill **Facility Name** (e.g. `Seminar Hall C-301`), **Building / Block**, **Floor**, **Room Number**, **Facility Type** (`14` types: Classroom, Computer Laboratory, Engineering Laboratory, Library, Washroom, Seminar Hall, Canteen, Hostel, Auditorium, Sports Facility, Drinking Water Facility, Parking Area, Administrative Office, Other), Optional Department -> click **Create Location**. An immutable opaque `FAC-*` code is auto-generated.
- **Generate & Preview QR Code:** Locate the facility row and click the **QR** button (`Preview, download, or print QR code`). The modal verifies `PUBLIC_APP_BASE_URL` (rejecting `localhost`/`127.0.0.1`) and displays the scannable high-contrast QR encoding `{PUBLIC_APP_BASE_URL}/report/{facility_code}`.
- **Download PNG / SVG or Print A4 Labels:** Inside the QR modal, click **PNG**, **SVG**, or **Print**. To print or export multiple labels at once, check multiple facility checkboxes in the table -> click **Print Selected** (formats an A4 multi-card print grid hiding navigation bars) or **Download QR ZIP**.

### Departments & Rule Mappings (`/management/departments`)
- **Manage Departments:** View the `12` seeded maintenance/admin units (`DEPT-ELEC`, `DEPT-IT`, `DEPT-LAB`, `DEPT-PLUMB`, `DEPT-HOUSE`, `DEPT-INFRA`, `DEPT-CIVIL`, `DEPT-CANTEEN`, `DEPT-HOSTEL`, `DEPT-LIBRARY`, `DEPT-SAFETY`, `DEPT-GEN`), click **Add Department** to create a unit, or **Edit** / **Deactivate**.
- **Category-to-Department Rules:** Update any of the `12` complaint category mappings below the directory table so rule-based routing and AI triage suggest the right unit automatically.

### Complaints Inbox, AI Triage & Resolution (`/management/complaints`)
1. Open **Complaints** from the sidebar -> filter by status, priority, category, building, department, overdue state, escalation level, or search `C360-...`.
2. Click any complaint (`C360-...`) to open `/management/complaints/[complaint_reference]`.
3. **Review Submission:** Under **Review Submission**, click **Move to Under Review** (`SUBMITTED -> UNDER_REVIEW`).
4. **Review AI Recommendations (`AI Triage Suggestions` panel):**
   - Inspect predicted category, calibrated confidence, top contributing words (`explanation`), extractive summary, deterministic safety flags, rule+ML department recommendation, and **Potential Duplicate Complaints** (same facility).
   - Click **Accept AI Recommendations** to accept and apply category, priority, and active department, OR click **Override with Reason** to enter corrections (`AIReviewFeedback` records your decision for offline evaluation without forcing automatic retraining).
   - Link confirmed duplicates non-destructively (**Confirm Duplicate** / **Reject**) under the Duplicate panel if two tickets describe the same room issue.
5. **Assign Department & Update Priority:** If not already assigned via AI approval, pick an active unit in **Assign Department** -> click **Assign Department** (`UNDER_REVIEW -> ASSIGNED`). Optionally adjust priority (requires reason) or post **Progress Notes** (toggle *Internal Management Only* vs *Student-Visible Update*).
6. **Start Maintenance:** Click **Start Maintenance (In Progress)** (`ASSIGNED -> IN_PROGRESS`).
7. **Upload Resolution Photos & Mark Resolved:**
   - Enter mandatory **Resolution Notes** describing the repair/inspection.
   - Under **Resolution Photos (Optional)**, click **Take Photo** (camera capture) or **Upload from Gallery** (attach up to `3` JPEG/PNG/WebP images `<= 5 MB`).
   - Tick **"I confirm work is complete and ready for student verification."** -> click **Mark Resolved** (`IN_PROGRESS -> RESOLVED`).

---

## 4. STUDENT PORTAL WALKTHROUGH

1. **Open Student Portal:** Visit http://localhost:3000/student (redirects to `/login/student` if unauthenticated).
2. **Scan a Classroom QR Code:**
   - **Recommended on Smartphone:** Point your phone's native Camera app at the printed QR code -> tap the `http://<LAN_IP>:3000/report/FAC-...` banner link.
   - **On Laptop / Manual Lookup:** On `/student`, enter the printed Facility Code (e.g. `FAC-B204AD9X`) into **Scan Campus Location** and click **Open Location** (or click **Browser Camera** if running on `localhost` / `https://` in Chromium).
3. **Two-Step Identity Verification:**
   - If you scanned the QR before logging in, you land on `/login/student?redirect=%2Freport%2FFAC-...`.
   - Step 1: Enter Roll Number (e.g. `23AD001`) -> **Continue to PIN Verification**.
   - Step 2: Enter Personal PIN (`246810` in demo mode) -> **Verify & Sign In**. You are redirected automatically back to `/report/FAC-...`.
4. **Verify Auto-Identified Location:** Confirm your **Verified Student Identity** card and locked **Registered Campus Location** (Facility Name, Block, Floor, Room Number, Facility Type) match the room cleanly. Inactive or invalid rooms are blocked.
5. **Register Complaint & Use AI Suggestions:**
   - Enter a short **Title** (`5–120` chars) and **Detailed Issue Description** (`10–2000` chars).
   - Click **Suggest Category (Local AI)** to get an automatic category prediction (works on English, Telugu Unicode, and Romanized Telugu like `"Lab lo wifi work avvatledu"`), or pick from the `12` categories manually.
6. **Upload Photo Evidence:** Click **Take Photo** or **Upload from Gallery** (`<= 3` JPEG/PNG/WebP images, `<= 5 MB` each; EXIF GPS/device metadata is stripped on upload). Review thumbnail previews -> **Submit Complaint**.
7. **Track Status & Notifications:**
   - Save/copy your `C360-YYYY-NNNNN` tracking ID or click **Track Complaint** -> `/student/complaints/[ref]`.
   - Click the top-right **Notification Bell** (or `/student/notifications`) to see submission, review, department assignment, work-started, and resolution alerts.
8. **Confirm Resolution (5-Star Feedback) or Reopen:**
   - Once status reaches **Resolved**, review Management's resolution notes and resolution photos.
   - Click **Confirm Resolution** -> choose **1–5 stars** + optional comments -> click **Confirm & Submit Feedback** (`RESOLVED -> CLOSED`).
   - If the repair is incomplete, click **Issue Not Resolved (Reopen)** -> enter a mandatory explanation -> click **Reopen Complaint** (`RESOLVED -> REOPENED`, starting a new SLA cycle while preserving history).

---

## 5. CAMERA AND PHOTO CAPTURE (INSPECTED & ENHANCED)

### Actual Implementation Status
- **In-Browser QR Code Scanning (`/student` -> `Browser Camera`):** Implemented in `StudentDashboardClient.tsx` using `navigator.mediaDevices.getUserMedia` + Chromium `BarcodeDetector({ formats: ["qr_code"] })`.
  - **Limitation:** Browser `getUserMedia` requires a **secure context (`https://` or `http://localhost`)** AND `BarcodeDetector` is supported primarily in Chromium-based browsers (Desktop/Android Chrome & Edge), **not** iOS Safari or plain HTTP LAN (`http://<LAN_IP>:3000`). That is why your smartphone's **native Camera app** is the primary QR scanning method.
- **Direct Evidence Photo Capture & Gallery Upload (`/report/[facility_code]` & Management Resolution):** Implemented via `frontend/src/components/complaints/PhotoEvidencePicker.tsx` providing two dedicated buttons side-by-side:
  1. **Take Photo:**
     - **On Smartphones (even over plain HTTP LAN `http://<LAN_IP>:3000`):** Triggers `<input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" />`, directly opening your smartphone's rear camera app with zero HTTPS restriction.
     - **On Laptops (`http://localhost:3000` or `https://...`):** Opens a **Live Camera Capture** modal powered by `navigator.mediaDevices.getUserMedia`, showing a live `<video>` feed and a **Capture Photo** button that saves a frame cleanly as a JPEG file (`<= 5 MB`) with full preview/remove controls and server-side Pillow decode + EXIF removal. Includes **Use Device Picker Instead** fallback if no webcam is attached.
  2. **Upload from Gallery:** Triggers `<input type="file" accept="image/jpeg,image/png,image/webp" multiple />` so users can attach up to `3` existing photos (`<= 5 MB` each).

### Enabling Camera Permissions
- **Android Chrome:** Tap the **Lock / Site Info icon** left of the address bar -> **Permissions** -> set **Camera** to **Allow** (or Android Settings -> Apps -> Chrome -> Permissions -> Camera). Note: On plain HTTP LAN URLs (`http://10.x.x.x:3000`), use the **Take Photo** button (native OS camera picker works without HTTPS) rather than the in-app **Browser Camera** QR scanner.
- **iPhone / iPad Safari:** iOS Settings -> Safari -> **Camera** -> Ask or Allow. Always scan printed QR codes with the native iPhone **Camera** app.
- **Windows Laptop (Edge / Chrome):** Click the **Lock / Tune icon** in the browser address bar (`localhost:3000`) -> toggle **Camera** to **Allow**, and verify Windows Settings -> **Privacy & security -> Camera -> Let desktop apps access your camera** is **On**.

### Handling Camera Permission Errors
If permission is blocked (`NotAllowedError`), no camera hardware exists (`NotFoundError`), another app locks the webcam (`NotReadableError`), or the page runs over non-HTTPS LAN (`SecurityError`):
- Read the inline alert in the modal, click **Use Device Picker Instead**, or click **Upload from Gallery** to attach a saved JPEG/PNG/WebP image without losing your complaint form text.

---

## 6. SMARTPHONE CONNECTION & LOCAL WI-FI QR SETUP

1. **Find Your Laptop's Active LAN IPv4 Address:**
   In PowerShell run:
   ```powershell
   ipconfig | Select-String "IPv4"
   ```
   Copy the active Wi-Fi IPv4 address (for example `10.127.69.98` or `192.168.1.42`). Never use `127.0.0.1` or `localhost` inside QR codes meant for a phone.
2. **Update `PUBLIC_APP_BASE_URL` in `backend/.env`:**
   ```dotenv
   PUBLIC_APP_BASE_URL="http://<YOUR_CURRENT_LAN_IP>:3000"
   ```
   Then restart the backend & frontend servers (`.\scripts\stop-demo.ps1` then `.\scripts\start-demo.ps1`) so the new URL is loaded.
3. **Connect Both Devices to the Same Wi-Fi / Mobile Hotspot:**
   - Ensure your laptop and phone are on the same Wi-Fi or personal mobile hotspot *(some college/public Wi-Fi routers enable "AP Isolation", which blocks device-to-device traffic — a laptop or phone Wi-Fi hotspot avoids that cleanly)*.
4. **Verify Frontend Port `3000` Through Windows Firewall (Do NOT Disable Firewall):**
   - Keep Windows Defender Firewall **enabled**.
   - Keep FastAPI bound strictly to `127.0.0.1:8000` (Next.js already proxies all `/api/v1/*` requests internally, so only port `3000` needs LAN reachability).
   - If your smartphone times out connecting to `http://<YOUR_CURRENT_LAN_IP>:3000`, run an **Administrator PowerShell** once to allow inbound TCP `3000` on **Private** networks only:
     ```powershell
     New-NetFirewallRule -DisplayName "Campus360 Frontend Port 3000" -Direction Inbound -Protocol TCP -LocalPort 3000 -Action Allow -Profile Private
     ```
5. **Generate & Scan Smartphone QR Codes:**
   - On your laptop, open http://localhost:3000/management/locations -> click **QR** on any room -> confirm the **Encoded Smartphone URL** displays `http://<YOUR_CURRENT_LAN_IP>:3000/report/FAC-...` -> point your phone's native Camera app at the screen or printed label to open it.

---

## 7. COMPLETE LIVE DEMONSTRATION SCRIPT (END-TO-END)

1. **Management Creates Location & QR:** Sign in at `/login/management` (`campus_admin` + `.env` password) -> `/management/locations` -> click **Add Location** -> Name: `AI Seminar Room D-201`, Block: `Block D`, Floor: `2nd Floor`, Room: `D-201`, Type: `Classroom` -> **Create Location** -> click **QR** on the new row.
2. **Student Scans & Logs In:** On smartphone (or browser tab), scan the QR URL -> redirects to `/login/student?redirect=%2Freport%2FFAC-...` -> enter `23AD001` -> Continue -> enter `246810` -> lands automatically back on `/report/FAC-...` with `23AD001` and `AI Seminar Room D-201` locked.
3. **Student Captures Evidence & Submits:** Type title `"Ceiling projector flickers during demo"` and description `"Overhead ceiling projector shuts off intermittently during class presentations."` -> click **Suggest Category (Local AI)** -> click **Take Photo** (snap live photo or camera capture) or **Upload from Gallery** -> click **Submit Complaint** -> note `C360-YYYY-NNNNN`.
4. **Automatic AI Analysis:** Immediately post-submit, the 10-node CPU AI orchestrator computes category probability, priority estimation, safety rules, extractive summary, token weights, same-facility duplicates, and department recommendation.
5. **Management Triages, Assigns & Resolves:** Open `/management/complaints/C360-YYYY-NNNNN` -> click **Move to Under Review** -> click **Accept AI Recommendations** -> ensure active department (`IT Support`) is assigned -> click **Start Maintenance (In Progress)** -> enter resolution notes, attach a resolution photo via **Take Photo** / **Upload from Gallery**, check confirmation -> click **Mark Resolved**.
6. **Student Confirms & Rates:** Refresh `/student/complaints/C360-YYYY-NNNNN` (or click unread **Notification Bell**) -> review repair notes & photo -> click **Confirm Resolution** -> pick `5` stars + comment -> **Confirm & Submit Feedback** -> ticket transitions to **Closed** and updates `/management/analytics` & downloadable PDF reports.

---

## 8. OTHER IMPLEMENTED FEATURES & CONFIGURATION NOTES

### Ready & Active Out of the Box
- **AI Insights (`/management/ai-insights`):** Displays active model readiness (`c360-sklearn-v1.0.0`), live acceptance/override telemetry (`AIReviewFeedback`), latency benchmarks, dense vs TF-IDF duplicate sweep comparisons, and scenario-disjoint **synthetic** evaluation charts (strictly labeled as synthetic benchmarks).
- **Duplicate Complaint Detection:** On `/management/complaints/[ref]`, filters unresolved, non-sensitive complaints at the **same facility**, displays cosine similarity scores via local `paraphrase-multilingual-MiniLM-L12-v2` (or `tfidf_fallback`), and allows Management to **Confirm** or **Reject** non-destructive links (`ComplaintDuplicateLink`) without deleting or auto-closing student tickets.
- **Priority Recommendations & Deterministic Safety Guardrails:** Priority model suggests `LOW`/`MEDIUM`/`HIGH`/`CRITICAL`, while keyword safety rules force immediate `HIGH`/`CRITICAL` floors and `can_handle_sensitive` restrictions whenever hazard/harassment keywords appear.
- **SLA Escalation (`/management/sla`):** Configures target elapsed hours (`CRITICAL=2h`, `HIGH=24h`, `MEDIUM=48h`, `LOW=72h`) and escalation steps. Click **Run Escalation Check Now** in UI or run outside Uvicorn via:
  ```powershell
  Set-Location c:\Users\reddy\Campus360-AI\backend
  .\.venv\Scripts\python.exe -m app.jobs.check_escalations
  ```
- **In-App Notifications (`/student/notifications` & `/management/notifications`):** Persistent deduplicated bell dropdown polling every 30s (pauses automatically when browser tab is hidden) with strict ownership & sensitive-case isolation.
- **Analytics Dashboards (`/management/analytics`):** Interactive Recharts KPIs & 10 charts across `Today`, `7d`, `30d`, `90d`, configurable `Academic Period`, and `Custom` dates, plus rule-based **Campus Infrastructure Intelligence** (`Good`, `Attention Required`, `High Maintenance Workload`).
- **Downloadable Reports (`/management/reports`):** Exports 8 report types across **PDF** (ReportLab), **Excel (`.xlsx`)** (`openpyxl`), and **CSV**. All general exports exclude student names/roll numbers and sensitive complaints, neutralize formula prefixes (`=`, `+`, `-`, `@`), and log to `ReportAuditLog`.
- **Application Settings (`/management/settings`):** Configures institution branding, safe logo path/URL, configurable academic period dates, notification toggles, and AI confidence/duplicate thresholds with `SettingsAuditLog` tracking.

### Features Requiring Additional Configuration (or Not Active in Local Dev by Default)
- **Live Outbound SMTP Emails:** `SMTP_ENABLED="false"` in local dev; email alerts log safely in `email_delivery_logs` as `simulated_dev` (no actual email delivered). Requires configuring valid SMTP server variables (`SMTP_ENABLED=true`, `SMTP_ALLOW_REAL_DELIVERY=true`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`) and production flags for real delivery.
- **Institutional OIDC / SSO Login:** `InstitutionalOIDCProvider` (`GET /api/v1/auth/sso/status`) is implemented and fails closed (`HTTP 503`) in production until college Identity Provider URLs (`OIDC_ISSUER_URL`, `OIDC_CLIENT_ID`, `OIDC_JWKS_URL`, `OIDC_REDIRECT_URI`) and `PRODUCTION_AUTH_PROVIDER_CONFIGURED=true` are supplied.
- **PostgreSQL 16 & Redis Distributed Rate Limiter:** Schema & Alembic migrations (`migrate_sqlite_to_postgres.py`) and `SlidingWindowRateLimiter` Redis ZSET support (`RATE_LIMIT_BACKEND=redis`) are implemented and verified via SQLite dry-run / mocked Redis; live PostgreSQL/Redis daemons require external PostgreSQL/Redis or Docker Desktop host deployment (`docker-compose.production.yml`).
- **Scheduled Background Workers:** `app.jobs.check_escalations`, `app.jobs.process_notifications`, and `app.jobs.retry_ai_analyses` must be scheduled via Windows Task Scheduler or cron rather than running as automatic background threads inside Uvicorn.
- **In-Browser QR Scanner over LAN HTTP:** Browsers block `getUserMedia` on non-HTTPS LAN IPs (`http://10.x.x.x:3000`), so use your smartphone's native Camera app on LAN HTTP, or deploy behind HTTPS for in-browser QR scanning on phones.

---

## 9. TROUBLESHOOTING

| Symptom | Cause & Exact Fix |
|---|---|
| **Backend fails to start (`uvicorn` error / port busy)** | Check if old process holds port `8000` (`netstat -ano \| Select-String ":8000"`). Run `.\scripts\stop-demo.ps1`, ensure you are using `backend\.venv\Scripts\python.exe`, and check `backend/.env` has `APP_ENV="development"` + `>=32`-char `JWT_SECRET_KEY`. |
| **Frontend fails to start / stale build error** | Run inside `frontend\`: `npm run build` (if `.next` corrupted, delete `.next` and rebuild cleanly), check `frontend\.env.local` has `BACKEND_INTERNAL_URL="http://127.0.0.1:8000"`, and verify port `3000` is free. |
| **Database connection / migration failure** | Inside `backend\`, verify `backend/data/` exists and run `.\.venv\Scripts\python.exe -m app.db.migrate`. If PostgreSQL is used, confirm `DATABASE_URL` starts with `postgresql+psycopg://` and the Postgres service is reachable. |
| **Invalid demo credentials (`401` / lockout)** | Check for accidental spaces when typing/pasting, confirm account isn't one of the 3 seeded inactive test accounts (`21CS004`, `21EC004`, `21ME004`), or run `.\.venv\Scripts\python.exe -m scripts.reset_demo_credentials --confirm` inside `backend\` to reset demo hashes & clear lockouts. |
| **QR code won't generate ("localhost/127.0.0.1 rejected")** | `qr_service.py` blocks `localhost`/`127.0.0.1` QR URLs intentionally so smartphones can scan them. Set `PUBLIC_APP_BASE_URL="http://<YOUR_LAN_IP>:3000"` in `backend/.env` and restart the backend. |
| **Smartphone cannot open QR URL over Wi-Fi** | Verify laptop `ipconfig` IP matches `PUBLIC_APP_BASE_URL`, connect phone & laptop to the same Wi-Fi/hotspot (disable AP isolation), and add the Windows Private-network Firewall rule allowing TCP port `3000` (do **not** disable Windows Firewall). |
| **Browser camera permission denied / HTTPS error** | On phones over `http://<LAN_IP>:3000`, use the phone's **native Camera app** for QR scanning and click **Take Photo** (uses native `<input capture="environment">` without needing HTTPS). On laptop `http://localhost:3000`, click the address-bar Lock icon -> Camera -> Allow, or click **Upload from Gallery**. |
| **Image upload rejected (`415` / `400` / size error)** | Only real `.jpg`, `.jpeg`, `.png`, or `.webp` images `<= 5 MB` (max `3` per complaint/resolution) that decode cleanly via Pillow are permitted. SVG, PDF, corrupted images, or empty files are blocked securely. |
| **AI suggestions say unavailable / fallback mode** | Verify `backend/ml/artifacts/manifest.json` and `.joblib` files exist (or run `python -m scripts.train_models`). If `sentence-transformers` weights aren't cached, duplicate detection explicitly uses `tfidf_fallback` without blocking complaints. |
| **Notifications or PDF/Excel/CSV reports fail** | Verify you are signed in with the proper role (`Management` for `/management/reports`), ensure you aren't exceeding the report export rate limit, and run `.\.venv\Scripts\python.exe -m app.db.migrate` if `0007_phase7_phase8` tables (`notifications`, `report_audit_logs`) are missing. |

---

## 10. QUICK REFERENCE GUIDE

| Item | Verified Reference |
|---|---|
| **App URLs** | Landing: `http://localhost:3000` &bull; Student: `/student` (`/login/student`) &bull; Management: `/management` (`/login/management`) &bull; Mobile LAN: `http://<YOUR_LAN_IP>:3000` &bull; API Health: `http://127.0.0.1:8000/api/v1/health` |
| **Management Demo Login** | Identifier: `campus_admin` or `admin.dev@demo.campus360.edu` &bull; Password: `backend/.env` -> `SEED_DEV_MANAGEMENT_PASSWORD` (`CampusAdmin#2026` in current local dev `.env`) |
| **Sample Student Roll Numbers** | Active: `23AD001`, `23AD002`, `24CS001`, `23CS002`, `24EC001`, `24EE001`, `24ME001`, `24CE001` (24 total) &bull; Inactive tests: `21CS004`, `21EC004`, `21ME004` &bull; Shared PIN: `backend/.env` -> `SEED_DEV_STUDENT_DEFAULT_PIN` (`246810` in local dev) |
| **Sample Facility QR Codes** | `FAC-B204AD9X` (AI & DS Lab), `FAC-A101K9M2` (Lecture Hall A-101), `FAC-B301CS4V` (CSE Systems Lab), `FAC-C201SH3W` (Seminar Hall) &bull; Inactive test: `FAC-A099IN3M` |
| **Quick Startup Command** | `.\scripts\start-demo.ps1 -SeedExpoDemo` (Stop: `.\scripts\stop-demo.ps1`) |
| **Manual Startup (2 Terminals)** | T1: `cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000` <br> T2: `cd frontend; npm run start -- --hostname 0.0.0.0 --port 3000` |
| **Credential Reset CLI** | `cd backend; .\.venv\Scripts\python.exe -m scripts.reset_demo_credentials --confirm` |
| **Database Location & Migrations** | `backend/data/campus360.db` (SQLite, 21 tables) &bull; Apply: `.\.venv\Scripts\python.exe -m app.db.migrate` |
| **QR Generation Process** | Set `PUBLIC_APP_BASE_URL="http://<LAN_IP>:3000"` in `backend/.env` -> restart -> `/management/locations` -> click **QR** / **PNG** / **SVG** / **Print** |
| **Camera Requirements** | Native phone camera scans QR & **Take Photo** (`capture="environment"`) works over LAN HTTP; laptop live capture & in-browser QR scanner require `localhost` or HTTPS + camera permission |
| **10-Step Live Demo Flow** | Create location -> Preview QR -> Phone scans QR -> Student login -> **Take Photo** / Gallery + AI Suggest + Submit -> AI analyzes -> Mgmt Review/Accept/Assign/Start -> Resolve (+ photo) -> Student Reopen or Confirm (1–5★) -> Analytics & PDF Report |
