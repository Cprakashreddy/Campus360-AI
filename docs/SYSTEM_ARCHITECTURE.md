# Campus360 AI – System Architecture

## 1. High-Level Topology

Next.js serves all 22 App Router frontend paths on port `3000` (reachable on LAN `0.0.0.0:3000` during smartphone QR demos) and proxies every `/api/v1/*` call server-to-server via `BACKEND_INTERNAL_URL` (`http://127.0.0.1:8000` locally or `http://backend:8000` in Docker Compose). Keeping FastAPI bound to loopback (`127.0.0.1`) during local Wi-Fi demonstrations simplifies same-origin HttpOnly cookies and firewall configuration.

```mermaid
flowchart LR
    Phone["Smartphone Camera (LAN Wi-Fi)"] -->|"Scan QR: http://LAN_IP:3000/report/FAC-*"| Next["Next.js 16 Frontend (0.0.0.0:3000)"]
    Desktop["Management Browser"] -->|"https / http :3000"| Next
    Next -->|"Same-Origin Rewrite (/api/v1/*)"| FastAPI["FastAPI Backend (Python 3.11)"]
    FastAPI -->|"Auth + RBAC + CSRF"| Sec["JWT / Argon2id / Rate Limiter"]
    Sec -.->|"Optional Multi-Worker"| Redis["Redis ZSET (Production)"]
    FastAPI -->|"ORM / Alembic"| DB["SQLite (Dev) / PostgreSQL 16 (Prod)"]
    FastAPI -->|"Local CPU Inference"| AI["10-Node AI Orchestrator + Scikit-Learn / MiniLM"]
    FastAPI -->|"Private Disk I/O"| Store["uploads/complaints (EXIF-stripped)"]
    Worker["Scheduled Jobs (Task Scheduler / Cron)"] -->|"check_escalations / process_notifications / retry_ai"| DB
```

---

## 2. End-to-End QR Complaint & Resolution Workflow

```mermaid
sequenceDiagram
    participant S as Student Smartphone
    participant UI as Next.js App Router
    participant API as FastAPI v1 API
    participant DB as SQLAlchemy Database
    participant AI as Local CPU AI Pipeline
    participant M as College Management

    S->>UI: Scan QR code -> GET /report/FAC-B204AD9X
    UI->>API: GET /api/v1/auth/me (verify HttpOnly JWT)
    API-->>UI: 401 Unauthenticated
    UI-->>S: Redirect /login/student?redirect=/report/FAC-B204AD9X
    S->>API: POST /api/v1/auth/student/login (roll_number + PIN)
    API-->>S: Set HttpOnly JWT + campus360_csrf cookies
    UI->>API: GET /api/v1/student/facilities/FAC-B204AD9X
    API-->>UI: Locked student profile + registered block/floor/room
    S->>API: POST /api/v1/student/ai/suggest-category (optional)
    AI-->>S: Advisory category + confidence disclaimer
    S->>API: POST /api/v1/student/complaints (multipart form + photos)
    API->>DB: Save Complaint (C360-YYYY-NNNNN), Location Snapshot, StatusLog, Notifications
    API->>AI: analyze_complaint_safe() post-commit (10-node workflow)
    AI->>DB: Persist ComplaintAIAnalysis (never blocks 201 Created)
    M->>API: Review -> Accept/Override AI -> Assign Dept -> Start -> Resolve (+ photos)
    API->>DB: Update Complaint + StatusLog + Student Notification
    S->>API: Confirm Resolution (+ 1-5 Star Feedback) OR Reopen with reason
```

---

## 3. Two-Role Boundary & Privacy Separation
- Only `UserRole.STUDENT` and `UserRole.MANAGEMENT` exist in `app/models/enums.py`.
- Departments (`Department`) are organizational units assigned by Management; there are no Technician or Faculty logins.
- Complaints flagged `is_sensitive=True` (via deterministic safety keyword match for harassment/personal safety) are strictly restricted to `ManagementUser` accounts with `can_handle_sensitive=True` across detail views, triage updates, AI analysis endpoints, notifications, analytics, and exported CSV/XLSX/PDF reports.

## 4. Bounded 10-Node AI Execution Pipeline (`backend/app/ai/orchestrator.py`)

```mermaid
flowchart TD
    N1["1. Input Validation"] --> N2["2. Text Preprocessing (NFKC, en + te/te_rom)"]
    N2 --> N3["3. Category Classification (LogReg TF-IDF)"]
    N3 --> N4["4. Priority Prediction (Calibrated LinearSVC)"]
    N4 --> N5["5. Deterministic Safety Guardrails (Floor HIGH/CRITICAL)"]
    N5 --> N6["6. Same-Facility Duplicate Check (MiniLM / TF-IDF)"]
    N6 --> N7["7. Department Recommendation (ML + Rule Mapping + Facility)"]
    N7 --> N8["8. Extractive Summarization (Verbatim Sentence Scoring)"]
    N8 --> N9["9. Confidence Threshold Evaluation (< 0.55 Flag)"]
    N9 --> N10["10. Human Review Preparation (Audit JSON)"]
```
