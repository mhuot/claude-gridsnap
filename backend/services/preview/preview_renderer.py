"""
2D preview renderer for Gridfinity bin and tool pocket.
Generates a PNG showing:
- Bin outline
- Tool pocket placement (offset contour)
- Finger notch positions (approximate)
"""

from typing import Tuple

import numpy as np
from PIL import Image, ImageDraw


def _mm_to_px_scale(bin_size_mm: Tuple[float, float], max_px: int = 800, padding_px: int = 24) -> Tuple[float, int, int]:
    """Compute scale (px/mm) to fit bin in canvas with padding."""
    width_mm, depth_mm = bin_size_mm
    usable = max_px - 2 * padding_px
    scale = min(usable / width_mm, usable / depth_mm) if max(width_mm, depth_mm) > 0 else 1.0
    canvas_w = int(width_mm * scale) + 2 * padding_px
    canvas_h = int(depth_mm * scale) + 2 * padding_px
    return scale, canvas_w, canvas_h


def _contour_mm_to_px(contour_mm: np.ndarray, scale: float, padding_px: int) -> np.ndarray:
    pts = contour_mm.reshape(-1, 2).astype(float)
    pts_px = pts * scale
    # Shift by padding; note image y-axis is downward, keep as-is
    pts_px[:, 0] += padding_px
    pts_px[:, 1] += padding_px
    return pts_px.astype(int)


def generate_preview_png(
    tool_outline_mm: np.ndarray,
    grid_dimensions: Tuple[int, int],
    grid_size_mm: float,
    offset_mm: float,
    wall_thickness_mm: float,
    add_finger_notches: bool,
    output_path: str,
) -> str:
    """
    Render a 2D preview PNG showing bin outline, tool pocket, and notch positions.
    """
    import math
    from services.stl_generator.gridfinity_bin import GridfinityBinGenerator

    gen = GridfinityBinGenerator()
    # Compute bin size in mm
    grid_x, grid_y = grid_dimensions
    width_mm = grid_x * grid_size_mm
    depth_mm = grid_y * grid_size_mm

    # Create offset contour for pocket preview
    offset_contour = gen._offset_contour(tool_outline_mm, offset_mm)

    # Scale to pixels
    padding_px = 24
    scale, canvas_w, canvas_h = _mm_to_px_scale((width_mm, depth_mm), max_px=800, padding_px=padding_px)

    # Create canvas (white background)
    img = Image.new("RGBA", (canvas_w, canvas_h), (255, 255, 255, 255))
    draw = ImageDraw.Draw(img)

    # Draw bin outline (black)
    bin_rect = [
        (padding_px, padding_px),
        (padding_px + int(width_mm * scale), padding_px + int(depth_mm * scale)),
    ]
    draw.rectangle(bin_rect, outline=(0, 0, 0, 255), width=3)

    # Draw tool pocket (blue)
    pocket_pts = _contour_mm_to_px(offset_contour, scale, padding_px)
    pocket_poly = [tuple(map(int, p)) for p in pocket_pts]
    if len(pocket_poly) >= 2:
        draw.line(pocket_poly + [pocket_poly[0]], fill=(0, 102, 204, 255), width=2)

    # Draw finger notches (gray semi-circles on front edge)
    if add_finger_notches:
        notch_radius_mm = 8.0
        notch_r_px = int(notch_radius_mm * scale)
        # Place 2 notches equally spaced on the front (bottom) edge
        y = padding_px + int(depth_mm * scale)
        thirds = [1 / 3.0, 2 / 3.0]
        for t in thirds:
            cx = padding_px + int(width_mm * scale * t)
            # Draw semi-circle inward
            bbox = [
                (cx - notch_r_px, y - 2 * notch_r_px),
                (cx + notch_r_px, y),
            ]
            draw.pieslice(bbox, start=0, end=180, fill=None, outline=(128, 128, 128, 255), width=2)

    # Save PNG
    img.save(output_path, format="PNG")
    return output_path

