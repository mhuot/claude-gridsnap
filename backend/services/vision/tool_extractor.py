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

        # Strategy 1: Adaptive threshold (INV)
        binary_adapt = cv2.adaptiveThreshold(
            gray_image, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
        )
        tool = self._select_contour(binary_adapt, corrected_image.shape[:2])
        if tool is not None:
            return tool

        # Strategy 2: Otsu (INV)
        _, binary_otsu_inv = cv2.threshold(
            gray_image, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
        )
        tool = self._select_contour(binary_otsu_inv, corrected_image.shape[:2])
        if tool is not None:
            return tool

        # Strategy 3: Otsu (normal)
        _, binary_otsu = cv2.threshold(
            gray_image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )
        tool = self._select_contour(binary_otsu, corrected_image.shape[:2])
        if tool is not None:
            return tool

        # Strategy 4: Edges + dilation
        edges = cv2.Canny(gray_image, 80, 160)
        kernel = np.ones((3, 3), np.uint8)
        edges = cv2.dilate(edges, kernel, iterations=1)
        tool = self._select_contour(edges, corrected_image.shape[:2])
        if tool is not None:
            return tool

        # Final fallback: relax area thresholds aggressively and pick largest
        contours, _ = cv2.findContours(binary_adapt, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            biggest = max(contours, key=cv2.contourArea)
            return biggest if biggest is not None and len(biggest) >= 3 else None

        return None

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

    def _select_contour(self, binary_image: np.ndarray, image_shape: Tuple[int, int]) -> Optional[np.ndarray]:
        """
        Run morphology cleanup, find contours, and select tool contour.
        """
        kernel = np.ones((3, 3), np.uint8)
        cleaned = cv2.morphologyEx(binary_image, cv2.MORPH_CLOSE, kernel)
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel)
        contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        tool = self._find_tool_contour(contours, image_shape)
        if tool is None and contours:
            # Loosen constraints slightly: accept the largest contour if within 0.1%-90%
            image_area = image_shape[0] * image_shape[1]
            biggest = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(biggest)
            ratio = area / image_area if image_area > 0 else 0
            if 0.001 < ratio < 0.9:
                return biggest
        return tool

    def generate_debug_images(self, corrected_image: np.ndarray) -> dict:
        """
        Produce several intermediate views useful for debugging extraction failures.
        Returns a dict of name -> grayscale/binary numpy arrays.
        """
        gray = cv2.cvtColor(corrected_image, cv2.COLOR_BGR2GRAY)
        out = {"gray": gray}
        out["adaptive_inv"] = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
        )
        _, out["otsu_inv"] = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        _, out["otsu"] = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        out["canny"] = cv2.Canny(gray, 80, 160)
        return out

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
