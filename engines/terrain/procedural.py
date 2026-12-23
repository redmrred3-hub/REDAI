"""Procedural Terrain — Advanced procedural generation (erosion, biomes, caves)."""
from __future__ import annotations

import logging
import numpy as np
from typing import Any, Dict, List, Optional

log = logging.getLogger("red_ai.terrain.procedural")


class ProceduralTerrain:
    """Procedural terrain generation algorithms."""

    @staticmethod
    def generate_heightmap(size: Tuple[int, int] = (512, 512),
                          seed: int = 42,
                          octaves: int = 6,
                          persistence: float = 0.5,
                          lacunarity: float = 2.0,
                          scale: float = 1.0) -> np.ndarray:
        """Generate heightmap using midpoint displacement / Perlin noise."""
        np.random.seed(seed)

        h, w = size
        heightmap = np.zeros((h, w), dtype=np.float32)

        # Generate multi-octave noise
        for octave in range(octaves):
            freq = 2.0 ** octave
            amp = persistence ** octave

            # Generate random grid
            grid_h = h // freq + 1
            grid_w = w // freq + 1
            grid = np.random.randn(grid_h, grid_w)
            grid -= grid.mean()

            # Upsample to full resolution (bilinear interpolation)
            from scipy.ndimage import zoom
            upsampled = zoom(grid, freq, order=1)[:h, :w]

            heightmap += upsampled * amp * scale

        # Normalize
        if heightmap.std() > 0:
            heightmap = (heightmap - heightmap.min()) / (heightmap.max() - heightmap.min())

        # Scale to desired range
        heightmap = heightmap * 100.0  # 0-100m range

        return heightmap

    @staticmethod
    def apply_erosion(heightmap: np.ndarray, iterations: int = 50000,
                      strength: float = 0.3) -> np.ndarray:
        """Apply simple water erosion simulation."""
        result = heightmap.copy()
        h, w = heightmap.shape

        for _ in range(iterations):
            # Random pixel
            x = np.random.randint(1, w - 1)
            y = np.random.randint(1, h - 1)

            current = heightmap[y, x]
            neighbors = [
                heightmap[y - 1, x],  # north
                heightmap[y + 1, x],  # south
                heightmap[y, x - 1],  # west
                heightmap[y, x + 1],  # east
            ]

            # Average neighbor height
            neighbor_avg = np.mean(neighbors)

            # Erode: lower pixel if it's higher than neighbors
            if current > neighbor_avg:
                current -= (current - neighbor_avg) * strength
                result[y, x] = current
            # Deposit: raise pixel if it's lower
            elif current < neighbor_avg:
                current += (neighbor_avg - current) * strength * 0.5
                result[y, x] = current

        return result

    @staticmethod
    def compute_normals(heightmap: np.ndarray) -> np.ndarray:
        """Compute normal map from heightmap."""
        # Sobel gradients
        gx = np.zeros_like(heightmap, dtype=np.float32)
        gy = np.zeros_like(heightmap, dtype=np.float32)

        # Central differences
        gx[1:-1, 1:-1] = (heightmap[2:, 1:-1] - heightmap[:-2, 1:-1]) / 2.0
        gy[1:-1, 1:-1] = (heightmap[1:-1, 2:] - heightmap[1:-1, :-2]) / 2.0

        # Pad edges
        gx[0, :] = gx[1, :]
        gx[-1, :] = gx[-2, :]
        gy[0, :] = gy[1, :]
        gy[-1, :] = gy[-2, :]

        # Compute normal
        normals = np.zeros((heightmap.shape[0], heightmap.shape[1], 3), dtype=np.float32)
        normals[:, :, 2] = 1.0  # Start with straight up
        normals[:, :, 0] = -gx  # X component
        normals[:, :, 1] = -gy  # Y component

        # Normalize
        lens = np.linalg.norm(normals, axis=2, keepdims=True)
        lens[lens == 0] = 1.0
        normals = normals / lens

        # Convert from OpenGL to DirectX if needed (flip Y)
        normals[:, :, 1] = -normals[:, :, 1]

        return normals

    @staticmethod
    def generate_splatmap(heightmap: np.ndarray) -> np.ndarray:
        """Generate splatmap from heightmap (simple version)."""
        h, w = heightmap.shape
        # 4 layers: rock (high), dirt (middle), grass (low), sand (very low)
        splatmap = np.zeros((h, w, 4), dtype=np.float32)

        hm_norm = (heightmap - heightmap.min()) / (heightmap.max() - heightmap.min() + 1e-6)

        # Rock: high areas
        splatmap[:, :, 0] = np.clip((hm_norm - 0.7) / 0.3, 0, 1)

        # Dirt: middle areas
        splatmap[:, :, 2] = np.clip((hm_norm - 0.3) / 0.4, 0, 1)

        # Grass: low areas
        splatmap[:, :, 1] = np.clip((0.7 - hm_norm) / 0.5, 0, 1)

        # Sand: very low areas
        splatmap[:, :, 3] = np.clip((0.1 - hm_norm) / 0.1, 0, 1)

        # Normalize weights
        weight_sum = splatmap.sum(axis=2, keepdims=True)
        weight_sum[weight_sum == 0] = 1.0
        splatmap = splatmap / weight_sum

        return splatmap

    @staticmethod
    def generate_biomes(heightmap: np.ndarray) -> Dict[str, np.ndarray]:
        """Generate biome mask maps from heightmap."""
        hm_norm = (heightmap - heightmap.min()) / (heightmap.max() - heightmap.min() + 1e-6)

        biomes = {
            "water": hm_norm < 0.1,
            "sand": (hm_norm >= 0.1) & (hm_norm < 0.3),
            "dirt": (hm_norm >= 0.3) & (hm_norm < 0.6),
            "grass": (hm_norm >= 0.6) & (hm_norm < 0.8),
            "rock": (hm_norm >= 0.8) & (hm_norm < 0.95),
            "snow": hm_norm >= 0.95,
        }

        return biomes