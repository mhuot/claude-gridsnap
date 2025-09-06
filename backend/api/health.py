"""
Health check endpoints
"""

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    """Health check response model"""

    status: str
    version: str


@router.get("/", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Basic health check endpoint"""
    from config import settings

    return HealthResponse(status="healthy", version=settings.app_version)


@router.get("/ready")
async def readiness_check() -> dict:
    """Readiness check for dependencies"""
    ready_status = {
        "status": "ready",
        "checks": {
            "api": True,
            "redis": False,  # Will implement Redis check later
            "disk_space": True,  # Will implement disk space check later
        },
    }
    return ready_status