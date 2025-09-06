"""
Paper detection and perspective correction
"""

from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from models.image import PaperSize, PAPER_DIMENSIONS


class PaperDetector:
    """Detects paper boundaries and corrects perspective"""

    def __init__(self):
        self.min_paper_area_ratio = 0.1  # Paper should be at least 10% of image
        self.max_paper_area_ratio = 0.9  # Paper shouldn't be more than 90% of image

    def detect_paper(
        self, image_path: str
    ) -> Tuple[Optional[np.ndarray], Optional[np.ndarray]]:
        """
        Detect paper boundaries in image

        Args:
            image_path: Path to input image

        Returns:
            Tuple of (corrected_image, corners) or (None, None) if detection fails
        """
        # Load image
        image = cv2.imread(str(image_path))
        if image is None:
            return None, None

        original_height, original_width = image.shape[:2]
        total_area = original_width * original_height

        # Convert to grayscale
        gray_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Apply Gaussian blur to reduce noise
        blurred_image = cv2.GaussianBlur(gray_image, (5, 5), 0)

        # Edge detection using Canny
        edges = cv2.Canny(blurred_image, 50, 150)

        # Find contours
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # Find the largest rectangular contour (likely the paper)
        paper_contour = None
        max_area = 0

        for contour in contours:
            # Approximate the contour to a polygon
            perimeter = cv2.arcLength(contour, True)
            approx_polygon = cv2.approxPolyDP(contour, 0.02 * perimeter, True)

            # Check if it's a quadrilateral
            if len(approx_polygon) == 4:
                area = cv2.contourArea(approx_polygon)

                # Check if area is reasonable for paper
                area_ratio = area / total_area
                if (
                    self.min_paper_area_ratio < area_ratio < self.max_paper_area_ratio
                    and area > max_area
                ):
                    paper_contour = approx_polygon
                    max_area = area

        if paper_contour is None:
            return None, None

        # Get corner points
        corners = paper_contour.reshape(4, 2)

        # Apply perspective correction
        corrected_image = self._correct_perspective(image, corners)

        return corrected_image, corners

    def _correct_perspective(
        self, image: np.ndarray, corners: np.ndarray
    ) -> np.ndarray:
        """
        Correct perspective distortion

        Args:
            image: Original image
            corners: Four corner points of paper

        Returns:
            Perspective-corrected image
        """
        # Order corners: top-left, top-right, bottom-right, bottom-left
        ordered_corners = self._order_corners(corners)

        # Calculate width and height of the corrected image
        width_top = np.linalg.norm(ordered_corners[1] - ordered_corners[0])
        width_bottom = np.linalg.norm(ordered_corners[2] - ordered_corners[3])
        max_width = int(max(width_top, width_bottom))

        height_left = np.linalg.norm(ordered_corners[3] - ordered_corners[0])
        height_right = np.linalg.norm(ordered_corners[2] - ordered_corners[1])
        max_height = int(max(height_left, height_right))

        # Define destination points for perspective transform
        destination_points = np.array(
            [[0, 0], [max_width, 0], [max_width, max_height], [0, max_height]],
            dtype=np.float32,
        )

        # Calculate perspective transform matrix
        transform_matrix = cv2.getPerspectiveTransform(
            ordered_corners.astype(np.float32), destination_points
        )

        # Apply perspective transform
        corrected_image = cv2.warpPerspective(
            image, transform_matrix, (max_width, max_height)
        )

        return corrected_image

    def _order_corners(self, corners: np.ndarray) -> np.ndarray:
        """
        Order corners as: top-left, top-right, bottom-right, bottom-left

        Args:
            corners: Unordered corner points

        Returns:
            Ordered corner points
        """
        ordered = np.zeros((4, 2), dtype=np.float32)

        # Sum and difference of coordinates
        sum_coords = corners.sum(axis=1)
        diff_coords = np.diff(corners, axis=1)

        # Top-left has smallest sum, bottom-right has largest sum
        ordered[0] = corners[np.argmin(sum_coords)]
        ordered[2] = corners[np.argmax(sum_coords)]

        # Top-right has smallest difference, bottom-left has largest difference
        ordered[1] = corners[np.argmin(diff_coords)]
        ordered[3] = corners[np.argmax(diff_coords)]

        return ordered

    def detect_paper_size(
        self, corrected_image: np.ndarray
    ) -> Optional[PaperSize]:
        """
        Detect paper size based on aspect ratio

        Args:
            corrected_image: Perspective-corrected image

        Returns:
            Detected paper size or None
        """
        height, width = corrected_image.shape[:2]
        aspect_ratio = width / height

        # Check both orientations
        for paper_size, dimensions in PAPER_DIMENSIONS.items():
            portrait_ratio = dimensions.width_mm / dimensions.height_mm
            landscape_ratio = dimensions.height_mm / dimensions.width_mm

            # Allow 5% tolerance for aspect ratio matching
            tolerance = 0.05
            if abs(aspect_ratio - portrait_ratio) < tolerance:
                return paper_size
            elif abs(aspect_ratio - landscape_ratio) < tolerance:
                return paper_size

        return None