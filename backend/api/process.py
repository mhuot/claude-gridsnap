"""
Processing endpoints for generating STL files
"""

import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from config import settings
from models.image import ProcessingResult, ProcessingStatus
from tasks import process_image

router = APIRouter()


class ProcessRequest(BaseModel):
    """Request model for processing"""

    job_id: str = Field(..., description="Job ID from upload")
    pocket_depth_mm: float = Field(10.0, description="Pocket depth in millimeters")
    offset_mm: float = Field(2.0, description="Offset from tool outline in mm")
    add_finger_notches: bool = Field(True, description="Add finger notches to bin")
    orientation: int = Field(0, description="Rotation in degrees (0, 90, 180, 270)")


@router.post("/start", response_model=ProcessingResult)
async def start_processing(request: ProcessRequest) -> ProcessingResult:
    """
    Start processing an uploaded image to generate STL

    Args:
        request: Processing configuration

    Returns:
        Processing status
    """
    # Validate job directory exists
    job_dir = Path(settings.temp_upload_dir) / request.job_id
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {request.job_id} not found")

    # Find uploaded image file
    image_files = list(job_dir.glob("original.*"))
    if not image_files:
        raise HTTPException(status_code=404, detail=f"No image found for job {request.job_id}")
    
    image_path = str(image_files[0])

    # Queue processing task with Celery
    task = process_image.delay(
        job_id=request.job_id,
        image_path=image_path,
        paper_size="A4",  # Default for now, will get from upload later
        tool_name="tool",  # Default for now
        pocket_depth_mm=request.pocket_depth_mm,
        offset_mm=request.offset_mm,
        add_finger_notches=request.add_finger_notches,
    )

    return ProcessingResult(
        job_id=request.job_id,
        status=ProcessingStatus.QUEUED,
        message="Processing queued",
    )


@router.get("/status/{job_id}", response_model=ProcessingResult)
async def get_processing_status(job_id: str) -> ProcessingResult:
    """
    Get processing status for a job

    Args:
        job_id: Job identifier

    Returns:
        Current processing status
    """
    from tasks import celery_app
    
    # Find task by job_id (we'll need to store task_id -> job_id mapping)
    # For now, we'll check if the job directory exists and has results
    job_dir = Path(settings.temp_upload_dir) / job_id
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    # Check for STL files (completed)
    stl_files = list(job_dir.glob("*.stl"))
    if stl_files:
        stl_filename = stl_files[0].name
        return ProcessingResult(
            job_id=job_id,
            status=ProcessingStatus.COMPLETED,
            message="Processing completed successfully",
            stl_url=f"/api/process/download/{job_id}",
            preview_url=None,  # TODO: Add preview generation
        )

    # Check for error files
    error_files = list(job_dir.glob("error.txt"))
    if error_files:
        with open(error_files[0], "r") as f:
            error_message = f.read()
        return ProcessingResult(
            job_id=job_id,
            status=ProcessingStatus.FAILED,
            message="Processing failed",
            error=error_message,
        )

    # Assume still processing
    return ProcessingResult(
        job_id=job_id,
        status=ProcessingStatus.PROCESSING,
        message="Processing in progress",
    )


@router.get("/download/{job_id}")
async def download_stl(job_id: str):
    """
    Download generated STL file

    Args:
        job_id: Job identifier

    Returns:
        STL file
    """
    # Find STL file for job
    job_dir = Path(settings.temp_upload_dir) / job_id
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    stl_files = list(job_dir.glob("*.stl"))
    if not stl_files:
        raise HTTPException(status_code=404, detail=f"No STL file found for job {job_id}")

    stl_file = stl_files[0]
    
    return FileResponse(
        path=str(stl_file),
        media_type="application/octet-stream",
        filename=stl_file.name,
    )