"""Animation Engine — Core animation management, playback, blending, layers."""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from core.exceptions import ValidationError

log = logging.getLogger("red_ai.animation")


@dataclass
class AnimationClip:
    """Single animation clip with metadata."""
    name: str
    duration: float  # seconds
    fps: int
    tracks: Dict[str, np.ndarray]  # bone_name -> (frames, 7) [pos_x, pos_y, pos_z, rot_x, rot_y, rot_z, rot_w]
    skeleton_hierarchy: List[Dict[str, Any]]  # bone hierarchy info
    events: List[Dict[str, Any]] = field(default_factory=list)  # animation events
    metadata: Dict[str, Any] = field(default_factory=dict)

    def get_track(self, bone_name: str) -> Optional[np.ndarray]:
        return self.tracks.get(bone_name)

    def set_track(self, bone_name: str, data: np.ndarray):
        self.tracks[bone_name] = data

    def num_frames(self) -> int:
        return int(self.duration * self.fps)


@dataclass
class AnimationLayer:
    """Animation layer for blending."""
    name: str
    clip: Optional[AnimationClip] = None
    weight: float = 1.0
    mask: Optional[List[str]] = None  # bone names to apply to
    additive: bool = False
    enabled: bool = True


@dataclass
class Skeleton:
    """Skeleton definition with hierarchy."""
    name: str
    bones: List[Dict[str, Any]]  # [{name, parent, bind_pose, ...}]
    bone_map: Dict[str, int] = field(default_factory=dict)  # name -> index

    def __post_init__(self):
        self.bone_map = {b["name"]: i for i, b in enumerate(self.bones)}

    def get_bone_index(self, name: str) -> Optional[int]:
        return self.bone_map.get(name)

    def get_children(self, bone_index: int) -> List[int]:
        parent_name = self.bones[bone_index]["name"]
        return [i for i, b in enumerate(self.bones) if b.get("parent") == parent_name]

    def get_root_bones(self) -> List[int]:
        return [i for i, b in enumerate(self.bones) if b.get("parent") is None]


class AnimationEngine:
    """Core animation engine managing clips, layers, playback, and blending."""

    def __init__(self, core: Any):
        self.core = core
        self.clips: Dict[str, AnimationClip] = {}
        self.skeletons: Dict[str, Skeleton] = {}
        self.active_skeleton: Optional[str] = None
        self.layers: List[AnimationLayer] = []
        self.playback_state = {
            "playing": False,
            "time": 0.0,
            "speed": 1.0,
            "loop": True,
        }

    def register_skeleton(self, skeleton: Skeleton) -> str:
        """Register a skeleton and return its ID."""
        sid = skeleton.name or str(uuid.uuid4())[:8]
        self.skeletons[sid] = skeleton
        if self.active_skeleton is None:
            self.active_skeleton = sid
        log.info(f"Registered skeleton: {sid} ({len(skeleton.bones)} bones)")
        return sid

    def register_clip(self, clip: AnimationClip) -> str:
        """Register an animation clip."""
        cid = clip.name or str(uuid.uuid4())[:8]
        self.clips[cid] = clip
        log.info(f"Registered clip: {cid} ({clip.duration:.2f}s @ {clip.fps}fps)")
        return cid

    def create_layer(self, name: str, clip_id: Optional[str] = None, weight: float = 1.0,
                     mask: Optional[List[str]] = None, additive: bool = False) -> AnimationLayer:
        """Create a new animation layer."""
        clip = self.clips.get(clip_id) if clip_id else None
        layer = AnimationLayer(name=name, clip=clip, weight=weight, mask=mask, additive=additive)
        self.layers.append(layer)
        return layer

    def set_layer_clip(self, layer_name: str, clip_id: str):
        """Assign a clip to a layer."""
        layer = next((l for l in self.layers if l.name == layer_name), None)
        if layer:
            layer.clip = self.clips.get(clip_id)

    def set_layer_weight(self, layer_name: str, weight: float):
        layer = next((l for l in self.layers if l.name == layer_name), None)
        if layer:
            layer.weight = max(0.0, min(1.0, weight))

    def evaluate(self, time: float) -> Dict[str, np.ndarray]:
        """Evaluate all layers at given time, return blended bone transforms."""
        if not self.active_skeleton or self.active_skeleton not in self.skeletons:
            return {}

        skeleton = self.skeletons[self.active_skeleton]
        num_bones = len(skeleton.bones)
        result_pos = np.zeros((num_bones, 3), dtype=np.float32)
        result_rot = np.zeros((num_bones, 4), dtype=np.float32)
        result_rot[:, 3] = 1.0  # identity quaternion
        total_weights = np.zeros(num_bones, dtype=np.float32)

        for layer in self.layers:
            if not layer.enabled or layer.clip is None or layer.weight <= 0:
                continue

            clip = layer.clip
            frame_time = time * clip.fps
            frame_idx = int(frame_time) % clip.num_frames()
            alpha = frame_time - int(frame_time)

            # Determine which bones this layer affects
            if layer.mask:
                bone_indices = [skeleton.get_bone_index(n) for n in layer.mask if skeleton.get_bone_index(n) is not None]
            else:
                bone_indices = list(range(num_bones))

            for bone_idx in bone_indices:
                bone_name = skeleton.bones[bone_idx]["name"]
                track = clip.get_track(bone_name)
                if track is None:
                    continue

                # Interpolate between frames
                next_idx = (frame_idx + 1) % clip.num_frames()
                curr = track[frame_idx]
                next_ = track[next_idx]

                # Position interpolation
                pos = curr[:3] * (1 - alpha) + next_[:3] * alpha

                # Quaternion slerp
                q1 = curr[3:]
                q2 = next_[3:]
                rot = self._slerp(q1, q2, alpha)

                if layer.additive:
                    # Additive: blend relative to bind pose
                    bind_pos = np.array(skeleton.bones[bone_idx].get("bind_pos", [0, 0, 0]), dtype=np.float32)
                    bind_rot = np.array(skeleton.bones[bone_idx].get("bind_rot", [0, 0, 0, 1]), dtype=np.float32)
                    pos = pos - bind_pos
                    rot = self._quat_multiply(rot, self._quat_inverse(bind_rot))

                w = layer.weight
                result_pos[bone_idx] += pos * w
                result_rot[bone_idx] = self._quat_slerp(result_rot[bone_idx], rot, w / (total_weights[bone_idx] + w))
                total_weights[bone_idx] += w

        # Normalize quaternions
        norms = np.linalg.norm(result_rot, axis=1, keepdims=True)
        result_rot = result_rot / np.maximum(norms, 1e-8)

        return {
            "positions": result_pos,
            "rotations": result_rot,
            "bone_names": [b["name"] for b in skeleton.bones],
        }

    def _slerp(self, q1: np.ndarray, q2: np.ndarray, t: float) -> np.ndarray:
        """Spherical linear interpolation of quaternions."""
        dot = np.clip(np.dot(q1, q2), -1.0, 1.0)
        if dot < 0:
            q2 = -q2
            dot = -dot
        if dot > 0.9995:
            return q1 + t * (q2 - q1)
        theta = np.arccos(dot)
        sin_theta = np.sin(theta)
        return (np.sin((1 - t) * theta) * q1 + np.sin(t * theta) * q2) / sin_theta

    def _quat_multiply(self, q1: np.ndarray, q2: np.ndarray) -> np.ndarray:
        """Multiply two quaternions."""
        w1, x1, y1, z1 = q1[3], q1[0], q1[1], q1[2]
        w2, x2, y2, z2 = q2[3], q2[0], q2[1], q2[2]
        return np.array([
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2
        ], dtype=np.float32)

    def _quat_inverse(self, q: np.ndarray) -> np.ndarray:
        """Inverse of unit quaternion."""
        return np.array([-q[0], -q[1], -q[2], q[3]], dtype=np.float32)

    def _quat_slerp(self, q1: np.ndarray, q2: np.ndarray, t: float) -> np.ndarray:
        """SLERP with weight blending."""
        return self._slerp(q1, q2, t)

    # Playback controls
    def play(self):
        self.playback_state["playing"] = True

    def pause(self):
        self.playback_state["playing"] = False

    def stop(self):
        self.playback_state["playing"] = False
        self.playback_state["time"] = 0.0

    def seek(self, time: float):
        self.playback_state["time"] = max(0.0, time)

    def set_speed(self, speed: float):
        self.playback_state["speed"] = speed

    def set_loop(self, loop: bool):
        self.playback_state["loop"] = loop

    def update(self, dt: float) -> Dict[str, np.ndarray]:
        """Update playback and return current pose."""
        if self.playback_state["playing"]:
            self.playback_state["time"] += dt * self.playback_state["speed"]
            # Check loop
            if self.layers:
                max_duration = max(l.clip.duration for l in self.layers if l.clip)
                if self.playback_state["time"] > max_duration:
                    if self.playback_state["loop"]:
                        self.playback_state["time"] = self.playback_state["time"] % max_duration
                    else:
                        self.playback_state["playing"] = False
                        self.playback_state["time"] = max_duration

        return self.evaluate(self.playback_state["time"])

    def get_playback_info(self) -> Dict[str, Any]:
        return {
            **self.playback_state,
            "layers": [
                {
                    "name": l.name,
                    "clip": l.clip.name if l.clip else None,
                    "weight": l.weight,
                    "enabled": l.enabled,
                    "additive": l.additive,
                }
                for l in self.layers
            ],
            "active_skeleton": self.active_skeleton,
        }

    # Export/Import
    def export_clips(self, output_dir: Path, format: str = "json") -> List[str]:
        """Export all clips to directory."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        exported = []

        for cid, clip in self.clips.items():
            if format == "json":
                import json
                data = {
                    "name": clip.name,
                    "duration": clip.duration,
                    "fps": clip.fps,
                    "tracks": {k: v.tolist() for k, v in clip.tracks.items()},
                    "skeleton_hierarchy": clip.skeleton_hierarchy,
                    "events": clip.events,
                    "metadata": clip.metadata,
                }
                path = output_dir / f"{cid}.json"
                path.write_text(json.dumps(data, indent=2))
                exported.append(str(path))

        return exported

    def load_clip_from_dict(self, data: Dict[str, Any]) -> AnimationClip:
        """Create clip from dictionary (e.g., loaded from JSON)."""
        tracks = {k: np.array(v, dtype=np.float32) for k, v in data.get("tracks", {}).items()}
        clip = AnimationClip(
            name=data.get("name", "clip"),
            duration=data.get("duration", 1.0),
            fps=data.get("fps", 30),
            tracks=tracks,
            skeleton_hierarchy=data.get("skeleton_hierarchy", []),
            events=data.get("events", []),
            metadata=data.get("metadata", {}),
        )
        return clip