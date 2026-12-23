"""Idempotent CLI job for SLA deadline warnings, overdue alerts, and optional email outbox retries.

Schedule safely outside Uvicorn workers (Windows Task Scheduler or Docker worker):
    python -m app.jobs.process_notifications
"""

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services.notification_service import (
    evaluate_sla_deadline_notifications,
    retry_pending_email_outbox,
)


def main() -> int:
    settings = get_settings()
    with SessionLocal() as db:
        sla_res = evaluate_sla_deadline_notifications(db, settings=settings)
        email_res = retry_pending_email_outbox(db, settings=settings)
        print(
            f"Notification job complete: sla_approaching={sla_res['sla_approaching_created']}, "
            f"sla_overdue={sla_res['sla_overdue_created']}, "
            f"emails_checked={email_res['checked']}, sent={email_res['sent']}, failed={email_res['failed']}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
