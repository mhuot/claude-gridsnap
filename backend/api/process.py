"""
Processing endpoints for generating STL files
"""

import os
from pathlib import Path
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from config import settings
from models.image import ProcessingResult, ProcessingStatus, Progress
from tasks import process_image
from utils.file_utils import read_job_meta, write_job_meta
from utils.job_tracking import set_job_task, get_task_id

router = APIRouter()


class ProcessRequest(BaseModel):
    """Request model for processing"""

    job_id: UUID = Field(..., description="Job ID from upload (UUID)")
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
    job_id_str = str(request.job_id)
    job_dir = Path(settings.temp_upload_dir) / job_id_str
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {job_id_str} not found")

    # Find uploaded image file
    image_files = list(job_dir.glob("original.*"))
    if not image_files:
        raise HTTPException(status_code=404, detail=f"No image found for job {request.job_id}")
    
    image_path = str(image_files[0])

    # Load job metadata (paper_size, tool_name)
    meta = read_job_meta(job_id_str) or {}
    paper_size = meta.get("paper_size") or "A4"
    tool_name = meta.get("tool_name") or "tool"

    # Queue processing task with Celery
    task = process_image.delay(
        job_id=job_id_str,
        image_path=image_path,
        paper_size=str(paper_size),
        tool_name=str(tool_name),
        pocket_depth_mm=request.pocket_depth_mm,
        offset_mm=request.offset_mm,
        add_finger_notches=request.add_finger_notches,
    )

    # Store job -> task mapping with a generous TTL
    try:
        ttl = max(2 * settings.processing_timeout_seconds, 300)
        set_job_task(job_id_str, task.id, ttl_seconds=ttl)
        # Augment meta with task_id for convenience
        current_meta = read_job_meta(job_id_str) or {}
        current_meta["task_id"] = task.id
        write_job_meta(job_id_str, current_meta)
    except Exception:
        # Non-fatal: mapping/meta write failure shouldn't block queuing
        pass

    return ProcessingResult(
        job_id=job_id_str,
        status=ProcessingStatus.QUEUED,
        message="Processing queued",
    )


@router.get("/status/{job_id}", response_model=ProcessingResult)
async def get_processing_status(job_id: UUID) -> ProcessingResult:
    """
    Get processing status for a job

    Args:
        job_id: Job identifier

    Returns:
        Current processing status
    """
    from tasks import celery_app

    # Look up Celery task for this job (if known)
    task_id = None
    try:
        task_id = get_task_id(job_id_str)
    except Exception:
        task_id = None

    if task_id:
        result = celery_app.AsyncResult(task_id)
        state = result.state
        info = result.info or {}

        # Map Celery states to our ProcessingStatus
        if state in ("PENDING",):
            return ProcessingResult(
                job_id=job_id_str,
                status=ProcessingStatus.QUEUED,
                message="Queued",
            )
        if state in ("STARTED", "PROGRESS"):
            message = info.get("status") if isinstance(info, dict) else str(info)
            # Build progress if meta present
            progress_obj = None
            if isinstance(info, dict) and "current" in info and "total" in info:
                cur = int(info.get("current") or 0)
                tot = int(info.get("total") or 0)
                pct = int(cur * 100 / tot) if tot > 0 else 0
                progress_obj = Progress(current=cur, total=tot, percent=pct, step=message)
            # Debug URLs if available and debug enabled
            debug_urls = _collect_debug_urls(job_id_str) if settings.debug else None
            return ProcessingResult(
                job_id=job_id_str,
                status=ProcessingStatus.PROCESSING,
                message=message or "Processing",
                progress=progress_obj,
                debug_urls=debug_urls,
            )
        if state in ("FAILURE",):
            error_msg = (
                info.get("exc_message") if isinstance(info, dict) else str(info)
            )
            debug_urls = _collect_debug_urls(job_id_str) if settings.debug else None
            return ProcessingResult(
                job_id=job_id_str,
                status=ProcessingStatus.FAILED,
                message="Processing failed",
                error=error_msg,
                debug_urls=debug_urls,
            )
        if state in ("SUCCESS",):
            # Fall through to file-based check below to form stl_url
            pass

    # Fallback/file-based completion detection
    job_id_str = str(job_id)
    job_dir = Path(settings.temp_upload_dir) / job_id_str
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {job_id_str} not found")

    # Check for STL files (completed)
    stl_files = list(job_dir.glob("*.stl"))
    if stl_files:
        stl_filename = stl_files[0].name
        # Optional preview
        preview_file = job_dir / "preview.png"
        debug_urls = _collect_debug_urls(job_id_str) if settings.debug else None
        return ProcessingResult(
            job_id=job_id_str,
            status=ProcessingStatus.COMPLETED,
            message="Processing completed successfully",
            stl_url=f"/api/process/download/{job_id_str}",
            preview_url=f"/api/process/preview/{job_id_str}" if preview_file.exists() else None,
            debug_urls=debug_urls,
        )

    # Check for error files
    error_files = list(job_dir.glob("error.txt"))
    if error_files:
        with open(error_files[0], "r") as f:
            error_message = f.read()
        return ProcessingResult(
            job_id=job_id_str,
            status=ProcessingStatus.FAILED,
            message="Processing failed",
            error=error_message,
        )

    # Assume still processing
    debug_urls = _collect_debug_urls(job_id_str) if settings.debug else None
    return ProcessingResult(
        job_id=job_id_str,
        status=ProcessingStatus.PROCESSING,
        message="Processing in progress",
        debug_urls=debug_urls,
    )


@router.get("/download/{job_id}")
async def download_stl(job_id: UUID):
    """
    Download generated STL file

    Args:
        job_id: Job identifier

    Returns:
        STL file
    """
    # Find STL file for job
    job_id_str = str(job_id)
    job_dir = Path(settings.temp_upload_dir) / job_id_str
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {job_id_str} not found")

    stl_files = list(job_dir.glob("*.stl"))
    if not stl_files:
        raise HTTPException(status_code=404, detail=f"No STL file found for job {job_id_str}")

    stl_file = stl_files[0]
    
    return FileResponse(
        path=str(stl_file),
        media_type="application/octet-stream",
        filename=stl_file.name,
    )


@router.get("/preview/{job_id}")
async def get_preview(job_id: UUID):
    """
    Download or view generated preview PNG

    Args:
        job_id: Job identifier

    Returns:
        PNG file
    """
    job_id_str = str(job_id)
    job_dir = Path(settings.temp_upload_dir) / job_id_str
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {job_id_str} not found")

    preview_file = job_dir / "preview.png"
    if not preview_file.exists():
        raise HTTPException(status_code=404, detail=f"No preview available for job {job_id_str}")

    return FileResponse(
        path=str(preview_file),
        media_type="image/png",
        filename=preview_file.name,
    )


@router.get("/debug/{job_id}/{name}")
async def get_debug_image(job_id: UUID, name: str):
    """
    Serve debug images when available (debug mode only).
    Allowed names: debug_gray.png, debug_adaptive_inv.png, debug_otsu_inv.png, debug_otsu.png, debug_canny.png
    """
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Debug assets not available")

    allowed = {
        "debug_gray.png",
        "debug_adaptive_inv.png",
        "debug_otsu_inv.png",
        "debug_otsu.png",
        "debug_canny.png",
    }
    if name not in allowed:
        raise HTTPException(status_code=404, detail="Debug image not found")

    job_id_str = str(job_id)
    job_dir = Path(settings.temp_upload_dir) / job_id_str
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {job_id_str} not found")

    file_path = job_dir / name
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"Debug image not found for job {job_id_str}")

    return FileResponse(path=str(file_path), media_type="image/png", filename=name)


def _collect_debug_urls(job_id_str: str):
    job_dir = Path(settings.temp_upload_dir) / job_id_str
    names = [
        "debug_gray.png",
        "debug_adaptive_inv.png",
        "debug_otsu_inv.png",
        "debug_otsu.png",
        "debug_canny.png",
    ]
    urls = []
    for n in names:
        if (job_dir / n).exists():
            urls.append(f"/api/process/debug/{job_id_str}/{n}")
    return urls or None
