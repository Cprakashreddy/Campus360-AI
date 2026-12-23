# Campus360 AI — 5-Minute Live Expo Demo Script (AI & DS Laboratory)

**Pre-Demo Check (2 minutes before judges arrive):**
1. Connect laptop and demo smartphone to the same Wi-Fi hotspot (`ipconfig` verified in `backend/.env`).
2. Run `.\scripts\start-demo.ps1 -SeedExpoDemo` in PowerShell (loads 24 synthetic students, 18 facilities, 12 departments, and 100 synthetic complaints).
3. Open two browser tabs beforehand on laptop:
   - Tab A: `http://localhost:3000/management` (signed in as `campus_admin`)
   - Tab B: `http://localhost:3000/management/locations` (with `FAC-B204AD9X` QR printed cleanly beside keyboard).

---

## Minute 0:00 – 1:00 | Introduction & Physical QR Scan
- *"Welcome to Campus360 AI — Scan. Report. Resolve. Notice we strictly support Student and Management roles cleanly without extra faculty/staff maintenance portals."*
- Point smartphone camera at the printed `FAC-B204AD9X` (AI & DS Deep Learning Laboratory) QR label.
- Show the mobile browser landing seamlessly on `/login/student?redirect=/report/FAC-B204AD9X`.

## Minute 1:00 – 2:15 | Secure Student Verification & Multilingual AI Assist
- Sign in on phone as `23AD001` (PIN `246810`). Point out both **Student Identity** and **AI & DS Lab B-204** snap in locked server-verified cards.
- Type a realistic mixed complaint: `"Lab lo ceiling projector display ravatledu and power socket loose"`.
- Tap **Suggest Category (Local AI)** -> explain it runs 100% locally on CPU (`~2ms` latency) supporting English, Telugu script, and Romanized Telugu with zero paid API keys.
- Attach a quick test photo and tap **Submit Complaint** -> show instant `C360-YYYY-NNNNN` confirmation.

## Minute 2:15 – 3:45 | Management AI Triage, Explanations & SLA Resolution
- Switch to Laptop Tab A -> open `/management/complaints/{C360-...}`.
- Show the **AI Triage Suggestions** card: ML category/priority recommendation, contributing token weights, extractive summary, rule+ML department recommendation (`IT Support` / `Electrical`), and same-facility semantic duplicate check (`paraphrase-multilingual-MiniLM-L12-v2`).
- Click **Accept AI Recommendations**, move to **Under Review -> Assigned -> In Progress -> Mark Resolved** with resolution notes.
- Note the **Safety Rule Separation** and **Sensitive Case Isolation (`can_handle_sensitive`)** clearly.

## Minute 3:45 – 5:00 | Student Notification, Feedback, Analytics & Reports
- Show phone notification bell updating -> open complaint -> tap **Confirm Resolution** with a 5-star rating -> ticket transitions cleanly to **Closed**.
- On laptop, click **Analytics & Health (`/management/analytics`)** showing Recharts trends, SLA compliance, and rule-based Campus Infrastructure Health (`Good` / `Attention Required` / `High Maintenance Workload`).
- Finish on **AI Insights (`/management/ai-insights`)** and **Reports (`/management/reports`)** downloading a formula-safe, PII-free PDF report cleanly in `<1` second.
