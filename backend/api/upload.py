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
from utils.file_utils import validate_image_file, save_upload_file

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