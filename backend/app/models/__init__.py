"""ORM model registry for SQLAlchemy metadata discovery."""

from app.models.ai import (
    AIReviewFeedback,
    ComplaintAIAnalysis,
    ComplaintDuplicateLink,
)
from app.models.complaint import (
    Complaint,
    ComplaintAttachment,
    ComplaintFeedback,
    ComplaintStatusLog,
)
from app.models.enums import (
    AuditEventType,
    AuthMode,
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
    EvidenceStage,
    FacilityType,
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
from app.models.platform import (
    EmailDeliveryLog,
    Notification,
    PlatformSettings,
    ReportAuditLog,
    SettingsAuditLog,
)
from app.models.user import ManagementUser, StudentRecord

__all__ = [
    "AIReviewFeedback",
    "AuditEventType",
    "AuthMode",
    "CategoryDepartmentMapping",
    "Complaint",
    "ComplaintAIAnalysis",
    "ComplaintAttachment",
    "ComplaintCategory",
    "ComplaintDuplicateLink",
    "ComplaintEscalation",
    "ComplaintFeedback",
    "ComplaintPriority",
    "ComplaintProgressNote",
    "ComplaintStatus",
    "ComplaintStatusLog",
    "Department",
    "EmailDeliveryLog",
    "EvidenceStage",
    "Facility",
    "FacilityType",
    "ManagementUser",
    "Notification",
    "PlatformSettings",
    "ReportAuditLog",
    "SLAPolicy",
    "SettingsAuditLog",
    "StudentRecord",
    "UserRole",
]
