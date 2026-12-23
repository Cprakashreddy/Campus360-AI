"""Pydantic schemas for student and management authentication endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import UserRole


class StudentLoginRequest(BaseModel):
    """Payload for two-factor student login (roll number + demo PIN)."""

    roll_number: str = Field(min_length=3, max_length=40)
    pin: str = Field(min_length=4, max_length=64)


class ManagementLoginRequest(BaseModel):
    """Payload for management login using email or username + password."""

    identifier: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)


class StudentSessionUser(BaseModel):
    """Authenticated student profile returned to the Student Dashboard."""

    id: int
    roll_number: str
    full_name: str
    department: str
    academic_year: int
    section: str
    institutional_email: str | None
    is_active: bool
    is_demo_record: bool


class ManagementSessionUser(BaseModel):
    """Authenticated management profile returned to the Management Dashboard."""

    id: int
    staff_id: str
    username: str | None
    email: str
    full_name: str
    department: str
    role_title: str
    is_active: bool
    is_demo_record: bool


class AuthSessionResponse(BaseModel):
    """Current authenticated session state returned by login and /auth/me."""

    authenticated: bool
    role: UserRole
    auth_mode: Literal["demo", "production"]
    csrf_token: str
    expires_at: datetime
    student: StudentSessionUser | None = None
    management: ManagementSessionUser | None = None


class LogoutResponse(BaseModel):
    """Confirmation payload after server-side session revocation."""

    message: str
