"""Domain enumerations shared across models and API schemas."""

from enum import StrEnum


class UserRole(StrEnum):
    """Strictly two roles supported across Campus360 AI (no faculty portal)."""

    STUDENT = "student"
    MANAGEMENT = "management"


class AuthMode(StrEnum):
    """Separates synthetic development auth from institutional production auth."""

    DEMO = "demo"
    PRODUCTION = "production"


class FacilityType(StrEnum):
    """Supported physical campus facility categories."""

    CLASSROOM = "Classroom"
    COMPUTER_LAB = "Computer Laboratory"
    ENGINEERING_LAB = "Engineering Laboratory"
    LIBRARY = "Library"
    WASHROOM = "Washroom"
    SEMINAR_HALL = "Seminar Hall"
    CANTEEN = "Canteen"
    HOSTEL = "Hostel"
    AUDITORIUM = "Auditorium"
    SPORTS_FACILITY = "Sports Facility"
    DRINKING_WATER = "Drinking Water Facility"
    PARKING_AREA = "Parking Area"
    ADMIN_OFFICE = "Administrative Office"
    OTHER = "Other"


class ComplaintCategory(StrEnum):
    """Official manual complaint categories supported in Phase 4."""

    ELECTRICAL = "Electrical"
    IT_AND_INTERNET = "IT and Internet"
    LAB_EQUIPMENT = "Laboratory Equipment"
    WATER_SUPPLY = "Water Supply"
    CLEANLINESS = "Cleanliness and Sanitation"
    CLASSROOM_FURNITURE = "Classroom Furniture"
    INFRASTRUCTURE = "Infrastructure"
    CANTEEN = "Canteen"
    HOSTEL = "Hostel"
    LIBRARY = "Library"
    SAFETY_AND_SECURITY = "Safety and Security"
    OTHER = "Other"


class ComplaintStatus(StrEnum):
    """Lifecycle states for campus complaints."""

    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    REOPENED = "reopened"
    CLOSED = "closed"
    REJECTED = "rejected"


class ComplaintPriority(StrEnum):
    """Priority tiers confirmed by management and flagged by deterministic safety rules."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class EvidenceStage(StrEnum):
    """Distinguishes initial student complaint evidence from management resolution photos."""

    COMPLAINT = "complaint"
    RESOLUTION = "resolution"


class AuditEventType(StrEnum):
    """Classifies audit entries recorded inside complaint_status_logs."""

    STATUS_CHANGE = "status_change"
    PRIORITY_CHANGE = "priority_change"
    DEPARTMENT_ASSIGNMENT = "department_assignment"
    CATEGORY_CHANGE = "category_change"
    SLA_ADJUSTMENT = "sla_adjustment"
    ESCALATION = "escalation"
    ADMIN_CLOSURE = "admin_closure"
