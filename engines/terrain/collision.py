"""Terrain Collision — Heightmap-based collision generation and simplified collision meshes."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import trimesh

log = logging.getLogger("red_ai.terrain.collision")


@dataclass
class CollisionConfig:
    """Configuration for collision generation."""
    simplification: float = 0.1  # Target reduction ratio
    min_height: float = 0.0
    max_height: float = 100.0
    terrain_layer_threshold: float = 0.1  # Minimum height to consider as ground


class TerrainCollision:
    """Handles terrain collision generation and simplified physics meshes."""

    def __init__(self, core: Any):
        self.core = core

    def generate_collision_mesh(self, terrain_data: Any, config: CollisionConfig) -> Optional[Dict[str, Any]]:
        """Generate simplified collision mesh from heightmap."""
        heightmap = terrain_data.heightmap
        h, w = heightmap.shape

        # Build heightfield mesh
        world_size = np.array([100.0, 100.0])  # Default world size
        cell_size = world_size / np.array([w - 1, h - 1])

        # Create heightfield mesh
        vertices = []
        indices = []

        for y in range(h):
            for x in range(w):
                vx = x * cell_size[0] - world_size[0] / 2
                vy = heightmap[y, x]
                vz = y * cell_size[1] - world_size[1] / 2
                vertices.append([vx, vy, vz])

        # Quad indices
        for y in range(h - 1):
            for x in range(w - 1):
                a = y * w + x
                b = y * w + x + 1
                c = (y + 1) * w + x + 1
                d = (y + 1) * w + x

                indices.append([a, b, d])
                indices.append([d, c, a])

        vertices = np.array(vertices, dtype=np.float32)
        indices = np.array(indices, dtype=np.uint32)

        # Simplify mesh
        if config.simplification > 0 and len(indices) > 100:
            target_faces = max(1, int(len(indices) / 3 * (1 - config.simplification)))
            simplified = self._simplify_mesh(vertices, indices, target_faces)
            if simplified:
                vertices, indices = simplified

        # Create trimesh
        mesh = trimesh.Trimesh(vertices=vertices, faces=indices, process=False)

        # Ensure proper winding and normals
        mesh.invert() if mesh.face_normals is None else None
        mesh.compute_normals()

        return {
            "vertices": vertices,
            "indices": indices,
            "mesh": mesh,
            "bounding_box": mesh.bounds,
            "triangle_count": len(indices),
            "vertex_count": len(vertices),
        }

    def _simplify_mesh(self, vertices: np.ndarray, indices: np.ndarray,
                       target_faces: int) -> Optional[Tuple[np.ndarray, np.ndarray]]:
        """Simplify mesh using edge collapse."""
        try:
            import meshoptimizer as mo
        except ImportError:
            log.warning("meshoptimizer not available, using simple quadric collapse fallback")
            return self._simple_collapse(vertices, indices, target_faces)

        # Use meshoptimizer decimation
        new_indices = mo.optimize_vertex_index_buffer(indices, vertices)
        new_vertices, new_indices = mo.optimize_mesh(vertices, new_indices, target_faces)

        return new_vertices, new_indices

    def _simple_collapse(self, vertices: np.ndarray, indices: np.ndarray,
                         target_faces: int) -> Optional[Tuple[np.ndarray, np.ndarray]]:
        """Simple quadric error collapse fallback."""
        # Simple approach: decimate by removing low-importance vertices
        num_faces = len(indices) // 3
        target_vertices = max(1, int(len(vertices) * target_faces / num_faces) if num_faces > 0 else len(vertices))

        if target_vertices >= len(vertices):
            return vertices, indices

        # Select vertices to keep (roughly uniform sampling)
        keep_count = target_vertices
        indices_arr = indices.astype(np.int32)

        # Count vertex usage
        vertex_usage = np.zeros(len(vertices), dtype=np.int32)
        for tri in indices_arr:
            vertex_usage[tri[0]] += 1
            vertex_usage[tri[1]] += 1
            vertex_usage[tri[2]] += 1

        # Keep hottest vertices
        keep_indices = np.argsort(vertex_usage)[-keep_count:]
        keep_set = set(keep_indices)

        # Build new indices
        new_indices = []
        for tri in indices_arr:
            if tri[0] in keep_set and tri[1] in keep_set and tri[2] in keep_set:
                new_indices.append(tri)

        new_indices = np.array(new_indices, dtype=np.uint32)

        # Remove duplicate faces
        seen = set()
        unique_indices = []
        for tri in new_indices:
            key = tuple(sorted(tri))
            if key not in seen:
                seen.add(key)
                unique_indices.append(tri)

        return vertices[:keep_count], np.array(unique_indices, dtype=np.uint32)

    def get_terrain_height_at(self, terrain_data: Any, world_x: float, world_z: float) -> float:
        """Get terrain height at world coordinates."""
        heightmap = terrain_data.heightmap
        h, w = heightmap.shape

        # Convert world coords to heightmap coords
        # Assuming world_size 100x100 centered at 0,0
        cell_w = 100.0 / w
        cell_h = 100.0 / h

        x_idx = int((world_x + 50.0) / cell_w)
        z_idx = int((world_z + 50.0) / cell_h)

        # Clamp
        x_idx = max(0, min(w - 1, x_idx))
        z_idx = max(0, min(h - 1, z_idx))

        return float(heightmap[z_idx, x_idx])

    def check_collision_point(self, terrain_data: Any, point: np.ndarray) -> Dict[str, Any]:
        """Check if a point is in collision with terrain."""
        height = self.get_terrain_height_at(terrain_data, point[0], point[2])

        # If point is below terrain height, collision
        collision = point[1] <= height + 5.0  # 5 unit margin

        return {
            "collision": collision,
            "terrain_height": height,
            "point_height": point[1],
            "penetration": height - point[1] if collision else 0.0,
        }