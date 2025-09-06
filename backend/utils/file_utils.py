"""
File handling utility functions
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import UploadFile
from PIL import Image

from config import settings


def validate_image_file(file: UploadFile) -> Optional[str]:
    """
    Lightweight validation of uploaded image metadata.
    Performs extension and content-type checks. Size is enforced during streaming save.

    Args:
        file: Uploaded file to validate

    Returns:
        Error message if validation fails, None if valid
    """
    # Check file extension
    if file.filename:
        file_extension = file.filename.split(".")[-1].lower()
        if file_extension not in settings.allowed_extensions_list:
            return f"Invalid file type. Allowed types: {settings.allowed_extensions}"

    # Check content type (best-effort; will verify with Pillow after save)
    content_type = getattr(file, "content_type", None)
    if not content_type or not content_type.startswith("image/"):
        return "Invalid content type. Only image uploads are allowed"

    return None


async def save_upload_file(upload_file: UploadFile, job_id: str) -> Path:
    """
    Stream-save uploaded file to the job directory with size enforcement and image verification.
    The file is written atomically via a temporary file and renamed on success.

    Args:
        upload_file: File to save
        job_id: Unique job identifier

    Returns:
        Path to saved file
    """
    # Create job directory
    job_directory = Path(settings.temp_upload_dir) / job_id
    job_directory.mkdir(parents=True, exist_ok=True)

    # Determine file extension
    file_extension = (
        upload_file.filename.split(".")[-1].lower() if upload_file.filename else "jpg"
    )

    final_path = job_directory / f"original.{file_extension}"
    tmp_path = job_directory / f".{final_path.name}.part"

    # Stream to disk with max size enforcement
    max_bytes = settings.max_upload_size_bytes
    bytes_written = 0
    chunk_size = 1024 * 1024  # 1MB

    try:
        with open(tmp_path, "wb") as buffer:
            while True:
                chunk = await upload_file.read(chunk_size)
                if not chunk:
                    break
                bytes_written += len(chunk)
                if bytes_written > max_bytes:
                    raise ValueError(
                        f"File too large. Maximum size: {settings.max_upload_size_mb}MB"
                    )
                buffer.write(chunk)

        # Verify the file is a valid image
        with Image.open(tmp_path) as im:
            im.verify()

        # Atomic rename to final path
        tmp_path.replace(final_path)
        return final_path
    except Exception:
        # Cleanup temp file on any error
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except Exception:
            pass
        raise


def write_job_meta(job_id: str, meta: Dict[str, Any]) -> Path:
    """
    Write job metadata atomically to meta.json in the job directory.

    Args:
        job_id: Job identifier
        meta: Metadata dictionary (must be JSON-serializable)

    Returns:
        Path to meta.json
    """
    job_directory = Path(settings.temp_upload_dir) / job_id
    job_directory.mkdir(parents=True, exist_ok=True)
    meta_path = job_directory / "meta.json"
    tmp_path = job_directory / ".meta.json.part"

    # Add server-managed fields
    enriched = {
        **meta,
        "job_id": job_id,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(enriched, f, ensure_ascii=False, indent=2)
    tmp_path.replace(meta_path)
    return meta_path


def read_job_meta(job_id: str) -> Optional[Dict[str, Any]]:
    """
    Read job metadata from meta.json if it exists.
    """
    meta_path = Path(settings.temp_upload_dir) / job_id / "meta.json"
    if not meta_path.exists():
        return None
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def cleanup_job_files(job_id: str) -> None:
    """
    Clean up temporary files for a job

    Args:
        job_id: Job identifier
    """
    job_directory = Path(settings.temp_upload_dir) / job_id
    if job_directory.exists():
        for file in job_directory.iterdir():
            file.unlink()
        job_directory.rmdir()
