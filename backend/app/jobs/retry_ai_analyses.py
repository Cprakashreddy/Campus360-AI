"""Bounded CLI job to retry pending or previously failed local AI complaint analyses.

Run safely as a standalone worker without blocking HTTP complaint registration:
    python -m app.jobs.retry_ai_analyses
"""

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.ai import ComplaintAIAnalysis
from app.models.complaint import Complaint
from app.services.ai_service import run_and_persist_ai_analysis


def main(limit: int = 50) -> int:
    settings = get_settings()
    retried = 0
    succeeded = 0
    with SessionLocal() as db:
        rows = list(
            db.scalars(
                select(Complaint)
                .options(selectinload(Complaint.facility), selectinload(Complaint.ai_analysis))
                .outerjoin(ComplaintAIAnalysis, ComplaintAIAnalysis.complaint_id == Complaint.id)
                .where(
                    (ComplaintAIAnalysis.id.is_(None))
                    | (ComplaintAIAnalysis.analysis_status.in_(["pending", "failed"]))
                )
                .order_by(Complaint.created_at.desc())
                .limit(limit)
            ).all()
        )
        for complaint in rows:
            retried += 1
            try:
                out = run_and_persist_ai_analysis(db, complaint=complaint, settings=settings)
                if out.analysis_status in {"completed", "partial"}:
                    succeeded += 1
            except Exception as exc:
                print(f"Retry failed for {complaint.ticket_code}: {exc}")
                db.rollback()

    print(f"AI retry job finished cleanly: retried={retried}, succeeded={succeeded}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
