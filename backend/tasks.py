"""
Celery tasks for background processing
"""

from celery import Celery
from celery import Task
from typing import Dict, Any
import os
import logging

from config import settings
from services.vision.paper_detector import PaperDetector
from services.vision.tool_extractor import ToolExtractor
from services.stl_generator.gridfinity_bin import GridfinityBinGenerator
from models.image import PaperSize, PAPER_DIMENSIONS
from services.preview.preview_renderer import generate_preview_png

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Celery
celery_app = Celery(
    "gridsnap",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30,  # 30 seconds max per task
    task_soft_time_limit=25,  # Soft limit at 25 seconds
)


@celery_app.task(bind=True, name="process_image")
def process_image(
    self: Task,
    job_id: str,
    image_path: str,
    paper_size: str,
    tool_name: str,
    pocket_depth_mm: float,
    offset_mm: float,
    add_finger_notches: bool,
) -> Dict[str, Any]:
    """
    Process uploaded image to generate STL file

    Args:
        job_id: Unique job identifier
        image_path: Path to uploaded image
        paper_size: Paper size (A4, Letter, or A3)
        tool_name: Name for the tool
        pocket_depth_mm: Depth of tool pocket
        offset_mm: Offset from tool outline
        add_finger_notches: Whether to add finger notches

    Returns:
        Processing result dictionary
    """
    try:
        logger.info(f"Starting processing for job {job_id}")
        
        # Update task state
        self.update_state(
            state="PROGRESS",
            meta={"current": 1, "total": 5, "status": "Detecting paper"}
        )

        # Initialize processors
        paper_detector = PaperDetector()
        tool_extractor = ToolExtractor()
        bin_generator = GridfinityBinGenerator()

        # Step 1: Detect paper and correct perspective
        corrected_image, corners = paper_detector.detect_paper(image_path)
        if corrected_image is None:
            raise ValueError("Failed to detect paper in image")

        self.update_state(
            state="PROGRESS",
            meta={"current": 2, "total": 5, "status": "Extracting tool outline"}
        )

        # Step 2: Extract tool outline
        tool_contour = tool_extractor.extract_tool_outline(corrected_image)
        if tool_contour is None:
            # Dump debug images to job dir to aid diagnosis
            try:
                debug = tool_extractor.generate_debug_images(corrected_image)
                dbg_dir = os.path.join(settings.temp_upload_dir, job_id)
                os.makedirs(dbg_dir, exist_ok=True)
                import cv2

                for name, arr in debug.items():
                    cv2.imwrite(os.path.join(dbg_dir, f"debug_{name}.png"), arr)
            except Exception as dbg_err:
                logger.warning(f"Failed to write debug images for job {job_id}: {dbg_err}")
            raise ValueError("Failed to extract tool outline")

        self.update_state(
            state="PROGRESS",
            meta={"current": 3, "total": 5, "status": "Scaling to real dimensions"}
        )

        # Step 3: Scale contour to millimeters
        paper_size_enum = PaperSize(paper_size.upper())
        paper_dims = PAPER_DIMENSIONS[paper_size_enum]
        
        scaled_contour = tool_extractor.scale_contour_to_mm(
            tool_contour,
            corrected_image.shape[:2],
            paper_dims.width_mm,
            paper_dims.height_mm,
        )

        self.update_state(
            state="PROGRESS",
            meta={"current": 4, "total": 5, "status": "Generating STL"}
        )

        # Step 4: Generate STL
        stl_mesh = bin_generator.generate_bin(
            scaled_contour,
            pocket_depth_mm,
            offset_mm,
            add_finger_notches,
        )

        # Persist scaled contour for preview generation/debugging
        try:
            import json
            contour_serializable = scaled_contour.reshape(-1, 2).tolist()
        except Exception:
            contour_serializable = None

        # Step 5: Save STL file and preview
        grid_dims = bin_generator._calculate_grid_dimensions(scaled_contour, offset_mm)
        height_units = bin_generator.calculate_height_units(pocket_depth_mm)
        
        stl_filename = bin_generator.generate_filename(
            grid_dims[0], grid_dims[1], height_units, tool_name
        )
        
        output_dir = os.path.join(settings.temp_upload_dir, job_id)
        os.makedirs(output_dir, exist_ok=True)
        stl_path = os.path.join(output_dir, stl_filename)
        
        stl_mesh.save(stl_path)

        # Save scaled contour JSON
        if contour_serializable is not None:
            try:
                with open(os.path.join(output_dir, "scaled_contour_mm.json"), "w", encoding="utf-8") as f:
                    json.dump({"points": contour_serializable}, f)
            except Exception:
                pass

        # Generate preview PNG
        # TODO: Provide a lightweight API endpoint to regenerate preview
        # from saved scaled_contour_mm.json without re-running full processing.
        # Example: POST /api/process/preview/{job_id}/refresh
        try:
            preview_path = os.path.join(output_dir, "preview.png")
            generate_preview_png(
                tool_outline_mm=scaled_contour,
                grid_dimensions=grid_dims,
                grid_size_mm=bin_generator.grid_size_mm,
                offset_mm=offset_mm,
                wall_thickness_mm=bin_generator.wall_thickness_mm,
                add_finger_notches=add_finger_notches,
                output_path=preview_path,
            )
        except Exception as e:
            logger.warning(f"Failed to generate preview for job {job_id}: {e}")

        self.update_state(
            state="PROGRESS",
            meta={"current": 5, "total": 5, "status": "Complete"}
        )

        logger.info(f"Successfully completed processing for job {job_id}")

        return {
            "status": "success",
            "job_id": job_id,
            "stl_path": stl_path,
            "stl_filename": stl_filename,
            "grid_dimensions": f"{grid_dims[0]}x{grid_dims[1]}",
            "height_units": height_units,
            "preview_path": os.path.join(output_dir, "preview.png"),
        }

    except Exception as e:
        logger.error(f"Error processing job {job_id}: {str(e)}")
        
        # Write error to file for status endpoint
        try:
            output_dir = os.path.join(settings.temp_upload_dir, job_id)
            os.makedirs(output_dir, exist_ok=True)
            error_file = os.path.join(output_dir, "error.txt")
            with open(error_file, "w") as f:
                f.write(str(e))
        except Exception as write_error:
            logger.error(f"Failed to write error file for job {job_id}: {str(write_error)}")
        
        return {
            "status": "failed",
            "job_id": job_id,
            "error": str(e),
        }


@celery_app.task(name="cleanup_job")
def cleanup_job(job_id: str) -> Dict[str, str]:
    """
    Clean up temporary files for a job

    Args:
        job_id: Job identifier

    Returns:
        Cleanup status
    """
    try:
        from utils.file_utils import cleanup_job_files
        
        cleanup_job_files(job_id)
        logger.info(f"Cleaned up files for job {job_id}")
        
        return {"status": "success", "job_id": job_id}
    except Exception as e:
        logger.error(f"Error cleaning up job {job_id}: {str(e)}")
        return {"status": "failed", "job_id": job_id, "error": str(e)}
