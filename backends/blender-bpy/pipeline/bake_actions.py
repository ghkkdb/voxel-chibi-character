"""Bake reusable Idle, Rig_Test, and optional Menu/Seated actions onto the Blender Armature."""

from __future__ import annotations

import math
from typing import Any


def _ease(value: float) -> float:
    t = max(0.0, min(1.0, value))
    return t * t * (3.0 - 2.0 * t)


def compute_sit_root_offset_blender(hip_to_knee: float, bend_deg: float) -> tuple[float, float, float]:
    """Compute Blender-space (+Z up, -Y forward) root translation so feet remain planted while sitting."""
    if hip_to_knee <= 0:
        raise ValueError("hip_to_knee must be positive")
    rad = math.radians(bend_deg)
    return (0.0, hip_to_knee * math.sin(rad), hip_to_knee * (math.cos(rad) - 1.0))


def _world_euler_to_bone_local_quat(pose_bone: Any, world_deg_xyz: tuple[float, float, float]) -> Any:
    """Convert canonical glTF-axis Euler (degrees: X pitch, Y yaw, Z roll) to Blender pose-bone local quaternion."""
    from mathutils import Euler, Matrix

    rx, ry, rz = [math.radians(a) for a in world_deg_xyz]
    # Basis mapping Blender (+X left, -Y forward, +Z up) -> glTF (+X left, +Y up, +Z forward)
    b_to_gltf = Matrix(((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)))
    m_gltf = Euler((rx, ry, rz), "XYZ").to_matrix()
    m_world = b_to_gltf.inverted() @ m_gltf @ b_to_gltf
    rest_rot = pose_bone.bone.matrix_local.to_3x3()
    m_local = rest_rot.inverted() @ m_world @ rest_rot
    return m_local.to_quaternion()


def _create_action_clip(
    arm_obj: Any,
    name: str,
    duration_sec: float,
    fps: int,
    tracks: list[tuple[str, str, Any]],
) -> Any:
    import bpy
    from mathutils import Vector

    action = bpy.data.actions.new(name=name)
    arm_obj.animation_data_create()
    arm_obj.animation_data.action = action

    total_frames = max(2, int(round(duration_sec * fps)) + 1)
    for f in range(total_frames):
        t = (f / (total_frames - 1)) * duration_sec
        frame = 1 + f
        for bone_name, kind, fn in tracks:
            pb = arm_obj.pose.bones.get(bone_name)
            if pb is None:
                continue
            if kind == "translation":
                # fn returns glTF-space [dx, dy_up, dz_fwd]; convert to Blender [dx, -dz_fwd, dy_up]
                gx, gy, gz = fn(t)
                pb.location = Vector((gx, -gz, gy))
                pb.keyframe_insert(data_path="location", frame=frame)
            else:
                val = fn(t)
                if kind == "x":
                    xyz = (val, 0.0, 0.0)
                elif kind == "y":
                    xyz = (0.0, val, 0.0)
                elif kind == "z":
                    xyz = (0.0, 0.0, val)
                else:
                    xyz = tuple(val)
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = _world_euler_to_bone_local_quat(pb, xyz)
                pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)

    # Reset pose after sampling and stash action on NLA track for multi-clip glTF export
    for pb in arm_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)

    nla = arm_obj.animation_data.nla_tracks.new()
    nla.name = name
    nla.strips.new(name=name, start=1, action=action)
    arm_obj.animation_data.action = None
    return action


def bake_standard_actions(
    arm_obj: Any,
    hip_to_knee: float,
    *,
    fps: int = 24,
    include_menu_actions: bool = False,
) -> list[str]:
    """Bake Idle, Rig_Test, and optional menu-actions clips into Armature NLA tracks."""
    baked: list[str] = []

    arm_l = arm_obj.data.bones.get("upper_arm.L")
    relax_deg = 0.0
    if arm_l is not None:
        v = (arm_l.tail_local - arm_l.head_local).normalized()
        cur_deg = math.degrees(math.atan2(abs(v.x), max(1e-5, -v.z)))
        relax_deg = max(0.0, min(32.0, cur_deg - 26.0))

    idle_tracks: list[tuple[str, str, Any]] = [
        ("head", "y", lambda t: 2.2 * math.sin(math.pi * t / 2.0)),
        ("chest", "x", lambda t: 1.5 * math.sin(math.pi * t / 2.0)),
        ("upper_arm.L", "z", lambda t, r=relax_deg: -r + 1.4 * math.sin(math.pi * t / 2.0 + 0.8)),
        ("upper_arm.R", "z", lambda t, r=relax_deg: r - 1.4 * math.sin(math.pi * t / 2.0 + 2.0)),
    ]
    if relax_deg > 10.0:
        idle_tracks.extend(
            [
                ("forearm.L", "x", lambda t: -12.0 - 1.5 * math.sin(math.pi * t / 2.0 + 0.8)),
                ("forearm.R", "x", lambda t: -12.0 - 1.5 * math.sin(math.pi * t / 2.0 + 2.0)),
            ]
        )

    _create_action_clip(
        arm_obj,
        "Idle",
        4.0,
        fps,
        idle_tracks,
    )
    baked.append("Idle")

    _create_action_clip(
        arm_obj,
        "Rig_Test",
        2.0,
        fps,
        [
            ("head", "y", lambda t: 14.0 * math.sin(math.pi * t)),
            ("upper_arm.L", "z", lambda t: -22.0 * math.sin(math.pi * t)),
            ("upper_arm.R", "z", lambda t: 22.0 * math.sin(math.pi * t)),
            ("forearm.L", "y", lambda t: -32.0 * (math.sin(math.pi * t) ** 2)),
            ("forearm.R", "y", lambda t: 32.0 * (math.sin(math.pi * t) ** 2)),
            ("thigh.L", "x", lambda t: 16.0 * math.sin(math.pi * t)),
            ("thigh.R", "x", lambda t: -16.0 * math.sin(math.pi * t)),
            ("shin.L", "x", lambda t: 22.0 * (math.sin(math.pi * t) ** 2)),
            ("shin.R", "x", lambda t: 22.0 * (math.sin(math.pi * t) ** 2)),
            ("foot.L", "x", lambda t: 8.0 * math.sin(math.pi * t)),
            ("foot.R", "x", lambda t: 8.0 * math.sin(math.pi * t)),
        ],
    )
    baked.append("Rig_Test")

    if include_menu_actions:
        read_dur = 4.5
        sit_dur = 1.5
        lift = lambda t: _ease(t / 0.85) * _ease((read_dur - t) / 0.8)
        scan = lambda t: 12.0 * lift(t) * math.sin((t - 0.7) * 2.4)
        bend_sit = lambda t: 88.0 * _ease(t / 1.25)

        _create_action_clip(
            arm_obj,
            "Read_Menu",
            read_dur,
            fps,
            [
                ("head", "xyz", lambda t: (22.0 * lift(t), scan(t), -2.0 * lift(t))),
                ("upper_arm.L", "xyz", lambda t: (-26.0 * lift(t), -16.0 * lift(t), -8.0 * lift(t))),
                ("upper_arm.R", "xyz", lambda t: (-26.0 * lift(t), 16.0 * lift(t), 8.0 * lift(t))),
                ("forearm.L", "y", lambda t: -42.0 * lift(t)),
                ("forearm.R", "y", lambda t: 42.0 * lift(t)),
            ],
        )
        baked.append("Read_Menu")

        def sit_root_gltf(t: float) -> tuple[float, float, float]:
            bx, by, bz = compute_sit_root_offset_blender(hip_to_knee, bend_sit(t))
            # Convert Blender offset back to glTF [x, z_up, -y_fwd] for generic writer
            return (bx, bz, -by)

        _create_action_clip(
            arm_obj,
            "Sit_Down",
            sit_dur,
            fps,
            [
                ("root", "translation", sit_root_gltf),
                ("spine", "x", lambda t: 10.0 * _ease(t / 0.85) - 6.0 * _ease((t - 0.7) / 0.55)),
                ("head", "x", lambda t: 6.0 * _ease(t / 0.65) - 6.0 * _ease((t - 0.7) / 0.55)),
                ("thigh.L", "x", lambda t: -bend_sit(t)),
                ("thigh.R", "x", lambda t: -bend_sit(t)),
                ("shin.L", "x", bend_sit),
                ("shin.R", "x", bend_sit),
            ],
        )
        baked.append("Sit_Down")

        _create_action_clip(
            arm_obj,
            "Sit_Read_Menu",
            sit_dur + read_dur,
            fps,
            [
                ("root", "translation", sit_root_gltf),
                ("thigh.L", "x", lambda t: -bend_sit(t)),
                ("thigh.R", "x", lambda t: -bend_sit(t)),
                ("shin.L", "x", bend_sit),
                ("shin.R", "x", bend_sit),
                ("head", "xyz", lambda t: (20.0 * lift(t - sit_dur), scan(t - sit_dur), 0.0)),
                ("upper_arm.L", "xyz", lambda t: (-26.0 * lift(t - sit_dur), -16.0 * lift(t - sit_dur), 0.0)),
                ("upper_arm.R", "xyz", lambda t: (-26.0 * lift(t - sit_dur), 16.0 * lift(t - sit_dur), 0.0)),
                ("forearm.L", "y", lambda t: -42.0 * lift(t - sit_dur)),
                ("forearm.R", "y", lambda t: 42.0 * lift(t - sit_dur)),
            ],
        )
        baked.append("Sit_Read_Menu")

    return baked
