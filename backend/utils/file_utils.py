"""
File handling utility functions
"""

import os
from pathlib import Path
from typing import Optional

from fastapi import UploadFile

from config import settings


def validate_image_file(file: UploadFile) -> Optional[str]:
    """
    Validate uploaded image file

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

    # Check file size
    if file.size and file.size > settings.max_upload_size_bytes:
        return f"File too large. Maximum size: {settings.max_upload_size_mb}MB"

    return None


async def save_upload_file(upload_file: UploadFile, job_id: str) -> Path:
    """
    Save uploaded file to temporary directory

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
    file_extension = upload_file.filename.split(".")[-1] if upload_file.filename else "jpg"

    # Create file path
    file_path = job_directory / f"original.{file_extension}"

    # Save file
    content = await upload_file.read()
    with open(file_path, "wb") as buffer:
        buffer.write(content)

    return file_path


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