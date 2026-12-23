"""Stage 3c: Terrain Engine — Procedural terrain generation, LOD meshing, texturing, instancing."""
from __future__ import annotations

from engines.terrain.engine import TerrainEngine
from engines.terrain.mesher import TerrainMesher
from engines.terrain.texturing import TerrainTexturing
from engines.terrain.instancing import TerrainInstancing
from engines.terrain.collision import TerrainCollision
from engines.terrain.procedural import ProceduralTerrain

__all__ = [
    "TerrainEngine",
    "TerrainMesher",
    "TerrainTexturing",
    "TerrainInstancing",
    "TerrainCollision",
    "ProceduralTerrain",
]