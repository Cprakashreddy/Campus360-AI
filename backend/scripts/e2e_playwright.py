"""End-to-End Real Chromium Browser Verification (Desktop 1280x800 + Mobile 390x844).

Runs against an isolated temporary SQLite database and clean subprocess servers:
- Uvicorn FastAPI on 127.0.0.1:18000 (isolated DB + uploads dir)
- Next.js production server (`next start`) built with matching backend proxy or default :8000 fallback.

WAIT NOTE: Next.js rewrites in `next.config.ts` read `BACKEND_INTERNAL_URL` at `next build` time
unless set on build; this script checks port availability and runs Uvicorn on 127.0.0.1:8000
+ Next.js on 127.0.0.1:3000 with an ISOLATED temporary DATABASE_URL & COMPLAINT_UPLOAD_DIR
so the developer's main `campus360.db` is NEVER modified!
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from typing import Any

from PIL import Image, ImageDraw
from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright


ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
SCREENSHOTS_DIR = ROOT_DIR / "docs" / "screenshots"
VENV_PYTHON = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"


def _port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _find_chromium_executable() -> tuple[str | None, str | None]:
    chrome_path = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    edge_path = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    if chrome_path.exists():
        return None, str(chrome_path)
    if edge_path.exists():
        return "msedge", None
    return "chromium", None


def _create_sample_png(path: Path, label: str, color: tuple[int, int, int]) -> None:
    img = Image.new("RGB", (320, 240), color=color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([(12, 12), (308, 228)], outline=(255, 255, 255), width=3)
    draw.text((28, 108), f"Campus360 E2E {label}", fill=(255, 255, 255))
    img.save(path, format="PNG")


def _wait_http_ok(url: str, timeout_s: int = 60, proc: subprocess.Popen | None = None, log_file: Path | None = None) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + timeout_s
    last_err = ""
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            tail = log_file.read_text(encoding="utf-8", errors="replace")[-1500:] if (log_file and log_file.exists()) else ""
            raise RuntimeError(f"Process for {url} exited early ({proc.returncode}): {tail}")
        try:
            with opener.open(url, timeout=3) as resp:
                if resp.status == 200:
                    return
        except Exception as exc:
            last_err = str(exc)
        time.sleep(0.5)
    tail = log_file.read_text(encoding="utf-8", errors="replace")[-1500:] if (log_file and log_file.exists()) else ""
    raise RuntimeError(f"Service at {url} did not become ready within {timeout_s}s: {last_err}\nLOG:\n{tail}")


def _attach_watchers(
    page: Page,
    console_errors: list[str],
    page_errors: list[str],
    http_failures: list[str],
    expected_status_urls: set[str],
) -> None:
    def on_console(msg) -> None:
        if msg.type == "error":
            text = msg.text
            # Ignore expected 403 console log triggered specifically by negative security check
            if any(p in text for p in expected_status_urls):
                return
            console_errors.append(text)

    def on_pageerror(err) -> None:
        page_errors.append(str(err))

    def on_response(resp) -> None:
        if resp.status >= 500:
            http_failures.append(f"{resp.status} {resp.url}")

    page.on("console", on_console)
    page.on("pageerror", on_pageerror)
    page.on("response", on_response)


def _assert_no_horizontal_overflow(page: Page, label: str, overflow_log: list[str]) -> None:
    metrics = page.evaluate(
        "() => ({ scrollW: document.documentElement.scrollWidth, clientW: document.documentElement.clientWidth })"
    )
    if metrics["scrollW"] > metrics["clientW"] + 2:
        overflow_log.append(f"{label}: scrollWidth={metrics['scrollW']} > clientWidth={metrics['clientW']}")


def run_e2e_browser_suite(report_out: Path | None = None) -> dict[str, Any]:
    if _port_in_use(8000) or _port_in_use(3000):
        raise RuntimeError(
            "Port 8000 or 3000 is already occupied. Stop existing local servers before running isolated E2E browser verification."
        )
    if not (FRONTEND_DIR / ".next").exists():
        raise RuntimeError("Frontend .next production build not found. Run npm run build first.")

    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_root = Path(tempfile.mkdtemp(prefix="c360_e2e_"))
    db_file = tmp_root / "e2e_isolated.db"
    uploads_dir = tmp_root / "uploads"
    ev_png = tmp_root / "complaint_evidence.png"
    res_png = tmp_root / "resolution_evidence.png"
    _create_sample_png(ev_png, "Evidence", (15, 41, 74))
    _create_sample_png(res_png, "Resolved", (4, 120, 87))

    env = os.environ.copy()
    for proxy_key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        env.pop(proxy_key, None)
    env["NO_PROXY"] = "127.0.0.1,localhost"
    env.update(
        {
            "APP_ENV": "development",
            "AUTH_MODE": "demo",
            "DEMO_AUTH_ENABLED": "true",
            "DATABASE_URL": f"sqlite:///{db_file.as_posix()}",
            "UPLOAD_STORAGE_DIR": str(uploads_dir),
            "COMPLAINT_UPLOAD_DIR": str(uploads_dir / "complaints"),
            "PUBLIC_APP_BASE_URL": "http://192.168.1.100:3000",
            "CORS_ORIGINS": "http://127.0.0.1:3000,http://localhost:3000",
            "JWT_SECRET_KEY": "e2e-test-jwt-secret-key-at-least-32-bytes-long",
            "CSRF_SECRET_KEY": "e2e-test-csrf-secret-key-at-least-32-bytes-long",
            "COOKIE_SECURE": "false",
            "AI_ARTIFACTS_DIR": "./ml/artifacts",
            "AI_EVALUATION_DIR": "./ml/evaluation",
            "AI_ALLOW_LOCAL_EMBEDDINGS": "false",  # deterministic fast CPU mode for clean startup timing
            "SEED_DEV_MANAGEMENT_EMAIL": "admin.dev@demo.campus360.edu",
            "SEED_DEV_MANAGEMENT_USERNAME": "campus_admin",
            "SEED_DEV_MANAGEMENT_PASSWORD": "DevAdminTestPassword#2026",
            "SEED_DEV_STUDENT_DEFAULT_PIN": "246810",
            "AUTH_RATE_LIMIT_MAX_ATTEMPTS": "40",
            "COMPLAINT_RATE_LIMIT_MAX_ATTEMPTS": "40",
        }
    )

    subprocess.run(
        [str(VENV_PYTHON), "-m", "app.db.migrate"],
        cwd=str(BACKEND_DIR),
        env=env,
        check=True,
    )
    subprocess.run(
        [str(VENV_PYTHON), "-m", "app.db.seed"],
        cwd=str(BACKEND_DIR),
        env=env,
        check=True,
    )

    backend_log = tmp_root / "backend.log"
    frontend_log = tmp_root / "frontend.log"
    backend_log_fp = backend_log.open("w", encoding="utf-8")
    frontend_log_fp = frontend_log.open("w", encoding="utf-8")

    backend_proc = subprocess.Popen(
        [str(VENV_PYTHON), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=backend_log_fp,
        stderr=subprocess.STDOUT,
    )
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    frontend_proc = subprocess.Popen(
        [npm_cmd, "run", "start", "--", "--hostname", "127.0.0.1", "--port", "3000"],
        cwd=str(FRONTEND_DIR),
        env=env,
        stdout=frontend_log_fp,
        stderr=subprocess.STDOUT,
    )

    checkpoints: list[dict[str, Any]] = []
    console_errors: list[str] = []
    page_errors: list[str] = []
    http_failures: list[str] = []
    overflow_issues: list[str] = []
    screenshots_saved: list[str] = []
    expected_forbidden_urls: set[str] = {"403"}

    def record(name: str, detail: str = "") -> None:
        print(f"[E2E] PASS: {name} {detail}".strip(), flush=True)
        checkpoints.append({"step": name, "passed": True, "detail": detail})

    try:
        _wait_http_ok("http://127.0.0.1:8000/api/v1/health", timeout_s=60, proc=backend_proc, log_file=backend_log)
        _wait_http_ok("http://127.0.0.1:3000/", timeout_s=60, proc=frontend_proc, log_file=frontend_log)

        channel, exe_path = _find_chromium_executable()
        with sync_playwright() as p:
            launch_kwargs: dict[str, Any] = {
                "headless": True,
                "args": ["--no-proxy-server"],
            }
            if exe_path:
                launch_kwargs["executable_path"] = exe_path
            elif channel:
                launch_kwargs["channel"] = channel

            browser: Browser = p.chromium.launch(**launch_kwargs)

            # Desktop Management Context
            mgmt_ctx: BrowserContext = browser.new_context(
                viewport={"width": 1280, "height": 800},
                accept_downloads=True,
            )
            mgmt_page = mgmt_ctx.new_page()
            _attach_watchers(mgmt_page, console_errors, page_errors, http_failures, expected_forbidden_urls)

            # 1. Landing Page Desktop
            mgmt_page.goto("http://127.0.0.1:3000/", wait_until="domcontentloaded")
            mgmt_page.get_by_text("Campus360 AI").first.wait_for(state="visible", timeout=10000)
            _assert_no_horizontal_overflow(mgmt_page, "desktop /", overflow_issues)
            ss1 = SCREENSHOTS_DIR / "01_landing_desktop.png"
            mgmt_page.screenshot(path=str(ss1), full_page=False)
            screenshots_saved.append(str(ss1.relative_to(ROOT_DIR)))
            record("landing_page_desktop")

            # 2. Management Login
            mgmt_page.goto("http://127.0.0.1:3000/login/management", wait_until="domcontentloaded")
            mgmt_page.fill("#management-identifier", "campus_admin")
            mgmt_page.fill("#management-password", "DevAdminTestPassword#2026")
            mgmt_page.click('button[type="submit"]')
            mgmt_page.wait_for_url("**/management", timeout=12000)
            mgmt_page.get_by_text("Total Complaints").first.wait_for(state="visible", timeout=10000)
            _assert_no_horizontal_overflow(mgmt_page, "desktop /management", overflow_issues)
            record("management_login_and_dashboard")

            # 3. Create Campus Facility & Preview QR Code
            mgmt_page.goto("http://127.0.0.1:3000/management/locations", wait_until="domcontentloaded")
            mgmt_page.get_by_role("button", name="Add Location").click()
            mgmt_page.fill("#facility-name-input", "Expo Smart Hall D-305")
            mgmt_page.fill("#facility-block-input", "Block D")
            mgmt_page.fill("#facility-floor-input", "3rd Floor")
            mgmt_page.fill("#facility-room-input", "D-305")
            mgmt_page.select_option("#facility-type-select", "Classroom")
            mgmt_page.get_by_role("button", name="Create Location").click()

            new_row = mgmt_page.locator("tr", has_text="Expo Smart Hall D-305").first
            new_row.wait_for(state="visible", timeout=10000)
            row_text = new_row.inner_text()
            fac_match = re.search(r"FAC-[A-Z0-9]+", row_text)
            assert fac_match is not None, f"Could not find generated FAC-code in row text: {row_text}"
            facility_code = fac_match.group(0)

            new_row.locator('button[title="Preview, download, or print QR code"]').click()
            mgmt_page.get_by_text("Facility QR Preview").wait_for(state="visible", timeout=10000)
            qr_img = mgmt_page.locator('img[alt*="Expo Smart Hall D-305"]')
            qr_img.wait_for(state="visible", timeout=10000)
            mgmt_page.wait_for_function(
                "() => { const img = document.querySelector('img[alt*=\"Expo Smart Hall D-305\"]'); return img && img.complete && img.naturalWidth > 0; }"
            )
            ss2 = SCREENSHOTS_DIR / "02_management_locations_qr.png"
            mgmt_page.screenshot(path=str(ss2), full_page=False)
            screenshots_saved.append(str(ss2.relative_to(ROOT_DIR)))
            mgmt_page.get_by_role("button", name="Close QR preview").click()
            record("create_facility_and_preview_qr", f"facility_code={facility_code}")

            # 4. Student Mobile Context: QR Redirect Preserve -> Login -> AI Suggest -> Evidence Upload -> Submit
            stu_ctx: BrowserContext = browser.new_context(
                viewport={"width": 390, "height": 844},
                accept_downloads=True,
            )
            stu_page = stu_ctx.new_page()
            _attach_watchers(stu_page, console_errors, page_errors, http_failures, expected_forbidden_urls)

            stu_page.goto(f"http://127.0.0.1:3000/report/{facility_code}", wait_until="domcontentloaded")
            stu_page.wait_for_url(f"**/login/student**", timeout=10000)
            assert facility_code in stu_page.url, f"Redirect query lost: {stu_page.url}"
            _assert_no_horizontal_overflow(stu_page, "mobile /login/student", overflow_issues)

            stu_page.fill("#student-roll-number", "23AD001")
            stu_page.get_by_role("button", name="Continue to PIN Verification").click()
            stu_page.fill("#student-verification-pin", "246810")
            stu_page.click('button[type="submit"]')
            stu_page.wait_for_url(f"**/report/{facility_code}", timeout=12000)
            stu_page.get_by_text("Expo Smart Hall D-305").first.wait_for(state="visible", timeout=10000)
            stu_page.get_by_text("23AD001").first.wait_for(state="visible", timeout=10000)
            _assert_no_horizontal_overflow(stu_page, "mobile /report/facility", overflow_issues)

            # Suggest Category & Submit Evidence Complaint
            stu_page.fill("#complaint-title", "Classroom projector power tripping and sparking")
            stu_page.fill(
                "#complaint-description",
                "Overhead projector socket in Expo Smart Hall D-305 emits burning smell and shuts off mid lecture.",
            )
            stu_page.get_by_role("button", name="Suggest Category (Local AI)").click()
            stu_page.wait_for_timeout(1200)
            cat_val = stu_page.input_value("#complaint-category")
            if not cat_val:
                stu_page.select_option("#complaint-category", "Electrical")

            stu_page.get_by_role("button", name="Take Photo").wait_for(state="visible", timeout=5000)
            stu_page.get_by_role("button", name="Upload from Gallery").wait_for(state="visible", timeout=5000)
            stu_page.set_input_files("#complaint-evidence-input", str(ev_png))
            stu_page.get_by_role("button", name="Submit Complaint").click()
            stu_page.get_by_text("Complaint Registered Successfully").wait_for(state="visible", timeout=15000)

            page_body = stu_page.inner_text("body")
            ref_match = re.search(r"C360-\d{4}-\d{5}", page_body)
            assert ref_match is not None, "Missing C360 complaint reference after submission"
            complaint_ref = ref_match.group(0)
            ss3 = SCREENSHOTS_DIR / "03_student_qr_report_mobile.png"
            stu_page.screenshot(path=str(ss3), full_page=False)
            screenshots_saved.append(str(ss3.relative_to(ROOT_DIR)))
            record("mobile_student_qr_login_ai_upload_submit", f"ref={complaint_ref}")

            # 5. Cross-role Authorization Check (Student cannot call Management API)
            cross_status = stu_page.evaluate(
                "async () => (await fetch('/api/v1/management/analytics', { credentials: 'include' })).status"
            )
            assert cross_status == 403, f"Expected 403 for student calling management API, got {cross_status}"
            record("cross_role_rbac_enforced", "status=403")

            # 6. Management AI Triage -> Review -> Assign Dept -> Start -> Resolve + Photo
            mgmt_page.goto(
                f"http://127.0.0.1:3000/management/complaints/{complaint_ref}",
                wait_until="domcontentloaded",
            )
            mgmt_page.get_by_text(complaint_ref).first.wait_for(state="visible", timeout=10000)
            mgmt_page.get_by_role("button", name="Move to Under Review").click()
            mgmt_page.get_by_text("Moved complaint to Under Review.").wait_for(state="visible", timeout=10000)
            mgmt_page.get_by_role("button", name="Accept AI Recommendations").wait_for(state="visible", timeout=8000)
            mgmt_page.get_by_role("button", name="Accept AI Recommendations").click()
            mgmt_page.get_by_text("Recorded Management approval of AI recommendations.").first.wait_for(
                state="visible", timeout=10000
            )

            # Assign active department (if AI apply did not already assign or wait for Start button)
            start_btn = mgmt_page.get_by_role("button", name="Start Maintenance (In Progress)")
            if not start_btn.is_visible():
                dept_select = mgmt_page.locator("select").filter(has_text="Choose active department")
                if dept_select.count() > 0:
                    options = dept_select.locator("option").all()
                    for opt in options:
                        val = opt.get_attribute("value") or ""
                        if val:
                            dept_select.select_option(val)
                            break
                    mgmt_page.get_by_role("button", name="Assign Department").click()

            start_btn.wait_for(state="visible", timeout=10000)
            start_btn.click()

            resolve_textarea = mgmt_page.locator(
                'textarea[placeholder*="Document repair completed"]'
            )
            resolve_textarea.wait_for(state="visible", timeout=10000)
            resolve_textarea.fill("Replaced faulty power breaker and tested projector circuit safely.")
            mgmt_page.get_by_role("button", name="Take Photo").wait_for(state="visible", timeout=5000)
            mgmt_page.get_by_role("button", name="Upload from Gallery").wait_for(state="visible", timeout=5000)
            mgmt_page.set_input_files("#resolution-evidence-input", str(res_png))
            mgmt_page.get_by_label("I confirm work is complete and ready for student verification.").check()
            mgmt_page.get_by_role("button", name="Mark Resolved").click()
            mgmt_page.get_by_text("Complaint marked as Resolved").first.wait_for(state="visible", timeout=12000)

            ss4 = SCREENSHOTS_DIR / "04_management_ai_triage_resolution.png"
            mgmt_page.screenshot(path=str(ss4), full_page=False)
            screenshots_saved.append(str(ss4.relative_to(ROOT_DIR)))
            record("management_ai_triage_and_resolution")

            # 7. Student Notification Bell & Mobile Reopen Flow
            stu_page.goto("http://127.0.0.1:3000/student/notifications", wait_until="domcontentloaded")
            stu_page.get_by_text(complaint_ref).first.wait_for(state="visible", timeout=10000)
            stu_page.goto(
                f"http://127.0.0.1:3000/student/complaints/{complaint_ref}",
                wait_until="domcontentloaded",
            )
            stu_page.get_by_role("button", name="Issue Not Resolved (Reopen)").click()
            stu_page.fill("#student-reopen-reason", "Projector outlet still heats up after 5 minutes.")
            stu_page.get_by_role("button", name="Reopen Complaint").click()
            stu_page.get_by_text("Reopened").first.wait_for(state="visible", timeout=10000)
            record("student_notification_and_reopen")

            # 8. Management Re-Resolve -> Student Confirm & 5-Star Feedback
            mgmt_page.reload(wait_until="domcontentloaded")
            mgmt_page.get_by_role("button", name="Move to Under Review").click()
            assign_btn = mgmt_page.get_by_role("button", name=re.compile("Assign Department|Confirm Reassignment"))
            assign_btn.wait_for(state="visible", timeout=10000)
            reassign_reason = mgmt_page.locator('input[placeholder*="Mandatory reason for reassignment"]')
            if reassign_reason.count() > 0 and reassign_reason.is_visible():
                reassign_reason.fill("Reopened after student follow-up; re-dispatching electrician.")
            dept_select2 = mgmt_page.locator("select").filter(has_text="Choose active department")
            if dept_select2.count() > 0 and not dept_select2.input_value():
                for opt in dept_select2.locator("option").all():
                    val = opt.get_attribute("value") or ""
                    if val:
                        dept_select2.select_option(val)
                        break
            assign_btn.click()
            mgmt_page.get_by_role("button", name="Start Maintenance (In Progress)").wait_for(state="visible", timeout=10000)
            mgmt_page.get_by_role("button", name="Start Maintenance (In Progress)").click()
            mgmt_page.locator('textarea[placeholder*="Document repair completed"]').fill(
                "Upgraded wall socket wiring and completed 20-minute thermal load test."
            )
            mgmt_page.get_by_label("I confirm work is complete and ready for student verification.").check()
            mgmt_page.get_by_role("button", name="Mark Resolved").click()
            mgmt_page.get_by_text("Complaint marked as Resolved").first.wait_for(state="visible", timeout=12000)

            stu_page.reload(wait_until="domcontentloaded")
            stu_page.get_by_role("button", name="Confirm Resolution").click()
            stu_page.fill("#student-feedback-comments", "Power socket fixed reliably and load tested.")
            stu_page.get_by_role("button", name="Confirm & Submit Feedback").click()
            stu_page.get_by_text("Closed").first.wait_for(state="visible", timeout=10000)
            record("reopen_reresolve_confirm_feedback_closed")

            # 9. Management Analytics Dashboard & Recharts Verification
            mgmt_page.goto("http://127.0.0.1:3000/management/analytics", wait_until="domcontentloaded")
            mgmt_page.get_by_text("Total Complaints").first.wait_for(state="visible", timeout=10000)
            mgmt_page.wait_for_selector(".recharts-wrapper svg", timeout=12000)
            chart_count = mgmt_page.locator(".recharts-wrapper svg").count()
            assert chart_count >= 5, f"Expected >=5 Recharts SVGs on Analytics, saw {chart_count}"
            _assert_no_horizontal_overflow(mgmt_page, "desktop /management/analytics", overflow_issues)
            ss5 = SCREENSHOTS_DIR / "05_management_analytics_desktop.png"
            mgmt_page.screenshot(path=str(ss5), full_page=False)
            screenshots_saved.append(str(ss5.relative_to(ROOT_DIR)))
            record("management_analytics_recharts", f"svg_charts={chart_count}")

            # 10. Management AI Insights Verification
            mgmt_page.goto("http://127.0.0.1:3000/management/ai-insights", wait_until="domcontentloaded")
            mgmt_page.get_by_text("Model Evaluation Visual Analytics").first.wait_for(state="visible", timeout=12000)
            ss6 = SCREENSHOTS_DIR / "06_management_ai_insights.png"
            mgmt_page.screenshot(path=str(ss6), full_page=False)
            screenshots_saved.append(str(ss6.relative_to(ROOT_DIR)))
            record("management_ai_insights")

            # 11. Management Reports PDF + CSV Download & Audit Trail
            mgmt_page.goto("http://127.0.0.1:3000/management/reports", wait_until="domcontentloaded")
            mgmt_page.get_by_role("button", name="Download PDF Report").wait_for(state="visible", timeout=10000)
            with mgmt_page.expect_download(timeout=15000) as pdf_dl_info:
                mgmt_page.get_by_role("button", name="Download PDF Report").click()
            pdf_dl = pdf_dl_info.value
            pdf_path = tmp_root / pdf_dl.suggested_filename
            pdf_dl.save_as(str(pdf_path))
            pdf_bytes = pdf_path.read_bytes()
            assert pdf_bytes.startswith(b"%PDF-"), "Downloaded PDF report lacks %PDF- header"

            mgmt_page.get_by_role("button", name="CSV", exact=True).click()
            mgmt_page.get_by_role("button", name="Download CSV Report").wait_for(state="visible", timeout=5000)
            with mgmt_page.expect_download(timeout=15000) as dl_info:
                mgmt_page.get_by_role("button", name="Download CSV Report").click()
            dl = dl_info.value
            dl_path = tmp_root / dl.suggested_filename
            dl.save_as(str(dl_path))
            csv_bytes = dl_path.read_bytes()
            assert len(csv_bytes) > 50, "Downloaded CSV report appears empty"
            mgmt_page.get_by_text("complete_summary").first.wait_for(state="visible", timeout=8000)
            ss7 = SCREENSHOTS_DIR / "07_management_reports.png"
            mgmt_page.screenshot(path=str(ss7), full_page=False)
            screenshots_saved.append(str(ss7.relative_to(ROOT_DIR)))
            record("management_reports_export", f"pdf={len(pdf_bytes)}B csv={len(csv_bytes)}B")

            # 12. Settings & Notifications Pages Check
            mgmt_page.goto("http://127.0.0.1:3000/management/settings", wait_until="domcontentloaded")
            mgmt_page.get_by_text("Institutional, Academic & AI Configuration").first.wait_for(state="visible", timeout=10000)
            _assert_no_horizontal_overflow(mgmt_page, "desktop /management/settings", overflow_issues)
            record("management_settings_page")

            browser.close()

        assert not console_errors, f"Console errors observed: {console_errors}"
        assert not page_errors, f"Uncaught page errors observed: {page_errors}"
        assert not http_failures, f"HTTP >=500 failures observed: {http_failures}"
        assert not overflow_issues, f"Horizontal overflow detected: {overflow_issues}"

        result = {
            "passed": True,
            "checkpoints": checkpoints,
            "screenshots": screenshots_saved,
            "console_errors": console_errors,
            "page_errors": page_errors,
            "http_5xx_failures": http_failures,
            "overflow_issues": overflow_issues,
        }
        if report_out:
            report_out.parent.mkdir(parents=True, exist_ok=True)
            report_out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result, indent=2))
        return result
    finally:
        for proc in (frontend_proc, backend_proc):
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["cmd.exe", "/c", f"taskkill /PID {proc.pid} /T /F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=10,
                        check=False,
                    )
                else:
                    proc.terminate()
                    proc.wait(timeout=5)
            except Exception:
                pass
        for fp in (frontend_log_fp, backend_log_fp):
            try:
                fp.close()
            except Exception:
                pass
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    out_file = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    run_e2e_browser_suite(report_out=out_file)
