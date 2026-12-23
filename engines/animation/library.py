"""Animation Library — Pre-built animations, procedural generation, preview thumbnails."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from engines.animation.engine import AnimationClip, Skeleton

log = logging.getLogger("red_ai.animation.library")


@dataclass
class AnimationAsset:
    """Animation asset with metadata and preview."""
    clip: AnimationClip
    category: str  # locomotion, action, idle, emote, etc.
    tags: List[str] = field(default_factory=list)
    preview_thumbnail: Optional[str] = None  # path to thumbnail image
    loopable: bool = True
    speed: float = 1.0
    description: str = ""


class AnimationLibrary:
    """Library of pre-built and procedural animations."""

    def __init__(self, core: Any):
        self.core = core
        self.assets: Dict[str, AnimationAsset] = {}
        self.categories = [
            "locomotion", "idle", "action", "emote", "combat", "interaction", "procedural"
        ]
        self._initialize_builtin_animations()

    def _initialize_builtin_animations(self):
        """Initialize built-in procedural animations."""
        # These will be generated procedurally when requested
        self.procedural_generators = {
            "walk": self._generate_walk_cycle,
            "run": self._generate_run_cycle,
            "idle": self._generate_idle_breathing,
            "idle_breathing": self._generate_idle_breathing,
            "idle_look_around": self._generate_idle_look_around,
            "turn_left": self._generate_turn,
            "turn_right": self._generate_turn,
            "jump": self._generate_jump,
            "crouch": self._generate_crouch,
            "wave": self._generate_wave,
            "point": self._generate_point,
        }

    def get_animation(self, name: str, skeleton: Skeleton,
                      params: Optional[Dict[str, Any]] = None) -> AnimationClip:
        """Get animation by name, generating procedurally if needed."""
        if name in self.assets:
            return self.assets[name].clip

        # Try procedural generation
        if name in self.procedural_generators:
            generator = self.procedural_generators[name]
            clip = generator(skeleton, params or {})
            self.assets[name] = AnimationAsset(
                clip=clip,
                category="procedural",
                tags=["procedural", name],
                loopable=name in ["walk", "run", "idle", "idle_breathing"],
                description=f"Procedural {name} animation"
            )
            return clip

        raise ValueError(f"Animation not found: {name}")

    def list_animations(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """List available animations."""
        result = []
        for name, asset in self.assets.items():
            if category is None or asset.category == category:
                result.append({
                    "name": name,
                    "category": asset.category,
                    "tags": asset.tags,
                    "duration": asset.clip.duration,
                    "fps": asset.clip.fps,
                    "loopable": asset.loopable,
                    "description": asset.description,
                })
        # Add procedural generators
        for name in self.procedural_generators:
            if not any(a["name"] == name for a in result):
                result.append({
                    "name": name,
                    "category": "procedural",
                    "tags": ["procedural", name],
                    "duration": 1.0,
                    "fps": 30,
                    "loopable": name in ["walk", "run", "idle", "idle_breathing"],
                    "description": f"Procedural {name} (generated on demand)",
                })
        return result

    def register_animation(self, name: str, clip: AnimationClip,
                           category: str = "custom", tags: Optional[List[str]] = None,
                           loopable: bool = True, description: str = "") -> AnimationAsset:
        """Register a custom animation."""
        asset = AnimationAsset(
            clip=clip,
            category=category,
            tags=tags or [],
            loopable=loopable,
            description=description,
        )
        self.assets[name] = asset
        return asset

    # Procedural Animation Generators
    def _generate_walk_cycle(self, skeleton: Skeleton, params: Dict[str, Any]) -> AnimationClip:
        """Generate a procedural walk cycle."""
        duration = params.get("duration", 1.0)  # 1 second cycle
        fps = params.get("fps", 30)
        speed = params.get("speed", 1.0)
        stride = params.get("stride", 1.0)

        num_frames = int(duration * fps)
        tracks = {}

        # Find leg bones
        left_leg_bones = [b["name"] for b in skeleton.bones if "thigh_l" in b["name"] or "calf_l" in b["name"] or "foot_l" in b["name"] or "toe_l" in b["name"]]
        right_leg_bones = [b["name"] for b in skeleton.bones if "thigh_r" in b["name"] or "calf_r" in b["name"] or "foot_r" in b["name"] or "toe_r" in b["name"]]
        left_arm_bones = [b["name"] for b in skeleton.bones if "upperarm_l" in b["name"] or "lowerarm_l" in b["name"] or "hand_l" in b["name"]]
        right_arm_bones = [b["name"] for b in skeleton.bones if "upperarm_r" in b["name"] or "lowerarm_r" in b["name"] or "hand_r" in b["name"]]
        spine_bones = [b["name"] for b in skeleton.bones if "spine" in b["name"] or "neck" in b["name"] or "head" in b["name"]]

        for frame in range(num_frames):
            t = frame / num_frames
            phase = t * 2 * np.pi

            # Left leg (phase 0)
            left_phase = phase
            # Right leg (phase offset by pi)
            right_phase = phase + np.pi

            # Generate tracks for each bone
            for bone in skeleton.bones:
                bone_name = bone["name"]
                bind_pos = np.array(bone.get("bind_pos", bone.get("pos", [0, 0, 0])), dtype=np.float32)
                bind_rot = np.array(bone.get("bind_rot", [0, 0, 0, 1]), dtype=np.float32)

                pos_offset = np.zeros(3, dtype=np.float32)
                rot_offset = np.array([0, 0, 0, 1], dtype=np.float32)

                # Leg animation
                if bone_name in left_leg_bones:
                    if "thigh" in bone_name:
                        pos_offset[2] = -0.05 * np.sin(left_phase)
                        rot_offset = self._euler_to_quat([0.5 * np.sin(left_phase), 0, 0])
                    elif "calf" in bone_name:
                        pos_offset[2] = -0.03 * np.sin(left_phase + 0.5)
                        rot_offset = self._euler_to_quat([-0.8 * max(0, np.sin(left_phase)), 0, 0])
                    elif "foot" in bone_name:
                        rot_offset = self._euler_to_quat([0.3 * max(0, -np.sin(left_phase)), 0, 0])
                elif bone_name in right_leg_bones:
                    if "thigh" in bone_name:
                        pos_offset[2] = -0.05 * np.sin(right_phase)
                        rot_offset = self._euler_to_quat([0.5 * np.sin(right_phase), 0, 0])
                    elif "calf" in bone_name:
                        pos_offset[2] = -0.03 * np.sin(right_phase + 0.5)
                        rot_offset = self._euler_to_quat([-0.8 * max(0, np.sin(right_phase)), 0, 0])
                    elif "foot" in bone_name:
                        rot_offset = self._euler_to_quat([0.3 * max(0, -np.sin(right_phase)), 0, 0])
                # Arm animation (counter-phase to legs)
                elif bone_name in left_arm_bones:
                    arm_phase = right_phase  # opposite to legs
                    if "upperarm" in bone_name:
                        rot_offset = self._euler_to_quat([-0.5 * np.sin(arm_phase), 0, 0])
                    elif "lowerarm" in bone_name:
                        rot_offset = self._euler_to_quat([0.3 * np.sin(arm_phase), 0, 0])
                elif bone_name in right_arm_bones:
                    arm_phase = left_phase
                    if "upperarm" in bone_name:
                        rot_offset = self._euler_to_quat([-0.5 * np.sin(arm_phase), 0, 0])
                    elif "lowerarm" in bone_name:
                        rot_offset = self._euler_to_quat([0.3 * np.sin(arm_phase), 0, 0])
                # Spine sway
                elif bone_name in spine_bones:
                    if "spine_01" in bone_name:
                        rot_offset = self._euler_to_quat([0, 0.05 * np.sin(phase * 2), 0.02 * np.sin(phase)])
                    elif "spine_02" in bone_name:
                        rot_offset = self._euler_to_quat([0, 0.08 * np.sin(phase * 2), 0.03 * np.sin(phase)])
                    elif "spine_03" in bone_name:
                        rot_offset = self._euler_to_quat([0, 0.1 * np.sin(phase * 2), 0.04 * np.sin(phase)])
                    elif "neck" in bone_name:
                        rot_offset = self._euler_to_quat([0.05 * np.sin(phase * 2), 0, 0.02 * np.sin(phase)])
                    elif "head" in bone_name:
                        rot_offset = self._euler_to_quat([0.03 * np.sin(phase * 2), 0, 0])

                # Apply offset to bind pose
                final_pos = bind_pos + pos_offset * stride
                final_rot = self._quat_multiply(bind_rot, rot_offset)

                if bone_name not in tracks:
                    tracks[bone_name] = np.zeros((num_frames, 7), dtype=np.float32)
                tracks[bone_name][frame] = np.concatenate([final_pos, final_rot])

        return AnimationClip(
            name="walk",
            duration=duration,
            fps=fps,
            tracks=tracks,
            skeleton_hierarchy=[{"name": b["name"], "parent": b.get("parent")} for b in skeleton.bones],
            metadata={"type": "procedural", "generator": "walk", "params": params}
        )

    def _generate_run_cycle(self, skeleton: Skeleton, params: Dict[str, Any]) -> AnimationClip:
        """Generate a procedural run cycle (faster, more exaggerated)."""
        params = params.copy()
        params["duration"] = params.get("duration", 0.6)
        params["speed"] = params.get("speed", 2.0)
        params["stride"] = params.get("stride", 1.5)
        clip = self._generate_walk_cycle(skeleton, params)
        clip.name = "run"
        clip.metadata["generator"] = "run"
        return clip

    def _generate_idle_breathing(self, skeleton: Skeleton, params: Dict[str, Any]) -> AnimationClip:
        """Generate a subtle breathing idle animation."""
        duration = params.get("duration", 4.0)
        fps = params.get("fps", 30)
        intensity = params.get("intensity", 1.0)

        num_frames = int(duration * fps)
        tracks = {}

        spine_bones = [b["name"] for b in skeleton.bones if "spine" in b["name"]]
        neck_bones = [b["name"] for b in skeleton.bones if "neck" in b["name"] or "head" in b["name"]]
        shoulder_bones = [b["name"] for b in skeleton.bones if "clavicle" in b["name"] or "shoulder" in b["name"]]

        for frame in range(num_frames):
            t = frame / num_frames
            phase = t * 2 * np.pi

            for bone in skeleton.bones:
                bone_name = bone["name"]
                bind_pos = np.array(bone.get("bind_pos", bone.get("pos", [0, 0, 0])), dtype=np.float32)
                bind_rot = np.array(bone.get("bind_rot", [0, 0, 0, 1]), dtype=np.float32)

                pos_offset = np.zeros(3, dtype=np.float32)
                rot_offset = np.array([0, 0, 0, 1], dtype=np.float32)

                if bone_name in spine_bones:
                    # Subtle chest expansion
                    breath = 0.02 * intensity * np.sin(phase)
                    pos_offset[2] = breath
                    rot_offset = self._euler_to_quat([0, 0, 0.01 * intensity * np.sin(phase * 0.5)])
                elif bone_name in neck_bones:
                    # Subtle head movement
                    rot_offset = self._euler_to_quat([0.02 * intensity * np.sin(phase * 0.3), 0, 0])
                elif bone_name in shoulder_bones:
                    # Shoulder rise with breath
                    breath = 0.015 * intensity * np.sin(phase)
                    pos_offset[2] = breath

                final_pos = bind_pos + pos_offset
                final_rot = self._quat_multiply(bind_rot, rot_offset)

                if bone_name not in tracks:
                    tracks[bone_name] = np.zeros((num_frames, 7), dtype=np.float32)
                tracks[bone_name][frame] = np.concatenate([final_pos, final_rot])

        return AnimationClip(
            name="idle_breathing",
            duration=duration,
            fps=fps,
            tracks=tracks,
            skeleton_hierarchy=[{"name": b["name"], "parent": b.get("parent")} for b in skeleton.bones],
            metadata={"type": "procedural", "generator": "idle_breathing", "params": params}
        )

    def _generate_idle_look_around(self, skeleton: Skeleton, params: Dict[str, Any]) -> AnimationClip:
        """Generate an idle animation with head looking around."""
        duration = params.get("duration", 8.0)
        fps = params.get("fps", 30)

        # Combine breathing with head turns
        base_clip = self._generate_idle_breathing(skeleton, {"duration": duration, "fps": fps, "intensity": 0.5})

        # Add head turns
        num_frames = int(duration * fps)
        head_bones = [b["name"] for b in skeleton.bones if "head" in b["name"] or "neck" in b["name"]]

        for frame in range(num_frames):
            t = frame / num_frames
            # Random-ish head turns
            yaw = 0.3 * np.sin(t * 2 * np.pi * 0.2) + 0.2 * np.sin(t * 2 * np.pi * 0.5)
            pitch = 0.1 * np.sin(t * 2 * np.pi * 0.3)

            for bone_name in head_bones:
                if bone_name in base_clip.tracks:
                    track = base_clip.tracks[bone_name]
                    bind_rot = track[frame, 3:]
                    turn_rot = self._euler_to_quat([pitch, yaw, 0])
                    track[frame, 3:] = self._quat_multiply(bind_rot, turn_rot)

        base_clip.name = "idle_look_around"
        base_clip.metadata["generator"] = "idle_look_around"
        return base_clip

    def _generate_turn(self, skeleton: Skeleton, params: Dict[str, Any]) -> AnimationClip:
        """Generate a turn in place animation."""
        duration = params.get("duration", 0.8)
        fps = params.get("fps", 30)
        direction = params.get("direction", "left")  # left or right

        num_frames = int(duration * fps)
        tracks = {}

        turn_amount = 0.8 if direction == "left" else -0.8

        for frame in range(num_frames):
            t = frame / num_frames
            # Ease in/out
            progress = self._smoothstep(t)

            for bone in skeleton.bones:
                bone_name = bone["name"]
                bind_pos = np.array(bone.get("bind_pos", bone.get("pos", [0, 0, 0])), dtype=np.float32)
                bind_rot = np.array(bone.get("bind_rot", [0, 0, 0, 1]), dtype=np.float32)

                pos_offset = np.zeros(3, dtype=np.float32)
                rot_offset = np.array([0, 0, 0, 1], dtype=np.float32)

                if "spine" in bone_name or "root" == bone_name:
                    # Root and spine rotate
                    rot_offset = self._euler_to_quat([0, 0, turn_amount * progress])
                elif "thigh" in bone_name or "calf" in bone_name or "foot" in bone_name:
                    # Feet plant and pivot
                    rot_offset = self._euler_to_quat([0, 0, turn_amount * progress * 0.5])

                final_pos = bind_pos + pos_offset
                final_rot = self._quat_multiply(bind_rot, rot_offset)

                if bone_name not in tracks:
                    tracks[bone_name] = np.zeros((num_frames, 7), dtype=np.float32)
                tracks[bone_name][frame] = np.concatenate([final_pos, final_rot])

        return AnimationClip(
            name=f"turn_{direction}",
            duration=duration,
            fps=fps,
            tracks=tracks,
            skeleton_hierarchy=[{"name": b["name"], "parent": b.get("parent")} for b in skeleton.bones],
            metadata={"type": "procedural", "generator": "turn", "params": params}
        )

    def _generate_jump(self, skeleton: Skeleton, params: Dict[str, Any]) -> AnimationClip:
        """Generate a jump animation."""
        duration = params.get("duration", 1.0)
        fps = params.get("fps", 30)
        height = params.get("height", 0.5)

        num_frames = int(duration * fps)
        tracks = {}

        for frame in range(num_frames):
            t = frame / num_frames
            # Parabolic jump
            jump_phase = 4 * t * (1 - t)  # 0 at start/end, 1 at middle
            vertical_offset = height * jump_phase

            for bone in skeleton.bones:
                bone_name = bone["name"]
                bind_pos = np.array(bone.get("bind_pos", bone.get("pos", [0, 0, 0])), dtype=np.float32)
                bind_rot = np.array(bone.get("bind_rot", [0, 0, 0, 1]), dtype=np.float32)

                pos_offset = np.zeros(3, dtype=np.float32)
                rot_offset = np.array([0, 0, 0, 1], dtype=np.float32)

                if "root" == bone_name:
                    pos_offset[2] = vertical_offset
                elif "thigh" in bone_name:
                    # Crouch then extend
                    knee_bend = -0.8 * (1 - jump_phase) * 0.5
                    rot_offset = self._euler_to_quat([knee_bend, 0, 0])
                elif "calf" in bone_name:
                    knee_bend = 1.2 * (1 - jump_phase) * 0.5
                    rot_offset = self._euler_to_quat([knee_bend, 0, 0])

                final_pos = bind_pos + pos_offset
                final_rot = self._quat_multiply(bind_rot, rot_offset)

                if bone_name not in tracks:
                    tracks[bone_name] = np.zeros((num_frames, 7), dtype=np.float32)
                tracks[bone_name][frame] = np.concatenate([final_pos, final_rot])

        return AnimationClip(
            name="jump",
            duration=duration,
            fps=fps,
            tracks=tracks,
            skeleton_hierarchy=[{"name": b["name"], "parent": b.get("parent")} for b in skeleton.bones],
            metadata={"type": "procedural", "generator": "jump", "params": params}
        )

    def _generate_crouch(self, skeleton: Skeleton, params: Dict[str, Any]) -> AnimationClip:
        """Generate a crouch animation."""
        duration = params.get("duration", 0.5)
        fps = params.get("fps", 30)

        num_frames = int(duration * fps)
        tracks = {}

        for frame in range(num_frames):
            t = frame / num_frames
            progress = self._smoothstep(t)

            for bone in skeleton.bones:
                bone_name = bone["name"]
                bind_pos = np.array(bone.get("bind_pos", bone.get("pos", [0, 0, 0])), dtype=np.float32)
                bind_rot = np.array(bone.get("bind_rot", [0, 0, 0, 1]), dtype=np.float32)

                pos_offset = np.zeros(3, dtype=np.float32)
                rot_offset = np.array([0, 0, 0, 1], dtype=np.float32)

                if "root" == bone_name:
                    pos_offset[2] = -0.3 * progress
                elif "thigh" in bone_name:
                    rot_offset = self._euler_to_quat([-1.0 * progress, 0, 0])
                elif "calf" in bone_name:
                    rot_offset = self._euler_to_quat([1.5 * progress, 0, 0])
                elif "foot" in bone_name:
                    rot_offset = self._euler_to_quat([0.3 * progress, 0, 0])

                final_pos = bind_pos + pos_offset
                final_rot = self._quat_multiply(bind_rot, rot_offset)

                if bone_name not in tracks:
                    tracks[bone_name] = np.zeros((num_frames, 7), dtype=np.float32)
                tracks[bone_name][frame] = np.concatenate([final_pos, final_rot])

        return AnimationClip(
            name="crouch",
            duration=duration,
            fps=fps,
            tracks=tracks,
            skeleton_hierarchy=[{"name": b["name"], "parent": b.get("parent")} for b in skeleton.bones],
            metadata={"type": "procedural", "generator": "crouch", "params": params}
        )

    def _generate_wave(self, skeleton: Skeleton, params: Dict[str, Any]) -> AnimationClip:
        """Generate a wave animation."""
        duration = params.get("duration", 2.0)
        fps = params.get("fps", 30)
        hand = params.get("hand", "right")

        num_frames = int(duration * fps)
        tracks = {}

        arm_bones = [b["name"] for b in skeleton.bones if f"upperarm_{hand[0]}" in b["name"] or f"lowerarm_{hand[0]}" in b["name"] or f"hand_{hand[0]}" in b["name"]]

        for frame in range(num_frames):
            t = frame / num_frames
            wave_phase = t * 4 * np.pi

            for bone in skeleton.bones:
                bone_name = bone["name"]
                bind_pos = np.array(bone.get("bind_pos", bone.get("pos", [0, 0, 0])), dtype=np.float32)
                bind_rot = np.array(bone.get("bind_rot", [0, 0, 0, 1]), dtype=np.float32)

                pos_offset = np.zeros(3, dtype=np.float32)
                rot_offset = np.array([0, 0, 0, 1], dtype=np.float32)

                if f"upperarm_{hand[0]}" in bone_name:
                    rot_offset = self._euler_to_quat([0, 0, 0.5 * np.sin(wave_phase)])
                elif f"lowerarm_{hand[0]}" in bone_name:
                    rot_offset = self._euler_to_quat([-0.5 * np.sin(wave_phase), 0, 0])
                elif f"hand_{hand[0]}" in bone_name:
                    rot_offset = self._euler_to_quat([0, 0.3 * np.sin(wave_phase * 2), 0])

                final_pos = bind_pos + pos_offset
                final_rot = self._quat_multiply(bind_rot, rot_offset)

                if bone_name not in tracks:
                    tracks[bone_name] = np.zeros((num_frames, 7), dtype=np.float32)
                tracks[bone_name][frame] = np.concatenate([final_pos, final_rot])

        return AnimationClip(
            name=f"wave_{hand}",
            duration=duration,
            fps=fps,
            tracks=tracks,
            skeleton_hierarchy=[{"name": b["name"], "parent": b.get("parent")} for b in skeleton.bones],
            metadata={"type": "procedural", "generator": "wave", "params": params}
        )

    def _generate_point(self, skeleton: Skeleton, params: Dict[str, Any]) -> AnimationClip:
        """Generate a pointing animation."""
        duration = params.get("duration", 1.5)
        fps = params.get("fps", 30)
        hand = params.get("hand", "right")
        target = params.get("target", [1, 0, 1])  # point direction

        num_frames = int(duration * fps)
        tracks = {}

        arm_bones = [b["name"] for b in skeleton.bones if f"upperarm_{hand[0]}" in b["name"] or f"lowerarm_{hand[0]}" in b["name"] or f"hand_{hand[0]}" in b["name"]]

        for frame in range(num_frames):
            t = frame / num_frames
            progress = self._smoothstep(t)

            for bone in skeleton.bones:
                bone_name = bone["name"]
                bind_pos = np.array(bone.get("bind_pos", bone.get("pos", [0, 0, 0])), dtype=np.float32)
                bind_rot = np.array(bone.get("bind_rot", [0, 0, 0, 1]), dtype=np.float32)

                pos_offset = np.zeros(3, dtype=np.float32)
                rot_offset = np.array([0, 0, 0, 1], dtype=np.float32)

                if bone_name in arm_bones:
                    # Point arm toward target
                    if f"upperarm_{hand[0]}" in bone_name:
                        rot_offset = self._euler_to_quat([-0.8 * progress, 0, 0.3 * progress])
                    elif f"lowerarm_{hand[0]}" in bone_name:
                        rot_offset = self._euler_to_quat([0, 0, 0])
                    elif f"hand_{hand[0]}" in bone_name:
                        rot_offset = self._euler_to_quat([0, 0, 0])

                final_pos = bind_pos + pos_offset
                final_rot = self._quat_multiply(bind_rot, rot_offset)

                if bone_name not in tracks:
                    tracks[bone_name] = np.zeros((num_frames, 7), dtype=np.float32)
                tracks[bone_name][frame] = np.concatenate([final_pos, final_rot])

        return AnimationClip(
            name=f"point_{hand}",
            duration=duration,
            fps=fps,
            tracks=tracks,
            skeleton_hierarchy=[{"name": b["name"], "parent": b.get("parent")} for b in skeleton.bones],
            metadata={"type": "procedural", "generator": "point", "params": params}
        )

    # Math helpers
    def _euler_to_quat(self, euler: List[float]) -> np.ndarray:
        """Convert Euler angles (XYZ) to quaternion."""
        x, y, z = euler
        cx, sx = np.cos(x * 0.5), np.sin(x * 0.5)
        cy, sy = np.cos(y * 0.5), np.sin(y * 0.5)
        cz, sz = np.cos(z * 0.5), np.sin(z * 0.5)

        return np.array([
            sx * cy * cz - cx * sy * sz,
            cx * sy * cz + sx * cy * sz,
            cx * cy * sz - sx * sy * cz,
            cx * cy * cz + sx * sy * sz
        ], dtype=np.float32)

    def _quat_multiply(self, q1: np.ndarray, q2: np.ndarray) -> np.ndarray:
        w1, x1, y1, z1 = q1[3], q1[0], q1[1], q1[2]
        w2, x2, y2, z2 = q2[3], q2[0], q2[1], q2[2]
        return np.array([
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2
        ], dtype=np.float32)

    def _smoothstep(self, t: float) -> float:
        """Smoothstep interpolation."""
        return t * t * (3 - 2 * t)

    def save_library(self, output_dir: Path):
        """Save animation library to disk."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        for name, asset in self.assets.items():
            clip_data = {
                "name": asset.clip.name,
                "duration": asset.clip.duration,
                "fps": asset.clip.fps,
                "tracks": {k: v.tolist() for k, v in asset.clip.tracks.items()},
                "skeleton_hierarchy": asset.clip.skeleton_hierarchy,
                "events": asset.clip.events,
                "metadata": asset.clip.metadata,
            }
            asset_data = {
                "clip": clip_data,
                "category": asset.category,
                "tags": asset.tags,
                "loopable": asset.loopable,
                "speed": asset.speed,
                "description": asset.description,
            }
            (output_dir / f"{name}.json").write_text(json.dumps(asset_data, indent=2))

        log.info(f"Saved animation library to {output_dir}")

    def load_library(self, input_dir: Path):
        """Load animation library from disk."""
        input_dir = Path(input_dir)
        for json_file in input_dir.glob("*.json"):
            data = json.loads(json_file.read_text())
            clip_data = data["clip"]
            tracks = {k: np.array(v, dtype=np.float32) for k, v in clip_data.get("tracks", {}).items()}
            clip = AnimationClip(
                name=clip_data.get("name", json_file.stem),
                duration=clip_data.get("duration", 1.0),
                fps=clip_data.get("fps", 30),
                tracks=tracks,
                skeleton_hierarchy=clip_data.get("skeleton_hierarchy", []),
                events=clip_data.get("events", []),
                metadata=clip_data.get("metadata", {}),
            )
            asset = AnimationAsset(
                clip=clip,
                category=data.get("category", "custom"),
                tags=data.get("tags", []),
                loopable=data.get("loopable", True),
                speed=data.get("speed", 1.0),
                description=data.get("description", ""),
            )
            self.assets[clip.name] = asset

        log.info(f"Loaded animation library from {input_dir} ({len(self.assets)} animations)")