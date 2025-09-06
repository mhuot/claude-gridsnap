"""
Gridfinity bin generation from tool outlines
"""

from typing import List, Optional, Tuple

import numpy as np
import trimesh
from stl import mesh

from config import settings


class GridfinityBinGenerator:
    """Generates Gridfinity-compatible bins from tool outlines"""

    def __init__(self):
        self.grid_size_mm = 42.0  # Standard Gridfinity grid size
        self.unit_height_mm = settings.gridfinity_unit_height_mm
        self.wall_thickness_mm = settings.default_bin_wall_thickness_mm
        self.base_thickness_mm = settings.default_bin_base_thickness_mm
        self.corner_radius_mm = 3.8  # Standard Gridfinity corner radius
        self.magnet_hole_diameter_mm = 6.5  # For 6mm magnets
        self.magnet_hole_depth_mm = 2.4

    def generate_bin(
        self,
        tool_outline_mm: np.ndarray,
        pocket_depth_mm: float,
        offset_mm: float = 2.0,
        add_finger_notches: bool = True,
    ) -> mesh.Mesh:
        """
        Generate a Gridfinity bin STL from tool outline

        Args:
            tool_outline_mm: Tool outline in millimeters
            pocket_depth_mm: Depth of the tool pocket
            offset_mm: Offset from tool outline
            add_finger_notches: Whether to add finger notches

        Returns:
            Generated mesh object
        """
        # Calculate grid dimensions
        grid_dimensions = self._calculate_grid_dimensions(tool_outline_mm, offset_mm)

        # Create base bin
        bin_mesh = self._create_base_bin(grid_dimensions)

        # Create tool pocket
        pocket_mesh = self._create_tool_pocket(
            tool_outline_mm, pocket_depth_mm, offset_mm
        )

        # Subtract pocket from bin
        final_mesh = self._boolean_difference(bin_mesh, pocket_mesh)

        # Add finger notches if requested
        if add_finger_notches:
            final_mesh = self._add_finger_notches(final_mesh, grid_dimensions)

        return final_mesh

    def _calculate_grid_dimensions(
        self, tool_outline_mm: np.ndarray, offset_mm: float
    ) -> Tuple[int, int]:
        """
        Calculate required grid dimensions for tool

        Args:
            tool_outline_mm: Tool outline in millimeters
            offset_mm: Offset from tool outline

        Returns:
            Tuple of (grid_x, grid_y) dimensions
        """
        # Get bounding box of tool outline
        min_x = np.min(tool_outline_mm[:, :, 0])
        max_x = np.max(tool_outline_mm[:, :, 0])
        min_y = np.min(tool_outline_mm[:, :, 1])
        max_y = np.max(tool_outline_mm[:, :, 1])

        # Add offset and wall thickness
        total_offset = offset_mm + self.wall_thickness_mm * 2
        width_mm = (max_x - min_x) + total_offset
        height_mm = (max_y - min_y) + total_offset

        # Calculate grid units needed
        grid_x = int(np.ceil(width_mm / self.grid_size_mm))
        grid_y = int(np.ceil(height_mm / self.grid_size_mm))

        return grid_x, grid_y

    def _create_base_bin(self, grid_dimensions: Tuple[int, int]) -> trimesh.Trimesh:
        """
        Create base Gridfinity bin

        Args:
            grid_dimensions: Grid dimensions (x, y)

        Returns:
            Base bin mesh
        """
        grid_x, grid_y = grid_dimensions
        width = grid_x * self.grid_size_mm
        depth = grid_y * self.grid_size_mm
        height = self.unit_height_mm

        # Create basic box with rounded corners
        bin_box = trimesh.creation.box(extents=[width, depth, height])

        # TODO: Add Gridfinity base features (stackable base pattern)
        # This would include the characteristic base grid pattern

        return bin_box

    def _create_tool_pocket(
        self,
        tool_outline_mm: np.ndarray,
        pocket_depth_mm: float,
        offset_mm: float,
    ) -> trimesh.Trimesh:
        """
        Create tool pocket mesh

        Args:
            tool_outline_mm: Tool outline in millimeters
            pocket_depth_mm: Depth of pocket
            offset_mm: Offset from tool outline

        Returns:
            Pocket mesh
        """
        # Offset the outline
        offset_outline = self._offset_contour(tool_outline_mm, offset_mm)

        # Convert 2D outline to 3D by extruding
        # Create vertices for top and bottom
        num_points = len(offset_outline)
        vertices_2d = offset_outline.reshape(-1, 2)

        # Create 3D vertices
        top_vertices = np.column_stack(
            [vertices_2d, np.full(num_points, pocket_depth_mm)]
        )
        bottom_vertices = np.column_stack([vertices_2d, np.zeros(num_points)])

        vertices = np.vstack([top_vertices, bottom_vertices])

        # Create faces (simplified - actual implementation would triangulate properly)
        faces = []
        for i in range(num_points):
            next_i = (i + 1) % num_points
            # Side faces
            faces.append([i, next_i, next_i + num_points])
            faces.append([i, next_i + num_points, i + num_points])

        pocket_mesh = trimesh.Trimesh(vertices=vertices, faces=faces)
        return pocket_mesh

    def _offset_contour(
        self, contour: np.ndarray, offset: float
    ) -> np.ndarray:
        """
        Offset contour outward by specified amount

        Args:
            contour: Original contour
            offset: Offset distance in mm

        Returns:
            Offset contour
        """
        # Simplified offset - actual implementation would use proper offsetting algorithm
        # like Clipper library or cv2.dilate for proper offset
        center = np.mean(contour, axis=0)
        offset_contour = contour.copy()

        for i in range(len(contour)):
            point = contour[i, 0]
            direction = point - center[0]
            direction_normalized = direction / np.linalg.norm(direction)
            offset_contour[i, 0] = point + direction_normalized * offset

        return offset_contour

    def _boolean_difference(
        self, base_mesh: trimesh.Trimesh, pocket_mesh: trimesh.Trimesh
    ) -> mesh.Mesh:
        """
        Subtract pocket from base mesh

        Args:
            base_mesh: Base bin mesh
            pocket_mesh: Pocket to subtract

        Returns:
            Result mesh
        """
        # Use trimesh boolean operations with preferred engine
        # This typically requires optional backends like manifold3d or OpenSCAD.
        try:
            engine = settings.mesh_boolean_engine
        except Exception:
            engine = None

        result = None
        # Try preferred engine first
        if engine:
            try:
                result = trimesh.boolean.difference([base_mesh, pocket_mesh], engine=engine)
            except Exception:
                result = None
        # Fallback: try trimesh default method
        if result is None:
            try:
                result = trimesh.boolean.difference([base_mesh, pocket_mesh])
            except Exception as e:
                raise RuntimeError(
                    "3D boolean difference failed. Install and configure a boolean engine (e.g., 'manifold3d') or OpenSCAD."
                ) from e

        # Convert to numpy-stl mesh format
        vertices = result.vertices
        faces = result.faces

        # Create numpy-stl mesh
        stl_mesh = mesh.Mesh(np.zeros(faces.shape[0], dtype=mesh.Mesh.dtype))
        for i, face in enumerate(faces):
            for j in range(3):
                stl_mesh.vectors[i][j] = vertices[face[j], :]

        return stl_mesh

    def _add_finger_notches(
        self, bin_mesh: mesh.Mesh, grid_dimensions: Tuple[int, int]
    ) -> mesh.Mesh:
        """
        Add finger notches to bin edges

        Args:
            bin_mesh: Bin mesh
            grid_dimensions: Grid dimensions

        Returns:
            Mesh with finger notches
        """
        # TODO: Implement finger notch generation
        # This would add semicircular cutouts on the edges for easy tool removal
        return bin_mesh

    def calculate_height_units(self, depth_mm: float) -> int:
        """
        Calculate Gridfinity height units from depth

        Args:
            depth_mm: Depth in millimeters

        Returns:
            Number of height units
        """
        total_height = depth_mm + self.base_thickness_mm
        units = int(np.ceil(total_height / self.unit_height_mm))
        return max(1, units)  # Minimum 1 unit

    def generate_filename(
        self,
        grid_x: int,
        grid_y: int,
        height_units: int,
        tool_name: str,
    ) -> str:
        """
        Generate standard filename for STL

        Args:
            grid_x: Grid X dimension
            grid_y: Grid Y dimension
            height_units: Height in Gridfinity units
            tool_name: Name of the tool

        Returns:
            Formatted filename
        """
        # Clean tool name for filename
        clean_tool_name = "".join(
            c if c.isalnum() or c in "-_" else "_" for c in tool_name
        ).lower()

        return f"bin_{grid_x}x{grid_y}_h{height_units}_{clean_tool_name}.stl"
