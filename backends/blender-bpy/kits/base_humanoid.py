"""Parametric clay-chibi humanoid generator and proportion solver.

Pure-Python proportion helpers (`compute_joint_positions`, `DEFAULT_BASELINE`) can be imported
outside Blender for unit tests and validation.
"""

from __future__ import annotations

import math
from typing import Any

DEFAULT_BASELINE: dict[str, Any] = {
    "id": "clay-chibi-default",
    "height": 1.1344,
    "headBodyRatio": 2.55,
    "aPoseDeg": 38.0,
    "legXRatio": 0.072,
    "ankleRatio": 0.08,
    "kneeRatio": 0.185,
    "hipRatio": 0.27,
    "waistRatio": 0.42,
    "chestRatio": 0.49,
    "shoulderRatio": 0.54,
    "neckRatio": 0.59,
    "headJointRatio": 0.62,
    "headCenterRatio": 0.785,
    "headWidthRatio": 0.34,
    "headDepthRatio": 0.32,
    "shoulderXRatio": 0.115,
    "upperArmRatio": 0.105,
    "forearmRatio": 0.100,
    "handRatio": 0.055,
}


def compute_joint_positions(baseline: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compute canonical joint coordinates in Blender space (+Z up, -Y forward, ground at Z=0)."""
    cfg = {**DEFAULT_BASELINE, **(baseline or {})}
    H = float(cfg["height"])
    rad = math.radians(float(cfg["aPoseDeg"]))
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)

    leg_x = H * float(cfg["legXRatio"])
    ankle_z = H * float(cfg["ankleRatio"])
    knee_z = H * float(cfg["kneeRatio"])
    hip_z = H * float(cfg["hipRatio"])
    waist_z = H * float(cfg["waistRatio"])
    chest_z = H * float(cfg["chestRatio"])
    shoulder_z = H * float(cfg["shoulderRatio"])
    neck_z = H * float(cfg["neckRatio"])
    head_joint_z = H * float(cfg["headJointRatio"])
    head_center_z = H * float(cfg["headCenterRatio"])

    sh_x = H * float(cfg["shoulderXRatio"])
    upper_len = H * float(cfg["upperArmRatio"])
    fore_len = H * float(cfg["forearmRatio"])
    hand_len = H * float(cfg["handRatio"])

    joints: dict[str, dict[str, list[float]]] = {
        "root": {"head": [0.0, 0.0, 0.0], "tail": [0.0, 0.0, hip_z * 0.45]},
        "hips": {"head": [0.0, 0.0, hip_z], "tail": [0.0, 0.0, waist_z]},
        "spine": {"head": [0.0, 0.0, waist_z], "tail": [0.0, 0.0, chest_z]},
        "chest": {"head": [0.0, 0.0, chest_z], "tail": [0.0, 0.0, neck_z]},
        "neck": {"head": [0.0, 0.0, neck_z], "tail": [0.0, 0.0, head_joint_z]},
        "head": {"head": [0.0, 0.0, head_joint_z], "tail": [0.0, 0.0, H * 0.94]},
    }

    for side, sign in (("L", 1.0), ("R", -1.0)):
        clav_start = [sign * sh_x * 0.35, 0.0, shoulder_z]
        sh_pos = [sign * sh_x, 0.0, shoulder_z]
        elb_pos = [
            sh_pos[0] + sign * upper_len * cos_a,
            0.0,
            sh_pos[2] - upper_len * sin_a,
        ]
        wri_pos = [
            elb_pos[0] + sign * fore_len * cos_a,
            -0.01 * H,
            elb_pos[2] - fore_len * sin_a,
        ]
        tip_pos = [
            wri_pos[0] + sign * hand_len * cos_a,
            -0.015 * H,
            wri_pos[2] - hand_len * sin_a,
        ]
        joints[f"shoulder.{side}"] = {"head": clav_start, "tail": sh_pos}
        joints[f"upper_arm.{side}"] = {"head": sh_pos, "tail": elb_pos}
        joints[f"forearm.{side}"] = {"head": elb_pos, "tail": wri_pos}
        joints[f"hand.{side}"] = {"head": wri_pos, "tail": tip_pos}

        joints[f"thigh.{side}"] = {"head": [sign * leg_x, 0.0, hip_z], "tail": [sign * leg_x, 0.0, knee_z]}
        joints[f"shin.{side}"] = {"head": [sign * leg_x, 0.0, knee_z], "tail": [sign * leg_x, 0.0, ankle_z]}
        joints[f"foot.{side}"] = {"head": [sign * leg_x, 0.0, ankle_z], "tail": [sign * leg_x, -0.075 * H, 0.02 * H]}

    exact_ratios = cfg.get("exactJointRatios")
    if isinstance(exact_ratios, dict) and exact_ratios:
        for bname, coords in exact_ratios.items():
            if isinstance(coords, dict) and "head" in coords and "tail" in coords:
                joints[bname] = {
                    "head": [float(c) * H for c in coords["head"]],
                    "tail": [float(c) * H for c in coords["tail"]],
                }
        hip_to_knee = abs(joints["thigh.L"]["head"][2] - joints["thigh.L"]["tail"][2])
    else:
        hip_to_knee = hip_z - knee_z

    return {
        "height": H,
        "headCenterZ": head_center_z,
        "headWidth": H * float(cfg["headWidthRatio"]),
        "headDepth": H * float(cfg["headDepthRatio"]),
        "hipToKnee": hip_to_knee,
        "aPoseRad": rad,
        "joints": joints,
    }


def _apply_smooth_and_subsurf(obj: Any, levels: int = 2) -> None:
    import bpy

    for poly in obj.data.polygons:
        poly.use_smooth = True
    mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod.levels = levels
    mod.render_levels = levels


def _create_bmesh_capsule(name: str, p0: tuple[float, float, float], p1: tuple[float, float, float], r0: float, r1: float, mat: Any, segments: int = 10, rings: int = 4, subsurf: int = 1) -> Any:
    import bpy
    import bmesh
    from mathutils import Vector, Matrix

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-6:
        axis = Vector((0, 0, 1))
        length = 0.01
    direction = axis.normalized()
    quat = direction.to_track_quat("Z", "Y")
    rot = quat.to_matrix().to_4x4()

    ring_verts = []
    # Bottom cap pole
    bottom_pole = bm.verts.new(v0 - direction * (r0 * 0.45))
    for i in range(rings):
        t = i / max(1, rings - 1)
        z = t * length
        r = r0 + (r1 - r0) * t
        verts = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            local = Vector((r * math.cos(ang), r * math.sin(ang), z))
            verts.append(bm.verts.new(v0 + (rot @ local)))
        ring_verts.append(verts)
    top_pole = bm.verts.new(v1 + direction * (r1 * 0.45))

    for s in range(segments):
        nxt = (s + 1) % segments
        bm.faces.new((bottom_pole, ring_verts[0][nxt], ring_verts[0][s]))
        for i in range(rings - 1):
            bm.faces.new((ring_verts[i][s], ring_verts[i][nxt], ring_verts[i + 1][nxt], ring_verts[i + 1][s]))
        bm.faces.new((ring_verts[-1][s], ring_verts[-1][nxt], top_pole))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    if mat is not None:
        obj.data.materials.append(mat)
    if subsurf > 0:
        _apply_smooth_and_subsurf(obj, levels=subsurf)
    else:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    return obj


def _create_rounded_hand(name: str, wrist: list[float], tip: list[float], side: str, H: float, mat: Any) -> Any:
    """Create simplified 5-finger rounded clay hand matching clay-chibi silhouette."""
    import bpy
    import bmesh
    from mathutils import Vector

    sign = 1.0 if side == "L" else -1.0
    w = Vector(wrist)
    t = Vector(tip)
    fwd = (t - w).normalized()
    up = Vector((0, 0, 1))
    palm_side = fwd.cross(up).normalized()
    palm_normal = palm_side.cross(fwd).normalized()

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()

    # Rounded clay palm
    palm_center = w + fwd * (0.018 * H)
    res_p = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=1.0)
    for v in res_p["verts"]:
        v.co = (
            palm_center
            + fwd * (v.co.x * 0.022 * H)
            + palm_side * (v.co.y * 0.021 * H)
            + palm_normal * (v.co.z * 0.014 * H)
        )

    # Four stubby rounded fingers
    finger_specs = [
        (-0.013 * H, 0.018 * H, 0.0062 * H, 0.020 * H),
        (-0.004 * H, 0.021 * H, 0.0065 * H, 0.023 * H),
        (0.005 * H, 0.020 * H, 0.0062 * H, 0.021 * H),
        (0.013 * H, 0.017 * H, 0.0058 * H, 0.018 * H),
    ]
    for offset_y, forward_off, rad, flen in finger_specs:
        base = palm_center + palm_side * (sign * offset_y) + fwd * (forward_off * 0.55)
        res = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=1.0)
        for v in res["verts"]:
            v.co = (
                base
                + fwd * ((v.co.z * 0.5 + 0.5) * flen)
                + palm_side * (v.co.x * rad)
                + palm_normal * (v.co.y * rad * 0.92)
            )

    # Rounded thumb pointing slightly forward (-Y in Blender)
    thumb_base = palm_center + palm_side * (sign * -0.014 * H) + fwd * (0.004 * H)
    thumb_dir = (fwd * 0.55 + Vector((0, -0.75, 0)) + palm_side * (-sign * 0.35)).normalized()
    thumb_side = thumb_dir.cross(up).normalized()
    thumb_norm = thumb_side.cross(thumb_dir).normalized()
    res_t = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=1.0)
    for v in res_t["verts"]:
        v.co = (
            thumb_base
            + thumb_dir * ((v.co.z * 0.5 + 0.5) * 0.020 * H)
            + thumb_side * (v.co.x * 0.0065 * H)
            + thumb_norm * (v.co.y * 0.0065 * H)
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    if mat is not None:
        obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def _build_facial_features_with_morphs(
    head_center: tuple[float, float, float],
    head_rx: float,
    head_ry: float,
    head_rz: float,
    *,
    eye_mat: Any,
    brow_mat: Any,
    blush_mat: Any,
    mouth_mat: Any,
    skin_mat: Any,
) -> Any:
    """Create 3D clay facial features (eyes, lids, brows, blush, mouth) with Shape Keys for glTF morphs."""
    import bpy
    import bmesh
    from mathutils import Vector

    mesh = bpy.data.meshes.new("Face_Features")
    obj = bpy.data.objects.new("Face_Features", mesh)
    bpy.context.collection.objects.link(obj)
    for m in (eye_mat, brow_mat, blush_mat, mouth_mat, skin_mat):
        obj.data.materials.append(m)

    bm = bmesh.new()
    cx, cy, cz = head_center
    front_y = cy - head_ry * 0.94

    groups: dict[str, list[Any]] = {
        "eye_L": [],
        "eye_R": [],
        "lid_L": [],
        "lid_R": [],
        "brow_L": [],
        "brow_R": [],
        "blush": [],
        "mouth": [],
    }

    def add_ellipsoid(group_key: str, mat_idx: int, pos: Vector, radii: tuple[float, float, float]) -> None:
        res = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=1.0)
        vset = set(res["verts"])
        for v in res["verts"]:
            v.co = Vector((pos.x + v.co.x * radii[0], pos.y + v.co.y * radii[1], pos.z + v.co.z * radii[2]))
        for f in bm.faces:
            if all(fv in vset for fv in f.verts):
                f.material_index = mat_idx
                f.smooth = True
        groups[group_key].extend(res["verts"])

    # Eyes & upper blink lids (initially tucked inside upper eye socket)
    eye_x = head_rx * 0.30
    eye_z = cz - head_rz * 0.04
    eye_y = front_y + head_ry * 0.02
    for side, sign in (("L", 1.0), ("R", -1.0)):
        ex = cx + sign * eye_x
        add_ellipsoid(f"eye_{side}", 0, Vector((ex, eye_y, eye_z)), (head_rx * 0.072, head_ry * 0.055, head_rz * 0.095))
        add_ellipsoid(f"lid_{side}", 4, Vector((ex, eye_y - head_ry * 0.015, eye_z + head_rz * 0.095)), (head_rx * 0.088, head_ry * 0.055, head_rz * 0.018))
        add_ellipsoid(f"brow_{side}", 1, Vector((ex, eye_y - head_ry * 0.015, eye_z + head_rz * 0.21)), (head_rx * 0.092, head_ry * 0.032, head_rz * 0.028))
        add_ellipsoid("blush", 2, Vector((cx + sign * head_rx * 0.48, eye_y + head_ry * 0.045, eye_z - head_rz * 0.14)), (head_rx * 0.125, head_ry * 0.035, head_rz * 0.068))

    # Gentle clay arc smile placed clearly outside cheek bulge
    mouth_z = cz - head_rz * 0.28
    mouth_y = front_y - head_ry * 0.015
    for i in range(5):
        t = (i - 2) / 2.0
        mx = cx + t * head_rx * 0.10
        mz = mouth_z + (t * t) * head_rz * 0.028
        add_ellipsoid("mouth", 3, Vector((mx, mouth_y, mz)), (head_rx * 0.028, head_ry * 0.028, head_rz * 0.020))

    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    group_indices = {k: [v.index for v in verts] for k, verts in groups.items()}
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Build glTF Shape Keys matching core/runtime/expression-drivers/morph-target-driver.mjs
    basis = obj.shape_key_add(name="Basis", from_mix=False)
    basis_co = [v.co.copy() for v in basis.data]

    def make_key(key_name: str, transform_fn: Any) -> None:
        sk = obj.shape_key_add(name=key_name, from_mix=False)
        for idx, v in enumerate(sk.data):
            v.co = basis_co[idx].copy()
        for gname, idxs in group_indices.items():
            for vi in idxs:
                sk.data[vi].co = transform_fn(gname, basis_co[vi].copy())

    def blink_fn(gname: str, co: Vector) -> Vector:
        if gname.startswith("lid_"):
            co.z -= head_rz * 0.105
            co.y -= head_ry * 0.020
        elif gname.startswith("eye_"):
            co.y += head_ry * 0.035
        return co

    make_key("blink", blink_fn)
    make_key("closed", blink_fn)

    def happy_fn(gname: str, co: Vector) -> Vector:
        if gname.startswith("lid_"):
            co.z -= head_rz * 0.085
            co.y -= head_ry * 0.015
        elif gname.startswith("brow_"):
            co.z += head_rz * 0.045
        elif gname == "mouth":
            dx = (co.x - cx) / max(1e-5, head_rx)
            co.z += abs(dx) * head_rz * 0.18
        elif gname == "blush":
            co.y -= head_ry * 0.015
        return co

    make_key("happy", happy_fn)

    def angry_fn(gname: str, co: Vector) -> Vector:
        if gname == "brow_L":
            dx = (co.x - (cx + eye_x)) / max(1e-5, head_rx)
            co.z += dx * head_rz * 0.25
        elif gname == "brow_R":
            dx = (co.x - (cx - eye_x)) / max(1e-5, head_rx)
            co.z -= dx * head_rz * 0.25
        elif gname == "mouth":
            dx = (co.x - cx) / max(1e-5, head_rx)
            co.z -= (dx * dx) * head_rz * 2.2
        return co

    make_key("angry", angry_fn)

    def sad_fn(gname: str, co: Vector) -> Vector:
        if gname == "brow_L":
            dx = (co.x - (cx + eye_x)) / max(1e-5, head_rx)
            co.z -= dx * head_rz * 0.25
        elif gname == "brow_R":
            dx = (co.x - (cx - eye_x)) / max(1e-5, head_rx)
            co.z += dx * head_rz * 0.25
        elif gname == "mouth":
            dx = (co.x - cx) / max(1e-5, head_rx)
            co.z -= (dx * dx) * head_rz * 1.6
        return co

    make_key("sad", sad_fn)

    def surprised_fn(gname: str, co: Vector) -> Vector:
        if gname.startswith("brow_"):
            co.z += head_rz * 0.075
        elif gname.startswith("eye_"):
            co.y -= head_ry * 0.015
        elif gname == "mouth":
            co.z -= head_rz * 0.03
        return co

    make_key("surprised", surprised_fn)
    return obj


def build_base_humanoid(
    baseline: dict[str, Any] | None = None,
    *,
    skin_mat: Any = None,
    eye_mat: Any = None,
    brow_mat: Any = None,
    blush_mat: Any = None,
    mouth_mat: Any = None,
) -> dict[str, Any]:
    """Build parametric rounded clay-chibi body parts and return object registry + joint metrics."""
    import bpy
    import bmesh
    from mathutils import Vector

    from .material_kit import create_clay_material

    info = compute_joint_positions(baseline)
    H = info["height"]
    j = info["joints"]

    skin_mat = skin_mat or create_clay_material("Mat_Skin", "#f4d7c3", roughness=0.76, subsurface=0.05)
    eye_mat = eye_mat or create_clay_material("Mat_Eye", "#2d201a", roughness=0.55, subsurface=0.0)
    brow_mat = brow_mat or create_clay_material("Mat_Brow", "#6e4735", roughness=0.78, subsurface=0.0)
    blush_mat = blush_mat or create_clay_material("Mat_Blush", "#ee9b8a", roughness=0.82, subsurface=0.02)
    mouth_mat = mouth_mat or create_clay_material("Mat_Mouth", "#8d4e43", roughness=0.78, subsurface=0.0)

    parts: dict[str, Any] = {}

    # 1. Head sphere sculpted into plump clay chibi oval
    head_rx = info["headWidth"] * 0.50
    head_ry = info["headDepth"] * 0.50
    head_rz = (H - j["head"]["head"][2]) * 0.44
    head_center = (0.0, -0.01 * H, info["headCenterZ"])

    head_mesh = bpy.data.meshes.new("Head")
    head_obj = bpy.data.objects.new("Head", head_mesh)
    bpy.context.collection.objects.link(head_obj)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
    for v in bm.verts:
        cheek_bulge = 1.0 + 0.06 * max(0.0, -v.co.z) * (1.0 - abs(v.co.y) * 0.5)
        v.co = Vector((
            head_center[0] + v.co.x * head_rx * cheek_bulge,
            head_center[1] + v.co.y * head_ry,
            head_center[2] + v.co.z * head_rz,
        ))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(head_mesh)
    bm.free()
    head_obj.data.materials.append(skin_mat)
    _apply_smooth_and_subsurf(head_obj, levels=1)
    parts["Head"] = head_obj

    # Soft nose bean + rounded side ears
    parts["Nose"] = _create_bmesh_capsule(
        "Nose",
        (0.0, head_center[1] - head_ry * 0.99, head_center[2] - head_rz * 0.14),
        (0.0, head_center[1] - head_ry * 0.99, head_center[2] - head_rz * 0.11),
        0.016 * H,
        0.016 * H,
        skin_mat,
        segments=10,
        rings=3,
    )
    for side, sign in (("L", 1.0), ("R", -1.0)):
        parts[f"Ear_{side}"] = _create_bmesh_capsule(
            f"Ear_{side}",
            (sign * head_rx * 0.96, head_center[1] + 0.01 * H, head_center[2] - head_rz * 0.10),
            (sign * head_rx * 0.96, head_center[1] + 0.01 * H, head_center[2] - head_rz * 0.02),
            0.032 * H,
            0.032 * H,
            skin_mat,
            segments=10,
            rings=3,
        )

    # 2. 3D clay facial features with Shape Keys
    parts["Face_Features"] = _build_facial_features_with_morphs(
        head_center,
        head_rx,
        head_ry,
        head_rz,
        eye_mat=eye_mat,
        brow_mat=brow_mat,
        blush_mat=blush_mat,
        mouth_mat=mouth_mat,
        skin_mat=skin_mat,
    )

    # 3. Neck & Torso core
    parts["Neck"] = _create_bmesh_capsule(
        "Neck",
        tuple(j["neck"]["head"]),
        tuple(j["head"]["head"]),
        0.052 * H,
        0.048 * H,
        skin_mat,
        segments=10,
        rings=3,
        subsurf=0,
    )
    parts["Torso_Base"] = _create_bmesh_capsule(
        "Torso_Base",
        tuple(j["hips"]["head"]),
        tuple(j["chest"]["tail"]),
        0.115 * H,
        0.102 * H,
        skin_mat,
        segments=10,
        rings=4,
        subsurf=0,
    )

    # 4. Arms, Hands, Legs (with smooth joint segmentation)
    for side in ("L", "R"):
        parts[f"Arm_{side}"] = _create_bmesh_capsule(
            f"Arm_{side}",
            tuple(j[f"upper_arm.{side}"]["head"]),
            tuple(j[f"forearm.{side}"]["tail"]),
            0.036 * H,
            0.028 * H,
            skin_mat,
            segments=10,
            rings=5,
            subsurf=0,
        )
        parts[f"Hand_{side}"] = _create_rounded_hand(
            f"Hand_{side}",
            j[f"hand.{side}"]["head"],
            j[f"hand.{side}"]["tail"],
            side,
            H,
            skin_mat,
        )
        parts[f"Leg_{side}"] = _create_bmesh_capsule(
            f"Leg_{side}",
            tuple(j[f"thigh.{side}"]["head"]),
            tuple(j[f"shin.{side}"]["tail"]),
            0.048 * H,
            0.038 * H,
            skin_mat,
            segments=10,
            rings=5,
            subsurf=0,
        )

    return {
        "metrics": info,
        "headCenter": head_center,
        "headRadii": (head_rx, head_ry, head_rz),
        "parts": parts,
    }
