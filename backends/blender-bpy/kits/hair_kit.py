"""Sculpted clay hair clump and hair cap builders using tapered curves."""

from __future__ import annotations

import math
from typing import Any, Callable


def create_hair_clump(
    name: str,
    points: list[tuple[float, float, float, float]],
    material: Any,
    *,
    bevel_depth: float = 0.045,
    resolution_u: int = 5,
    bevel_resolution: int = 2,
    weight_group: str | None = None,
) -> Any:
    """Create a sculpted tapered clay hair strand from (x, y, z, radius) control points."""
    import bpy

    if len(points) < 2:
        raise ValueError("Hair clump requires at least 2 control points")

    curve_data = bpy.data.curves.new(name=f"{name}_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = resolution_u
    curve_data.bevel_depth = bevel_depth
    curve_data.bevel_resolution = bevel_resolution
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("NURBS")
    spline.points.add(len(points) - 1)
    for idx, (x, y, z, rad) in enumerate(points):
        spline.points[idx].co = (x, y, z, 1.0)
        spline.points[idx].radius = max(0.02, float(rad))
    spline.use_endpoint_u = True
    spline.order_u = min(4, len(points))

    curve_obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(curve_obj)

    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    curve_obj.select_set(False)

    mesh_obj = bpy.context.active_object
    for poly in mesh_obj.data.polygons:
        poly.use_smooth = True
    if material is not None:
        mesh_obj.data.materials.append(material)

    if weight_group:
        vg = mesh_obj.vertex_groups.new(name=weight_group)
        zs = [v.co.z for v in mesh_obj.data.vertices]
        z_max = max(zs) if zs else 1.0
        z_min = min(zs) if zs else 0.0
        span = max(1e-5, z_max - z_min)
        for v in mesh_obj.data.vertices:
            tip_t = max(0.0, min(1.0, (z_max - v.co.z) / span))
            if tip_t > 0.05:
                vg.add([v.index], tip_t, "REPLACE")

    return mesh_obj


def build_hair_cap(
    name: str,
    head_center: tuple[float, float, float],
    head_radii: tuple[float, float, float],
    material: Any,
    *,
    scale_mul: tuple[float, float, float] = (1.10, 1.10, 1.10),
) -> Any:
    """Create a fitted outer hair skull shell covering top and rear while clearing ears and forehead."""
    import bpy
    import bmesh
    from mathutils import Vector

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=22, v_segments=14, radius=1.0)
    cx, cy, cz = head_center
    rx, ry, rz = head_radii
    sx, sy, sz = scale_mul

    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Keep front hairline above upper bangs & lift side rims slightly above ear openings
        if ny < -0.15 and nz < 0.36:
            nz = max(nz, 0.36 + (-ny - 0.15) * 0.35)
        if abs(nx) > 0.72 and ny < 0.30 and nz < 0.06:
            nz = max(nz, 0.06 + (0.30 - ny) * 0.25)
        v.co = Vector((
            cx + nx * rx * sx,
            cy + ny * ry * sy + 0.012 * rz,
            cz + nz * rz * sz + 0.025 * rz,
        ))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    if material is not None:
        obj.data.materials.append(material)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def _catmull_rom_sample(
    values: list[Any],
    sub_steps: int,
    *,
    is_scalar: bool = False,
) -> list[Any]:
    from mathutils import Vector

    n = len(values)
    if n < 2 or sub_steps <= 1:
        return [float(v) if is_scalar else Vector(v) for v in values]

    pts = [float(v) if is_scalar else Vector(v) for v in values]
    padded = [2.0 * pts[0] - pts[1], *pts, 2.0 * pts[-1] - pts[-2]]
    out: list[Any] = []
    for i in range(n - 1):
        p0, p1, p2, p3 = padded[i], padded[i + 1], padded[i + 2], padded[i + 3]
        for s in range(sub_steps):
            t = s / float(sub_steps)
            t2 = t * t
            t3 = t2 * t
            val = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            if is_scalar:
                val = max(1e-5, float(val))
            out.append(val)
    out.append(pts[-1])
    return out


def add_sculpted_hair_strand(
    bm: Any,
    uv_layer: Any,
    points: list[tuple[float, float, float]],
    widths: list[float],
    thicknesses: list[float],
    *,
    profile_segs: int = 8,
    sub_steps: int = 2,
    groove_depth: float = 0.14,
    groove_count: int = 2,
    twist_rad: float = 0.0,
    arch_sharpness: float = 0.85,
    inward_ref: tuple[float, float, float] | None = None,
) -> list[Any]:
    """Sweep a fluted D-arch sculpted clay hair strand with crevice-aligned UVMap."""
    import bmesh
    from mathutils import Vector

    if len(points) < 2:
        raise ValueError("Sculpted hair strand requires at least 2 control points")
    if len(widths) != len(points) or len(thicknesses) != len(points):
        raise ValueError("points, widths, and thicknesses must match length")

    dense_pts = _catmull_rom_sample(points, sub_steps, is_scalar=False)
    dense_w = _catmull_rom_sample(widths, sub_steps, is_scalar=True)
    dense_t = _catmull_rom_sample(thicknesses, sub_steps, is_scalar=True)
    total = len(dense_pts)
    in_vec = Vector(inward_ref) if inward_ref is not None else None

    ring_verts: list[list[Any]] = []
    ring_uvs: list[list[tuple[float, float]]] = []
    prev_out = Vector((0.0, 1.0, 0.0))
    first_outward: Any = None

    for idx, (pt, w_val, t_val) in enumerate(zip(dense_pts, dense_w, dense_t)):
        if idx == 0:
            tan = (dense_pts[1] - dense_pts[0]).normalized()
        elif idx == total - 1:
            tan = (dense_pts[-1] - dense_pts[-2]).normalized()
        else:
            tan = (dense_pts[idx + 1] - dense_pts[idx - 1]).normalized()

        t_along = idx / float(max(1, total - 1))
        if in_vec is not None:
            raw_out = pt - in_vec
            raw_out = raw_out - tan * raw_out.dot(tan)
            if raw_out.length < 1e-5:
                raw_out = prev_out - tan * prev_out.dot(tan)
            if raw_out.length < 1e-5:
                ref = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                raw_out = tan.cross(ref)
            outward = raw_out.normalized()
        else:
            raw_out = prev_out - tan * prev_out.dot(tan)
            if idx == 0 or raw_out.length < 1e-5:
                ref = Vector((0.0, 1.0, 0.0)) if abs(tan.y) < 0.9 else Vector((0.0, 0.0, 1.0))
                raw_out = ref - tan * ref.dot(tan)
            outward = raw_out.normalized()

        if idx == 0:
            first_outward = outward
        prev_out = outward
        side = outward.cross(tan).normalized()
        if abs(twist_rad) > 1e-6:
            tw = twist_rad * t_along
            ct, st = math.cos(tw), math.sin(tw)
            side, outward = side * ct + outward * st, outward * ct - side * st

        half_w = 0.5 * w_val
        half_t = 0.5 * t_val
        r_verts: list[Any] = []
        r_uvs: list[tuple[float, float]] = []
        for k in range(profile_segs):
            ang = 2.0 * math.pi * k / float(profile_segs)
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)
            u_prof = 0.5 * (1.0 - cos_a)
            if sin_a >= 0.0:
                flute = 1.0 - groove_depth * (0.5 - 0.5 * math.cos(2.0 * math.pi * groove_count * u_prof)) * (sin_a ** 0.7)
                local_s = cos_a * half_w
                local_o = (sin_a ** arch_sharpness) * half_t * flute
            else:
                local_s = cos_a * half_w * 0.88
                local_o = sin_a * half_t * 0.42
            r_verts.append(bm.verts.new(pt + side * local_s + outward * local_o))
            r_uvs.append((u_prof, t_along))
        ring_verts.append(r_verts)
        ring_uvs.append(r_uvs)

    start_dir = (dense_pts[0] - dense_pts[1]).normalized()
    end_dir = (dense_pts[-1] - dense_pts[-2]).normalized()
    if in_vec is not None and first_outward is not None:
        cap_start = bm.verts.new(dense_pts[0] + start_dir * (dense_t[0] * 0.20) - first_outward * (dense_t[0] * 0.25))
    else:
        cap_start = bm.verts.new(dense_pts[0] + start_dir * (dense_t[0] * 0.35))
    cap_end = bm.verts.new(dense_pts[-1] + end_dir * (dense_t[-1] * 0.55))

    created_faces: list[Any] = []
    for k in range(profile_segs):
        kn = (k + 1) % profile_segs
        f0 = bm.faces.new((cap_start, ring_verts[0][kn], ring_verts[0][k]))
        f0.smooth = True
        for lp, uv in zip(f0.loops, ((0.5, 0.0), ring_uvs[0][kn], ring_uvs[0][k])):
            lp[uv_layer].uv = uv
        created_faces.append(f0)

        for i in range(total - 1):
            fq = bm.faces.new((ring_verts[i][k], ring_verts[i][kn], ring_verts[i + 1][kn], ring_verts[i + 1][k]))
            fq.smooth = True
            for lp, uv in zip(
                fq.loops,
                (ring_uvs[i][k], ring_uvs[i][kn], ring_uvs[i + 1][kn], ring_uvs[i + 1][k]),
            ):
                lp[uv_layer].uv = uv
            created_faces.append(fq)

        f1 = bm.faces.new((ring_verts[-1][k], ring_verts[-1][kn], cap_end))
        f1.smooth = True
        for lp, uv in zip(f1.loops, (ring_uvs[-1][k], ring_uvs[-1][kn], (0.5, 1.0))):
            lp[uv_layer].uv = uv
        created_faces.append(f1)

    bmesh.ops.recalc_face_normals(bm, faces=created_faces)
    return created_faces


def add_hair_undercap_bm(
    bm: Any,
    uv_layer: Any,
    head_center: tuple[float, float, float],
    radii: tuple[float, float, float],
    *,
    u_segments: int = 20,
    v_segments: int = 12,
    deform_fn: Callable[[float, float, float, float, float, float], tuple[float, float, float]] | None = None,
    snap_body: Any = None,
    shell_offset: float | Callable[[float, float, float, Any, Any], float] = 0.0,
) -> list[Any]:
    """Build a dark recessed skull-liner undercap mapped into the valley-AO corner of Mat_Hair UVMap."""
    import bmesh
    from mathutils import Vector

    cx, cy, cz = head_center
    rx, ry, rz = radii
    if snap_body is not None:
        mat_world = snap_body.matrix_world
        mat_inv = mat_world.inverted()
        norm_mat = mat_world.to_3x3().inverted().transposed()
    else:
        mat_world = mat_inv = norm_mat = None

    def make_pt(nx: float, ny: float, nz: float) -> Vector:
        wx = cx + nx * rx
        wy = cy + ny * ry
        wz = cz + nz * rz
        if deform_fn is not None:
            wx, wy, wz = deform_fn(nx, ny, nz, wx, wy, wz)
        pt = Vector((wx, wy, wz))
        if snap_body is not None:
            ok, loc_local, norm_local, _ = snap_body.closest_point_on_mesh(mat_inv @ pt)
            if ok:
                loc = mat_world @ loc_local
                norm = (norm_mat @ norm_local).normalized()
                off = float(shell_offset(nx, ny, nz, loc, norm)) if callable(shell_offset) else float(shell_offset)
                pt = loc + norm * off
        return pt

    south_pole = bm.verts.new(make_pt(0.0, 0.0, -1.0))
    north_pole = bm.verts.new(make_pt(0.0, 0.0, 1.0))
    rings: list[list[Any]] = []
    for iv in range(1, v_segments):
        phi = math.pi * (-0.5 + iv / float(v_segments))
        cos_p, sin_p = math.cos(phi), math.sin(phi)
        row: list[Any] = []
        for iu in range(u_segments):
            theta = 2.0 * math.pi * iu / float(u_segments)
            nx = cos_p * math.cos(theta)
            ny = cos_p * math.sin(theta)
            nz = sin_p
            row.append(bm.verts.new(make_pt(nx, ny, nz)))
        rings.append(row)

    def map_ao_uv(iu: float, iv: float) -> tuple[float, float]:
        return (0.02 + 0.03 * (iu / float(u_segments)), 0.04 + 0.07 * (iv / float(v_segments)))

    created_faces: list[Any] = []
    for iu in range(u_segments):
        iun = (iu + 1) % u_segments
        f_s = bm.faces.new((south_pole, rings[0][iun], rings[0][iu]))
        f_s.smooth = True
        for lp, uv in zip(f_s.loops, (map_ao_uv(iu + 0.5, 0.0), map_ao_uv(iu + 1.0, 1.0), map_ao_uv(iu, 1.0))):
            lp[uv_layer].uv = uv
        created_faces.append(f_s)

        for iv in range(len(rings) - 1):
            fq = bm.faces.new((rings[iv][iu], rings[iv][iun], rings[iv + 1][iun], rings[iv + 1][iu]))
            fq.smooth = True
            for lp, uv in zip(
                fq.loops,
                (map_ao_uv(iu, iv + 1), map_ao_uv(iu + 1, iv + 1), map_ao_uv(iu + 1, iv + 2), map_ao_uv(iu, iv + 2)),
            ):
                lp[uv_layer].uv = uv
            created_faces.append(fq)

        f_n = bm.faces.new((rings[-1][iu], rings[-1][iun], north_pole))
        f_n.smooth = True
        for lp, uv in zip(
            f_n.loops,
            (map_ao_uv(iu, v_segments - 1), map_ao_uv(iu + 1, v_segments - 1), map_ao_uv(iu + 0.5, v_segments)),
        ):
            lp[uv_layer].uv = uv
        created_faces.append(f_n)

    bmesh.ops.recalc_face_normals(bm, faces=created_faces)
    return created_faces


def _smooth_step_hair(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _sample_mirrored_rim(
    rim_profile: list[tuple[float, float, float, float]],
    deg_val: float,
) -> tuple[float, float, float]:
    """Sample a mirror-symmetric rim curve (deg, x, y, z) smoothly using finite-difference cubic Hermite."""
    from mathutils import Vector

    knots = sorted(rim_profile, key=lambda item: float(item[0]))
    if len(knots) < 2:
        raise ValueError("rim_profile requires at least 2 (deg, x, y, z) control points")

    ext: list[tuple[float, Vector]] = []
    for d, x, y, z in reversed(knots[1:]):
        ext.append((-float(d), Vector((-float(x), float(y), float(z)))))
    for d, x, y, z in knots:
        ext.append((float(d), Vector((float(x), float(y), float(z)))))
    for d, x, y, z in reversed(knots[:-1]):
        ext.append((360.0 - float(d), Vector((-float(x), float(y), float(z)))))

    n = len(ext)
    slopes: list[Vector] = []
    for i in range(n):
        if i == 0:
            s = (ext[1][1] - ext[0][1]) / max(1e-5, ext[1][0] - ext[0][0])
        elif i == n - 1:
            s = (ext[-1][1] - ext[-2][1]) / max(1e-5, ext[-1][0] - ext[-2][0])
        else:
            s0 = (ext[i][1] - ext[i - 1][1]) / max(1e-5, ext[i][0] - ext[i - 1][0])
            s1 = (ext[i + 1][1] - ext[i][1]) / max(1e-5, ext[i + 1][0] - ext[i][0])
            s = 0.5 * (s0 + s1)
        slopes.append(s)

    target = max(0.0, min(180.0, float(deg_val)))
    idx = 0
    for i in range(n - 1):
        if ext[i][0] <= target <= ext[i + 1][0]:
            idx = i
            break

    d0, p0 = ext[idx]
    d1, p1 = ext[idx + 1]
    h = max(1e-5, d1 - d0)
    u = (target - d0) / h
    u2 = u * u
    u3 = u2 * u
    m0 = slopes[idx] * h
    m1 = slopes[idx + 1] * h
    val = (
        (2.0 * u3 - 3.0 * u2 + 1.0) * p0
        + (u3 - 2.0 * u2 + u) * m0
        + (-2.0 * u3 + 3.0 * u2) * p1
        + (u3 - u2) * m1
    )
    return (float(val.x), float(val.y), float(val.z))


def build_sculpted_hair_dome(
    bm: Any,
    uv_layer: Any,
    base_body: Any,
    head_center: tuple[float, float, float],
    H: float,
    *,
    rim_profile: list[tuple[float, float, float, float]],
    lobes_per_side: int = 6,
    steps_per_lobe: int = 7,
    n_ring: int = 14,
    part_y_front: float = -0.118,
    part_y_whorl: float = 0.028,
    base_floor: float = 0.0085,
    lobe_relief: float = 0.021,
    back_boost: float = 0.006,
    crease_power: float = 0.42,
    micro_amp: float = 0.075,
    exclude_z_below: float = 0.635,
) -> list[Any]:
    """Build a single continuous pinched-V-crease sculpted hair dome with seamless lobe UVs."""
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    hc = Vector(head_center)

    bm_skull = bmesh.new()
    bm_skull.from_mesh(base_body.data)
    bm_skull.transform(base_body.matrix_world)
    bm_skull.verts.ensure_lookup_table()
    cutoff_z = float(exclude_z_below) * H
    to_del = [v for v in bm_skull.verts if v.co.z < cutoff_z]
    if to_del:
        bmesh.ops.delete(bm_skull, geom=to_del, context="VERTS")
    bm_skull.verts.ensure_lookup_table()
    bm_skull.faces.ensure_lookup_table()
    skull_bvh = BVHTree.FromBMesh(bm_skull)
    bm_skull.free()

    def snap_skull_ray(direction: Vector) -> tuple[Vector, Vector]:
        d = direction.normalized()
        loc, norm, _idx, _dist = skull_bvh.ray_cast(hc, d, 1.5 * H)
        if loc is not None and norm is not None:
            return loc, norm.normalized()
        n_loc, n_norm, _n_idx, _n_dist = skull_bvh.find_nearest(hc + d * (0.175 * H))
        if n_loc is not None and n_norm is not None:
            return n_loc, n_norm.normalized()
        return hc + d * (0.170 * H), d

    j_half = lobes_per_side * steps_per_lobe
    n_alpha = 2 * j_half
    j_whorl = max(1, round(0.62 * j_half))

    # Build shared center-parting spine vertices (j = 0..j_whorl)
    part_verts: list[Any] = []
    for k in range(j_whorl + 1):
        side_alpha = math.pi * k / float(j_half)
        front_u = max(0.0, 1.0 - side_alpha / (0.62 * math.pi))
        y_root = (part_y_whorl + (part_y_front - part_y_whorl) * (front_u ** 1.15)) * H
        root_target = Vector((0.0, y_root, hc.z + 0.175 * H))
        dir_root = (root_target - hc).normalized()
        loc, norm = snap_skull_ray(dir_root)
        out_n = (norm * 0.65 + dir_root * 0.35).normalized()
        part_verts.append(bm.verts.new(loc + out_n * (base_floor * H)))
    whorl_vert = part_verts[j_whorl]

    ring_verts: list[list[Any]] = []
    ring_t: list[float] = []

    for i in range(1, n_ring + 2):
        is_tuck = i == (n_ring + 1)
        t = 1.0 if is_tuck else ((i / float(n_ring)) ** 0.94)
        ring_t.append(t)
        row: list[Any] = []
        for j in range(n_alpha):
            alpha = 2.0 * math.pi * j / float(n_alpha)
            if alpha <= math.pi:
                side_alpha = alpha
                x_sign = 1.0
            else:
                side_alpha = 2.0 * math.pi - alpha
                x_sign = -1.0

            front_u = max(0.0, 1.0 - side_alpha / (0.62 * math.pi))
            y_root = (part_y_whorl + (part_y_front - part_y_whorl) * (front_u ** 1.15)) * H
            dir_root = (Vector((0.0, y_root, hc.z + 0.175 * H)) - hc).normalized()

            rx_l, ry_r, rz_r = _sample_mirrored_rim(rim_profile, math.degrees(side_alpha))
            dir_rim = (Vector((x_sign * rx_l * H, ry_r * H, rz_r * H)) - hc).normalized()

            dir_pt = dir_root.slerp(dir_rim, t).normalized()
            loc, norm = snap_skull_ray(dir_pt)
            out_n = (norm * 0.65 + dir_pt * 0.35).normalized()

            if is_tuck:
                pos = loc - out_n * (0.008 * H)
            else:
                phase = (side_alpha / math.pi) * float(lobes_per_side)
                pillow = abs(math.sin(math.pi * phase)) ** crease_power
                micro = micro_amp * (0.5 - 0.5 * math.cos(4.0 * math.pi * phase))
                part_swell = _smooth_step_hair(0.0, 0.15, t) ** 0.72
                rim_round = 1.0 - 0.68 * (_smooth_step_hair(0.80, 1.0, t) ** 1.35)
                back_w = _smooth_step_hair(0.55 * math.pi, 0.85 * math.pi, side_alpha)
                crease_fade = (1.0 - 0.58 * _smooth_step_hair(0.76, 1.0, t)) * _smooth_step_hair(0.02, 0.14, t)
                relief_h = (lobe_relief + back_boost * back_w) * H * part_swell * rim_round
                lift = base_floor * H + relief_h * (0.28 + 0.72 * (1.0 - crease_fade + crease_fade * min(1.0, pillow + micro)))
                pos = loc + out_n * lift
            row.append(bm.verts.new(pos))
        ring_verts.append(row)

    created_faces: list[Any] = []
    # Connect shared parting spine & crown whorl (ring 0) to ring_verts[0] (i=1)
    v1_first = ring_t[0]
    for j in range(n_alpha):
        jn = (j + 1) % n_alpha
        u0 = (j % steps_per_lobe) / float(steps_per_lobe)
        u1 = ((j % steps_per_lobe) + 1) / float(steps_per_lobe)

        if j < j_whorl:
            verts_f = (part_verts[j], ring_verts[0][j], ring_verts[0][jn], part_verts[j + 1])
            uvs_f = ((u0, 0.0), (u0, v1_first), (u1, v1_first), (u1, 0.0))
        elif j < n_alpha - j_whorl:
            verts_f = (whorl_vert, ring_verts[0][j], ring_verts[0][jn])
            uvs_f = ((0.5 * (u0 + u1), 0.0), (u0, v1_first), (u1, v1_first))
        else:
            k_cur = n_alpha - j
            k_next = n_alpha - (j + 1)
            verts_f = (part_verts[k_cur], ring_verts[0][j], ring_verts[0][jn], part_verts[k_next])
            uvs_f = ((u0, 0.0), (u0, v1_first), (u1, v1_first), (u1, 0.0))

        f = bm.faces.new(verts_f)
        f.smooth = True
        for lp, uv in zip(f.loops, uvs_f):
            lp[uv_layer].uv = uv
        created_faces.append(f)

    # Connect rings i=1..n_ring+1
    for idx_r in range(len(ring_verts) - 1):
        v_a = ring_t[idx_r]
        v_b = ring_t[idx_r + 1]
        for j in range(n_alpha):
            jn = (j + 1) % n_alpha
            u0 = (j % steps_per_lobe) / float(steps_per_lobe)
            u1 = ((j % steps_per_lobe) + 1) / float(steps_per_lobe)
            f = bm.faces.new(
                (ring_verts[idx_r][j], ring_verts[idx_r + 1][j], ring_verts[idx_r + 1][jn], ring_verts[idx_r][jn])
            )
            f.smooth = True
            for lp, uv in zip(f.loops, ((u0, v_a), (u0, v_b), (u1, v_b), (u1, v_a))):
                lp[uv_layer].uv = uv
            created_faces.append(f)

    bmesh.ops.recalc_face_normals(bm, faces=created_faces)
    return created_faces


def build_sculpted_ponytail(
    bm: Any,
    uv_layer: Any,
    spine_pts: list[tuple[float, float, float]],
    radii: list[float],
    *,
    groove_count: int = 6,
    steps_per_groove: int = 6,
    sub_steps: int = 3,
    groove_depth: float = 0.20,
    groove_power: float = 0.45,
    twist_rad: float = 0.55,
) -> list[Any]:
    """Sweep a single continuous teardrop ponytail with deep pinched V-grooves and seamless UVs."""
    import bmesh
    from mathutils import Vector

    if len(spine_pts) < 2 or len(spine_pts) != len(radii):
        raise ValueError("build_sculpted_ponytail requires >= 2 spine_pts matching radii length")

    dense_pts = _catmull_rom_sample(spine_pts, sub_steps, is_scalar=False)
    dense_r = _catmull_rom_sample(radii, sub_steps, is_scalar=True)
    total = len(dense_pts)
    n_theta = groove_count * steps_per_groove

    ring_verts: list[list[Any]] = []
    prev_up = Vector((0.0, 1.0, 0.0))

    for idx, (pt, r_val) in enumerate(zip(dense_pts, dense_r)):
        if idx == 0:
            tan = (dense_pts[1] - dense_pts[0]).normalized()
        elif idx == total - 1:
            tan = (dense_pts[-1] - dense_pts[-2]).normalized()
        else:
            tan = (dense_pts[idx + 1] - dense_pts[idx - 1]).normalized()

        if abs(tan.dot(prev_up)) > 0.92:
            prev_up = Vector((1.0, 0.0, 0.0)) if abs(tan.x) < 0.9 else Vector((0.0, 0.0, 1.0))
        side = tan.cross(prev_up).normalized()
        up = side.cross(tan).normalized()
        prev_up = up

        t_along = idx / float(max(1, total - 1))
        along_env = math.sin(math.pi * t_along) ** 0.55
        r_row: list[Any] = []
        for k in range(n_theta):
            theta = 2.0 * math.pi * k / float(n_theta)
            theta_w = theta + twist_rad * t_along
            pinch = abs(math.sin(0.5 * groove_count * theta)) ** groove_power
            mod = 1.0 - groove_depth * (1.0 - pinch) * along_env
            rr = r_val * mod
            pos = pt + (side * math.cos(theta_w) + up * math.sin(theta_w)) * rr
            r_row.append(bm.verts.new(pos))
        ring_verts.append(r_row)

    start_dir = (dense_pts[0] - dense_pts[1]).normalized()
    end_dir = (dense_pts[-1] - dense_pts[-2]).normalized()
    cap_start = bm.verts.new(dense_pts[0] + start_dir * (dense_r[0] * 0.35))
    cap_end = bm.verts.new(dense_pts[-1] + end_dir * (dense_r[-1] * 1.15))

    created_faces: list[Any] = []
    for k in range(n_theta):
        kn = (k + 1) % n_theta
        u0 = (k % steps_per_groove) / float(steps_per_groove)
        u1 = ((k % steps_per_groove) + 1) / float(steps_per_groove)

        f0 = bm.faces.new((cap_start, ring_verts[0][kn], ring_verts[0][k]))
        f0.smooth = True
        for lp, uv in zip(f0.loops, ((0.5 * (u0 + u1), 0.0), (u1, 0.0), (u0, 0.0))):
            lp[uv_layer].uv = uv
        created_faces.append(f0)

        for idx in range(total - 1):
            v0 = idx / float(max(1, total - 1))
            v1 = (idx + 1) / float(max(1, total - 1))
            fq = bm.faces.new(
                (ring_verts[idx][k], ring_verts[idx][kn], ring_verts[idx + 1][kn], ring_verts[idx + 1][k])
            )
            fq.smooth = True
            for lp, uv in zip(fq.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
            created_faces.append(fq)

        f1 = bm.faces.new((ring_verts[-1][k], ring_verts[-1][kn], cap_end))
        f1.smooth = True
        for lp, uv in zip(f1.loops, ((u0, 1.0), (u1, 1.0), (0.5 * (u0 + u1), 1.0))):
            lp[uv_layer].uv = uv
        created_faces.append(f1)

    bmesh.ops.recalc_face_normals(bm, faces=created_faces)
    return created_faces
