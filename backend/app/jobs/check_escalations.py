"""Idempotent CLI job for deterministic SLA escalation checks.

Schedule periodically via Windows Task Scheduler (without spawning multiple
uncontrolled background schedulers inside Uvicorn):
    python -m app.jobs.check_escalations
"""

from app.db.session import SessionLocal
from app.services.operations_service import run_escalation_check


def main() -> int:
    with SessionLocal() as session:
        result = run_escalation_check(session, trigger_source="cli_job")
        print(
            f"Escalation check finished cleanly: checked={result.checked_complaints}, "
            f"newly_escalated={result.newly_escalated_count} "
            f"(L1={result.level1_triggered}, L2={result.level2_triggered}, L3={result.level3_triggered}) "
            f"at {result.checked_at.isoformat()}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
