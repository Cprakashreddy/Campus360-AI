"""Idempotent Expo Demonstration Dataset Seeder (~100 realistic synthetic complaints).

Keeps Phase 1-6 baseline seed minimal (`python -m app.db.seed`) while providing a rich,
realistic, 100% synthetic campus scenario dataset for analytics charts, SLA tracking,
AI insights, duplicate detection reviews, notifications, and expo demos.

Safeguards:
- Every demo complaint uses deterministic idempotency_key `expo-demo-XXX`.
- `--reset-demo --confirm` strictly removes only `expo-demo-*` artifacts and preserves
  any non-demo complaints, students, facilities, departments, or management credentials.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import sys
from typing import Any
from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.orm import sessionmaker

from app.ai.model_registry import get_ai_artifacts
from app.core.config import Settings
from app.db.seed import seed_development_data
from app.db.session import create_db_engine
from app.models.ai import AIReviewFeedback, ComplaintAIAnalysis, ComplaintDuplicateLink
from app.models.complaint import Complaint, ComplaintFeedback, ComplaintStatusLog
from app.models.enums import (
    AuditEventType,
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
    UserRole,
)
from app.models.facility import Facility
from app.models.operations import (
    CategoryDepartmentMapping,
    ComplaintEscalation,
    ComplaintProgressNote,
    Department,
    SLAPolicy,
)
from app.models.platform import EmailDeliveryLog, Notification
from app.models.user import ManagementUser, StudentRecord


DEMO_TEMPLATES: list[dict[str, Any]] = [
    {"cat": ComplaintCategory.ELECTRICAL, "prio": ComplaintPriority.HIGH, "title": "Ceiling fan sparking and making grinding noise", "desc": "The second ceiling fan above row 3 emits sparks when switched to high speed and smells warm.", "safety": True},
    {"cat": ComplaintCategory.ELECTRICAL, "prio": ComplaintPriority.MEDIUM, "title": "LED tube lights flickering continuously", "desc": "Two tube light fixtures near the projector board blink every few seconds during lectures.", "safety": False},
    {"cat": ComplaintCategory.ELECTRICAL, "prio": ComplaintPriority.LOW, "title": "Spare wall power socket cover loose", "desc": "Plastic faceplate on the back-left power outlet needs re-tightening.", "safety": False},
    {"cat": ComplaintCategory.IT_AND_INTERNET, "prio": ComplaintPriority.HIGH, "title": "Classroom projector HDMI port showing no signal", "desc": "Podium HDMI cable connected to multiple laptops displays blank screen during class.", "safety": False},
    {"cat": ComplaintCategory.IT_AND_INTERNET, "prio": ComplaintPriority.MEDIUM, "title": "Campus Wi-Fi access point dropping packets", "desc": "Wi-Fi disconnects every 5 minutes making LMS portal unreachable for lab exercises.", "safety": False},
    {"cat": ComplaintCategory.IT_AND_INTERNET, "prio": ComplaintPriority.LOW, "title": "Audio speaker volume knob unresponsive", "desc": "Wall-mounted lecture hall amplifier works only on left channel.", "safety": False},
    {"cat": ComplaintCategory.LAB_EQUIPMENT, "prio": ComplaintPriority.HIGH, "title": "Workstation PSU overheating during ML practicals", "desc": "Lab systems PC-04 and PC-05 shut down automatically after 15 minutes of GPU/CPU workload.", "safety": False},
    {"cat": ComplaintCategory.LAB_EQUIPMENT, "prio": ComplaintPriority.MEDIUM, "title": "Oscilloscope probe channel 2 calibration drift", "desc": "Bench 6 digital oscilloscope shows noisy square wave on channel 2.", "safety": False},
    {"cat": ComplaintCategory.LAB_EQUIPMENT, "prio": ComplaintPriority.CRITICAL, "title": "Live wire exposed behind lab UPS rack", "desc": "Exposed copper conductor behind battery rack near entrance poses immediate electric shock hazard.", "safety": True},
    {"cat": ComplaintCategory.WATER_SUPPLY, "prio": ComplaintPriority.HIGH, "title": "RO water cooler leaking onto corridor floor", "desc": "Continuous water leak underneath cooler causes slippery walkway near stairs.", "safety": False},
    {"cat": ComplaintCategory.WATER_SUPPLY, "prio": ComplaintPriority.MEDIUM, "title": "Drinking water tap pressure very slow", "desc": "Only a thin trickle flows from both cold water taps during lunch hour.", "safety": False},
    {"cat": ComplaintCategory.CLEANLINESS, "prio": ComplaintPriority.HIGH, "title": "Blocked washroom drain causing standing water", "desc": "Center floor drain is clogged causing stagnant water and strong odor.", "safety": False},
    {"cat": ComplaintCategory.CLEANLINESS, "prio": ComplaintPriority.MEDIUM, "title": "Dustbins overflowing near staircase", "desc": "Waste bins have not been emptied since yesterday afternoon.", "safety": False},
    {"cat": ComplaintCategory.CLASSROOM_FURNITURE, "prio": ComplaintPriority.MEDIUM, "title": "Four student desk hinges broken in row 2", "desc": "Foldable writing pads detach unexpectedly while writing notes.", "safety": False},
    {"cat": ComplaintCategory.CLASSROOM_FURNITURE, "prio": ComplaintPriority.LOW, "title": "Podium stool caster wheel jammed", "desc": "Instructor stool in lecture room cannot roll smoothly.", "safety": False},
    {"cat": ComplaintCategory.INFRASTRUCTURE, "prio": ComplaintPriority.HIGH, "title": "Rainwater seepage along window sill plaster", "desc": "Damp patch near north corner window drips onto electrical conduit box.", "safety": False},
    {"cat": ComplaintCategory.INFRASTRUCTURE, "prio": ComplaintPriority.MEDIUM, "title": "Classroom door latch alignment issue", "desc": "Main door lock catches on frame and requires heavy force to close.", "safety": False},
    {"cat": ComplaintCategory.CANTEEN, "prio": ComplaintPriority.MEDIUM, "title": "Food counter exhaust hood fan noisy", "desc": "Exhaust ventilation hood vibrates loudly and does not clear cooking steam.", "safety": False},
    {"cat": ComplaintCategory.HOSTEL, "prio": ComplaintPriority.HIGH, "title": "Corridor emergency exit light battery dead", "desc": "Backup emergency lamp stays off during evening power changeover tests.", "safety": False},
    {"cat": ComplaintCategory.LIBRARY, "prio": ComplaintPriority.LOW, "title": "Reading desk task lamp switch stuck", "desc": "Individual study carrel #14 reading light stays permanently dim.", "safety": False},
    {"cat": ComplaintCategory.SAFETY_AND_SECURITY, "prio": ComplaintPriority.CRITICAL, "title": "Broken glass pane and safety concern near corridor exit", "desc": "Shattered corridor fire exit glass poses cut risk and blocks emergency latch.", "safety": True},
    {"cat": ComplaintCategory.OTHER, "prio": ComplaintPriority.LOW, "title": "Notice board acrylic glass hinge missing", "desc": "Department notice frame cover cannot be latched properly.", "safety": False},
]

DEMO_TE_SUFFIXES = [
    "",
    "",
    " (Lab lo system/power problem immediate ga check cheyandi)",
    " — విద్యార్థుల కోసం త్వరగా పరిష్కరించగలరు",
]

POSITIVE_COMMENTS = [
    "Issue fixed promptly by maintenance team after inspection.",
    "Technician tested the unit thoroughly before closing. Satisfied.",
    "Work completed cleanly and equipment is working normally again.",
    "Appreciate clear status updates and timely repair.",
    "Minor delay initially, but final repair quality is good.",
]


def _clear_expo_demo(db) -> int:
    """Remove strictly `expo-demo-*` complaints and linked demo notifications/emails."""
    demo_complaints = list(
        db.scalars(
            select(Complaint).where(Complaint.idempotency_key.like("expo-demo-%"))
        ).all()
    )
    count = len(demo_complaints)
    if count == 0:
        return 0

    refs = [c.ticket_code for c in demo_complaints]
    ids = [c.id for c in demo_complaints]

    db.execute(delete(EmailDeliveryLog).where(EmailDeliveryLog.complaint_reference.in_(refs)))
    db.execute(delete(Notification).where(Notification.complaint_id.in_(ids)))
    for comp in demo_complaints:
        db.delete(comp)
    db.commit()
    return count


def _build_session(settings: Settings):
    engine = create_db_engine(settings.DATABASE_URL)
    return engine, sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)


def seed_expo_demo_data(total_count: int = 100) -> dict[str, int]:
    """Seed ~100 realistic synthetic complaints across all categories, statuses, and facilities."""
    settings = Settings()
    now = datetime.now(timezone.utc)
    artifacts = get_ai_artifacts(settings)
    model_version = artifacts.model_version
    engine, session_factory = _build_session(settings)

    try:
      with session_factory() as db:
        seed_development_data(db, settings)

        existing_demo = int(
            db.scalar(
                select(func.count(Complaint.id)).where(Complaint.idempotency_key.like("expo-demo-%"))
            )
            or 0
        )
        if existing_demo >= total_count:
            return {"created": 0, "skipped_existing": existing_demo}

        students = list(
            db.scalars(
                select(StudentRecord).where(StudentRecord.is_active.is_(True)).order_by(StudentRecord.id.asc())
            ).all()
        )
        facilities = list(
            db.scalars(
                select(Facility).where(Facility.is_active.is_(True)).order_by(Facility.id.asc())
            ).all()
        )
        depts = {
            d.department_name: d
            for d in db.scalars(select(Department).where(Department.is_active.is_(True))).all()
        }
        mappings = {
            m.category: m.department_id
            for m in db.scalars(select(CategoryDepartmentMapping)).all()
        }
        sla_hours = {
            p.priority: p.target_hours
            for p in db.scalars(select(SLAPolicy)).all()
        }
        mgmt = db.scalar(select(ManagementUser).order_by(ManagementUser.id.asc()))

        if not students or not facilities or not depts:
            raise RuntimeError("Baseline seed must run before seed_expo_demo.")

        # Weight hotspots cleanly so Infrastructure Intelligence shows Good / Attention / High Workload tiers
        weighted_facilities: list[Facility] = []
        for idx, fac in enumerate(facilities):
            weight = 4 if idx < 3 else (2 if idx < 8 else 1)
            weighted_facilities.extend([fac] * weight)

        # Deterministic status breakdown spanning entire lifecycle (100 entries)
        status_schedule: list[ComplaintStatus] = (
            [ComplaintStatus.CLOSED] * 42
            + [ComplaintStatus.RESOLVED] * 14
            + [ComplaintStatus.IN_PROGRESS] * 14
            + [ComplaintStatus.ASSIGNED] * 10
            + [ComplaintStatus.UNDER_REVIEW] * 8
            + [ComplaintStatus.SUBMITTED] * 6
            + [ComplaintStatus.REOPENED] * 4
            + [ComplaintStatus.REJECTED] * 2
        )

        created_complaints: list[Complaint] = []
        created_count = 0

        for i in range(total_count):
            idem_key = f"expo-demo-{i + 1:03d}"
            exists = db.scalar(select(Complaint.id).where(Complaint.idempotency_key == idem_key))
            if exists is not None:
                continue

            tmpl = DEMO_TEMPLATES[i % len(DEMO_TEMPLATES)]
            student = students[(i * 3) % len(students)]
            fac = weighted_facilities[(i * 5) % len(weighted_facilities)]
            status_val = status_schedule[i % len(status_schedule)]
            cat = tmpl["cat"]
            prio = tmpl["prio"]

            # Spread created_at over last 75 days (heavier in recent 30 days)
            days_ago = 0 if i < 6 else ((i * 2) % 72)
            created_at = now - timedelta(days=days_ago, hours=(i % 14), minutes=(i * 7) % 59)

            dept_id = mappings.get(cat.value) or next(iter(depts.values())).id
            dept_obj = next((d for d in depts.values() if d.id == dept_id), next(iter(depts.values())))

            target_h = sla_hours.get(prio, 48)
            orig_due = created_at + timedelta(hours=target_h)
            due_at = orig_due

            # Intentionally create 8 active overdue + escalated complaints for demo richness
            force_overdue = (status_val in {ComplaintStatus.ASSIGNED, ComplaintStatus.IN_PROGRESS, ComplaintStatus.REOPENED}) and (i % 7 == 0)
            if force_overdue:
                created_at = now - timedelta(hours=target_h + 18)
                orig_due = created_at + timedelta(hours=target_h)
                due_at = orig_due

            is_sensitive = i == 96
            te_suffix = DEMO_TE_SUFFIXES[i % len(DEMO_TE_SUFFIXES)]
            title = f"{tmpl['title']} ({fac.room_number})"[:118]
            desc = f"[Synthetic Expo Record] {tmpl['desc']}{te_suffix}"

            comp = Complaint(
                ticket_code=f"TMP-{uuid4().hex[:16]}",
                facility_id=fac.id,
                student_id=student.id,
                title=title,
                description=desc,
                category=cat,
                is_sensitive=is_sensitive,
                requires_immediate_attention=bool(tmpl["safety"]),
                idempotency_key=idem_key,
                version=1,
                facility_code_snapshot=fac.facility_code,
                facility_name_snapshot=fac.facility_name,
                block_name_snapshot=fac.block_name,
                floor_label_snapshot=fac.floor_label,
                room_number_snapshot=fac.room_number,
                facility_type_snapshot=fac.facility_type,
                ai_category=cat.value if i % 6 != 0 else ComplaintCategory.OTHER.value,
                ai_recommended_priority=prio,
                ai_confidence=round(0.48 + ((i * 7) % 45) / 100.0, 4),
                ai_routing_metadata={"source": "expo_demo_seed", "predicted_by": model_version},
                assigned_department_id=None if status_val in {ComplaintStatus.SUBMITTED, ComplaintStatus.UNDER_REVIEW, ComplaintStatus.REJECTED} else dept_obj.id,
                assigned_department=None if status_val in {ComplaintStatus.SUBMITTED, ComplaintStatus.UNDER_REVIEW, ComplaintStatus.REJECTED} else dept_obj.department_name,
                assigned_at=(created_at + timedelta(hours=2)) if status_val not in {ComplaintStatus.SUBMITTED, ComplaintStatus.UNDER_REVIEW, ComplaintStatus.REJECTED} else None,
                started_at=(created_at + timedelta(hours=5)) if status_val in {ComplaintStatus.IN_PROGRESS, ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED, ComplaintStatus.REOPENED} else None,
                status=status_val,
                priority=prio,
                sla_cycle=2 if status_val == ComplaintStatus.REOPENED else 1,
                original_due_at=orig_due,
                due_at=due_at,
                escalation_level=2 if (force_overdue and i % 14 == 0) else (1 if force_overdue else 0),
                last_escalated_at=(now - timedelta(hours=4)) if force_overdue else None,
                reopened_count=1 if status_val == ComplaintStatus.REOPENED else 0,
                reopen_reason="Issue recurred after initial check; requesting follow-up." if status_val == ComplaintStatus.REOPENED else None,
                rejected_reason="Duplicate off-campus inquiry outside registered campus jurisdiction." if status_val == ComplaintStatus.REJECTED else None,
                created_at=created_at,
                updated_at=created_at,
            )

            if status_val in {ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED}:
                # Mix SLA-compliant and slight SLA-exceeded completions realistically
                resolve_hours = max(2, int(target_h * (0.35 if i % 4 != 0 else 1.15)))
                comp.resolved_at = min(now - timedelta(minutes=30), created_at + timedelta(hours=resolve_hours))
                comp.resolution_notes = f"Inspected {fac.facility_name}, replaced faulty component, and verified safe operation."
                comp.updated_at = comp.resolved_at

            if status_val == ComplaintStatus.CLOSED:
                comp.closed_at = min(now - timedelta(minutes=10), (comp.resolved_at or created_at) + timedelta(hours=4))
                if i % 15 == 0:
                    comp.is_admin_closed = True
                    comp.admin_closed_reason = "Administrative closure completed after verification window and physical inspection."
                else:
                    comp.student_confirmed_at = comp.closed_at
                comp.updated_at = comp.closed_at

            db.add(comp)
            db.flush()
            ref = f"C360-{created_at.year}-{comp.id:05d}"
            comp.ticket_code = ref
            db.flush()
            created_complaints.append(comp)
            created_count += 1

            # Initial status log
            db.add(
                ComplaintStatusLog(
                    complaint_id=comp.id,
                    event_type=AuditEventType.STATUS_CHANGE.value,
                    actor_role="student",
                    actor_display=student.roll_number,
                    changed_by_student_id=student.id,
                    from_status=None,
                    to_status=ComplaintStatus.SUBMITTED,
                    note="Complaint submitted via QR verification (synthetic expo record).",
                    created_at=created_at,
                )
            )
            if status_val != ComplaintStatus.SUBMITTED:
                db.add(
                    ComplaintStatusLog(
                        complaint_id=comp.id,
                        event_type=AuditEventType.STATUS_CHANGE.value,
                        actor_role="management",
                        actor_display=mgmt.username if mgmt else "campus_admin",
                        changed_by_management_id=mgmt.id if mgmt else None,
                        from_status=ComplaintStatus.SUBMITTED,
                        to_status=status_val,
                        note=f"Lifecycle progression to {status_val.value}.",
                        created_at=comp.updated_at,
                    )
                )

            if comp.assigned_department_id and i % 3 == 0:
                db.add(
                    ComplaintProgressNote(
                        complaint_id=comp.id,
                        author_management_id=mgmt.id if mgmt else None,
                        author_display=mgmt.full_name if mgmt else "Campus Operations",
                        is_internal=False,
                        note=f"Assigned to {dept_obj.department_name} for inspection at {fac.room_number}.",
                        created_at=comp.assigned_at or created_at,
                    )
                )

            if force_overdue:
                db.add(
                    ComplaintEscalation(
                        complaint_id=comp.id,
                        sla_cycle=comp.sla_cycle,
                        escalation_level=comp.escalation_level,
                        trigger_source="expo_demo_seed",
                        triggered_by_management_id=mgmt.id if mgmt else None,
                        reason=f"Exceeded {target_h}h SLA deadline by elapsed time.",
                        escalated_at=comp.last_escalated_at or now,
                    )
                )

            # Student feedback for non-admin closed complaints (mix of 3, 4, 5 and occasional 2 star)
            if status_val == ComplaintStatus.CLOSED and not comp.is_admin_closed:
                rating_pool = [5, 5, 4, 5, 4, 3, 5, 4, 2, 5]
                rating_val = rating_pool[i % len(rating_pool)]
                db.add(
                    ComplaintFeedback(
                        complaint_id=comp.id,
                        student_id=student.id,
                        rating=rating_val,
                        comments=POSITIVE_COMMENTS[i % len(POSITIVE_COMMENTS)],
                        created_at=comp.closed_at or now,
                    )
                )

            # AI Analysis + human review record
            is_low_conf = (comp.ai_confidence or 0.7) < 0.55
            accepted_cat = comp.ai_category == cat.value
            human_reviewed = status_val not in {ComplaintStatus.SUBMITTED}
            ai_row = ComplaintAIAnalysis(
                complaint_id=comp.id,
                predicted_category=comp.ai_category,
                category_confidence=comp.ai_confidence,
                alternative_categories=[{"category": cat.value, "confidence": round((comp.ai_confidence or 0.6) - 0.12, 4)}],
                recommended_priority=prio,
                priority_confidence=round(0.65 + (i % 25) / 100.0, 4),
                recommended_department_id=dept_obj.id,
                recommended_department_name=dept_obj.department_name,
                extractive_summary=f"{tmpl['title']} reported in {fac.facility_name}.",
                explanation_json={"top_features": [{"token": cat.value.split()[0].lower(), "weight": 0.42}]},
                safety_flags_json={"requires_immediate_attention": bool(tmpl["safety"]), "matched_keywords": ["sparking"] if tmpl["safety"] else []},
                duplicate_candidates_json=[],
                is_low_confidence=is_low_conf,
                model_version=model_version,
                duplicate_engine="tfidf_fallback",
                analysis_status="completed",
                inference_latency_ms=round(18.0 + (i % 15) * 1.4, 2),
                human_reviewed=human_reviewed,
                human_decision="accepted" if (human_reviewed and accepted_cat) else ("overridden" if human_reviewed else None),
                reviewed_by_management_id=mgmt.id if human_reviewed and mgmt else None,
                reviewed_at=comp.updated_at if human_reviewed else None,
                analyzed_at=created_at + timedelta(seconds=1),
            )
            db.add(ai_row)
            db.flush()

            if human_reviewed:
                db.add(
                    AIReviewFeedback(
                        complaint_id=comp.id,
                        ai_analysis_id=ai_row.id,
                        predicted_category=ai_row.predicted_category,
                        predicted_priority=prio.value,
                        recommended_department=dept_obj.department_name,
                        final_category=cat.value,
                        final_priority=prio.value,
                        final_department=dept_obj.department_name,
                        accepted_category=accepted_cat,
                        accepted_priority=True,
                        accepted_department=True,
                        correction_reason=None if accepted_cat else "Management corrected category during review.",
                        model_version=model_version,
                        reviewed_by_management_id=mgmt.id if mgmt else None,
                        created_at=comp.updated_at,
                    )
                )

            # Seed sample notifications on most recent complaints cleanly
            if i < 6:
                db.add(
                    Notification(
                        recipient_role=UserRole.STUDENT,
                        recipient_student_id=student.id,
                        notification_type=f"complaint_{status_val.value}",
                        title=f"Complaint {ref} Status Update",
                        message=f"Your complaint {ref} ({fac.room_number}) is currently {status_val.value.replace('_', ' ')}.",
                        complaint_id=comp.id,
                        complaint_reference=ref,
                        is_sensitive_complaint=is_sensitive,
                        is_read=(i >= 3),
                        event_dedupe_key=f"expo-demo-stu-notif-{ref}",
                        created_at=comp.updated_at,
                    )
                )
                if mgmt:
                    db.add(
                        Notification(
                            recipient_role=UserRole.MANAGEMENT,
                            recipient_management_id=mgmt.id,
                            notification_type="new_complaint_submitted" if not tmpl["safety"] else "critical_safety_complaint",
                            title=f"{'URGENT Safety ' if tmpl['safety'] else ''}Complaint {ref}",
                            message=f"{cat.value} issue reported at {fac.block_name} {fac.room_number}.",
                            complaint_id=comp.id,
                            complaint_reference=ref,
                            is_sensitive_complaint=is_sensitive,
                            is_read=(i >= 4),
                            event_dedupe_key=f"expo-demo-mgmt-notif-{ref}",
                            created_at=created_at,
                        )
                    )
                    db.add(
                        EmailDeliveryLog(
                            recipient_role=UserRole.STUDENT,
                            recipient_student_id=student.id,
                            recipient_email_masked=f"st***@{settings.APP_NAME.lower().replace(' ', '')}.edu",
                            event_type="complaint_submitted",
                            subject=f"Campus360 AI Notification: {ref}",
                            body_preview=f"Generic portal link alert for {ref} (no private body included).",
                            complaint_reference=ref,
                            delivery_mode="simulated_dev",
                            status="simulated",
                            attempts=1,
                            max_attempts=3,
                            dedupe_key=f"expo-demo-email-{ref}",
                            sent_at=created_at,
                            created_at=created_at,
                        )
                    )

        # Add 2 duplicate link records if at least 4 demo complaints created
        if len(created_complaints) >= 6:
            pairs = [
                (created_complaints[1], created_complaints[0], 0.87, "confirmed"),
                (created_complaints[3], created_complaints[2], 0.74, "rejected"),
                (created_complaints[5], created_complaints[4], 0.82, "suggested"),
            ]
            for primary_c, rel_c, score, r_status in pairs:
                if primary_c.id != rel_c.id:
                    db.add(
                        ComplaintDuplicateLink(
                            primary_complaint_id=primary_c.id,
                            related_complaint_id=rel_c.id,
                            similarity_score=score,
                            relationship_status=r_status,
                            decision_notes="Expo demonstration duplicate review link.",
                            confirmed_by_management_id=mgmt.id if (r_status != "suggested" and mgmt) else None,
                        )
                    )

        db.commit()
        return {"created": created_count, "skipped_existing": existing_demo}
    finally:
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed idempotent Campus360 AI Expo demo dataset.")
    parser.add_argument("--count", type=int, default=100, help="Number of demo complaints to ensure (default 100).")
    parser.add_argument(
        "--reset-demo",
        action="store_true",
        help="Remove ONLY expo-demo-* records before exit (requires --confirm).",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Confirmation safeguard required for --reset-demo.",
    )
    args = parser.parse_args()

    if args.reset_demo:
        if not args.confirm:
            print("Refusing --reset-demo without --confirm safeguard.")
            return 2
        settings = Settings()
        engine, session_factory = _build_session(settings)
        try:
            with session_factory() as db:
                removed = _clear_expo_demo(db)
        finally:
            engine.dispose()
        print(f"Removed {removed} expo-demo complaints cleanly.")
        return 0

    result = seed_expo_demo_data(total_count=args.count)
    print(f"Expo demo seed complete: {result}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
