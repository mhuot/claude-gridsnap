"""
Image-related data models
"""

from enum import Enum
from typing import Optional, List

from pydantic import BaseModel, Field


class PaperSize(str, Enum):
    """Supported paper sizes for reference scaling"""

    A4 = "A4"
    LETTER = "LETTER"
    A3 = "A3"


class PaperDimensions(BaseModel):
    """Paper dimensions in millimeters"""

    width_mm: float
    height_mm: float


# Standard paper dimensions in mm
PAPER_DIMENSIONS = {
    PaperSize.A4: PaperDimensions(width_mm=210, height_mm=297),
    PaperSize.LETTER: PaperDimensions(width_mm=215.9, height_mm=279.4),
    PaperSize.A3: PaperDimensions(width_mm=297, height_mm=420),
}


class ImageUploadResponse(BaseModel):
    """Response model for image upload"""

    job_id: str = Field(..., description="Unique job identifier")
    status: str = Field(..., description="Upload status")
    message: str = Field(..., description="Status message")
    paper_size: Optional[PaperSize] = Field(
        None, description="Detected or specified paper size"
    )
    tool_name: str = Field("tool", description="Name for the tool")


class ProcessingStatus(str, Enum):
    """Processing job status"""

    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ProcessingResult(BaseModel):
    """Result of image processing"""

    job_id: str
    status: ProcessingStatus
    message: str
    stl_url: Optional[str] = None
    preview_url: Optional[str] = None
    error: Optional[str] = None
    debug_urls: Optional[List[str]] = None
    progress: Optional["Progress"] = None


class Progress(BaseModel):
    """Progress information for a processing job"""

    current: int
    total: int
    percent: int
    step: Optional[str] = None
