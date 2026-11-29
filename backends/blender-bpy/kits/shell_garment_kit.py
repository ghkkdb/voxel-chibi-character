"""Body-shell extraction garment kit and flattened sculpted hair ribbons for Hunyuan clay masters."""

from __future__ import annotations

import json
import math
from typing import Any, Callable


def _prune_small_islands(bm: Any, min_faces: int = 12) -> None:
    import bmesh

    visited: set[Any] = set()
    to_delete: list[Any] = []
    for face in list(bm.faces):
        if face in visited:
            continue
        island: list[Any] = []
        stack = [face]
        visited.add(face)
        while stack:
            cur = stack.pop()
            island.append(cur)
            for edge in cur.edges:
                for adj in edge.link_faces:
                    if adj not in visited:
                        visited.add(adj)
                        stack.append(adj)
        if len(island) < min_faces:
            to_delete.extend(island)

    if to_delete:
        bmesh.ops.delete(bm, geom=to_delete, context="FACES")

    orphan_verts = [v for v in bm.verts if not v.link_faces]
    if orphan_verts:
        bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")


def _extract_ordered_boundary_loops(bm: Any) -> list[list[Any]]:
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    if not boundary_edges:
        return []

    adj: dict[Any, list[Any]] = {}
    for e in boundary_edges:
        v0, v1 = e.verts[0], e.verts[1]
        adj.setdefault(v0, []).append(e)
        adj.setdefault(v1, []).append(e)

    visited_edges: set[Any] = set()
    loops: list[list[Any]] = []
    for start_edge in boundary_edges:
        if start_edge in visited_edges:
            continue
        visited_edges.add(start_edge)
        v_start = start_edge.verts[0]
        v_cur = start_edge.verts[1]
        loop_verts = [v_start, v_cur]

        guard = len(boundary_edges) + 4
        while guard > 0:
            guard -= 1
            nxt_edge = None
            for cand in adj.get(v_cur, []):
                if cand not in visited_edges:
                    nxt_edge = cand
                    break
            if nxt_edge is None:
                break
            visited_edges.add(nxt_edge)
            v_nxt = nxt_edge.other_vert(v_cur)
            if v_nxt == v_start:
                break
            loop_verts.append(v_nxt)
            v_cur = v_nxt

        if len(loop_verts) >= 3:
            loops.append(loop_verts)
    return loops


def extract_body_shell(
    base_body: Any,
    name: str,
    select_fn: Callable[[Any], bool],
    material: Any,
    *,
    offset: float | Callable[[Any], float] = 0.0085,
    hem_tuck: float = 0.0075,
    smooth_iters: int = 5,
    boundary_smooth_iters: int = 24,
    flare_fn: Callable[[Any], Any] | None = None,
    flatten_bottom_z: float | None = None,
    clean_cut_z: float | None = None,
    bisect_bottom_z: float | None = None,
    secondary_material: Any = None,
    secondary_face_fn: Callable[[Any], bool] | None = None,
) -> Any:
    """Extract a watertight clothing/hair shell directly from Base_Body faces with smoothed chamfered hems."""
    import bpy
    import bmesh
    from mathutils import Vector

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    if secondary_material is not None:
        obj.data.materials.append(secondary_material)

    bm = bmesh.new()
    bm.from_mesh(base_body.data)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()

    del_faces = [f for f in bm.faces if not select_fn(f.calc_center_median())]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    orphan_verts = [v for v in bm.verts if not v.link_faces]
    if orphan_verts:
        bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")

    _prune_small_islands(bm, min_faces=12)
    if bisect_bottom_z is not None:
        bmesh.ops.bisect_plane(
            bm,
            geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
            dist=1e-5,
            plane_co=(0.0, 0.0, float(bisect_bottom_z)),
            plane_no=(0.0, 0.0, 1.0),
            clear_inner=True,
            clear_outer=False,
        )
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Smooth open boundary loops evenly without edge pinching
    total_b_iters = max(0, int(boundary_smooth_iters))
    project_cutoff = int(total_b_iters * 0.70)
    for b_idx in range(total_b_iters):
        boundary_verts = [v for v in bm.verts if any(e.is_boundary for e in v.link_edges)]
        if not boundary_verts:
            break
        updates: dict[Any, Vector] = {}
        for v in boundary_verts:
            b_nbrs = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(b_nbrs) >= 2:
                avg = sum(b_nbrs, Vector((0.0, 0.0, 0.0))) / float(len(b_nbrs))
                blended = v.co.lerp(avg, 0.45)
                if b_idx < project_cutoff:
                    ok, loc, _norm, _idx = base_body.closest_point_on_mesh(blended)
                    updates[v] = loc if ok else blended
                else:
                    updates[v] = blended
        for v, pos in updates.items():
            v.co = pos

    # Gentle interior Laplacian relaxation
    boundary_set = {v for v in bm.verts if any(e.is_boundary for e in v.link_edges)}
    for _ in range(max(0, int(smooth_iters))):
        updates = {}
        for v in bm.verts:
            if v in boundary_set:
                continue
            nbrs = [e.other_vert(v).co for e in v.link_edges]
            if nbrs:
                avg = sum(nbrs, Vector((0.0, 0.0, 0.0))) / float(len(nbrs))
                updates[v] = v.co.lerp(avg, 0.35)
        for v, pos in updates.items():
            v.co = pos

    if flare_fn is not None:
        for v in bm.verts:
            res = flare_fn(v.co)
            if res is not None:
                v.co = Vector(res)

    bm.normal_update()
    # Outward normal displacement (supports float or per-vertex spatial callback)
    offsets = []
    for v in bm.verts:
        d = float(offset(v.co)) if callable(offset) else float(offset)
        offsets.append((v, v.normal.copy() * d))
    for v, disp in offsets:
        v.co += disp

    # Record smoothed outer rim boundary loops before inward hem tucking so extract_boundary_trim sits flush
    outer_loops = _extract_ordered_boundary_loops(bm)
    serialized_loops = [[[float(v.co.x), float(v.co.y), float(v.co.z)] for v in lp] for lp in outer_loops]

    # Chamfered 2-step inward boundary tuck (zero redundant inner back-shell triangles)
    if hem_tuck > 1e-6:
        b_edges = [e for e in bm.edges if e.is_boundary]
        if b_edges:
            for frac, z_bias in ((0.42, -0.0008), (0.58, -0.0012)):
                cur_b_edges = [e for e in bm.edges if e.is_boundary]
                cur_b_verts = list({v for e in cur_b_edges for v in e.verts})
                ext_dirs: dict[Any, Vector] = {}
                for v in cur_b_verts:
                    inward = -v.normal
                    if flatten_bottom_z is not None and v.co.z <= flatten_bottom_z + 0.006:
                        inward.z = 0.0
                    if inward.length < 1e-6:
                        inward = Vector((0.0, 0.0, 1.0))
                    inward.normalize()
                    ext_dirs[v] = inward * (hem_tuck * frac) + Vector((0.0, 0.0, z_bias if flatten_bottom_z is None else 0.0))

                res = bmesh.ops.extrude_edge_only(bm, edges=cur_b_edges)
                new_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
                for nv in new_verts:
                    src = next((e.other_vert(nv) for e in nv.link_edges if e.other_vert(nv) in ext_dirs), None)
                    if src is not None:
                        nv.co = src.co + ext_dirs[src]

    if flatten_bottom_z is not None:
        thresh = float(flatten_bottom_z) + 0.0045
        for v in bm.verts:
            if v.co.z < thresh:
                v.co.z = float(flatten_bottom_z)

    if clean_cut_z is not None:
        all_geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(
            bm,
            geom=all_geom,
            dist=1e-5,
            plane_co=(0.0, 0.0, float(clean_cut_z)),
            plane_no=(0.0, 0.0, 1.0),
            clear_inner=False,
            clear_outer=False,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if secondary_material is not None and secondary_face_fn is not None:
        for f in bm.faces:
            f.material_index = 1 if secondary_face_fn(f.calc_center_median()) else 0
    else:
        for f in bm.faces:
            f.material_index = 0

    bm.to_mesh(mesh)
    bm.free()

    for poly in obj.data.polygons:
        poly.use_smooth = True
    obj["_outer_loops_json"] = json.dumps(serialized_loops)
    return obj


def _smooth_and_resample_loop(
    pts: list[Any],
    smooth_iters: int = 6,
    target_count: int = 18,
    radial_gain: float = 1.02,
) -> list[Any]:
    from mathutils import Vector

    if len(pts) <= 4:
        return list(pts)
    cur = [Vector(p) for p in pts]
    center = sum(cur, Vector((0.0, 0.0, 0.0))) / float(len(cur))
    avg_r_before = sum((p - center).length for p in cur) / float(len(cur))
    for _ in range(smooth_iters):
        nxt = []
        n = len(cur)
        for i in range(n):
            nxt.append(cur[i] * 0.5 + (cur[(i - 1) % n] + cur[(i + 1) % n]) * 0.25)
        cur = nxt

    # Restore radial girth + subtle configurable outward rim push so trim tubes hug shell rims cleanly
    avg_r_after = sum((p - center).length for p in cur) / float(len(cur))
    if avg_r_after > 1e-5:
        scale = (avg_r_before / avg_r_after) * float(radial_gain)
        cur = [center + (p - center) * scale for p in cur]

    if len(cur) <= target_count:
        return cur
    out = []
    n = len(cur)
    for k in range(target_count):
        f_idx = (k / float(target_count)) * n
        i0 = int(f_idx) % n
        i1 = (i0 + 1) % n
        frac = f_idx - int(f_idx)
        out.append(cur[i0].lerp(cur[i1], frac))
    return out


def extract_boundary_trim(
    shell_obj: Any,
    name: str,
    loop_filter_fn: Callable[[Any], bool],
    material: Any,
    *,
    radius: float = 0.0062,
    resolution_u: int = 2,
    bevel_resolution: int = 1,
    loop_points: int = 18,
    radial_gain: float = 1.02,
) -> Any:
    """Turn selected outer boundary loop(s) of a shell into smooth low-poly sculpted NURBS collar/cuff rims."""
    import bpy
    import bmesh
    from mathutils import Vector

    raw_loops = shell_obj.get("_outer_loops_json")
    loops_pts: list[list[Vector]] = []
    if isinstance(raw_loops, str) and raw_loops.strip():
        for lp in json.loads(raw_loops):
            loops_pts.append([Vector(p) for p in lp])
    else:
        bm = bmesh.new()
        bm.from_mesh(shell_obj.data)
        for lp in _extract_ordered_boundary_loops(bm):
            loops_pts.append([v.co.copy() for v in lp])
        bm.free()

    matched_loops: list[list[Vector]] = []
    for lp in loops_pts:
        if len(lp) < 3:
            continue
        centroid = sum(lp, Vector((0.0, 0.0, 0.0))) / float(len(lp))
        if loop_filter_fn(centroid):
            matched_loops.append(lp)

    if not matched_loops:
        raise ValueError(f"No matching boundary loop found on {shell_obj.name} for trim {name}")

    curve_data = bpy.data.curves.new(f"{name}_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = resolution_u
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = bevel_resolution
    curve_data.use_fill_caps = True

    for lp in matched_loops:
        pts = _smooth_and_resample_loop(lp, smooth_iters=10, target_count=loop_points, radial_gain=radial_gain)
        spline = curve_data.splines.new(type="NURBS")
        spline.points.add(len(pts) - 1)
        for idx, pt in enumerate(pts):
            spline.points[idx].co = (pt.x, pt.y, pt.z, 1.0)
        spline.use_cyclic_u = True
        spline.order_u = min(4, len(pts))

    trim_obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(trim_obj)
    bpy.ops.object.select_all(action="DESELECT")
    trim_obj.select_set(True)
    bpy.context.view_layer.objects.active = trim_obj
    bpy.ops.object.convert(target="MESH")
    mesh_obj = bpy.context.active_object
    for poly in mesh_obj.data.polygons:
        poly.use_smooth = True
    mesh_obj.data.materials.append(material)
    return mesh_obj


def create_sculpted_hair_lock(
    base_body: Any,
    name: str,
    points: list[tuple[float, float, float, float]],
    material: Any,
    *,
    width: float = 0.048,
    thickness: float = 0.026,
    resolution_u: int = 4,
    bevel_resolution: int = 1,
    snap_offset: float | None = None,
    weight_group: str | None = None,
) -> Any:
    """Create a plump sculpted clay lock ribbon that snaps smoothly onto Base_Body skull curvature."""
    import bpy
    from mathutils import Vector

    if len(points) < 2:
        raise ValueError("Hair lock requires at least 2 control points")

    # Plump rounded oval cross-section curve bevel object (stays soft & organic from all angles)
    bev_curve = bpy.data.curves.new(f"{name}_BevelProfile", type="CURVE")
    bev_curve.dimensions = "2D"
    bev_curve.resolution_u = max(1, bevel_resolution)
    bev_spline = bev_curve.splines.new("NURBS")
    rx, ry = width * 0.5, thickness * 0.5
    oval_pts = []
    num_prof = 8
    for i in range(num_prof):
        ang = 2.0 * math.pi * i / num_prof
        oval_pts.append((rx * math.cos(ang), ry * math.sin(ang)))
    bev_spline.points.add(len(oval_pts) - 1)
    for idx, (ox, oy) in enumerate(oval_pts):
        bev_spline.points[idx].co = (ox, oy, 0.0, 1.0)
    bev_spline.use_cyclic_u = True
    bev_spline.order_u = 4

    bev_obj = bpy.data.objects.new(f"{name}_BevelObj", bev_curve)
    bpy.context.collection.objects.link(bev_obj)

    curve_data = bpy.data.curves.new(f"{name}_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = resolution_u
    curve_data.bevel_mode = "OBJECT"
    curve_data.bevel_object = bev_obj
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("NURBS")
    spline.points.add(len(points) - 1)
    n_pts = len(points)
    for idx, (x, y, z, rad) in enumerate(points):
        pt = Vector((x, y, z))
        if snap_offset is not None and 0 < idx < n_pts - 1:
            ok, loc, norm, _f = base_body.closest_point_on_mesh(pt)
            if ok:
                pt = loc + norm * float(snap_offset)
        spline.points[idx].co = (pt.x, pt.y, pt.z, 1.0)
        spline.points[idx].radius = max(0.03, float(rad))
    spline.use_endpoint_u = True
    spline.order_u = min(4, len(points))

    lock_obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(lock_obj)

    bpy.ops.object.select_all(action="DESELECT")
    lock_obj.select_set(True)
    bpy.context.view_layer.objects.active = lock_obj
    bpy.ops.object.convert(target="MESH")

    mesh_obj = bpy.context.active_object
    # Clean temporary bevel curve object & data
    bpy.data.objects.remove(bev_obj, do_unlink=True)
    bpy.data.curves.remove(bev_curve)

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


def _add_swept_hair_lobe_bm(
    bm: Any,
    pts: list[tuple[float, float, float]],
    radii: list[float],
    *,
    segments: int = 12,
) -> None:
    """Sweep a rounded hemisphere-capped clay hair lobe through multi-point spine in bmesh."""
    from mathutils import Vector

    vecs = [Vector(p) for p in pts]
    # Subdivide path softly with Catmull-like midpoint smoothing for extra roundness
    dense_pts: list[Vector] = []
    dense_rads: list[float] = []
    sub_steps = 4
    n = len(vecs)
    for i in range(n - 1):
        for s in range(sub_steps):
            t = s / float(sub_steps)
            dense_pts.append(vecs[i].lerp(vecs[i + 1], t))
            dense_rads.append(radii[i] + (radii[i + 1] - radii[i]) * t)
    dense_pts.append(vecs[-1])
    dense_rads.append(radii[-1])

    ring_verts: list[list[Any]] = []
    prev_up = Vector((0.0, 1.0, 0.0))
    total = len(dense_pts)
    for idx, (pt, rad) in enumerate(zip(dense_pts, dense_rads)):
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

        ring: list[Any] = []
        for k in range(segments):
            ang = 2.0 * math.pi * k / segments
            ring.append(bm.verts.new(pt + (side * math.cos(ang) + up * math.sin(ang)) * rad))
        ring_verts.append(ring)

    start_dir = (dense_pts[0] - dense_pts[1]).normalized()
    end_dir = (dense_pts[-1] - dense_pts[-2]).normalized()
    cap0 = bm.verts.new(dense_pts[0] + start_dir * (dense_rads[0] * 0.72))
    cap1 = bm.verts.new(dense_pts[-1] + end_dir * (dense_rads[-1] * 0.72))

    for k in range(segments):
        nxt = (k + 1) % segments
        bm.faces.new((cap0, ring_verts[0][nxt], ring_verts[0][k]))
        for i in range(len(ring_verts) - 1):
            bm.faces.new((ring_verts[i][k], ring_verts[i][nxt], ring_verts[i + 1][nxt], ring_verts[i + 1][k]))
        bm.faces.new((ring_verts[-1][k], ring_verts[-1][nxt], cap1))


def build_unified_sculpted_hair(
    base_body: Any,
    name: str,
    material: Any,
    H: float,
    *,
    target_tris: int = 2400,
) -> Any:
    """Build a single watertight Voxel+Smooth sculpted clay hair helmet with bangs, sideburns, ahoge, and rear bob."""
    import bpy
    import bmesh
    from mathutils import Vector

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if material is not None:
        obj.data.materials.append(material)

    bm = bmesh.new()

    # 1. Plump rounded crown volume clearing front face/brows & both Hunyuan ears cleanly
    crown_c = Vector((0.0, 0.015 * H, 0.855 * H))
    crown_r = (0.184 * H, 0.194 * H, 0.155 * H)
    res = bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=1.0)
    for v in res["verts"]:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Lift lower front face/cheek side above brow line (z >= 0.835*H)
        if ny < -0.10 and nz < 0.08:
            nz = max(nz, 0.08 + (-ny - 0.10) * 0.10)
        wx = crown_c.x + nx * crown_r[0]
        wy = crown_c.y + ny * crown_r[1]
        wz = crown_c.z + nz * crown_r[2]
        # Carve cleanly around left & right Hunyuan sculpted ear boxes
        if abs(wx) > 0.158 * H and -0.025 * H <= wy <= 0.082 * H and wz < 0.858 * H:
            wz = 0.858 * H
        v.co = Vector((wx, wy, wz))

    # 2. Five overlapping curved bang lobes sweeping cleanly above eyebrows (brow z = 0.804*H)
    bang_specs = [
        # (pts, radii)
        ([(0.0, -0.06 * H, 0.96 * H), (-0.005 * H, -0.175 * H, 0.885 * H), (0.004 * H, -0.168 * H, 0.816 * H)], [0.036 * H, 0.038 * H, 0.022 * H]),
        ([(-0.025 * H, -0.05 * H, 0.955 * H), (-0.062 * H, -0.176 * H, 0.885 * H), (-0.064 * H, -0.166 * H, 0.822 * H)], [0.036 * H, 0.038 * H, 0.024 * H]),
        ([(0.025 * H, -0.05 * H, 0.955 * H), (0.062 * H, -0.176 * H, 0.885 * H), (0.064 * H, -0.166 * H, 0.822 * H)], [0.036 * H, 0.038 * H, 0.024 * H]),
        ([(-0.065 * H, -0.04 * H, 0.94 * H), (-0.116 * H, -0.152 * H, 0.875 * H), (-0.122 * H, -0.138 * H, 0.808 * H)], [0.034 * H, 0.036 * H, 0.024 * H]),
        ([(0.065 * H, -0.04 * H, 0.94 * H), (0.116 * H, -0.152 * H, 0.875 * H), (0.122 * H, -0.138 * H, 0.808 * H)], [0.034 * H, 0.036 * H, 0.024 * H]),
    ]
    for b_pts, b_rads in bang_specs:
        _add_swept_hair_lobe_bm(bm, b_pts, b_rads, segments=12)

    # 3. Cute rounded crown swirl / ahoge tuft on top
    _add_swept_hair_lobe_bm(
        bm,
        [(0.010 * H, -0.030 * H, 0.995 * H), (-0.008 * H, -0.038 * H, 1.028 * H), (-0.028 * H, -0.045 * H, 1.038 * H)],
        [0.024 * H, 0.018 * H, 0.010 * H],
        segments=10,
    )

    # 4. Soft curved sideburn lobes cleanly framing in front of the ears
    for sign in (1.0, -1.0):
        _add_swept_hair_lobe_bm(
            bm,
            [(sign * 0.138 * H, -0.068 * H, 0.855 * H), (sign * 0.152 * H, -0.065 * H, 0.800 * H), (sign * 0.148 * H, -0.048 * H, 0.745 * H)],
            [0.028 * H, 0.025 * H, 0.016 * H],
            segments=10,
        )

    # 5. Five broad rounded rear bob lobes hugging tightly along back skull
    for bx_r in (-0.105, -0.055, 0.0, 0.055, 0.105):
        bx = bx_r * H
        y_pull = abs(bx) * 0.22
        _add_swept_hair_lobe_bm(
            bm,
            [(bx * 0.82, 0.125 * H, 0.860 * H), (bx, 0.178 * H - y_pull, 0.765 * H), (bx * 0.86, 0.132 * H - y_pull * 0.8, 0.648 * H)],
            [0.038 * H, 0.036 * H, 0.028 * H],
            segments=12,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    remesh_mod = obj.modifiers.new(name="HairVoxelMerge", type="REMESH")
    remesh_mod.mode = "VOXEL"
    remesh_mod.voxel_size = H / 160.0
    remesh_mod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    smooth_mod = obj.modifiers.new(name="HairClaySmooth", type="SMOOTH")
    smooth_mod.factor = 0.52
    smooth_mod.iterations = 8
    bpy.ops.object.modifier_apply(modifier=smooth_mod.name)

    cur_tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    if cur_tris > target_tris:
        dec_mod = obj.modifiers.new(name="HairDecimate", type="DECIMATE")
        dec_mod.decimate_type = "COLLAPSE"
        dec_mod.ratio = max(0.03, float(target_tris) / float(cur_tris))
        dec_mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=dec_mod.name)

    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def _smooth_step_ribbon(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def add_body_conforming_ribbon(
    bm: Any,
    body_obj: Any,
    spine_probes: list[tuple[float, float, float]],
    *,
    width: float,
    thickness: float,
    surface_offset: float = 0.0042,
    exclude_z_above: float | None = None,
    sub_steps: int = 3,
    profile_segs: int = 8,
    end_blend: float = 0.14,
) -> list[Any]:
    """Sweep a rounded garment ribbon strictly conformed to the torso BVH (excluding overhanging head/chin)."""
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    if len(spine_probes) < 2:
        raise ValueError("add_body_conforming_ribbon requires at least 2 spine_probes")

    pts = [Vector(p) for p in spine_probes]
    if sub_steps > 1:
        padded = [2.0 * pts[0] - pts[1], *pts, 2.0 * pts[-1] - pts[-2]]
        dense_pts: list[Vector] = []
        for i in range(len(pts) - 1):
            p0, p1, p2, p3 = padded[i], padded[i + 1], padded[i + 2], padded[i + 3]
            for s in range(sub_steps):
                t = s / float(sub_steps)
                t2 = t * t
                t3 = t2 * t
                dense_pts.append(
                    0.5
                    * (
                        (2.0 * p1)
                        + (-p0 + p2) * t
                        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                    )
                )
        dense_pts.append(pts[-1])
    else:
        dense_pts = pts

    bm_body = bmesh.new()
    bm_body.from_mesh(body_obj.data)
    bm_body.transform(body_obj.matrix_world)
    bm_body.verts.ensure_lookup_table()
    if exclude_z_above is not None:
        z_lim = float(exclude_z_above)
        del_v = [v for v in bm_body.verts if v.co.z > z_lim]
        if del_v:
            bmesh.ops.delete(bm_body, geom=del_v, context="VERTS")
    bm_body.verts.ensure_lookup_table()
    bm_body.faces.ensure_lookup_table()
    body_bvh = BVHTree.FromBMesh(bm_body)
    bm_body.free()

    total = len(dense_pts)
    snapped_pts: list[Vector] = []
    raw_norms: list[Vector] = []
    for idx, pt in enumerate(dense_pts):
        t = idx / float(max(1, total - 1))
        snap_w = (
            _smooth_step_ribbon(0.0, end_blend, t) * (1.0 - _smooth_step_ribbon(1.0 - end_blend, 1.0, t))
            if end_blend > 1e-5
            else 1.0
        )
        loc, norm, _f, _d = body_bvh.find_nearest(pt)
        if loc is not None and norm is not None:
            out_n = norm.normalized()
            target = loc + out_n * (surface_offset + 0.5 * thickness)
            snapped_pts.append(pt.lerp(target, snap_w))
            raw_norms.append(out_n)
        else:
            snapped_pts.append(pt)
            raw_norms.append(Vector((0.0, 0.0, 1.0)))

    for _ in range(2):
        smoothed = [raw_norms[0]]
        for idx in range(1, total - 1):
            avg = (raw_norms[idx - 1] + 2.0 * raw_norms[idx] + raw_norms[idx + 1]).normalized()
            smoothed.append(avg)
        smoothed.append(raw_norms[-1])
        raw_norms = smoothed

    half_w = 0.5 * width
    half_t = 0.5 * thickness
    ring_verts: list[list[Any]] = []
    for idx, pt in enumerate(snapped_pts):
        if idx == 0:
            tan = (snapped_pts[1] - snapped_pts[0]).normalized()
        elif idx == total - 1:
            tan = (snapped_pts[-1] - snapped_pts[-2]).normalized()
        else:
            tan = (snapped_pts[idx + 1] - snapped_pts[idx - 1]).normalized()

        perp_n = raw_norms[idx] - tan * raw_norms[idx].dot(tan)
        if perp_n.length < 1e-5:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            perp_n = ref - tan * ref.dot(tan)
        out_n = perp_n.normalized()
        side = out_n.cross(tan).normalized()

        row: list[Any] = []
        for k in range(profile_segs):
            ang = 2.0 * math.pi * k / float(profile_segs)
            ca, sa = math.cos(ang), math.sin(ang)
            sx = math.copysign(abs(ca) ** 0.72, ca) * half_w
            sy = math.copysign(abs(sa) ** 0.85, sa) * half_t
            row.append(bm.verts.new(pt + side * sx + out_n * sy))
        ring_verts.append(row)

    start_dir = (snapped_pts[0] - snapped_pts[1]).normalized()
    end_dir = (snapped_pts[-1] - snapped_pts[-2]).normalized()
    cap0 = bm.verts.new(snapped_pts[0] + start_dir * (half_t * 0.6))
    cap1 = bm.verts.new(snapped_pts[-1] + end_dir * (half_t * 0.6))

    created_faces: list[Any] = []
    for k in range(profile_segs):
        kn = (k + 1) % profile_segs
        f0 = bm.faces.new((cap0, ring_verts[0][kn], ring_verts[0][k]))
        f0.smooth = True
        created_faces.append(f0)
        for idx in range(total - 1):
            fq = bm.faces.new(
                (ring_verts[idx][k], ring_verts[idx][kn], ring_verts[idx + 1][kn], ring_verts[idx + 1][k])
            )
            fq.smooth = True
            created_faces.append(fq)
        f1 = bm.faces.new((ring_verts[-1][k], ring_verts[-1][kn], cap1))
        f1.smooth = True
        created_faces.append(f1)

    bmesh.ops.recalc_face_normals(bm, faces=created_faces)
    return created_faces
