"""Idempotent synthetic development database seeder.

Creates:
- Dev Management account (from environment variables)
- 24 synthetic student records across AI & DS, CSE, ECE, EEE, MECH, CIVIL
- 18 synthetic campus facilities across multiple buildings, floors, and types

Refuses to execute when APP_ENV='production' or AUTH_MODE!='demo'.
Never overwrites existing student records or management credentials.

Usage:
    python -m app.db.seed
    python -m app.db.seed --facilities-only
"""

import argparse
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import hash_secret
from app.db.migrate import run_migrations
from app.db.session import SessionLocal
from app.models.enums import ComplaintCategory, ComplaintPriority, FacilityType
from app.models.facility import Facility
from app.models.operations import CategoryDepartmentMapping, Department, SLAPolicy
from app.models.user import ManagementUser, StudentRecord
from app.schemas.facility import build_location_key


@dataclass(frozen=True)
class SyntheticStudentSpec:
    roll_number: str
    full_name: str
    department: str
    academic_year: int
    section: str
    institutional_email: str | None
    is_active: bool


@dataclass(frozen=True)
class SyntheticFacilitySpec:
    facility_code: str
    facility_name: str
    block_name: str
    floor_label: str
    room_number: str
    facility_type: FacilityType
    department: str | None
    description: str | None
    is_active: bool


SYNTHETIC_STUDENTS: tuple[SyntheticStudentSpec, ...] = (
    # AI & DS (4 students: 4 active)
    SyntheticStudentSpec("23AD001", "Aarav Sharma", "AI & DS", 2, "A", "23ad001@demo.campus360.edu", True),
    SyntheticStudentSpec("23AD002", "Diya Nair", "AI & DS", 2, "B", "23ad002@demo.campus360.edu", True),
    SyntheticStudentSpec("22AD003", "Rohan Kulkarni", "AI & DS", 3, "A", "22ad003@demo.campus360.edu", True),
    SyntheticStudentSpec("21AD004", "Meera Krishnan", "AI & DS", 4, "A", None, True),
    # CSE (4 students: 3 active, 1 inactive)
    SyntheticStudentSpec("24CS001", "Kabir Verma", "CSE", 1, "A", "24cs001@demo.campus360.edu", True),
    SyntheticStudentSpec("23CS002", "Ananya Iyer", "CSE", 2, "A", "23cs002@demo.campus360.edu", True),
    SyntheticStudentSpec("22CS003", "Siddharth Rao", "CSE", 3, "B", "22cs003@demo.campus360.edu", True),
    SyntheticStudentSpec("21CS004", "Neha Deshmukh", "CSE", 4, "B", "21cs004@demo.campus360.edu", False),
    # ECE (4 students: 3 active, 1 inactive)
    SyntheticStudentSpec("24EC001", "Vikram Menon", "ECE", 1, "A", "24ec001@demo.campus360.edu", True),
    SyntheticStudentSpec("23EC002", "Priya Subramanian", "ECE", 2, "B", "23ec002@demo.campus360.edu", True),
    SyntheticStudentSpec("22EC003", "Arjun Chatterjee", "ECE", 3, "A", None, True),
    SyntheticStudentSpec("21EC004", "Ishita Bose", "ECE", 4, "A", "21ec004@demo.campus360.edu", False),
    # EEE (4 students: 4 active)
    SyntheticStudentSpec("24EE001", "Karthik Reddy", "EEE", 1, "B", "24ee001@demo.campus360.edu", True),
    SyntheticStudentSpec("23EE002", "Sneha Joshi", "EEE", 2, "A", "23ee002@demo.campus360.edu", True),
    SyntheticStudentSpec("22EE003", "Manish Tiwari", "EEE", 3, "A", "22ee003@demo.campus360.edu", True),
    SyntheticStudentSpec("21EE004", "Pooja Bansal", "EEE", 4, "B", "21ee004@demo.campus360.edu", True),
    # MECH (4 students: 3 active, 1 inactive)
    SyntheticStudentSpec("24ME001", "Rahul Mishra", "MECH", 1, "A", "24me001@demo.campus360.edu", True),
    SyntheticStudentSpec("23ME002", "Nikhil Patil", "MECH", 2, "B", "23me002@demo.campus360.edu", True),
    SyntheticStudentSpec("22ME003", "Tanvi Kulkarni", "MECH", 3, "A", "22me003@demo.campus360.edu", True),
    SyntheticStudentSpec("21ME004", "Harshvardhan Singh", "MECH", 4, "B", None, False),
    # CIVIL (4 students: 4 active)
    SyntheticStudentSpec("24CE001", "Aditi Kapoor", "CIVIL", 1, "A", "24ce001@demo.campus360.edu", True),
    SyntheticStudentSpec("23CE002", "Pranav Hegde", "CIVIL", 2, "A", "23ce002@demo.campus360.edu", True),
    SyntheticStudentSpec("22CE003", "Shreya Sen", "CIVIL", 3, "B", "22ce003@demo.campus360.edu", True),
    SyntheticStudentSpec("21CE004", "Devansh Malhotra", "CIVIL", 4, "A", "21ce004@demo.campus360.edu", True),
)

SYNTHETIC_FACILITIES: tuple[SyntheticFacilitySpec, ...] = (
    SyntheticFacilitySpec(
        "FAC-A101K9M2",
        "Lecture Hall A-101",
        "Academic Block A",
        "1st Floor",
        "101",
        FacilityType.CLASSROOM,
        "CSE",
        "Smart classroom with ceiling projector and 70-seat lecture gallery.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-A202N4P7",
        "Lecture Hall A-202",
        "Academic Block A",
        "2nd Floor",
        "202",
        FacilityType.CLASSROOM,
        "ECE",
        "Undergraduate lecture room equipped with audio PA system.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-A0W1R8C3",
        "Block A Ground RO Water Station",
        "Academic Block A",
        "Ground Floor",
        "GW-01",
        FacilityType.DRINKING_WATER,
        None,
        "Chilled RO drinking water dispenser near main staircase.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-A1WR5T6H",
        "Block A 1st Floor West Washroom",
        "Academic Block A",
        "1st Floor",
        "WR-102",
        FacilityType.WASHROOM,
        None,
        "Student restroom facility on the west corridor.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-B204AD9X",
        "AI & DS Deep Learning Laboratory",
        "Science & Innovation Block",
        "2nd Floor",
        "204",
        FacilityType.COMPUTER_LAB,
        "AI & DS",
        "GPU workstation lab supporting machine learning and NLP coursework.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-B301CS4V",
        "CSE Systems & Networks Laboratory",
        "Science & Innovation Block",
        "3rd Floor",
        "301",
        FacilityType.COMPUTER_LAB,
        "CSE",
        "Dual-boot Linux/Windows systems laboratory with rack switches.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-B105EC7Q",
        "ECE Embedded & VLSI Laboratory",
        "Science & Innovation Block",
        "1st Floor",
        "105",
        FacilityType.ENGINEERING_LAB,
        "ECE",
        "Oscilloscopes, FPGA kits, and digital logic workbenches.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-B208WR2J",
        "Science Block 2nd Floor Washroom",
        "Science & Innovation Block",
        "2nd Floor",
        "WR-208",
        FacilityType.WASHROOM,
        None,
        "Restroom facility adjacent to laboratory wing.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-E102ME6D",
        "Mechanical Fluid Dynamics Lab",
        "Engineering Workshops Block",
        "Ground Floor",
        "EW-02",
        FacilityType.ENGINEERING_LAB,
        "MECH",
        "Hydraulic benches, flow rigs, and heavy instrumentation bay.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-E204EE8L",
        "Electrical Machines & Power Lab",
        "Engineering Workshops Block",
        "1st Floor",
        "EW-104",
        FacilityType.ENGINEERING_LAB,
        "EEE",
        "High-voltage safety bay and motor-generator test benches.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-C201SH3W",
        "Dr. Kalam Seminar Hall",
        "Central Campus Wing",
        "2nd Floor",
        "SH-201",
        FacilityType.SEMINAR_HALL,
        None,
        "250-seat seminar hall with dual projectors and podium AV.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-C100LB5Y",
        "Central Reference Library",
        "Central Campus Wing",
        "1st Floor",
        "LIB-100",
        FacilityType.LIBRARY,
        None,
        "Quiet study zones, digital catalog kiosks, and reading tables.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-C001AD7N",
        "Student Services & Admin Office",
        "Central Campus Wing",
        "Ground Floor",
        "ADM-01",
        FacilityType.ADMIN_OFFICE,
        None,
        "Records counter, scholarship desk, and administrative reception.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-C300AU9Z",
        "Main Campus Auditorium",
        "Central Campus Wing",
        "3rd Floor",
        "AUD-300",
        FacilityType.AUDITORIUM,
        None,
        "700-seat auditorium with stage lighting and acoustic panels.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-S001CN2K",
        "Main Campus Cafeteria",
        "Student Amenities Block",
        "Ground Floor",
        "CAF-01",
        FacilityType.CANTEEN,
        None,
        "Dining hall, handwash stations, and food service counters.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-S002PK6R",
        "East Student Two-Wheeler Parking",
        "Student Amenities Block",
        "Ground Floor",
        "PKG-E1",
        FacilityType.PARKING_AREA,
        None,
        "Covered student parking bay with LED floodlights.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-H101HS4B",
        "North Hostel Reading & Common Room",
        "North Hostel Annex",
        "1st Floor",
        "HR-101",
        FacilityType.HOSTEL,
        None,
        "Residential common room with study tables and Wi-Fi access point.",
        True,
    ),
    SyntheticFacilitySpec(
        "FAC-A099IN3M",
        "Old Annex Classroom 099 (Renovation)",
        "Academic Block A",
        "Ground Floor",
        "099",
        FacilityType.CLASSROOM,
        "CIVIL",
        "Temporarily closed for structural and electrical upgrade.",
        False,
    ),
)


@dataclass(frozen=True)
class SyntheticDepartmentSpec:
    department_code: str
    department_name: str
    description: str
    contact_name: str
    contact_email: str
    mapped_category: ComplaintCategory


SYNTHETIC_DEPARTMENTS: tuple[SyntheticDepartmentSpec, ...] = (
    SyntheticDepartmentSpec(
        "DEPT-ELEC",
        "Electrical Maintenance",
        "Power wiring, circuit breakers, lighting fixtures, HVAC power supply, and UPS panels.",
        "Electrical Supervisor",
        "electrical.ops@demo.campus360.edu",
        ComplaintCategory.ELECTRICAL,
    ),
    SyntheticDepartmentSpec(
        "DEPT-IT",
        "IT Support",
        "Campus Wi-Fi, Ethernet switching, classroom projectors, AV podiums, and workstations.",
        "Campus Network Lead",
        "itsupport.ops@demo.campus360.edu",
        ComplaintCategory.IT_AND_INTERNET,
    ),
    SyntheticDepartmentSpec(
        "DEPT-LAB",
        "Laboratory Maintenance",
        "Engineering lab instruments, computing hardware benches, calibration, and safety exhausts.",
        "Lab Technical Coordinator",
        "labmaint.ops@demo.campus360.edu",
        ComplaintCategory.LAB_EQUIPMENT,
    ),
    SyntheticDepartmentSpec(
        "DEPT-PLUMB",
        "Plumbing Department",
        "Drinking water RO stations, restrooms, pipelines, drainage, and overhead tank leaks.",
        "Plumbing Unit Supervisor",
        "plumbing.ops@demo.campus360.edu",
        ComplaintCategory.WATER_SUPPLY,
    ),
    SyntheticDepartmentSpec(
        "DEPT-HOUSE",
        "Housekeeping",
        "Daily sanitation, washroom hygiene, waste disposal, corridors, and common-area cleaning.",
        "Sanitation Lead",
        "housekeeping.ops@demo.campus360.edu",
        ComplaintCategory.CLEANLINESS,
    ),
    SyntheticDepartmentSpec(
        "DEPT-INFRA",
        "Infrastructure Maintenance",
        "Classroom desks, benches, boards, lab stools, podiums, doors, and fixture carpentry.",
        "Furniture & Fixtures Lead",
        "inframaint.ops@demo.campus360.edu",
        ComplaintCategory.CLASSROOM_FURNITURE,
    ),
    SyntheticDepartmentSpec(
        "DEPT-CIVIL",
        "Civil Maintenance",
        "Structural plastering, flooring, roofing leaks, stairways, ramps, and masonry repair.",
        "Civil Works Officer",
        "civil.ops@demo.campus360.edu",
        ComplaintCategory.INFRASTRUCTURE,
    ),
    SyntheticDepartmentSpec(
        "DEPT-CANTEEN",
        "Canteen Administration",
        "Food-court seating, hygiene compliance, kitchen exhaust, and dining utility upkeep.",
        "Canteen Operations Manager",
        "canteen.ops@demo.campus360.edu",
        ComplaintCategory.CANTEEN,
    ),
    SyntheticDepartmentSpec(
        "DEPT-HOSTEL",
        "Hostel Administration",
        "Student residential rooms, corridor amenities, hostel water heaters, and common rooms.",
        "Hostel Maintenance Warden",
        "hostel.ops@demo.campus360.edu",
        ComplaintCategory.HOSTEL,
    ),
    SyntheticDepartmentSpec(
        "DEPT-LIBRARY",
        "Library Administration",
        "Reading halls, study carrels, acoustics, OPAC terminals, and library lighting.",
        "Chief Librarian Office",
        "library.ops@demo.campus360.edu",
        ComplaintCategory.LIBRARY,
    ),
    SyntheticDepartmentSpec(
        "DEPT-SAFETY",
        "Safety and Security",
        "Restricted safety, fire hazard, emergency access, and confidential protection handling.",
        "Authorized Safety Officers",
        "safety.ops@demo.campus360.edu",
        ComplaintCategory.SAFETY_AND_SECURITY,
    ),
    SyntheticDepartmentSpec(
        "DEPT-GEN",
        "General Administration",
        "Cross-functional campus requests, signage, parking areas, and general administrative tasks.",
        "Campus Operations Desk",
        "admin.ops@demo.campus360.edu",
        ComplaintCategory.OTHER,
    ),
)


DEFAULT_SLA_SPECS: tuple[tuple[ComplaintPriority, int, int, str], ...] = (
    (
        ComplaintPriority.CRITICAL,
        2,
        1,
        "Demonstration target: 2 elapsed hours; escalation step every 1 hour overdue.",
    ),
    (
        ComplaintPriority.HIGH,
        24,
        6,
        "Demonstration target: 24 elapsed hours; escalation step every 6 hours overdue.",
    ),
    (
        ComplaintPriority.MEDIUM,
        48,
        12,
        "Demonstration target: 48 elapsed hours; escalation step every 12 hours overdue.",
    ),
    (
        ComplaintPriority.LOW,
        72,
        24,
        "Demonstration target: 72 elapsed hours; escalation step every 24 hours overdue.",
    ),
)


def seed_operations_data(db: Session, settings: Settings | None = None) -> dict[str, int]:
    """Idempotently seed synthetic departments, rule-based category mappings, and default SLA policies."""
    active_settings = settings or get_settings()
    _validate_demo_environment(active_settings)

    existing_by_code = {
        dept.department_code: dept for dept in db.scalars(select(Department)).all()
    }
    existing_by_name = {
        dept.department_name.lower(): dept for dept in existing_by_code.values()
    }

    departments_created = 0
    for spec in SYNTHETIC_DEPARTMENTS:
        dept = existing_by_code.get(spec.department_code) or existing_by_name.get(
            spec.department_name.lower()
        )
        if dept is None:
            dept = Department(
                department_code=spec.department_code,
                department_name=spec.department_name,
                description=spec.description,
                contact_name=spec.contact_name,
                contact_email=spec.contact_email,
                is_active=True,
            )
            db.add(dept)
            db.flush()
            existing_by_code[dept.department_code] = dept
            existing_by_name[dept.department_name.lower()] = dept
            departments_created += 1

    existing_mappings = {
        m.category for m in db.scalars(select(CategoryDepartmentMapping)).all()
    }
    mappings_created = 0
    for spec in SYNTHETIC_DEPARTMENTS:
        cat_name = spec.mapped_category.value
        if cat_name in existing_mappings:
            continue
        dept = existing_by_code[spec.department_code]
        db.add(
            CategoryDepartmentMapping(
                category=cat_name,
                department_id=dept.id,
                rule_notes=(
                    "Rule-based safety handling via Authorized Safety Officers."
                    if spec.mapped_category == ComplaintCategory.SAFETY_AND_SECURITY
                    else f"Rule-based default mapping: {cat_name} -> {dept.department_name}"
                ),
                is_active=True,
            )
        )
        mappings_created += 1

    existing_slas = {p.priority for p in db.scalars(select(SLAPolicy)).all()}
    slas_created = 0
    for priority_val, target_hours, step_hours, notes in DEFAULT_SLA_SPECS:
        if priority_val in existing_slas:
            continue
        db.add(
            SLAPolicy(
                priority=priority_val,
                target_hours=target_hours,
                escalation_step_hours=step_hours,
                is_active=True,
                notes=notes,
            )
        )
        slas_created += 1

    db.commit()
    return {
        "departments_created": departments_created,
        "mappings_created": mappings_created,
        "slas_created": slas_created,
    }


def _validate_demo_environment(settings: Settings) -> None:
    """Ensure seeding is strictly blocked in production or non-demo configs."""
    if settings.APP_ENV == "production" or settings.AUTH_MODE != "demo" or not settings.DEMO_AUTH_ENABLED:
        raise RuntimeError(
            "Development seeding is strictly restricted to non-production demo mode "
            "(APP_ENV != 'production', AUTH_MODE='demo', DEMO_AUTH_ENABLED=true)."
        )


def _validate_seed_environment(settings: Settings) -> tuple[str, str, str, str]:
    """Ensure student/management seed env vars are configured without hardcoded secrets."""
    _validate_demo_environment(settings)

    mgmt_email = (settings.SEED_DEV_MANAGEMENT_EMAIL or "").strip().lower()
    mgmt_username = (settings.SEED_DEV_MANAGEMENT_USERNAME or "").strip().lower()
    mgmt_password = settings.SEED_DEV_MANAGEMENT_PASSWORD or ""
    student_pin = settings.SEED_DEV_STUDENT_DEFAULT_PIN or ""

    missing = [
        name
        for name, val in (
            ("SEED_DEV_MANAGEMENT_EMAIL", mgmt_email),
            ("SEED_DEV_MANAGEMENT_USERNAME", mgmt_username),
            ("SEED_DEV_MANAGEMENT_PASSWORD", mgmt_password),
            ("SEED_DEV_STUDENT_DEFAULT_PIN", student_pin),
        )
        if not val or "CHANGE_ME" in val
    ]
    if missing:
        raise RuntimeError(
            f"Configure non-placeholder seed env vars in backend/.env before seeding: {', '.join(missing)}"
        )

    if len(mgmt_password) < 8:
        raise RuntimeError("SEED_DEV_MANAGEMENT_PASSWORD must be at least 8 characters.")
    if len(student_pin) < 4:
        raise RuntimeError("SEED_DEV_STUDENT_DEFAULT_PIN must be at least 4 characters.")

    return mgmt_email, mgmt_username, mgmt_password, student_pin


def seed_facilities_data(db: Session, settings: Settings | None = None) -> dict[str, int]:
    """Idempotently seed synthetic campus facilities without touching students or management."""
    active_settings = settings or get_settings()
    _validate_demo_environment(active_settings)

    existing_locations = set(db.scalars(select(Facility.location_key)).all())
    existing_codes = set(db.scalars(select(Facility.facility_code)).all())

    facilities_created = 0
    for spec in SYNTHETIC_FACILITIES:
        loc_key = build_location_key(spec.block_name, spec.floor_label, spec.room_number)
        if loc_key in existing_locations or spec.facility_code in existing_codes:
            continue
        db.add(
            Facility(
                facility_code=spec.facility_code,
                qr_token=f"qr-{spec.facility_code.lower()}",
                facility_name=spec.facility_name,
                block_name=spec.block_name,
                floor_label=spec.floor_label,
                room_number=spec.room_number,
                location_key=loc_key,
                facility_type=spec.facility_type.value,
                default_department=spec.department,
                description=spec.description,
                is_active=spec.is_active,
            )
        )
        existing_locations.add(loc_key)
        existing_codes.add(spec.facility_code)
        facilities_created += 1

    db.commit()
    return {
        "facilities_created": facilities_created,
        "total_synthetic_facilities": len(SYNTHETIC_FACILITIES),
    }


def seed_development_data(db: Session, settings: Settings) -> dict[str, int]:
    """Idempotently seed synthetic demo students, dev management account, and facilities."""
    mgmt_email, mgmt_username, mgmt_password, student_pin = _validate_seed_environment(settings)

    mgmt_created = 0
    existing_mgmt = db.scalar(
        select(ManagementUser).where(
            ManagementUser.email.in_([mgmt_email, "admin.dev@campus360.local"])
        )
    )
    if existing_mgmt is None:
        db.add(
            ManagementUser(
                staff_id="MGMT-DEV-001",
                username=mgmt_username,
                email=mgmt_email,
                full_name=settings.SEED_DEV_MANAGEMENT_FULL_NAME,
                department="Campus Operations",
                role_title="Operations Administrator",
                password_hash=hash_secret(mgmt_password),
                is_active=True,
                is_demo_record=True,
                can_handle_sensitive=True,
            )
        )
        mgmt_created = 1
    else:
        changed = False
        if existing_mgmt.email != mgmt_email and existing_mgmt.is_demo_record:
            existing_mgmt.email = mgmt_email
            changed = True
        if existing_mgmt.is_demo_record and not existing_mgmt.can_handle_sensitive:
            existing_mgmt.can_handle_sensitive = True
            changed = True
        if changed:
            db.add(existing_mgmt)

    for stu in db.scalars(select(StudentRecord).where(StudentRecord.is_demo_record.is_(True))).all():
        if stu.institutional_email and stu.institutional_email.endswith("@demo.campus360.local"):
            stu.institutional_email = stu.institutional_email.replace("@demo.campus360.local", "@demo.campus360.edu")
            db.add(stu)

    shared_demo_pin_hash = hash_secret(student_pin)
    existing_rolls = set(db.scalars(select(StudentRecord.roll_number)).all())

    students_created = 0
    for spec in SYNTHETIC_STUDENTS:
        if spec.roll_number in existing_rolls:
            continue
        db.add(
            StudentRecord(
                roll_number=spec.roll_number,
                full_name=spec.full_name,
                institutional_email=spec.institutional_email,
                department=spec.department,
                academic_year=spec.academic_year,
                section=spec.section,
                verification_hash=shared_demo_pin_hash,
                is_active=spec.is_active,
                is_demo_record=True,
            )
        )
        students_created += 1

    db.commit()
    facility_summary = seed_facilities_data(db, settings)
    ops_summary = seed_operations_data(db, settings)
    return {
        "management_created": mgmt_created,
        "students_created": students_created,
        "total_synthetic_catalog": len(SYNTHETIC_STUDENTS),
        "facilities_created": facility_summary["facilities_created"],
        "total_synthetic_facilities": facility_summary["total_synthetic_facilities"],
        "departments_created": ops_summary["departments_created"],
        "mappings_created": ops_summary["mappings_created"],
        "slas_created": ops_summary["slas_created"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed synthetic development data for Campus360 AI.")
    parser.add_argument(
        "--facilities-only",
        action="store_true",
        help="Seed only synthetic campus facilities without requiring student/management seed env vars.",
    )
    args = parser.parse_args()

    cfg = get_settings()
    run_migrations()
    with SessionLocal() as session:
        if args.facilities_only:
            summary = seed_facilities_data(session, cfg)
            print(
                f"Facilities seed completed safely: facilities_created={summary['facilities_created']} "
                f"(catalog={summary['total_synthetic_facilities']})."
            )
            return 0

        summary = seed_development_data(session, cfg)
        print(
            f"Seed completed safely: management_created={summary['management_created']}, "
            f"students_created={summary['students_created']} (catalog={summary['total_synthetic_catalog']}), "
            f"facilities_created={summary['facilities_created']} (catalog={summary['total_synthetic_facilities']}), "
            f"departments_created={summary['departments_created']}, slas_created={summary['slas_created']}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
