"""
Redis-backed job tracking utilities for mapping job_id <-> task_id.
"""

from typing import Optional

from redis import Redis

from config import settings


def _get_redis() -> Redis:
    """Create a Redis client from configuration."""
    return Redis.from_url(settings.redis_url, decode_responses=True)


def set_job_task(job_id: str, task_id: str, ttl_seconds: int = 3600) -> None:
    """
    Store mapping from job_id to Celery task_id with a TTL.
    """
    r = _get_redis()
    r.setex(f"job:{job_id}:task_id", ttl_seconds, task_id)


def get_task_id(job_id: str) -> Optional[str]:
    """
    Retrieve the Celery task_id for a given job_id.
    """
    r = _get_redis()
    return r.get(f"job:{job_id}:task_id")

