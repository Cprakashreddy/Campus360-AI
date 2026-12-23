# Campus360 AI — Exhibition Judges Q&A Preparation (32 Questions)

## A. System Design, Scope & Roles
1. **Why restrict roles strictly to Student and Management instead of adding Faculty or Technician logins?**  
   Adding extra account portals widens onboarding overhead and access-control surface area. Instead, organizational maintenance units exist as **Departments** managed by authorized College Management—keeping accountability unified while preserving clear audit trails.
2. **How do QR codes work when the server runs locally for a campus exhibition?**  
   QR codes are generated dynamically using `{PUBLIC_APP_BASE_URL}/report/{facility_code}` (never hardcoded `localhost`). Over campus Wi-Fi, setting `PUBLIC_APP_BASE_URL=http://<LAN_IP>:3000` allows any smartphone to connect through the Next.js proxy while FastAPI stays securely on loopback `127.0.0.1:8000`.
3. **Does scanning a QR code prove the student is physically inside that room?**  
   No—honesty is a core design principle. QR codes can be photographed or shared, so a QR scan identifies the *registered location* reliably and removes manual room-entry errors, without falsely claiming physical GPS proof.
4. **What happens if a classroom is renamed or renovated later?**  
   `facilities.facility_code` is immutable once created, and every complaint stores an explicit location snapshot (`facility_code_snapshot`, `facility_name_snapshot`, `block_name_snapshot`, `floor_label_snapshot`, `room_number_snapshot`) at submission so historical complaints remain historically faithful.
5. **Can inactive rooms accept new complaints?**  
   No. Deactivated facilities block new complaints on both frontend lookup and backend `POST /api/v1/student/complaints`, while preserving historical analytics and complaint timelines.

## B. Artificial Intelligence, NLP & Evaluation Honesty
6. **Do you call OpenAI, Gemini API, or external translation APIs?**  
   Zero paid external APIs are required. Everything executes locally on CPU using Scikit-learn, NumPy, SciPy, and optional cached Apache-2.0 SentenceTransformer weights (`local_files_only=True`).
7. **How does the system understand Telugu and mixed Telugu-English complaints?**  
   Our custom preprocessor performs NFKC normalization without stripping Telugu Unicode (`\u0c00-\u0c7f`) and keeps negation words (`not`, `no`, `n't`). Combining word `(1,2)` n-grams with subword `char_wb (3,5)` n-grams enables resilient matching across Romanized Telugu (`"Lab lo internet work avvatledu"`), Telugu script, and spelling typos.
8. **Why report `61.96%` held-out test accuracy instead of claiming `98%`?**  
   Our synthetic dataset splits cleanly by **disjoint `scenario_group`** templates so similar phrasing never leaks across train and test (`12` overlapping maintenance categories with short ambiguous text). Reporting honest scenario-disjoint held-out metrics (`61.96%`), independent eval (`80.83%`), and locked eval (`86.11%`) builds engineering credibility rather than hiding leakage.
9. **What does the 100% selective accuracy in confidence analysis mean?**  
   At `AI_CONFIDENCE_THRESHOLD = 0.55` on `independent_eval.csv` (`n=240`), only `35.42%` of samples met the threshold (`100%` selective accuracy on that subset), while the remaining `64.58%` display `"Manual review recommended."`. We explicitly disclose coverage so selective accuracy is never presented as overall accuracy.
10. **What if an ML priority classifier under-predicts an electrical shock or harassment emergency?**  
    Deterministic safety rules (`backend/app/ai/safety_rules.py`) inspect English, Telugu, and Romanized Telugu keywords independently and enforce a hard floor (`CRITICAL` or `HIGH`). ML predictions **cannot** downgrade safety flags.
11. **Why compare dense `MiniLM-L12-v2` against `TF-IDF` for duplicate detection?**  
    Dense bi-encoder embeddings (`paraphrase-multilingual-MiniLM-L12-v2`) score `0.9375` F1 at threshold `0.60` vs `0.7852` F1 for TF-IDF (`0.28`), capturing cross-script paraphrases cleanly—at a measured CPU cost of `+985.39 MB` RAM and `25.8 ms` latency vs `~164 MB` RSS and `2.38 ms` for TF-IDF. Smaller servers can switch off dense embeddings cleanly via one environment toggle.
12. **Do duplicate links automatically merge or close student complaints?**  
    Never. Management reviews candidates and approves non-destructive `ComplaintDuplicateLink` relationships (`suggested -> confirmed/rejected`). Each student retains independent tracking and feedback rights.
13. **Is your model automatically retrained whenever Management overrides a category?**  
    No—silent online learning can poison models via bad clicks. Overrides are recorded strictly in `ai_review_feedback`, exported anonymized without student PII or sensitive cases, and only evaluated offline before promoting artifacts.
14. **Is there true agentic LLM tool calling here?**  
    No—we explicitly use a bounded, deterministic 10-node workflow orchestrator (`orchestrator.py`) rather than misleadingly branding fixed pipelines as autonomous LLM agents.

## C. Security, Privacy & Production Migration
15. **Why not authenticate students with roll number alone?**  
    Roll numbers are public institutional identifiers posted on exam halls and attendance lists. Campus360 AI strictly requires an Argon2id-hashed personal PIN in demo mode (`AUTH_MODE=demo`) and institutional OIDC/SSO (`AUTH_MODE=production`), plus sliding-window rate limiting and lockouts.
16. **How is demo authentication blocked in production?**  
    `Settings.validate_security_separation()` fails application startup if `APP_ENV=production` with `DEMO_AUTH_ENABLED=true`, weak default secrets, or `COOKIE_SECURE=false`. Production OIDC fails closed (`HTTP 503`) until IDP JWKS/issuer configuration is provided.
17. **Where are JWTs stored in the browser?**  
    Strictly in `HttpOnly`, `SameSite=Lax` cookies (`campus360_access_token`) backed by server-side `token_version` revocation and double-submit `X-CSRF-Token` validation—never in `localStorage`.
18. **How are uploaded student images protected against malware or location leaks?**  
    All uploads validate MIME signatures and Pillow image decoding (rejecting SVG/corrupt/executable files), cap pixel dimensions, strip EXIF camera/GPS metadata, store under random UUID filenames outside public web folders, and serve solely via authenticated ownership-checked endpoints.
19. **How do you handle sensitive safety/harassment complaints privately?**  
    `is_sensitive=True` complaints are accessible **only** to `ManagementUser` accounts with `can_handle_sensitive=True`. They are excluded from general analytics, general reports, non-cleared admin notifications, general duplicate searches, and AI feedback exports.
20. **How do CSV/Excel exports prevent spreadsheet formula attacks?**  
    `sanitize_export_cell()` prefixes leading `=`, `+`, `-`, `@`, `\t`, and `\r` characters cleanly across both CSV and Excel generators before writing cells.
21. **How does the app avoid race conditions on complaint IDs and concurrent updates?**  
    Complaint IDs (`C360-YYYY-NNNNN`) derive post-flush from database autoincrement primary keys cleanly inside transactions, and Management complaint mutations enforce SQLAlchemy optimistic locking (`version` -> `HTTP 409 Conflict`).
22. **Can Campus360 AI migrate from SQLite to PostgreSQL without data loss?**  
    Yes. `Campus360Base` enforces consistent constraint naming, all 7 Alembic migrations support both SQLite and PostgreSQL, and `backend/scripts/migrate_sqlite_to_postgres.py` transfers all 20 tables in a single atomic transaction with row-count verification and serial sequence resets.
23. **How do you avoid Uvicorn duplicate-job issues for escalations and emails?**  
    Instead of embedding scheduler threads inside every worker process, SLA escalations (`app.jobs.check_escalations`), notification alerts (`app.jobs.process_notifications`), and AI retries (`app.jobs.retry_ai_analyses`) run as idempotent standalone CLI scripts triggered cleanly by Task Scheduler/cron.
24. **Does the app crash if Redis or SMTP email isn't running?**  
    No. Dev mode defaults cleanly to thread-safe in-memory rate limiting (`RATE_LIMIT_BACKEND=memory`) and `simulated_dev` outbox logging (`SMTP_ENABLED=false`). Production can enable `RATE_LIMIT_FAIL_CLOSED_ON_REDIS_ERROR=true` (`HTTP 503`) cleanly.
25. **Why can't students delete their own complaints or management delete facilities/departments?**  
    Immutable audit integrity ensures historical compliance records, financial/maintenance workload metrics, and safety timelines cannot be erased. Entities use explicit status deactivation (`is_active=false`) or audited administrative states instead.
26. **How is HSTS handled so LAN HTTP demos don't get browser-locked?**  
    HSTS (`Strict-Transport-Security`) is only emitted when `APP_ENV=production` / `ENABLE_HSTS=true` over HTTPS (`X-Forwarded-Proto: https`), leaving local Wi-Fi HTTP smartphone demos completely unblocked.
27. **What prevents duplicate complaints when a student taps Submit twice or refreshes the page?**  
    Every submission attaches a client `idempotency_key` constrained cleanly (`unique`) in SQLite/PostgreSQL so duplicate submits return cleanly without creating twin complaints.
28. **What prevents duplicate notifications during repeated SLA polling?**  
    Every `Notification` and `EmailDeliveryLog` enforces a unique deterministic `event_dedupe_key` (`e.g. sla_overdue:cycle1`), ignoring duplicates safely within nested savepoints.
29. **Does your Campus Health score use a hidden ML black box?**  
    No—Campus Infrastructure Intelligence explicitly exposes its rule-based criteria (`Good`, `Attention Required`, `High Maintenance Workload` derived from open/overdue/critical workload counts) directly alongside raw facility counts.
30. **What if no complaints fall in a selected date filter on Analytics?**  
    The API returns `empty_data=True` with explicit `null` averages and the UI shows a clean empty-state notice rather than fabricating metrics or zeroed charts.
31. **What does the student see if Management closes a ticket administratively without student confirmation?**  
    Admin-closed tickets set `is_admin_closed=True` and mandatory `admin_closed_reason`, distinguishing them transparently from `student_confirmed_at` closures in both UI badges and Analytics KPIs.
32. **What real-world steps remain before deploying Campus360 AI in full institutional production?**  
    Wiring college OIDC/SSO credentials, provisioning managed PostgreSQL 16 + Redis + HTTPS TLS termination, running live smartphone camera QR scans on institutional Wi-Fi, and recalibrating the ML classifiers on consented real institutional complaint logs.
