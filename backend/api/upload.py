"""
File upload endpoints for processing tool images
"""

import os
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from config import settings
from models.image import ImageUploadResponse, PaperSize
from utils.file_utils import (
    validate_image_file,
    save_upload_file,
    write_job_meta,
)
from datetime import datetime, timezone

router = APIRouter()


@router.post("/image", response_model=ImageUploadResponse)
async def upload_image(
    file: UploadFile = File(...),
    paper_size: Optional[str] = Form(None),
    tool_name: Optional[str] = Form("tool"),
) -> ImageUploadResponse:
    """
    Upload an image for processing

    Args:
        file: Image file containing tool on paper
        paper_size: Paper size (A4, Letter, or A3)
        tool_name: Name for the tool (used in filename)

    Returns:
        Upload response with job ID and status
    """
    # Validate file type and size
    validation_error = validate_image_file(file)
    if validation_error:
        raise HTTPException(status_code=400, detail=validation_error)

    # Validate paper size if provided
    if paper_size:
        try:
            paper_size_enum = PaperSize(paper_size.upper())
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid paper size. Must be one of: {', '.join([p.value for p in PaperSize])}",
            )
    else:
        paper_size_enum = None

    # Generate unique job ID
    job_id = str(uuid.uuid4())

    # Save uploaded file
    try:
        file_path = await save_upload_file(file, job_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save upload: {str(e)}")

    # Write job metadata
    try:
        file_size = file_path.stat().st_size if file_path.exists() else None
        write_job_meta(
            job_id,
            {
                "paper_size": paper_size_enum.value if paper_size_enum else None,
                "tool_name": tool_name,
                "original_filename": file.filename,
                "content_type": getattr(file, "content_type", None),
                "file_path": str(file_path),
                "file_size": file_size,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        )
    except Exception as e:
        # Do not fail the upload if metadata write fails; log via exception
        # Here we surface a 500 to client to be strict, but could be relaxed.
        raise HTTPException(status_code=500, detail=f"Failed to write job metadata: {str(e)}")

    # Create response
    response = ImageUploadResponse(
        job_id=job_id,
        status="uploaded",
        message="Image uploaded successfully",
        paper_size=paper_size_enum,
        tool_name=tool_name,
    )

    # Queue processing job with Celery (optional auto-processing)
    # For now, we'll require explicit processing request via /process/start
    
    return response
