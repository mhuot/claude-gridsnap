"""
Tool outline extraction from corrected paper images
"""

from typing import List, Optional, Tuple

import cv2
import numpy as np


class ToolExtractor:
    """Extracts tool outlines from paper background"""

    def __init__(self):
        self.min_tool_area_ratio = 0.01  # Tool should be at least 1% of image
        self.max_tool_area_ratio = 0.7  # Tool shouldn't be more than 70% of image

    def extract_tool_outline(
        self, corrected_image: np.ndarray
    ) -> Optional[np.ndarray]:
        """
        Extract tool outline from corrected paper image

        Args:
            corrected_image: Perspective-corrected image with tool on paper

        Returns:
            Tool contour points or None if extraction fails
        """
        # Convert to grayscale
        gray_image = cv2.cvtColor(corrected_image, cv2.COLOR_BGR2GRAY)

        # Apply adaptive thresholding to handle varying lighting
        binary_image = cv2.adaptiveThreshold(
            gray_image,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            11,
            2,
        )

        # Morphological operations to clean up the image
        kernel = np.ones((3, 3), np.uint8)
        cleaned_image = cv2.morphologyEx(binary_image, cv2.MORPH_CLOSE, kernel)
        cleaned_image = cv2.morphologyEx(cleaned_image, cv2.MORPH_OPEN, kernel)

        # Find contours
        contours, _ = cv2.findContours(
            cleaned_image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        # Filter contours to find tool
        tool_contour = self._find_tool_contour(
            contours, corrected_image.shape[:2]
        )

        return tool_contour

    def _find_tool_contour(
        self, contours: List[np.ndarray], image_shape: Tuple[int, int]
    ) -> Optional[np.ndarray]:
        """
        Find the contour most likely to be the tool

        Args:
            contours: List of contours
            image_shape: Shape of the image (height, width)

        Returns:
            Tool contour or None
        """
        image_area = image_shape[0] * image_shape[1]
        valid_contours = []

        for contour in contours:
            area = cv2.contourArea(contour)
            area_ratio = area / image_area

            # Check if contour area is reasonable for a tool
            if self.min_tool_area_ratio < area_ratio < self.max_tool_area_ratio:
                # Calculate contour properties
                perimeter = cv2.arcLength(contour, True)
                if perimeter > 0:
                    circularity = 4 * np.pi * area / (perimeter * perimeter)
                    valid_contours.append((contour, area, circularity))

        if not valid_contours:
            return None

        # Return the largest valid contour
        valid_contours.sort(key=lambda x: x[1], reverse=True)
        return valid_contours[0][0]

    def simplify_outline(
        self, contour: np.ndarray, epsilon_factor: float = 0.01
    ) -> np.ndarray:
        """
        Simplify contour using Douglas-Peucker algorithm

        Args:
            contour: Original contour points
            epsilon_factor: Simplification factor (0.01 = 1% of perimeter)

        Returns:
            Simplified contour
        """
        perimeter = cv2.arcLength(contour, True)
        epsilon = epsilon_factor * perimeter
        simplified_contour = cv2.approxPolyDP(contour, epsilon, True)
        return simplified_contour

    def get_bounding_box(self, contour: np.ndarray) -> Tuple[int, int, int, int]:
        """
        Get bounding box for contour

        Args:
            contour: Contour points

        Returns:
            Tuple of (x, y, width, height)
        """
        return cv2.boundingRect(contour)

    def scale_contour_to_mm(
        self,
        contour: np.ndarray,
        image_shape: Tuple[int, int],
        paper_width_mm: float,
        paper_height_mm: float,
    ) -> np.ndarray:
        """
        Scale contour from pixels to millimeters

        Args:
            contour: Contour in pixel coordinates
            image_shape: Image dimensions (height, width)
            paper_width_mm: Paper width in millimeters
            paper_height_mm: Paper height in millimeters

        Returns:
            Contour scaled to millimeters
        """
        image_height, image_width = image_shape

        # Calculate scale factors
        scale_x = paper_width_mm / image_width
        scale_y = paper_height_mm / image_height

        # Scale contour
        scaled_contour = contour.copy().astype(np.float32)
        scaled_contour[:, :, 0] *= scale_x
        scaled_contour[:, :, 1] *= scale_y

        return scaled_contour