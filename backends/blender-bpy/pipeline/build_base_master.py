"""Generate the sculpted clay-chibi base mannequin (.blend + 2x2 preview PNG).

Run headless via Blender:
    blender --background --factory-startup --python-exit-code 1 \
        --python backends/blender-bpy/pipeline/build_base_master.py -- \
        --baseline styles/clay-chibi/assets/clay-chibi-baseline.json \
        --output styles/clay-chibi/assets/base-master.blend \
        --preview styles/clay-chibi/assets/base-master-preview.png
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
import tempfile
from typing import Any

_PIPELINE_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _PIPELINE_DIR.parent
_REPO_ROOT = _BACKEND_ROOT.parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))


DEFAULT_HUNYUAN_GLB = _REPO_ROOT / "styles" / "clay-chibi" / "assets" / "base-mannequin-hunyuan.glb"

HUNYUAN_EXACT_JOINT_RATIOS: dict[str, dict[str, list[float]]] = {
    "root": {"head": [0.0, 0.0, 0.0], "tail": [0.0, 0.0, 0.05]},
    "hips": {"head": [0.0, 0.012, 0.235], "tail": [0.0, 0.010, 0.340]},
    "spine": {"head": [0.0, 0.010, 0.340], "tail": [0.0, 0.012, 0.440]},
    "chest": {"head": [0.0, 0.012, 0.440], "tail": [0.0, 0.015, 0.545]},
    "neck": {"head": [0.0, 0.012, 0.545], "tail": [0.0, 0.005, 0.605]},
    "head": {"head": [0.0, 0.005, 0.605], "tail": [0.0, 0.0, 0.990]},
    "shoulder.L": {"head": [0.045, 0.025, 0.515], "tail": [0.125, 0.036, 0.505]},
    "upper_arm.L": {"head": [0.125, 0.036, 0.505], "tail": [0.205, 0.033, 0.452]},
    "forearm.L": {"head": [0.205, 0.033, 0.452], "tail": [0.278, 0.020, 0.382]},
    "hand.L": {"head": [0.278, 0.020, 0.382], "tail": [0.365, 0.004, 0.368]},
    "shoulder.R": {"head": [-0.045, 0.025, 0.515], "tail": [-0.125, 0.036, 0.505]},
    "upper_arm.R": {"head": [-0.125, 0.036, 0.505], "tail": [-0.205, 0.033, 0.452]},
    "forearm.R": {"head": [-0.205, 0.033, 0.452], "tail": [-0.278, 0.020, 0.382]},
    "hand.R": {"head": [-0.278, 0.020, 0.382], "tail": [-0.365, 0.004, 0.368]},
    "thigh.L": {"head": [0.073, 0.015, 0.235], "tail": [0.071, 0.012, 0.145]},
    "shin.L": {"head": [0.071, 0.012, 0.145], "tail": [0.069, 0.016, 0.055]},
    "foot.L": {"head": [0.069, 0.016, 0.055], "tail": [0.069, -0.055, 0.022]},
    "thigh.R": {"head": [-0.073, 0.015, 0.235], "tail": [-0.071, 0.012, 0.145]},
    "shin.R": {"head": [-0.071, 0.012, 0.145], "tail": [-0.069, 0.016, 0.055]},
    "foot.R": {"head": [-0.069, 0.016, 0.055], "tail": [-0.069, -0.055, 0.022]},
}


def _load_baseline(baseline_path: Path, *, use_hunyuan: bool | None = None) -> dict[str, Any]:
    data = json.loads(baseline_path.read_text(encoding="utf-8"))
    master = dict(data)
    if use_hunyuan is None:
        use_hunyuan = DEFAULT_HUNYUAN_GLB.is_file()
    if use_hunyuan:
        master["aPoseDeg"] = 45.0
        master["shoulderRatio"] = 0.505
        master["shoulderXRatio"] = 0.125
        master["legXRatio"] = 0.071
        master["headCenterRatio"] = 0.800
        master["headWidthRatio"] = 0.336
        master["headDepthRatio"] = 0.350
        master["noseZRatio"] = 0.7134
        master["exactJointRatios"] = HUNYUAN_EXACT_JOINT_RATIOS
    else:
        master["aPoseDeg"] = 42.0
        master["shoulderRatio"] = 0.525
        master["shoulderXRatio"] = 0.095
    return master


def _create_temp_capsule_mesh(
    bm: Any,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    r0: float,
    r1: float,
    segments: int = 16,
    rings: int = 6,
) -> None:
    """Create a true hemisphere-capped capsule inside bmesh (no sharp cylinder rims)."""
    from mathutils import Vector

    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-6:
        axis = Vector((0.0, 0.0, 1.0))
        length = 0.002
    direction = axis.normalized()
    rot = direction.to_track_quat("Z", "Y").to_matrix().to_4x4()

    profile: list[tuple[float, float]] = []
    cap_steps = 3
    for c in range(cap_steps, 0, -1):
        theta = (c / (cap_steps + 1)) * (math.pi * 0.5)
        profile.append((-math.sin(theta) * r0, math.cos(theta) * r0))
    for i in range(rings):
        t = i / max(1, rings - 1)
        profile.append((t * length, r0 + (r1 - r0) * t))
    for c in range(1, cap_steps + 1):
        theta = (c / (cap_steps + 1)) * (math.pi * 0.5)
        profile.append((length + math.sin(theta) * r1, math.cos(theta) * r1))

    ring_verts: list[list[Any]] = []
    bottom_pole = bm.verts.new(v0 - direction * r0)
    for z, r in profile:
        ring: list[Any] = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            local = Vector((r * math.cos(ang), r * math.sin(ang), z))
            ring.append(bm.verts.new(v0 + (rot @ local)))
        ring_verts.append(ring)
    top_pole = bm.verts.new(v1 + direction * r1)

    for s in range(segments):
        nxt = (s + 1) % segments
        bm.faces.new((bottom_pole, ring_verts[0][nxt], ring_verts[0][s]))
        for i in range(len(ring_verts) - 1):
            bm.faces.new((ring_verts[i][s], ring_verts[i][nxt], ring_verts[i + 1][nxt], ring_verts[i + 1][s]))
        bm.faces.new((ring_verts[-1][s], ring_verts[-1][nxt], top_pole))


def _add_ellipsoid_to_bm(
    bm: Any,
    center: tuple[float, float, float],
    radii: tuple[float, float, float],
    *,
    rot_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
    u_segments: int = 20,
    v_segments: int = 14,
) -> list[Any]:
    import bmesh
    from mathutils import Euler, Matrix, Vector

    res = bmesh.ops.create_uvsphere(bm, u_segments=u_segments, v_segments=v_segments, radius=1.0)
    verts = res["verts"]
    rot_mat = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    cx, cy, cz = center
    rx, ry, rz = radii
    for v in verts:
        p = Vector((v.co.x * rx, v.co.y * ry, v.co.z * rz))
        p = rot_mat @ p
        v.co = Vector((cx + p.x, cy + p.y, cz + p.z))
    return verts


def _add_tapered_arc_tube_to_bm(
    bm: Any,
    points: list[tuple[float, float, float]],
    base_radius: float,
    segments: int = 10,
) -> list[Any]:
    """Sweep a smooth circular clay tube with hemispherical tapered tips inside bmesh."""
    from mathutils import Vector

    pts = [Vector(p) for p in points]
    n = len(pts)
    if n < 2:
        return []

    created_verts: list[Any] = []
    ring_verts: list[list[Any]] = []
    prev_up = Vector((0.0, 1.0, 0.0))

    for idx, pt in enumerate(pts):
        if idx == 0:
            tangent = (pts[1] - pts[0]).normalized()
        elif idx == n - 1:
            tangent = (pts[-1] - pts[-2]).normalized()
        else:
            tangent = (pts[idx + 1] - pts[idx - 1]).normalized()

        # Construct orthonormal frame perpendicular to tangent
        if abs(tangent.dot(prev_up)) > 0.92:
            prev_up = Vector((0.0, 0.0, 1.0)) if abs(tangent.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        side = tangent.cross(prev_up).normalized()
        up = side.cross(tangent).normalized()
        prev_up = up

        t = idx / max(1, n - 1)
        taper = math.sin(math.pi * (0.12 + 0.76 * t))
        r = base_radius * max(0.32, taper)

        ring: list[Any] = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            offset = (side * math.cos(ang) + up * math.sin(ang)) * r
            v = bm.verts.new(pt + offset)
            ring.append(v)
            created_verts.append(v)
        ring_verts.append(ring)

    start_dir = (pts[0] - pts[1]).normalized()
    end_dir = (pts[-1] - pts[-2]).normalized()
    cap_start = bm.verts.new(pts[0] + start_dir * (base_radius * 0.45))
    cap_end = bm.verts.new(pts[-1] + end_dir * (base_radius * 0.45))
    created_verts.extend([cap_start, cap_end])

    for s in range(segments):
        nxt = (s + 1) % segments
        bm.faces.new((cap_start, ring_verts[0][nxt], ring_verts[0][s]))
        for i in range(len(ring_verts) - 1):
            bm.faces.new((ring_verts[i][s], ring_verts[i][nxt], ring_verts[i + 1][nxt], ring_verts[i + 1][s]))
        bm.faces.new((ring_verts[-1][s], ring_verts[-1][nxt], cap_end))

    return created_verts


def _add_fanned_hand_to_bm(
    bm: Any,
    wrist: list[float],
    tip: list[float],
    side: str,
    H: float,
) -> None:
    """Build a sculpted plump clay palm + 5 separated fanned fingers oriented in A-pose."""
    from mathutils import Vector

    sign = 1.0 if side == "L" else -1.0
    w_vec = Vector(wrist)
    t_vec = Vector(tip)
    fwd = t_vec - w_vec
    if fwd.length < 1e-6:
        fwd = Vector((sign * 0.65, 0.0, -0.75))
    fwd.normalize()

    # Keep palm back facing mostly outward-forward, fingers fanning front(-Y) to back(+Y)
    lat = Vector((0.0, -1.0, 0.0))  # Front direction (-Y) -> thumb lies toward front!
    normal = fwd.cross(lat).normalized()
    lat = normal.cross(fwd).normalized()  # Orthogonalize front axis in palm plane

    # Palm ellipsoid: plump rounded pad
    palm_center = w_vec + fwd * (0.020 * H) + lat * (0.001 * H)
    # Transform local basis (x along fwd, y along lat, z along normal) into vertices manually
    import bmesh

    palm_res = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
    for v in palm_res["verts"]:
        local_x = v.co.x * (0.023 * H)
        local_y = v.co.y * (0.029 * H)
        local_z = v.co.z * (0.016 * H)
        v.co = palm_center + fwd * local_x + lat * local_y + normal * local_z

    # Four splayed fingers (index -> pinky): generous angular separation so tips stay crisp after remesh
    finger_specs = [
        # (splay_deg_in_palm, curl_deg_toward_body, base_lat, length, r_base, r_tip)
        (30.0, 9.0, 0.021 * H, 0.032 * H, 0.0076 * H, 0.0062 * H),   # Index
        (9.0, 11.0, 0.007 * H, 0.035 * H, 0.0078 * H, 0.0063 * H),   # Middle
        (-12.0, 11.0, -0.007 * H, 0.032 * H, 0.0075 * H, 0.0060 * H),# Ring
        (-33.0, 8.0, -0.020 * H, 0.026 * H, 0.0068 * H, 0.0055 * H), # Pinky
    ]
    for splay_deg, curl_deg, lat_off, f_len, r0, r1 in finger_specs:
        sa = math.radians(splay_deg)
        ca = math.radians(curl_deg)
        f_dir = (fwd * math.cos(sa) + lat * math.sin(sa) - normal * math.sin(ca) * sign).normalized()
        p0 = w_vec + fwd * (0.030 * H) + lat * lat_off
        p1 = p0 + f_dir * f_len
        _create_temp_capsule_mesh(bm, tuple(p0), tuple(p1), r0, r1, segments=10, rings=4)

    # Plump opposable thumb projecting gently forward-inward toward thigh
    t_dir = (fwd * 0.52 + lat * 0.82 - normal * (0.20 * sign)).normalized()
    thumb_p0 = w_vec + fwd * (0.014 * H) + lat * (0.022 * H) - normal * (0.004 * sign * H)
    thumb_p1 = thumb_p0 + t_dir * (0.029 * H)
    _create_temp_capsule_mesh(
        bm,
        tuple(thumb_p0),
        tuple(thumb_p1),
        0.0086 * H,
        0.0068 * H,
        segments=10,
        rings=4,
    )


def build_sculpted_base_body(
    baseline: dict[str, Any],
    skin_mat: Any,
    target_tris: int = 5800,
) -> tuple[Any, dict[str, Any], tuple[float, float, float], tuple[float, float, float]]:
    """Build a unified, watertight, seamless clay bare mannequin via Voxel Remesh + Smooth + Decimate."""
    import bpy
    import bmesh
    from mathutils import Vector

    from kits.base_humanoid import compute_joint_positions

    info = compute_joint_positions(baseline)
    H = info["height"]
    j = info["joints"]

    head_rx = info["headWidth"] * 0.50
    head_ry = info["headDepth"] * 0.50
    head_rz = (H - j["head"]["head"][2]) * 0.44
    head_center = (0.0, -0.01 * H, info["headCenterZ"])

    mesh = bpy.data.meshes.new("Base_Body_Raw")
    obj = bpy.data.objects.new("Base_Body", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # 1. Plump clay head with chubby cheek bulge
    res_head = bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=20, radius=1.0)
    for v in res_head["verts"]:
        cheek_bulge = 1.0 + 0.068 * max(0.0, -v.co.z) * (1.0 - abs(v.co.y) * 0.45)
        v.co = Vector((
            head_center[0] + v.co.x * head_rx * cheek_bulge,
            head_center[1] + v.co.y * head_ry,
            head_center[2] + v.co.z * head_rz,
        ))

    # Soft seamless button nose melted into face center
    _add_ellipsoid_to_bm(
        bm,
        (0.0, head_center[1] - head_ry * 0.955, head_center[2] - head_rz * 0.13),
        (0.014 * H, 0.011 * H, 0.011 * H),
        u_segments=12,
        v_segments=10,
    )

    # Vertical rounded ears sitting smoothly at head sides without protruding too far
    for side, sign in (("L", 1.0), ("R", -1.0)):
        _add_ellipsoid_to_bm(
            bm,
            (sign * head_rx * 0.97, head_center[1] + 0.016 * H, head_center[2] - head_rz * 0.06),
            (0.025 * H, 0.030 * H, 0.042 * H),
            rot_euler=(0.0, sign * 0.14, -sign * 0.14),
            u_segments=14,
            v_segments=10,
        )

    # 2. Neck & organic pear-shaped chibi trunk (smooth sloping shoulders, zero shelves)
    hip_z = j["hips"]["head"][2]
    chest_top_z = j["chest"]["tail"][2]
    _create_temp_capsule_mesh(
        bm,
        (0.0, -0.008 * H, chest_top_z - 0.025 * H),
        (0.0, -0.010 * H, j["head"]["head"][2] + 0.035 * H),
        0.056 * H,
        0.050 * H,
        segments=16,
        rings=4,
    )
    # Continuous smooth pear capsule from hip center up into upper chest dome
    _create_temp_capsule_mesh(
        bm,
        (0.0, -0.002 * H, hip_z + 0.035 * H),
        (0.0, -0.006 * H, chest_top_z - 0.030 * H),
        0.104 * H,
        0.082 * H,
        segments=20,
        rings=8,
    )
    # Soft belly/pelvis cushion + sloped shoulder trapezius dome
    _add_ellipsoid_to_bm(
        bm,
        (0.0, -0.002 * H, hip_z + 0.035 * H),
        (0.110 * H, 0.090 * H, 0.082 * H),
        u_segments=20,
        v_segments=14,
    )
    _add_ellipsoid_to_bm(
        bm,
        (0.0, -0.007 * H, chest_top_z - 0.022 * H),
        (0.098 * H, 0.078 * H, 0.072 * H),
        u_segments=18,
        v_segments=12,
    )

    # 3. Seamless sloped shoulders, tapered arms & fanned 5-finger clay hands
    for side, sign in (("L", 1.0), ("R", -1.0)):
        sh_head = j[f"shoulder.{side}"]["head"]
        ua_head = j[f"upper_arm.{side}"]["head"]
        fa_tail = j[f"forearm.{side}"]["tail"]
        hd_head = j[f"hand.{side}"]["head"]
        hd_tail = j[f"hand.{side}"]["tail"]

        # Shoulder bridge + deltoid bulb (tapered smoothly into upper arm)
        _create_temp_capsule_mesh(
            bm,
            (sh_head[0] * 0.48, -0.006 * H, sh_head[2] - 0.008 * H),
            tuple(ua_head),
            0.056 * H,
            0.035 * H,
            segments=16,
            rings=5,
        )
        # Arm tube extending gently into palm core so wrist has zero step
        arm_dir = (Vector(fa_tail) - Vector(ua_head)).normalized()
        _create_temp_capsule_mesh(
            bm,
            tuple(ua_head),
            tuple(Vector(fa_tail) + arm_dir * (0.015 * H)),
            0.035 * H,
            0.022 * H,
            segments=16,
            rings=8,
        )
        _add_fanned_hand_to_bm(bm, hd_head, hd_tail, side, H)

    # 4. Seamless legs + plump grounded chibi feet
    for side in ("L", "R"):
        th_head = j[f"thigh.{side}"]["head"]
        kn_tail = j[f"thigh.{side}"]["tail"]
        an_tail = j[f"shin.{side}"]["tail"]
        ft_tail = j[f"foot.{side}"]["tail"]

        _create_temp_capsule_mesh(
            bm,
            (th_head[0] * 0.72, th_head[1], th_head[2] + 0.035 * H),
            tuple(kn_tail),
            0.044 * H,
            0.037 * H,
            segments=16,
            rings=6,
        )
        _create_temp_capsule_mesh(
            bm,
            tuple(kn_tail),
            (an_tail[0], an_tail[1] + 0.006 * H, 0.024 * H),
            0.037 * H,
            0.030 * H,
            segments=16,
            rings=6,
        )
        _create_temp_capsule_mesh(
            bm,
            (an_tail[0], an_tail[1] + 0.008 * H, 0.025 * H),
            (ft_tail[0], ft_tail[1] + 0.018 * H, 0.023 * H),
            0.032 * H,
            0.034 * H,
            segments=14,
            rings=4,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Watertight Voxel Remesh -> Smooth -> Decimate into single clean clay skin mesh
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    remesh_mod = obj.modifiers.new(name="VoxelClayMerge", type="REMESH")
    remesh_mod.mode = "VOXEL"
    remesh_mod.voxel_size = H / 225.0
    remesh_mod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    smooth_mod = obj.modifiers.new(name="ClaySmooth", type="SMOOTH")
    smooth_mod.factor = 0.45
    smooth_mod.iterations = 4
    bpy.ops.object.modifier_apply(modifier=smooth_mod.name)

    cur_tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    if cur_tris > target_tris:
        dec_mod = obj.modifiers.new(name="ClayDecimate", type="DECIMATE")
        dec_mod.decimate_type = "COLLAPSE"
        dec_mod.ratio = max(0.02, float(target_tris) / float(cur_tris))
        dec_mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=dec_mod.name)

    # Flatten very bottom soles gently and ground exact min_z = 0.0
    min_z = min(v.co.z for v in obj.data.vertices)
    for v in obj.data.vertices:
        v.co.z -= min_z
        if v.co.z < 0.004 * H:
            v.co.z = 0.0

    for poly in obj.data.polygons:
        poly.use_smooth = True
    obj.data.materials.append(skin_mat)
    return obj, info, head_center, (head_rx, head_ry, head_rz)


def build_face_features_with_morphs(
    base_body: Any,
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
    facial_layout: dict[str, Any] | None = None,
) -> Any:
    """Build separate 3D clay Face_Features with continuous curve-tube smile/brows and 6 Shape Keys snapped to head."""
    import bpy
    import bmesh
    from mathutils import Vector

    cx, cy, cz = head_center
    layout = facial_layout or {}

    def snap_front_y(x: float, z: float, fallback_y: float, offset_y: float) -> float:
        ok, loc, _norm, _idx = base_body.ray_cast(
            Vector((x, cy - max(0.35, head_ry * 1.8), z)),
            Vector((0.0, 1.0, 0.0)),
        )
        base_y = loc.y if ok else fallback_y
        return base_y + offset_y

    mesh = bpy.data.meshes.new("Face_Features")
    obj = bpy.data.objects.new("Face_Features", mesh)
    bpy.context.collection.objects.link(obj)
    for m in (eye_mat, brow_mat, blush_mat, mouth_mat, skin_mat):
        obj.data.materials.append(m)

    bm = bmesh.new()
    groups: dict[str, list[Any]] = {}

    def assign_mat_slot(verts: list[Any], mat_idx: int) -> None:
        vset = set(verts)
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = mat_idx

    eye_x = float(layout.get("eyeX", head_rx * 0.30))
    eye_z = float(layout.get("eyeZ", cz - head_rz * 0.04))
    eye_radii = tuple(layout.get("eyeRadii", (head_rx * 0.072, head_ry * 0.056, head_rz * 0.110)))
    eye_offset_y = float(layout.get("eyeOffsetY", head_ry * 0.012))

    # 1. Bean eyes & recessed neutral lids snapped flush onto sculpted cheeks
    for side, sign in (("L", 1.0), ("R", -1.0)):
        ex = cx + sign * eye_x
        eye_y = snap_front_y(ex, eye_z, cy - head_ry * 0.94, eye_offset_y)
        eye_v = _add_ellipsoid_to_bm(
            bm,
            (ex, eye_y, eye_z),
            eye_radii,
            u_segments=18,
            v_segments=12,
        )
        groups[f"eye_{side}"] = eye_v
        assign_mat_slot(eye_v, 0)

        lid_v = _add_ellipsoid_to_bm(
            bm,
            (ex, eye_y + max(0.016, eye_radii[1] * 1.75), eye_z + eye_radii[2] * 0.72),
            (eye_radii[0] * 1.25, eye_radii[1] * 1.15, eye_radii[2] * 0.92),
            u_segments=16,
            v_segments=10,
        )
        groups[f"lid_{side}"] = lid_v
        assign_mat_slot(lid_v, 4)

    # 2. Smooth continuous curved eyebrows (tapered multi-segment tube)
    brow_z_base = float(layout.get("browZ", eye_z + head_rz * 0.24))
    brow_half_w = float(layout.get("browHalfW", head_rx * 0.120))
    brow_rad = float(layout.get("browRadius", head_rx * 0.022))
    brow_arch_h = float(layout.get("browArch", head_rz * 0.026))
    for side, sign in (("L", 1.0), ("R", -1.0)):
        bx_c = cx + sign * eye_x
        b_pts: list[tuple[float, float, float]] = []
        for i in range(9):
            u = (i / 8.0) * 2.0 - 1.0  # -1 inner -> +1 outer
            px = bx_c + sign * u * brow_half_w
            arch = (1.0 - u * u) * brow_arch_h
            pz = brow_z_base + arch
            py = snap_front_y(px, pz, cy - head_ry * 0.93, +0.001)
            b_pts.append((px, py, pz))
        brow_v = _add_tapered_arc_tube_to_bm(bm, b_pts, brow_rad, segments=10)
        groups[f"brow_{side}"] = brow_v
        assign_mat_slot(brow_v, 1)

    # 3. Soft clay cheek blush reliefs tangent to cheek curvature
    blush_x = float(layout.get("blushX", head_rx * 0.44))
    blush_z = float(layout.get("blushZ", eye_z - head_rz * 0.14))
    blush_radii = tuple(layout.get("blushRadii", (head_rx * 0.105, head_ry * 0.036, head_rz * 0.056)))
    blush_offset_y = float(layout.get("blushOffsetY", 0.0025 * (head_rx / 0.17)))
    blush_verts: list[Any] = []
    for sign in (1.0, -1.0):
        bl_x = cx + sign * blush_x
        bl_y = snap_front_y(bl_x, blush_z, cy - head_ry * 0.87, blush_offset_y)
        blush_v = _add_ellipsoid_to_bm(
            bm,
            (bl_x, bl_y, blush_z),
            blush_radii,
            rot_euler=(0.08, 0.0, -sign * 0.48),
            u_segments=16,
            v_segments=10,
        )
        blush_verts.extend(blush_v)
        assign_mat_slot(blush_v, 2)
    groups["blush"] = blush_verts

    # 4. Smooth continuous curved smile tube (ZERO beads!)
    mouth_z_base = float(layout.get("mouthZ", cz - head_rz * 0.32))
    mouth_half_w = float(layout.get("mouthHalfW", head_rx * 0.115))
    mouth_rad = float(layout.get("mouthRadius", head_rx * 0.019))
    mouth_lift = float(layout.get("mouthLift", head_rz * 0.042))
    mouth_pts: list[tuple[float, float, float]] = []
    for i in range(13):
        u = (i / 12.0) * 2.0 - 1.0
        mx = cx + u * mouth_half_w
        mz = mouth_z_base + (u * u) * mouth_lift
        my = snap_front_y(mx, mz, cy - head_ry * 0.93, -0.0005)
        mouth_pts.append((mx, my, mz))
    mouth_v = _add_tapered_arc_tube_to_bm(bm, mouth_pts, mouth_rad, segments=10)
    groups["mouth"] = mouth_v
    assign_mat_slot(mouth_v, 3)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.index_update()
    vert_index_groups = {g: [v.index for v in vlist] for g, vlist in groups.items()}
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    basis = obj.shape_key_add(name="Basis", from_mix=False)
    basis_coords = [v.co.copy() for v in mesh.vertices]

    def make_key(key_name: str, fn: Any) -> None:
        sk = obj.shape_key_add(name=key_name, from_mix=False)
        for gname, indices in vert_index_groups.items():
            for idx in indices:
                sk.data[idx].co = fn(gname, basis_coords[idx].copy())

    def blink_fn(gname: str, co: Vector) -> Vector:
        if gname.startswith("lid_"):
            co.y -= max(0.016, eye_radii[1] * 1.85)
            co.z -= max(0.012, eye_radii[2] * 0.90)
        elif gname.startswith("eye_"):
            co.y += max(0.003, eye_radii[1] * 0.35)
        return co

    make_key("blink", blink_fn)
    make_key("closed", blink_fn)

    def happy_fn(gname: str, co: Vector) -> Vector:
        if gname.startswith("lid_"):
            co.y -= head_ry * 0.025
            co.z -= head_rz * 0.080
        elif gname.startswith("brow_"):
            co.z += head_rz * 0.045
        elif gname == "mouth":
            dx = (co.x - cx) / max(1e-5, head_rx)
            co.z += abs(dx) * head_rz * 0.16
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
            co.z -= (dx * dx) * head_rz * 1.9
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
            co.z -= (dx * dx) * head_rz * 1.4
        return co

    make_key("sad", sad_fn)

    def surprised_fn(gname: str, co: Vector) -> Vector:
        if gname.startswith("brow_"):
            co.z += head_rz * 0.075
        elif gname.startswith("eye_"):
            co.y -= head_ry * 0.016
        elif gname == "mouth":
            co.z -= head_rz * 0.030
        return co

    make_key("surprised", surprised_fn)
    return obj


def _rig_sculpted_master(
    base_body: Any,
    face_obj: Any,
    baseline: dict[str, Any],
    joints: dict[str, Any],
) -> dict[str, Any]:
    """Create canonical 20-bone Character_Rig with ARMATURE_AUTO on Base_Body and rigid head binding on Face_Features."""
    import bpy
    from mathutils import Vector

    from pipeline.auto_rig import CANONICAL_PARENTS, _point_to_segment_distance

    arm_data = bpy.data.armatures.new("Character_Rig_Data")
    arm_obj = bpy.data.objects.new("Character_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj

    bpy.ops.object.mode_set(mode="EDIT")
    edit_bones: dict[str, Any] = {}
    for bname, parent_name in CANONICAL_PARENTS.items():
        eb = arm_data.edit_bones.new(bname)
        eb.head = Vector(joints[bname]["head"])
        eb.tail = Vector(joints[bname]["tail"])
        eb.roll = 0.0
        eb.use_connect = False
        if parent_name:
            eb.parent = edit_bones[parent_name]
        edit_bones[bname] = eb
    bpy.ops.object.mode_set(mode="OBJECT")

    base_body.hide_viewport = False
    base_body.hide_render = False
    skinning_method = "ARMATURE_AUTO"

    bpy.ops.object.select_all(action="DESELECT")
    base_body.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    except Exception:
        skinning_method = "DISTANCE_FALLBACK"

    has_weights = any(
        len(v.groups) > 0 and any(g.weight > 1e-4 for g in v.groups)
        for v in base_body.data.vertices
    )
    if not has_weights:
        skinning_method = "DISTANCE_FALLBACK"
        arm_mod = next((m for m in base_body.modifiers if m.type == "ARMATURE"), None)
        if arm_mod is None:
            arm_mod = base_body.modifiers.new(name="Armature", type="ARMATURE")
        arm_mod.object = arm_obj
        base_body.parent = arm_obj
        vgroups = {
            bname: base_body.vertex_groups.get(bname) or base_body.vertex_groups.new(name=bname)
            for bname in CANONICAL_PARENTS
        }
        segs = {bname: (tuple(joints[bname]["head"]), tuple(joints[bname]["tail"])) for bname in CANONICAL_PARENTS}
        H = float(baseline.get("height", 1.1344))
        sharpness = 26.0 / max(0.25, H)
        for v in base_body.data.vertices:
            p = (v.co.x, v.co.y, v.co.z)
            scored = sorted(
                ((b, math.exp(-sharpness * _point_to_segment_distance(p, *segs[b]))) for b in CANONICAL_PARENTS),
                key=lambda kv: kv[1],
                reverse=True,
            )[:4]
            tot = sum(w for _, w in scored) or 1.0
            for b, w in scored:
                vgroups[b].add([v.index], w / tot, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    base_body.select_set(True)
    bpy.context.view_layer.objects.active = base_body
    if len(base_body.vertex_groups) > 0:
        bpy.ops.object.vertex_group_limit_total(limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    # Bind Face_Features strictly 1.0 to head bone while keeping Shape Keys intact
    face_obj.hide_viewport = False
    face_obj.hide_render = False
    face_mod = face_obj.modifiers.new(name="Armature", type="ARMATURE")
    face_mod.object = arm_obj
    face_obj.parent = arm_obj
    head_vg = face_obj.vertex_groups.get("head") or face_obj.vertex_groups.new(name="head")
    idx_list = [v.index for v in face_obj.data.vertices]
    if idx_list:
        head_vg.add(idx_list, 1.0, "REPLACE")

    arm_obj["clay_baseline"] = json.dumps(baseline)
    arm_obj["skinning_method"] = skinning_method
    return {
        "armature": arm_obj,
        "boneCount": len(arm_data.bones),
        "skinningMethod": skinning_method,
    }


def _ss(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _clean_wrist_weights(arm_obj: Any, base_body: Any) -> None:
    """Ensure 100% hand weight distal to wrist crease so forearm pronation rotates the palm rigidly."""
    import bpy

    bpy.ops.object.mode_set(mode="OBJECT")
    mesh = base_body.data

    for side, sign in (("L", 1.0), ("R", -1.0)):
        fore_vg = base_body.vertex_groups.get(f"forearm.{side}")
        hand_vg = base_body.vertex_groups.get(f"hand.{side}")
        fore_bone = arm_obj.data.bones.get(f"forearm.{side}")
        hand_bone = arm_obj.data.bones.get(f"hand.{side}")
        if fore_vg is None or hand_vg is None or fore_bone is None or hand_bone is None:
            continue

        fore_idx = fore_vg.index
        hand_idx = hand_vg.index
        w0 = hand_bone.head_local.copy()
        u_wrist = (fore_bone.tail_local - fore_bone.head_local).normalized()

        for v in mesh.vertices:
            if v.co.x * sign <= 0.22:
                continue
            w_fore = 0.0
            w_hand = 0.0
            for g in v.groups:
                if g.group == fore_idx:
                    w_fore = g.weight
                elif g.group == hand_idx:
                    w_hand = g.weight
            total_fh = w_fore + w_hand
            if total_fh <= 0.05:
                continue
            a = (v.co - w0).dot(u_wrist)
            t_hand = _ss(-0.018, 0.010, a)
            fore_vg.add([v.index], total_fh * (1.0 - t_hand), "REPLACE")
            hand_vg.add([v.index], total_fh * t_hand, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    base_body.select_set(True)
    bpy.context.view_layer.objects.active = base_body
    if len(base_body.vertex_groups) > 0:
        bpy.ops.object.vertex_group_limit_total(limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)


def _clean_leg_weights(arm_obj: Any, base_body: Any) -> None:
    """Eliminate cross-leg weight bleed and above-hip thigh pull while keeping smooth crotch/knee/ankle transitions."""
    import bpy

    bpy.ops.object.mode_set(mode="OBJECT")
    mesh = base_body.data

    bones = arm_obj.data.bones
    hips_bone = bones.get("hips")
    thigh_l = bones.get("thigh.L")
    shin_l = bones.get("shin.L")
    foot_l = bones.get("foot.L")
    if hips_bone is None or thigh_l is None or shin_l is None or foot_l is None:
        return

    req_names = ("hips", "thigh.L", "thigh.R", "shin.L", "shin.R", "foot.L", "foot.R")
    vgroups = {name: base_body.vertex_groups.get(name) or base_body.vertex_groups.new(name=name) for name in req_names}
    idx_to_name = {vg.index: name for name, vg in vgroups.items()}
    spine_indices = {
        vg.index
        for name in ("spine", "chest")
        if (vg := base_body.vertex_groups.get(name)) is not None
    }

    z_hip = float(thigh_l.head_local.z)
    z_knee = float(shin_l.head_local.z)
    z_ankle = float(foot_l.head_local.z)
    z_waist = float(hips_bone.tail_local.z)
    z_upper_torso = z_waist + 0.18

    for v in mesh.vertices:
        # Guard against touching A-pose arms, hands, or head/neck
        if v.co.z >= z_upper_torso or abs(v.co.x) >= 0.19:
            continue

        present: dict[str, float] = {}
        w_spine = 0.0
        for g in v.groups:
            bname = idx_to_name.get(g.group)
            if bname is not None:
                present[bname] = g.weight
            elif g.group in spine_indices:
                w_spine += g.weight

        w_pelvis_leg = sum(present.values())
        if w_pelvis_leg + w_spine <= 0.5 or w_pelvis_leg <= 1e-6:
            continue

        side = "L" if v.co.x >= 0.0 else "R"
        opp = "R" if side == "L" else "L"
        ax = abs(v.co.x)
        z = v.co.z

        for opp_prefix in ("thigh", "shin", "foot"):
            opp_name = f"{opp_prefix}.{opp}"
            if opp_name in present:
                vgroups[opp_name].remove([v.index])

        t_z = 1.0 - _ss(z_hip - 0.062, z_hip + 0.028, z)
        crotch_zone = _ss(z_hip - 0.082, z_hip - 0.052, z)
        t_x = 1.0 - crotch_zone * (1.0 - _ss(0.004, 0.045, ax))
        t_leg = t_z * t_x
        w_leg = w_pelvis_leg * t_leg

        t_above_knee = _ss(z_knee - 0.024, z_knee + 0.024, z)
        t_above_ankle = _ss(z_ankle - 0.016, z_ankle + 0.016, z)

        target_weights = {
            "hips": w_pelvis_leg * (1.0 - t_leg),
            f"thigh.{side}": w_leg * t_above_knee,
            f"shin.{side}": w_leg * (1.0 - t_above_knee) * t_above_ankle,
            f"foot.{side}": w_leg * (1.0 - t_above_knee) * (1.0 - t_above_ankle),
        }
        for bname, w_val in target_weights.items():
            if w_val > 1e-5:
                vgroups[bname].add([v.index], w_val, "REPLACE")
            elif bname in present:
                vgroups[bname].remove([v.index])

    mesh.update()
    bpy.ops.object.select_all(action="DESELECT")
    base_body.select_set(True)
    bpy.context.view_layer.objects.active = base_body
    if len(base_body.vertex_groups) > 0:
        bpy.ops.object.vertex_group_limit_total(limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)


def _bake_natural_hand_pronation(arm_obj: Any, base_body: Any) -> None:
    """Bake natural anatomical inward palm pronation into Hunyuan Base_Body rest pose (+Y axial roll)."""
    import bpy

    bpy.ops.object.mode_set(mode="OBJECT")
    arm_obj.hide_viewport = False
    arm_obj.hide_render = False
    base_body.hide_viewport = False
    base_body.hide_render = False

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    pronation_deg = {
        "upper_arm.L": 20.0,
        "forearm.L": 60.0,
        "hand.L": 0.0,
        "upper_arm.R": -20.0,
        "forearm.R": -60.0,
        "hand.R": 0.0,
    }
    for bname, deg in pronation_deg.items():
        pb = arm_obj.pose.bones.get(bname)
        if pb is not None:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0.0, math.radians(deg), 0.0)

    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")

    # Bake posed arm deformation into Base_Body rest mesh
    bpy.ops.object.select_all(action="DESELECT")
    base_body.select_set(True)
    bpy.context.view_layer.objects.active = base_body
    arm_mod = next((m for m in base_body.modifiers if m.type == "ARMATURE"), None)
    if arm_mod is not None:
        bpy.ops.object.modifier_apply(modifier=arm_mod.name)

    # Apply current pose as the new rest pose on Character_Rig
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Re-attach Armature modifier to Base_Body keeping all ARMATURE_AUTO vertex groups
    arm_mod_new = base_body.modifiers.new(name="Armature", type="ARMATURE")
    arm_mod_new.object = arm_obj
    base_body.parent = arm_obj


def _apply_gentle_isometric_finger_curl(arm_obj: Any, base_body: Any) -> None:
    """Apply subtle isometric tip curl to distal four fingers only, leaving thumb and finger thickness intact."""
    import bpy
    from mathutils import Vector

    bpy.ops.object.mode_set(mode="OBJECT")
    mesh = base_body.data

    for side, sign in (("L", 1.0), ("R", -1.0)):
        vg = base_body.vertex_groups.get(f"hand.{side}")
        bone = arm_obj.data.bones.get(f"hand.{side}")
        if vg is None or bone is None:
            continue
        vg_idx = vg.index
        hand_head = bone.head_local.copy()
        hand_tail = bone.tail_local.copy()
        u_along = (hand_tail - hand_head).normalized()
        fwd_ref = Vector((0.0, -1.0, 0.0))
        u_thumb = fwd_ref - u_along * fwd_ref.dot(u_along)
        if u_thumb.length < 1e-5:
            u_thumb = Vector((0.0, -1.0, 0.0))
        else:
            u_thumb.normalize()
        u_palm = u_along.cross(u_thumb).normalized()
        if u_palm.dot(Vector((-sign, 0.0, -0.8))) < 0.0:
            u_palm = -u_palm

        for v in mesh.vertices:
            w_hand = 0.0
            for g in v.groups:
                if g.group == vg_idx:
                    w_hand = g.weight
                    break
            if w_hand <= 0.5:
                continue

            d = v.co - hand_head
            a = d.dot(u_along)
            if a <= 0.052:
                continue
            s = d.dot(u_thumb)
            p = d.dot(u_palm)

            thumb_exclude = 1.0 - _ss(0.032, 0.052, s)
            c_t = _ss(0.052, 0.112, a) * thumb_exclude
            if c_t <= 1e-6:
                continue
            theta = math.radians(14.0) * c_t
            da = a - 0.052
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)
            a_rot = 0.052 + da * cos_t - p * sin_t
            p_rot = da * sin_t + p * cos_t
            v.co = hand_head + u_along * a_rot + u_thumb * s + u_palm * p_rot

    mesh.update()


def _import_and_normalize_hunyuan(
    glb_path: Path,
    *,
    target_height: float = 1.1344,
    max_tris: int = 12000,
    skin_mat: Any,
) -> Any:
    """Import sculpted Hunyuan mannequin GLB cleanly, normalize scale/origin, enable smooth shading, assign Mat_Skin."""
    import bpy
    from mathutils import Vector

    bpy.ops.import_scene.gltf(filepath=str(glb_path))

    mesh_objs = [o for o in list(bpy.data.objects) if o.type == "MESH"]
    for obj in list(bpy.data.objects):
        if obj.type != "MESH":
            bpy.data.objects.remove(obj, do_unlink=True)
    if not mesh_objs:
        raise RuntimeError(f"No mesh objects found in {glb_path}")

    bpy.ops.object.select_all(action="DESELECT")
    for obj in mesh_objs:
        obj.hide_viewport = False
        obj.hide_render = False
        obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    if len(mesh_objs) > 1:
        bpy.ops.object.join()

    base_body = bpy.context.view_layer.objects.active
    base_body.name = "Base_Body"
    base_body.data.name = "Base_Body"
    if base_body.data.shape_keys:
        base_body.shape_key_clear()
    base_body.data.materials.clear()
    base_body.data.materials.append(skin_mat)

    bpy.ops.object.select_all(action="DESELECT")
    base_body.select_set(True)
    bpy.context.view_layer.objects.active = base_body
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    coords = [base_body.matrix_world @ v.co for v in base_body.data.vertices]
    min_x = min(c.x for c in coords)
    max_x = max(c.x for c in coords)
    min_z = min(c.z for c in coords)
    max_z = max(c.z for c in coords)
    raw_h = max(1e-5, max_z - min_z)
    scale = target_height / raw_h

    cx = 0.5 * (min_x + max_x)
    base_body.scale = (scale, scale, scale)
    base_body.location = Vector((-cx * scale, 0.0, -min_z * scale))
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Clear any flat custom split normals and enable smooth shading on all polygons
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:
        pass
    for poly in base_body.data.polygons:
        poly.use_smooth = True

    cur_tris = sum(max(1, len(p.vertices) - 2) for p in base_body.data.polygons)
    if cur_tris > max_tris:
        dec = base_body.modifiers.new(name="PreserveDecimate", type="DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = max(0.05, float(max_tris) / float(cur_tris))
        dec.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=dec.name)
        for poly in base_body.data.polygons:
            poly.use_smooth = True

    # Ensure grounded exact Z=0.0
    min_z_after = min(v.co.z for v in base_body.data.vertices)
    if abs(min_z_after) > 1e-6:
        for v in base_body.data.vertices:
            v.co.z -= min_z_after

    return base_body


def _render_master_preview(preview_path: Path, height: float) -> Path:
    """Render a 2x2 studio preview sheet (Front, 3/4, Face, Hand) with designer-toy lighting."""
    import bpy
    from mathutils import Vector

    from pipeline.compat import resolve_eevee_engine
    from pipeline.render_views import _cleanup_render_objects, _setup_studio_lights, configure_studio_world, stitch_contact_sheet

    scene = bpy.context.scene
    scene.render.engine = resolve_eevee_engine(bpy)
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 32
        if hasattr(scene.eevee, "use_raytracing"):
            try:
                scene.eevee.use_raytracing = False
            except Exception:
                pass
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False

    configure_studio_world(scene)
    cam_data = bpy.data.cameras.new("MasterPreviewCam")
    cam_data.lens = 55.0
    cam_data.clip_start = 0.01
    cam_data.clip_end = 100.0
    cam_obj = bpy.data.objects.new("MasterPreviewCam", cam_data)
    cam_obj.rotation_mode = "QUATERNION"
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    created_lights = _setup_studio_lights(height)
    dist = height * 2.25
    target = Vector((0.0, 0.0, height * 0.50))
    head_target = Vector((0.0, -0.02 * height, height * 0.77))
    hand_target = Vector((height * 0.28, 0.0, height * 0.37))
    views = [
        ("front", Vector((0.0, -dist, height * 0.50)), target),
        ("three_quarter", Vector((dist * 0.58, -dist * 0.81, height * 0.54)), target),
        ("closeup_face", Vector((0.10 * height, -height * 0.80, height * 0.77)), head_target),
        ("closeup_hand", Vector((hand_target.x + 0.05 * height, -height * 0.38, hand_target.z + 0.14 * height)), hand_target),
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        paths: list[Path] = []
        for name, loc, tgt in views:
            cam_obj.location = loc
            cam_obj.rotation_quaternion = (tgt - loc).to_track_quat("-Z", "Y")
            p = Path(tmpdir) / f"{name}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            paths.append(p)
        stitch_contact_sheet(paths, preview_path, cols=2)

    _cleanup_render_objects(scene, [cam_obj, *created_lights])
    return preview_path


def build_base_master(
    baseline_path: Path,
    output_blend: Path,
    preview_path: Path,
    *,
    from_glb: Path | None = None,
    use_procedural: bool = False,
    target_tris: int = 5800,
    max_tris: int = 12000,
) -> dict[str, Any]:
    """Build Base_Body + Face_Features + Character_Rig and save clean base-master.blend."""
    import bpy

    from kits.base_humanoid import compute_joint_positions
    from kits.material_kit import create_clay_material
    from pipeline.scene_bootstrap import reset_scene

    reset_scene(fps=24)
    source_glb = from_glb
    if source_glb is None and not use_procedural and DEFAULT_HUNYUAN_GLB.is_file():
        source_glb = DEFAULT_HUNYUAN_GLB

    baseline = _load_baseline(baseline_path, use_hunyuan=bool(source_glb is not None))
    palette = baseline.get("defaultPalette", {})

    skin_mat = create_clay_material(
        "Mat_Skin",
        palette.get("skin", "#f1d4bd") if source_glb else palette.get("skin", "#f4d7c3"),
        roughness=0.78,
        subsurface=0.045,
        specular=0.22,
    )
    eye_mat = create_clay_material(
        "Mat_Eye",
        palette.get("eye", "#2b1e18"),
        roughness=0.30,
        subsurface=0.0,
        specular=0.35,
        clamp_roughness=False,
    )
    brow_mat = create_clay_material("Mat_Brow", palette.get("brow", "#5d3b2b"), roughness=0.78, subsurface=0.0)
    blush_mat = create_clay_material("Mat_Blush", palette.get("blush", "#ec9a88"), roughness=0.85, subsurface=0.02)
    mouth_mat = create_clay_material("Mat_Mouth", palette.get("mouth", "#8b5044"), roughness=0.78, subsurface=0.0)

    if source_glb is not None:
        H = float(baseline.get("height", 1.1344))
        base_body = _import_and_normalize_hunyuan(
            source_glb,
            target_height=H,
            max_tris=max_tris,
            skin_mat=skin_mat,
        )
        info = compute_joint_positions(baseline)
        head_center = (0.0, -0.012 * H, float(baseline.get("headCenterRatio", 0.800)) * H)
        head_radii = (
            float(baseline.get("headWidthRatio", 0.336)) * H * 0.5,
            float(baseline.get("headDepthRatio", 0.350)) * H * 0.5,
            0.22 * H,
        )
        hunyuan_face_layout = {
            "eyeX": 0.062 * H,
            "eyeZ": 0.750 * H,
            "eyeRadii": (0.0135 * H, 0.0095 * H, 0.0195 * H),
            "eyeOffsetY": 0.0012 * H,
            "browZ": 0.804 * H,
            "browHalfW": 0.032 * H,
            "browRadius": 0.0038 * H,
            "browArch": 0.0045 * H,
            "blushX": 0.090 * H,
            "blushZ": 0.710 * H,
            "blushRadii": (0.019 * H, 0.0065 * H, 0.010 * H),
            "blushOffsetY": 0.0038 * H,
            "mouthZ": 0.674 * H,
            "mouthHalfW": 0.025 * H,
            "mouthRadius": 0.0035 * H,
            "mouthLift": 0.0072 * H,
        }
        face_obj = build_face_features_with_morphs(
            base_body,
            head_center,
            head_radii[0],
            head_radii[1],
            head_radii[2],
            eye_mat=eye_mat,
            brow_mat=brow_mat,
            blush_mat=blush_mat,
            mouth_mat=mouth_mat,
            skin_mat=skin_mat,
            facial_layout=hunyuan_face_layout,
        )
        rig_res = _rig_sculpted_master(base_body, face_obj, baseline, info["joints"])
        arm_obj = rig_res["armature"]
        _clean_wrist_weights(arm_obj, base_body)
        _clean_leg_weights(arm_obj, base_body)
        _bake_natural_hand_pronation(arm_obj, base_body)
        _apply_gentle_isometric_finger_curl(arm_obj, base_body)
    else:
        base_body, info, head_center, head_radii = build_sculpted_base_body(
            baseline,
            skin_mat,
            target_tris=target_tris,
        )
        face_obj = build_face_features_with_morphs(
            base_body,
            head_center,
            head_radii[0],
            head_radii[1],
            head_radii[2],
            eye_mat=eye_mat,
            brow_mat=brow_mat,
            blush_mat=blush_mat,
            mouth_mat=mouth_mat,
            skin_mat=skin_mat,
        )
        rig_res = _rig_sculpted_master(base_body, face_obj, baseline, info["joints"])
        arm_obj = rig_res["armature"]
        _clean_leg_weights(arm_obj, base_body)
        H = info["height"]

    # Ensure zero Actions remain in master file
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act, do_unlink=True)

    _render_master_preview(preview_path, H)

    output_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output_blend), compress=True)
    backup = Path(f"{output_blend}1")
    if backup.exists():
        backup.unlink()

    tris = sum(max(1, len(p.vertices) - 2) for p in base_body.data.polygons)
    return {
        "sourceGlb": str(source_glb) if source_glb else "procedural",
        "outputBlend": str(output_blend),
        "previewPng": str(preview_path),
        "baseBodyTriangles": tris,
        "boneCount": rig_res["boneCount"],
        "skinningMethod": rig_res["skinningMethod"],
        "shapeKeys": [k.name for k in face_obj.data.shape_keys.key_blocks if k.name != "Basis"] if face_obj and face_obj.data.shape_keys else [],
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    args_list = argv if argv is not None else (sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])
    parser = argparse.ArgumentParser(description="Build sculpted clay-chibi base-master.blend")
    parser.add_argument(
        "--baseline",
        default=str(_REPO_ROOT / "styles" / "clay-chibi" / "assets" / "clay-chibi-baseline.json"),
        help="Path to clay-chibi-baseline.json",
    )
    parser.add_argument(
        "--output",
        default=str(_REPO_ROOT / "styles" / "clay-chibi" / "assets" / "base-master.blend"),
        help="Output .blend path",
    )
    parser.add_argument(
        "--preview",
        default=str(_REPO_ROOT / "styles" / "clay-chibi" / "assets" / "base-master-preview.png"),
        help="Output 2x2 preview PNG path",
    )
    parser.add_argument("--from-glb", default=None, help="Optional reference GLB to import into Base_Body")
    parser.add_argument("--procedural", action="store_true", help="Force legacy procedural mannequin instead of Hunyuan GLB")
    parser.add_argument("--target-tris", type=int, default=5800, help="Target triangle count for procedural fallback")
    parser.add_argument("--max-tris", type=int, default=12000, help="Max triangles when importing source GLB")
    return parser.parse_args(args_list)


if __name__ == "__main__":
    ns = _parse_args()
    summary = build_base_master(
        Path(ns.baseline).resolve(),
        Path(ns.output).resolve(),
        Path(ns.preview).resolve(),
        from_glb=Path(ns.from_glb).resolve() if ns.from_glb else None,
        use_procedural=bool(ns.procedural),
        target_tris=int(ns.target_tris),
        max_tris=int(ns.max_tris),
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
