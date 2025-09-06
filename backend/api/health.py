"""
Health check endpoints
"""

import shutil
from pathlib import Path

import redis
import trimesh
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
    from config import settings

    # Check Redis
    redis_ok = False
    try:
        client = redis.Redis.from_url(settings.redis_url)
        redis_ok = client.ping()
    except Exception:
        redis_ok = False

    # Check disk space on upload dir
    try:
        upload_dir = Path(settings.temp_upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        usage = shutil.disk_usage(upload_dir)
        # At least 100MB free
        disk_ok = usage.free > 100 * 1024 * 1024
    except Exception:
        disk_ok = False

    # Check boolean engine availability by attempting a tiny boolean op
    boolean_ok = False
    try:
        from trimesh.creation import box
        from config import settings as _s

        a = box((10, 10, 10))
        b = box((6, 6, 6))
        b.apply_translation((0, 0, 4))
        _ = trimesh.boolean.difference([a, b], engine=_s.mesh_boolean_engine)
        boolean_ok = True
    except Exception:
        boolean_ok = False

    overall = redis_ok and disk_ok and boolean_ok

    return {
        "status": "ready" if overall else "degraded",
        "checks": {
            "api": True,
            "redis": redis_ok,
            "disk_space": disk_ok,
            "boolean_engine": boolean_ok,
        },
    }
