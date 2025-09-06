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
        Detect paper boundaries in image using multiple approaches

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

        # Try multiple detection methods
        corners = None
        
        # Method 1: Color-based detection (for off-white paper)
        corners = self._detect_paper_by_color(image)
        
        # Method 2: Edge-based detection (fallback)
        if corners is None:
            corners = self._detect_paper_by_edges(image)
            
        # Method 3: Morphological detection (fallback)
        if corners is None:
            corners = self._detect_paper_by_morphology(image)

        if corners is None:
            return None, None

        # Apply perspective correction
        corrected_image = self._correct_perspective(image, corners)

        return corrected_image, corners

    def _detect_paper_by_color(self, image: np.ndarray) -> Optional[np.ndarray]:
        """Detect paper using color thresholding for off-white paper"""
        # Convert to HSV for better color detection
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        
        # Define range for off-white/cream colors
        # Lower bound: slightly yellow/beige
        lower_white = np.array([0, 0, 180])  # Low saturation, high value
        upper_white = np.array([30, 40, 255])  # Allow some yellow tint
        
        # Create mask for paper-like colors
        mask = cv2.inRange(hsv, lower_white, upper_white)
        
        # Clean up the mask
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        
        # Find contours in the mask
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        return self._find_paper_contour_from_list(contours, image.shape[:2])

    def _detect_paper_by_edges(self, image: np.ndarray) -> Optional[np.ndarray]:
        """Traditional edge-based detection with improved parameters"""
        gray_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Enhance contrast
        gray_image = cv2.equalizeHist(gray_image)
        
        # Apply stronger blur for better edge detection
        blurred_image = cv2.GaussianBlur(gray_image, (7, 7), 0)
        
        # Use adaptive thresholds for Canny
        median_intensity = np.median(blurred_image)
        lower_thresh = int(max(0, 0.5 * median_intensity))
        upper_thresh = int(min(255, 1.5 * median_intensity))
        
        edges = cv2.Canny(blurred_image, lower_thresh, upper_thresh)
        
        # Dilate edges to connect broken lines
        kernel = np.ones((3, 3), np.uint8)
        edges = cv2.dilate(edges, kernel, iterations=1)
        
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        return self._find_paper_contour_from_list(contours, image.shape[:2])

    def _detect_paper_by_morphology(self, image: np.ndarray) -> Optional[np.ndarray]:
        """Detect paper using morphological operations"""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply threshold to get binary image
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Morphological operations to find rectangular regions
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (20, 20))
        closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        return self._find_paper_contour_from_list(contours, image.shape[:2])

    def _find_paper_contour_from_list(self, contours, image_shape) -> Optional[np.ndarray]:
        """Find the best paper contour from a list of contours"""
        image_height, image_width = image_shape
        total_area = image_width * image_height
        
        best_contour = None
        best_score = 0
        
        for contour in contours:
            # Approximate the contour to a polygon
            perimeter = cv2.arcLength(contour, True)
            if perimeter == 0:
                continue
                
            # Try different epsilon values for approximation
            for epsilon_factor in [0.01, 0.02, 0.03]:
                approx_polygon = cv2.approxPolyDP(contour, epsilon_factor * perimeter, True)
                
                # Check if it's approximately rectangular (3-6 vertices)
                if 3 <= len(approx_polygon) <= 6:
                    area = cv2.contourArea(approx_polygon)
                    area_ratio = area / total_area
                    
                    # Check if area is reasonable for paper
                    if self.min_paper_area_ratio < area_ratio < self.max_paper_area_ratio:
                        # Calculate rectangularity score
                        rect = cv2.minAreaRect(contour)
                        rect_area = rect[1][0] * rect[1][1] if rect[1][0] > 0 and rect[1][1] > 0 else 1
                        rectangularity = area / rect_area if rect_area > 0 else 0
                        
                        # Calculate aspect ratio score (paper should be roughly rectangular)
                        if len(approx_polygon) >= 4:
                            # Force to 4 corners for rectangles
                            if len(approx_polygon) > 4:
                                hull = cv2.convexHull(approx_polygon)
                                if len(hull) >= 4:
                                    # Get the 4 corner points
                                    approx_polygon = self._get_corner_points(hull)
                            
                            if len(approx_polygon) == 4:
                                aspect_score = self._calculate_aspect_ratio_score(approx_polygon)
                                total_score = rectangularity * area_ratio * aspect_score
                                
                                if total_score > best_score:
                                    best_score = total_score
                                    best_contour = approx_polygon.reshape(4, 2)
                                    
                        break  # Found good approximation, no need to try other epsilon values
        
        return best_contour

    def _get_corner_points(self, hull) -> np.ndarray:
        """Extract 4 corner points from a convex hull"""
        if len(hull) <= 4:
            return hull
            
        # Find the 4 extreme points
        hull = hull.reshape(-1, 2)
        
        # Find corners by looking for points that are farthest from each other
        distances = []
        n = len(hull)
        
        for i in range(n):
            for j in range(i + 1, n):
                dist = np.linalg.norm(hull[i] - hull[j])
                distances.append((dist, i, j))
        
        # Sort by distance and take the longest diagonal
        distances.sort(reverse=True)
        
        # Take the first diagonal as starting points
        _, idx1, idx2 = distances[0]
        corner_indices = [idx1, idx2]
        
        # Find the other two corners
        remaining_points = [i for i in range(n) if i not in corner_indices]
        
        if len(remaining_points) >= 2:
            # Find points that are farthest from the existing diagonal
            max_dist1, max_dist2 = 0, 0
            best_idx1, best_idx2 = remaining_points[0], remaining_points[1] if len(remaining_points) > 1 else remaining_points[0]
            
            for idx in remaining_points:
                dist1 = np.linalg.norm(hull[idx] - hull[corner_indices[0]])
                dist2 = np.linalg.norm(hull[idx] - hull[corner_indices[1]])
                total_dist = dist1 + dist2
                
                if total_dist > max_dist1:
                    max_dist2 = max_dist1
                    best_idx2 = best_idx1
                    max_dist1 = total_dist
                    best_idx1 = idx
                elif total_dist > max_dist2:
                    max_dist2 = total_dist
                    best_idx2 = idx
            
            corner_indices.extend([best_idx1, best_idx2])
        
        # Return the 4 corner points
        corners = hull[corner_indices[:4]]
        return corners.reshape(-1, 1, 2)

    def _calculate_aspect_ratio_score(self, corners) -> float:
        """Calculate how close the shape is to a standard paper aspect ratio"""
        corners = corners.reshape(4, 2)
        
        # Calculate side lengths
        sides = []
        for i in range(4):
            j = (i + 1) % 4
            side_length = np.linalg.norm(corners[i] - corners[j])
            sides.append(side_length)
        
        sides.sort()
        
        if sides[3] == 0:  # Avoid division by zero
            return 0
            
        # Calculate aspect ratio
        aspect_ratio = sides[3] / sides[2] if sides[2] > 0 else 1
        
        # Standard paper ratios (A4: 1.414, Letter: 1.294)
        target_ratios = [1.414, 1.294, 1.0]  # A4, Letter, Square
        
        best_score = 0
        for target_ratio in target_ratios:
            # Score based on how close to target ratio
            ratio_diff = abs(aspect_ratio - target_ratio) / target_ratio
            score = max(0, 1 - ratio_diff)
            best_score = max(best_score, score)
        
        return best_score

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