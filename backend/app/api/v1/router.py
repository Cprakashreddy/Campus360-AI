"""Aggregate router for /api/v1 endpoints."""

from fastapi import APIRouter

from app.api.v1.endpoints.ai import router as ai_router
from app.api.v1.endpoints.analytics_reports import router as analytics_reports_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.complaints import router as complaints_router
from app.api.v1.endpoints.facilities import router as facilities_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.management import router as management_router
from app.api.v1.endpoints.notifications import router as notifications_router
from app.api.v1.endpoints.operations import router as operations_router
from app.api.v1.endpoints.student import router as student_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(facilities_router)
api_router.include_router(operations_router)
api_router.include_router(complaints_router)
api_router.include_router(ai_router)
api_router.include_router(analytics_reports_router)
api_router.include_router(notifications_router)
api_router.include_router(management_router)
api_router.include_router(student_router)
