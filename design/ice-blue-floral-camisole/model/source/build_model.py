"""Clay-chibi character builder for 浅冰蓝碎花 · 侧马尾少女 atop base-master.blend."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from kits.base_humanoid import compute_joint_positions
from kits.hair_kit import add_sculpted_hair_strand, build_sculpted_hair_dome, build_sculpted_ponytail
from kits.material_kit import create_clay_hair_material, create_clay_material, hex_to_srgb_float
from kits.shell_garment_kit import add_body_conforming_ribbon, extract_body_shell
from pipeline.compat import set_principled_input


def _smooth_step(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _add_swept_lobe(
    bm: Any,
    pts: list[tuple[float, float, float]],
    radii: list[float],
    *,
    segments: int = 12,
    sub_steps: int = 4,
    ellipse_ratio: tuple[float, float] = (1.0, 1.0),
) -> None:
    """Sweep a rounded hemispherical-capped clay lobe along a 3D spine in bmesh."""
    from mathutils import Vector

    vecs = [Vector(p) for p in pts]
    dense_pts: list[Vector] = []
    dense_rads: list[float] = []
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
    ex, ey = ellipse_ratio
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
            offset = (side * (math.cos(ang) * ex) + up * (math.sin(ang) * ey)) * rad
            ring.append(bm.verts.new(pt + offset))
        ring_verts.append(ring)

    start_dir = (dense_pts[0] - dense_pts[1]).normalized()
    end_dir = (dense_pts[-1] - dense_pts[-2]).normalized()
    cap0 = bm.verts.new(dense_pts[0] + start_dir * (dense_rads[0] * 0.65))
    cap1 = bm.verts.new(dense_pts[-1] + end_dir * (dense_rads[-1] * 0.65))

    for k in range(segments):
        nxt = (k + 1) % segments
        bm.faces.new((cap0, ring_verts[0][nxt], ring_verts[0][k]))
        for i in range(len(ring_verts) - 1):
            bm.faces.new((ring_verts[i][k], ring_verts[i][nxt], ring_verts[i + 1][nxt], ring_verts[i + 1][k]))
        bm.faces.new((ring_verts[-1][k], ring_verts[-1][nxt], cap1))


def _remesh_smooth_decimate(obj: Any, voxel_size: float, target_tris: int, smooth_iters: int = 8) -> None:
    import bpy

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    remesh_mod = obj.modifiers.new(name="ClayVoxelMerge", type="REMESH")
    remesh_mod.mode = "VOXEL"
    remesh_mod.voxel_size = voxel_size
    remesh_mod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

    smooth_mod = obj.modifiers.new(name="ClaySmooth", type="SMOOTH")
    smooth_mod.factor = 0.52
    smooth_mod.iterations = smooth_iters
    bpy.ops.object.modifier_apply(modifier=smooth_mod.name)

    cur_tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    if cur_tris > target_tris:
        dec_mod = obj.modifiers.new(name="ClayDecimate", type="DECIMATE")
        dec_mod.decimate_type = "COLLAPSE"
        dec_mod.ratio = max(0.03, float(target_tris) / float(cur_tris))
        dec_mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=dec_mod.name)

    for poly in obj.data.polygons:
        poly.use_smooth = True


def _create_floral_camisole_material(
    name: str,
    base_hex: str,
    flower_hex: str,
    flower_deep_hex: str,
    leaf_hex: str,
    size: int = 512,
) -> Any:
    """Generate a seamless packed pale ice-blue fabric texture with readable dusty-blue florals & sage leaves."""
    import bpy

    br, bg, bb = hex_to_srgb_float(base_hex)
    fr, fg, fb = hex_to_srgb_float(flower_hex)
    dr, dg, db = hex_to_srgb_float(flower_deep_hex)
    lr, lg, lb = hex_to_srgb_float(leaf_hex)

    pixels = [0.0] * (size * size * 4)
    for idx in range(0, size * size * 4, 4):
        pixels[idx] = br
        pixels[idx + 1] = bg
        pixels[idx + 2] = bb
        pixels[idx + 3] = 1.0

    def blend_px(px: int, py: int, r: float, g: float, b: float, alpha: float) -> None:
        wx = px % size
        wy = py % size
        i = (wy * size + wx) * 4
        inv = 1.0 - alpha
        pixels[i] = pixels[i] * inv + r * alpha
        pixels[i + 1] = pixels[i + 1] * inv + g * alpha
        pixels[i + 2] = pixels[i + 2] * inv + b * alpha

    def draw_soft_ellipse(
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        angle: float,
        col: tuple[float, float, float],
        opacity: float = 0.94,
    ) -> None:
        ca, sa = math.cos(angle), math.sin(angle)
        rad = int(math.ceil(max(rx, ry) + 2))
        for dy in range(-rad, rad + 1):
            for dx in range(-rad, rad + 1):
                lx = dx * ca + dy * sa
                ly = -dx * sa + dy * ca
                d = math.sqrt((lx / max(0.5, rx)) ** 2 + (ly / max(0.5, ry)) ** 2)
                if d < 1.0:
                    a = opacity * min(1.0, (1.0 - d) * 3.2)
                    blend_px(int(round(cx + dx)), int(round(cy + dy)), col[0], col[1], col[2], a)

    def draw_flower_cluster(u: float, v: float, scale: float, rot: float) -> None:
        cx, cy = u * size, v * size
        # 3 muted sage-green leaves radiating around the main flower
        for a_off in (-2.2, 0.25, 2.35):
            ang = rot + a_off
            lx = cx + math.cos(ang) * (15.5 * scale)
            ly = cy + math.sin(ang) * (15.5 * scale)
            draw_soft_ellipse(lx, ly, 8.2 * scale, 3.6 * scale, ang, (lr, lg, lb), 0.90)

        # Main 5-petal dusty cornflower-blue blossom
        for k in range(5):
            ang = rot + 2.0 * math.pi * k / 5.0
            px = cx + math.cos(ang) * (7.8 * scale)
            py = cy + math.sin(ang) * (7.8 * scale)
            draw_soft_ellipse(px, py, 5.8 * scale, 4.6 * scale, ang, (fr, fg, fb), 0.96)
        draw_soft_ellipse(cx, cy, 3.5 * scale, 3.5 * scale, 0.0, (dr, dg, db), 0.98)

        # Companion 3-petal bud + leaf beside main blossom
        bx = cx + math.cos(rot + 1.15) * (19.0 * scale)
        by = cy + math.sin(rot + 1.15) * (19.0 * scale)
        draw_soft_ellipse(
            bx + math.cos(rot + 1.55) * (6.5 * scale),
            by + math.sin(rot + 1.55) * (6.5 * scale),
            5.0 * scale,
            2.4 * scale,
            rot + 1.55,
            (lr, lg, lb),
            0.85,
        )
        for k in range(3):
            ang = rot + 0.5 + 2.0 * math.pi * k / 3.0
            draw_soft_ellipse(
                bx + math.cos(ang) * (4.0 * scale),
                by + math.sin(ang) * (4.0 * scale),
                3.4 * scale,
                2.8 * scale,
                ang,
                (fr, fg, fb),
                0.90,
            )
        draw_soft_ellipse(bx, by, 2.1 * scale, 2.1 * scale, 0.0, (dr, dg, db), 0.94)

    # 13 well-spaced sparse clusters per tile (mapped twice around garment = ~6 clusters on front)
    clusters = [
        (0.11, 0.16, 1.00, 0.35),
        (0.42, 0.12, 0.90, 1.45),
        (0.76, 0.19, 1.04, 2.40),
        (0.24, 0.39, 1.06, 1.85),
        (0.57, 0.35, 0.92, 0.70),
        (0.89, 0.42, 0.98, 2.75),
        (0.09, 0.61, 0.94, 2.15),
        (0.39, 0.58, 1.05, 0.95),
        (0.70, 0.64, 0.92, 1.65),
        (0.95, 0.72, 0.88, 0.50),
        (0.21, 0.84, 1.00, 2.60),
        (0.54, 0.81, 0.95, 1.15),
        (0.83, 0.89, 0.90, 2.05),
    ]
    for u, v, sc, rot in clusters:
        draw_flower_cluster(u, v, sc, rot)

    img_name = f"{name}_Tex"
    img = bpy.data.images.get(img_name)
    if img is None:
        img = bpy.data.images.new(img_name, width=size, height=size, alpha=True)
    img.pixels.foreach_set(pixels)
    img.pack()

    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    for n in list(nt.nodes):
        if n.type == "TEX_IMAGE":
            nt.nodes.remove(n)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    set_principled_input(bsdf, "Roughness", 0.82)
    set_principled_input(bsdf, "Metallic", 0.0)
    set_principled_input(bsdf, "Specular", 0.20)
    set_principled_input(bsdf, "Subsurface", 0.01)
    return mat


def _build_hair_and_ponytail(
    base_body: Any,
    H: float,
    hair_mat: Any,
    scrunchie_mat: Any,
) -> tuple[list[Any], list[dict[str, Any]]]:
    """Build continuous center-parted sculpted clay hair dome + cheek wisps + puffy scrunchie + carved ponytail."""
    import bpy
    import bmesh
    from mathutils import Vector

    head_center = (0.0, 0.006 * H, 0.848 * H)

    # 1. Hair_Crown (single continuous pinched-V-crease sculpted dome + cheek wisps + delicate S-wisp)
    crown_mesh = bpy.data.meshes.new("Hair_Crown")
    crown_obj = bpy.data.objects.new("Hair_Crown", crown_mesh)
    bpy.context.collection.objects.link(crown_obj)
    crown_obj.data.materials.append(hair_mat)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    rim_profile = [
        (0.0,   0.000, -0.156, 0.916),
        (18.0,  0.056, -0.168, 0.888),
        (36.0,  0.114, -0.150, 0.850),
        (55.0,  0.154, -0.096, 0.808),
        (75.0,  0.164, -0.022, 0.834),
        (96.0,  0.158,  0.052, 0.804),
        (116.0, 0.138,  0.108, 0.726),
        (145.0, 0.076,  0.140, 0.692),
        (180.0, 0.000,  0.148, 0.688),
    ]
    build_sculpted_hair_dome(
        bm,
        uv_layer,
        base_body,
        head_center,
        H,
        rim_profile=rim_profile,
        lobes_per_side=6,
        steps_per_lobe=7,
        n_ring=14,
        part_y_front=-0.118,
        part_y_whorl=0.028,
        base_floor=0.0085,
        lobe_relief=0.022,
        back_boost=0.007,
        crease_power=0.42,
        micro_amp=0.075,
    )

    for sign in (1.0, -1.0):
        # Slender curved cheek-framing wisp in front of ear (clearing eyes & blush)
        add_sculpted_hair_strand(
            bm,
            uv_layer,
            [
                (sign * 0.148 * H, -0.078 * H, 0.828 * H),
                (sign * 0.156 * H, -0.082 * H, 0.766 * H),
                (sign * 0.136 * H, -0.076 * H, 0.696 * H),
            ],
            [0.024 * H, 0.018 * H, 0.006 * H],
            [0.016 * H, 0.013 * H, 0.005 * H],
            profile_segs=8,
            sub_steps=3,
            groove_depth=0.06,
            groove_count=1,
            inward_ref=(0.0, -0.04 * H, 0.76 * H),
        )

    # Delicate S-curved accent bang lock on right-front temple (clearing right brow & eye)
    add_sculpted_hair_strand(
        bm,
        uv_layer,
        [
            (-0.022 * H, -0.148 * H, 0.918 * H),
            (-0.076 * H, -0.172 * H, 0.876 * H),
            (-0.116 * H, -0.156 * H, 0.832 * H),
            (-0.130 * H, -0.128 * H, 0.788 * H),
        ],
        [0.022 * H, 0.020 * H, 0.015 * H, 0.006 * H],
        [0.014 * H, 0.013 * H, 0.010 * H, 0.005 * H],
        profile_segs=8,
        sub_steps=3,
        groove_depth=0.06,
        groove_count=1,
        inward_ref=head_center,
    )

    bm.to_mesh(crown_mesh)
    bm.free()
    for poly in crown_obj.data.polygons:
        poly.use_smooth = True

    # 2. Hair_Scrunchie (fuller puffy ivory crinkled cloth ring at right-back ponytail root)
    scrunchie_center = Vector((-0.122 * H, 0.130 * H, 0.678 * H))
    exit_dir = Vector((-0.020, 0.026, -0.085)).normalized()
    ring_rot = exit_dir.to_track_quat("Z", "Y").to_matrix().to_4x4()

    sc_mesh = bpy.data.meshes.new("Hair_Scrunchie")
    sc_obj = bpy.data.objects.new("Hair_Scrunchie", sc_mesh)
    bpy.context.collection.objects.link(sc_obj)
    sc_obj.data.materials.append(scrunchie_mat)
    bm_sc = bmesh.new()

    u_segs = 28
    v_segs = 10
    major_r = 0.043 * H
    minor_r = 0.025 * H
    sc_grid: list[list[Any]] = []
    for iu in range(u_segs):
        u = 2.0 * math.pi * iu / u_segs
        ruffle_r = 1.0 + 0.25 * math.sin(9.0 * u) + 0.10 * math.cos(18.0 * u + 0.5)
        ruffle_z = 0.0055 * H * math.sin(9.0 * u + 0.9)
        row: list[Any] = []
        cu, su = math.cos(u), math.sin(u)
        for iv in range(v_segs):
            v = 2.0 * math.pi * iv / v_segs
            tube_r = minor_r * (1.0 + 0.24 * math.sin(9.0 * u + 0.4 * math.sin(v)))
            rr = major_r * ruffle_r + tube_r * math.cos(v)
            local = Vector((rr * cu, rr * su, tube_r * math.sin(v) + ruffle_z))
            row.append(bm_sc.verts.new(scrunchie_center + (ring_rot @ local)))
        sc_grid.append(row)

    for iu in range(u_segs):
        iu_n = (iu + 1) % u_segs
        for iv in range(v_segs):
            iv_n = (iv + 1) % v_segs
            bm_sc.faces.new((sc_grid[iu][iv], sc_grid[iu_n][iv], sc_grid[iu_n][iv_n], sc_grid[iu][iv_n]))

    bmesh.ops.recalc_face_normals(bm_sc, faces=bm_sc.faces)
    bm_sc.to_mesh(sc_mesh)
    bm_sc.free()
    for poly in sc_obj.data.polygons:
        poly.use_smooth = True

    # 3. Hair_Ponytail_R (single continuous teardrop shell with deep carved V-grooves)
    pt_mesh = bpy.data.meshes.new("Hair_Ponytail_R")
    pt_obj = bpy.data.objects.new("Hair_Ponytail_R", pt_mesh)
    bpy.context.collection.objects.link(pt_obj)
    pt_obj.data.materials.append(hair_mat)
    bm_pt = bmesh.new()
    pt_uv = bm_pt.loops.layers.uv.new("UVMap")

    spine_pts = [
        (-0.122 * H, 0.130 * H, 0.678 * H),
        (-0.142 * H, 0.160 * H, 0.598 * H),
        (-0.156 * H, 0.174 * H, 0.506 * H),
        (-0.150 * H, 0.168 * H, 0.422 * H),
        (-0.136 * H, 0.152 * H, 0.362 * H),
    ]
    radii = [0.028 * H, 0.048 * H, 0.056 * H, 0.038 * H, 0.008 * H]
    build_sculpted_ponytail(
        bm_pt,
        pt_uv,
        spine_pts,
        radii,
        groove_count=6,
        steps_per_groove=6,
        sub_steps=3,
        groove_depth=0.22,
        groove_power=0.45,
        twist_rad=0.55,
    )

    bm_pt.to_mesh(pt_mesh)
    bm_pt.free()
    for poly in pt_obj.data.polygons:
        poly.use_smooth = True

    secondary_bones = [
        {
            "name": "hair_ponytail_R",
            "parent": "head",
            "head": [-0.122 * H, 0.130 * H, 0.678 * H],
            "tail": [-0.142 * H, 0.156 * H, 0.368 * H],
            "stiffness": 65.0,
            "damping": 9.5,
            "maxAngle": 0.28,
        }
    ]
    return [crown_obj, sc_obj, pt_obj], secondary_bones


def _camisole_surface_point(H: float, theta: float, w: float) -> tuple[float, float, float]:
    """Compute smooth babydoll A-line camisole surface coordinate at normalized height w and angle theta."""
    sx = math.sin(theta)
    cy = -math.cos(theta)  # -1 at front, +1 at back

    t_down = max(0.0, min(1.0, (0.502 - w) / 0.288))
    rx = (0.104 + 0.022 * math.sin(t_down * math.pi * 0.65) + 0.038 * (t_down ** 1.15)) * H
    ry_front = (0.094 + 0.032 * math.sin(t_down * math.pi * 0.72) + 0.034 * (t_down ** 1.15)) * H
    ry_back = (0.098 + 0.028 * math.sin(t_down * math.pi * 0.70) + 0.032 * (t_down ** 1.15)) * H
    ry = ry_front if cy < 0.0 else ry_back
    y_center = 0.010 * H

    # Soft gathered fabric ripples starting below the neckline lace band
    gather_amp = (0.0012 + 0.0026 * _smooth_step(0.10, 0.88, t_down)) * H
    gather = gather_amp * math.cos(10.0 * theta)
    front_flat = 1.0 - 0.85 * math.exp(-((theta / 0.24) ** 2))
    r_mod = gather * front_flat

    x = (rx + r_mod) * sx
    y = y_center + (ry + r_mod) * cy
    return (x, y, w * H)


def _camisole_top_w(theta: float) -> float:
    """Shallow curved U-scoop front neckline rising to strap corners, gentle armpit dip, and level back neckline."""
    # Scoop depth ~0.018*H at center front (theta=0), rising smoothly toward strap corners (|theta| ~ 0.65)
    front_scoop = 0.018 * math.exp(-((theta / 0.42) ** 2))
    # Gentle dip under left & right armpits (|sin(theta)| -> 1) so upper arms clear cleanly
    armpit_dip = 0.022 * (abs(math.sin(theta)) ** 2.6)
    return 0.502 - front_scoop - armpit_dip


def _camisole_bottom_w(theta: float) -> float:
    """Rounded front-center split hem peaking near theta=0 while keeping back hem level & unbroken."""
    th = (theta + math.pi) % (2.0 * math.pi) - math.pi
    split_arch = 0.038 * math.exp(-((th / 0.22) ** 2))
    return 0.216 + split_arch


def _build_camisole_ensemble(
    base_body: Any,
    H: float,
    camisole_mat: Any,
    lace_mat: Any,
    strap_mat: Any,
    button_mat: Any,
) -> list[Any]:
    """Build floral A-line camisole, front scalloped lace trim, 4-button front placket, and shoulder ribbon bows."""
    import bpy
    import bmesh
    from mathutils import Vector

    created: list[Any] = []

    # 1. Shirt_Camisole (with cylindrical UVs + Solidify thickness)
    cami_mesh = bpy.data.meshes.new("Shirt_Camisole")
    cami_obj = bpy.data.objects.new("Shirt_Camisole", cami_mesh)
    bpy.context.collection.objects.link(cami_obj)
    cami_obj.data.materials.append(camisole_mat)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_theta = 36
    n_rings = 12
    grid: list[list[Any]] = []
    thetas = [-math.pi + 2.0 * math.pi * i / n_theta for i in range(n_theta)]

    for ir in range(n_rings):
        v_frac = ir / float(n_rings - 1)
        row: list[Any] = []
        for th in thetas:
            w_bot = _camisole_bottom_w(th)
            w_top = _camisole_top_w(th)
            w = w_bot + (w_top - w_bot) * v_frac
            pt = _camisole_surface_point(H, th, w)
            row.append(bm.verts.new(pt))
        grid.append(row)

    for ir in range(n_rings - 1):
        v0 = ir / float(n_rings - 1)
        v1 = (ir + 1) / float(n_rings - 1)
        for it in range(n_theta):
            it_n = (it + 1) % n_theta
            f = bm.faces.new((grid[ir][it], grid[ir][it_n], grid[ir + 1][it_n], grid[ir + 1][it]))
            u0 = (2.0 * it) / float(n_theta)
            u1 = (2.0 * (it + 1)) / float(n_theta)
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(cami_mesh)
    bm.free()

    sol_mod = cami_obj.modifiers.new("Solidify", "SOLIDIFY")
    sol_mod.thickness = 0.0075 * H
    sol_mod.offset = -0.35
    sol_mod.use_rim = True
    bpy.context.view_layer.objects.active = cami_obj
    bpy.ops.object.select_all(action="DESELECT")
    cami_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol_mod.name)
    for poly in cami_obj.data.polygons:
        poly.use_smooth = True
    created.append(cami_obj)

    # 2. Shirt_Lace_Trim (WIDE scalloped crochet lace across FRONT neckline, narrow trim on BACK)
    lace_mesh = bpy.data.meshes.new("Shirt_Lace_Trim")
    lace_obj = bpy.data.objects.new("Shirt_Lace_Trim", lace_mesh)
    bpy.context.collection.objects.link(lace_obj)
    lace_obj.data.materials.append(lace_mat)

    bm_l = bmesh.new()
    n_l = 72
    lace_grid: list[list[Any]] = []
    for ir in range(3):
        t_v = ir / 2.0
        row = []
        for it in range(n_l):
            th = -math.pi + 2.0 * math.pi * it / n_l
            w_top = _camisole_top_w(th) + 0.0020
            # 1.0 across front chest (|th| <= 0.24*pi) fading to 0.0 on sides/back (|th| >= 0.40*pi)
            front_blend = 1.0 - _smooth_step(0.24 * math.pi, 0.40 * math.pi, abs(th))
            scallop = 0.0075 * abs(math.sin(6.5 * th)) * front_blend
            band_h = (0.011 + 0.020 * front_blend) + scallop
            w = (w_top - band_h) + band_h * t_v
            px, py, pz = _camisole_surface_point(H, th, w)
            r_xy = math.hypot(px, py - 0.010 * H)
            if r_xy > 1e-5:
                out_push = 0.0036 * H
                px += (px / r_xy) * out_push
                py += ((py - 0.010 * H) / r_xy) * out_push
            row.append(bm_l.verts.new((px, py, pz)))
        lace_grid.append(row)

    for ir in range(2):
        for it in range(n_l):
            it_n = (it + 1) % n_l
            bm_l.faces.new((lace_grid[ir][it], lace_grid[ir][it_n], lace_grid[ir + 1][it_n], lace_grid[ir + 1][it]))
    bmesh.ops.recalc_face_normals(bm_l, faces=bm_l.faces)
    bm_l.to_mesh(lace_mesh)
    bm_l.free()

    sol_l = lace_obj.modifiers.new("Solidify", "SOLIDIFY")
    sol_l.thickness = 0.0042 * H
    sol_l.offset = 0.25
    sol_l.use_rim = True
    bpy.context.view_layer.objects.active = lace_obj
    bpy.ops.object.select_all(action="DESELECT")
    lace_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol_l.name)
    for poly in lace_obj.data.polygons:
        poly.use_smooth = True
    created.append(lace_obj)

    # 3. Shirt_Placket_Buttons (flush center-front placket bar ending cleanly at split apex + 4 mist-blue buttons)
    pl_mesh = bpy.data.meshes.new("Shirt_Placket_Buttons")
    pl_obj = bpy.data.objects.new("Shirt_Placket_Buttons", pl_mesh)
    bpy.context.collection.objects.link(pl_obj)
    pl_obj.data.materials.append(strap_mat)
    pl_obj.data.materials.append(button_mat)
    bm_p = bmesh.new()

    top_front_w = _camisole_top_w(0.0) + 0.001
    bot_front_w = _camisole_bottom_w(0.0) + 0.002
    pl_z_levels = [bot_front_w + (top_front_w - bot_front_w) * (i / 5.0) for i in range(6)]
    pl_half_th = 0.072
    pl_cols = 3
    p_grid: list[list[Any]] = []
    for wz in pl_z_levels:
        p_row: list[Any] = []
        for ic in range(pl_cols):
            th = (-1.0 + 2.0 * ic / (pl_cols - 1)) * pl_half_th
            px, py, pz = _camisole_surface_point(H, th, wz)
            p_row.append(bm_p.verts.new((px, py - 0.0052 * H, pz)))
        p_grid.append(p_row)
    for ir in range(len(pl_z_levels) - 1):
        for ic in range(pl_cols - 1):
            bm_p.faces.new((p_grid[ir][ic], p_grid[ir][ic + 1], p_grid[ir + 1][ic + 1], p_grid[ir + 1][ic]))

    bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)
    bm_p.to_mesh(pl_mesh)
    bm_p.free()

    sol_p = pl_obj.modifiers.new("Solidify", "SOLIDIFY")
    sol_p.thickness = 0.0040 * H
    sol_p.offset = 0.2
    sol_p.use_rim = True
    bpy.context.view_layer.objects.active = pl_obj
    bpy.ops.object.select_all(action="DESELECT")
    pl_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol_p.name)

    # Add 4 distinct mist-blue rounded buttons along front placket (1 on lace + 3 down placket)
    bm_btn = bmesh.new()
    bm_btn.from_mesh(pl_obj.data)
    for f in bm_btn.faces:
        f.material_index = 0
    for bz_w in (0.472, 0.415, 0.356, 0.296):
        _, by, bz = _camisole_surface_point(H, 0.0, bz_w)
        btn_y = by - (0.0100 * H if bz_w > 0.45 else 0.0085 * H)
        res_b = bmesh.ops.create_uvsphere(bm_btn, u_segments=10, v_segments=6, radius=1.0)
        b_vset = set(res_b["verts"])
        br = 0.0070 * H
        for v in res_b["verts"]:
            v.co = Vector((v.co.x * br, btn_y + v.co.y * (br * 0.50), bz + v.co.z * br))
        for f in bm_btn.faces:
            if all(v in b_vset for v in f.verts):
                f.material_index = 1
    bmesh.ops.recalc_face_normals(bm_btn, faces=bm_btn.faces)
    bm_btn.to_mesh(pl_obj.data)
    bm_btn.free()
    for poly in pl_obj.data.polygons:
        poly.use_smooth = True
    created.append(pl_obj)

    # 4. Shirt_Strap_L & Shirt_Strap_R (torso-BVH conforming ribbon straps + cute top-shoulder bows)
    from mathutils.bvhtree import BVHTree

    bm_torso = bmesh.new()
    bm_torso.from_mesh(base_body.data)
    bm_torso.transform(base_body.matrix_world)
    bm_torso.verts.ensure_lookup_table()
    head_del = [v for v in bm_torso.verts if v.co.z > 0.600 * H]
    if head_del:
        bmesh.ops.delete(bm_torso, geom=head_del, context="VERTS")
    bm_torso.verts.ensure_lookup_table()
    bm_torso.faces.ensure_lookup_table()
    torso_bvh = BVHTree.FromBMesh(bm_torso)
    bm_torso.free()

    for side, sign in (("L", 1.0), ("R", -1.0)):
        strap_mesh = bpy.data.meshes.new(f"Shirt_Strap_{side}")
        strap_obj = bpy.data.objects.new(f"Shirt_Strap_{side}", strap_mesh)
        bpy.context.collection.objects.link(strap_obj)
        strap_obj.data.materials.append(strap_mat)

        bm_s = bmesh.new()
        front_pt = _camisole_surface_point(H, sign * 0.62, _camisole_top_w(sign * 0.62))
        back_pt = _camisole_surface_point(H, sign * 2.52, _camisole_top_w(sign * 2.52))
        probes = [
            (front_pt[0], front_pt[1], front_pt[2] - 0.005 * H),
            (sign * 0.068 * H, -0.038 * H, 0.515 * H),
            (sign * 0.074 * H, -0.005 * H, 0.572 * H),
            (sign * 0.076 * H,  0.038 * H, 0.596 * H),
            (sign * 0.074 * H,  0.074 * H, 0.566 * H),
            (back_pt[0], back_pt[1], back_pt[2] - 0.005 * H),
        ]
        add_body_conforming_ribbon(
            bm_s,
            base_body,
            probes,
            width=0.0175 * H,
            thickness=0.0068 * H,
            surface_offset=0.0045 * H,
            exclude_z_above=0.600 * H,
            sub_steps=3,
            profile_segs=8,
            end_blend=0.14,
        )

        bow_loc, bow_norm, _, _ = torso_bvh.find_nearest(Vector((sign * 0.076 * H, 0.036 * H, 0.600 * H)))
        bow_c = (
            (bow_loc + bow_norm.normalized() * (0.0115 * H))
            if (bow_loc is not None and bow_norm is not None)
            else Vector((sign * 0.076 * H, 0.036 * H, 0.598 * H))
        )
        _add_swept_lobe(
            bm_s,
            [
                (bow_c.x - 0.003 * H, bow_c.y - 0.003 * H, bow_c.z),
                (bow_c.x + 0.003 * H, bow_c.y + 0.003 * H, bow_c.z),
            ],
            [0.0060 * H, 0.0060 * H],
            segments=8,
            sub_steps=1,
        )
        for l_sign in (-1.0, 1.0):
            _add_swept_lobe(
                bm_s,
                [
                    (bow_c.x, bow_c.y, bow_c.z),
                    (bow_c.x + l_sign * 0.012 * H, bow_c.y + l_sign * 0.003 * H, bow_c.z + 0.008 * H),
                    (bow_c.x + l_sign * 0.018 * H, bow_c.y + l_sign * 0.005 * H, bow_c.z + 0.002 * H),
                ],
                [0.0040 * H, 0.0072 * H, 0.0052 * H],
                segments=6,
                sub_steps=2,
                ellipse_ratio=(1.0, 0.55),
            )
            _add_swept_lobe(
                bm_s,
                [
                    (bow_c.x, bow_c.y, bow_c.z - 0.002 * H),
                    (bow_c.x + l_sign * 0.010 * H, bow_c.y + l_sign * 0.008 * H, bow_c.z - 0.014 * H),
                    (bow_c.x + l_sign * 0.016 * H, bow_c.y + l_sign * 0.014 * H, bow_c.z - 0.024 * H),
                ],
                [0.0036 * H, 0.0044 * H, 0.0032 * H],
                segments=6,
                sub_steps=2,
                ellipse_ratio=(1.1, 0.42),
            )

        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        bm_s.to_mesh(strap_mesh)
        bm_s.free()
        for poly in strap_obj.data.polygons:
            poly.use_smooth = True
        created.append(strap_obj)

    return created


def _build_shorts_and_mary_janes(
    base_body: Any,
    H: float,
    shorts_mat: Any,
    shoe_mat: Any,
    sole_mat: Any,
) -> list[Any]:
    """Build loose pale dusty-blue shorts + bare-ankle single-strap Mary Janes with treaded flat soles."""
    import bpy
    import bmesh
    from mathutils import Vector

    created: list[Any] = []

    def select_shorts(c: Any) -> bool:
        u, _v, w = c.x / H, c.y / H, c.z / H
        return 0.172 <= w <= 0.308 and abs(u) <= 0.144

    def shorts_offset(co: Any) -> float:
        w = co.z / H
        if w > 0.240:
            t = max(0.0, min(1.0, (w - 0.240) / 0.045))
            return (0.0066 - 0.0046 * t) * H
        return 0.0066 * H

    def flare_shorts(co: Any) -> tuple[float, float, float]:
        w = co.z / H
        if w < 0.214 and abs(co.x) > 0.010 * H:
            t = max(0.0, min(1.0, (0.214 - w) / 0.036))
            leg_cx = math.copysign(0.070 * H, co.x)
            dx = co.x - leg_cx
            dy = co.y
            r = math.hypot(dx, dy)
            if r > 1e-4:
                push = t * 0.0038 * H
                return (co.x + (dx / r) * push, co.y + (dy / r) * push, co.z)
        return (co.x, co.y, co.z)

    shorts_obj = extract_body_shell(
        base_body,
        "Garment_Shorts",
        select_shorts,
        shorts_mat,
        offset=shorts_offset,
        hem_tuck=0.0065 * H,
        smooth_iters=4,
        boundary_smooth_iters=14,
        flare_fn=flare_shorts,
        bisect_bottom_z=0.180 * H,
    )
    created.append(shorts_obj)

    for side, sign in (("L", 1.0), ("R", -1.0)):
        def select_mary_jane(c: Any, s: float = sign) -> bool:
            if (c.x * s) <= 0.005 * H:
                return False
            yr = c.y / H
            zr = c.z / H
            instep_dip = 0.016 * math.exp(-(((yr + 0.010) / 0.022) ** 2))
            max_zr = 0.044 - instep_dip
            return zr <= max_zr

        shoe_obj = extract_body_shell(
            base_body,
            f"Garment_Shoe_{side}",
            select_mary_jane,
            shoe_mat,
            offset=0.0092 * H,
            hem_tuck=0.0055 * H,
            smooth_iters=4,
            boundary_smooth_iters=14,
            flatten_bottom_z=0.0020 * H,
            clean_cut_z=0.0160 * H,
            secondary_material=sole_mat,
            secondary_face_fn=lambda c: c.z <= 0.0160 * H,
        )
        created.append(shoe_obj)

        tread_mesh = bpy.data.meshes.new(f"Garment_Shoe_Tread_{side}")
        tread_obj = bpy.data.objects.new(f"Garment_Shoe_Tread_{side}", tread_mesh)
        bpy.context.collection.objects.link(tread_obj)
        tread_obj.data.materials.append(sole_mat)
        bm_t = bmesh.new()
        fx = sign * 0.069 * H
        for ty_r, half_w in ((-0.034, 0.031), (-0.012, 0.036), (0.012, 0.036), (0.036, 0.033)):
            res_c = bmesh.ops.create_cube(bm_t, size=1.0)
            for v in res_c["verts"]:
                v.co = Vector((
                    fx + v.co.x * (half_w * 2.0 * H),
                    ty_r * H + v.co.y * (0.011 * H),
                    (0.0015 + v.co.z * 0.0030) * H,
                ))
        bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
        bm_t.to_mesh(tread_mesh)
        bm_t.free()
        created.append(tread_obj)

        strap_mesh = bpy.data.meshes.new(f"Garment_Shoe_Strap_{side}")
        strap_obj = bpy.data.objects.new(f"Garment_Shoe_Strap_{side}", strap_mesh)
        bpy.context.collection.objects.link(strap_obj)
        strap_obj.data.materials.append(shoe_mat)
        bm_st = bmesh.new()

        fx_c = sign * 0.069 * H
        arc_probes = [
            Vector((fx_c - sign * 0.042 * H, -0.014 * H, 0.026 * H)),
            Vector((fx_c - sign * 0.032 * H, -0.018 * H, 0.046 * H)),
            Vector((fx_c, -0.020 * H, 0.056 * H)),
            Vector((fx_c + sign * 0.032 * H, -0.018 * H, 0.046 * H)),
            Vector((fx_c + sign * 0.042 * H, -0.014 * H, 0.026 * H)),
        ]
        arc_pts: list[tuple[float, float, float]] = []
        arc_rads: list[float] = []
        for idx, probe in enumerate(arc_probes):
            ok, loc, norm, _ = base_body.closest_point_on_mesh(probe)
            pt = (loc + norm * (0.0068 * H)) if ok else probe
            if idx == 0 or idx == len(arc_probes) - 1:
                pt.z = min(pt.z, 0.028 * H)
            arc_pts.append((pt.x, pt.y, pt.z))
            arc_rads.append(0.0056 * H)

        _add_swept_lobe(bm_st, arc_pts, arc_rads, segments=8, sub_steps=2, ellipse_ratio=(1.25, 0.52))
        bmesh.ops.recalc_face_normals(bm_st, faces=bm_st.faces)
        bm_st.to_mesh(strap_mesh)
        bm_st.free()
        for poly in strap_obj.data.polygons:
            poly.use_smooth = True
        created.append(strap_obj)

    return created


def build_character(spec: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    repo_root = Path(context["repoRoot"])
    baseline_path = repo_root / "styles" / "clay-chibi" / "assets" / "clay-chibi-baseline.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))

    master_ctx = context.get("baseMaster")
    if master_ctx is None:
        raise RuntimeError("ice-blue-floral-camisole requires baseMaster (styles/clay-chibi/assets/base-master.blend)")
    if isinstance(master_ctx.get("baseline"), dict):
        baseline = {**baseline, **master_ctx["baseline"]}

    base_body = master_ctx["baseBody"]
    face_features = master_ctx.get("faceFeatures")
    metrics = compute_joint_positions(baseline)
    H = metrics["height"]

    pal = {**baseline.get("defaultPalette", {}), **spec.get("palette", {})}
    # 5 recolored master clay materials
    create_clay_material("Mat_Skin", pal.get("skin", "#F3D5C1"), roughness=0.78, subsurface=0.02, specular=0.22)
    create_clay_material("Mat_Eye", pal.get("eye", "#35231A"), roughness=0.30, subsurface=0.0, specular=0.35, clamp_roughness=False)
    create_clay_material("Mat_Brow", pal.get("brow", "#4A352A"), roughness=0.78, subsurface=0.0)
    create_clay_material("Mat_Blush", pal.get("blush", "#E69780"), roughness=0.85, subsurface=0.01)
    create_clay_material("Mat_Mouth", pal.get("mouth", pal.get("lip", "#B86A62")), roughness=0.78, subsurface=0.0)

    # 9 character materials (14 total <= 14 maxMaterials budget)
    hair_mat = create_clay_hair_material(
        "Mat_Hair",
        pal.get("hairBase", "#282423"),
        pal.get("hairHighlight", "#433B38"),
        roughness=0.72,
        specular=0.25,
        normal_strength=0.34,
        ridge_count=6,
        size=512,
    )
    scrunchie_mat = create_clay_material("Mat_Scrunchie", pal.get("scrunchieIvory", "#F4EEE3"), roughness=0.84, subsurface=0.0, specular=0.18)
    camisole_mat = _create_floral_camisole_material(
        "Mat_Camisole_Floral",
        "#DCE8F0",
        "#6C8EAD",
        "#4E7092",
        "#7E9889",
    )
    lace_mat = create_clay_material("Mat_Lace", pal.get("necklineLace", "#F2ECE0"), roughness=0.84, subsurface=0.0, specular=0.18)
    strap_mat = create_clay_material("Mat_Strap", pal.get("strapRibbon", "#DCE6EE"), roughness=0.82, subsurface=0.0, specular=0.20)
    button_mat = create_clay_material("Mat_Button", "#BACCD9", roughness=0.76, subsurface=0.0, specular=0.22)
    shorts_mat = create_clay_material("Mat_Shorts", pal.get("shorts", "#B9CAD6"), roughness=0.83, subsurface=0.0, specular=0.20)
    shoe_mat = create_clay_material("Mat_Shoe", pal.get("shoeUpper", "#92A8BA"), roughness=0.75, subsurface=0.0, specular=0.24)
    sole_mat = create_clay_material("Mat_Sole", pal.get("shoeSole", "#D6C5AE"), roughness=0.85, subsurface=0.0, specular=0.18)

    meshes: list[Any] = [base_body]
    if face_features is not None:
        meshes.append(face_features)

    hair_meshes, secondary_bones = _build_hair_and_ponytail(base_body, H, hair_mat, scrunchie_mat)
    meshes.extend(hair_meshes)
    meshes.extend(_build_camisole_ensemble(base_body, H, camisole_mat, lace_mat, strap_mat, button_mat))
    meshes.extend(_build_shorts_and_mary_janes(base_body, H, shorts_mat, shoe_mat, sole_mat))

    return {
        "meshes": meshes,
        "baseline": baseline,
        "secondaryBones": secondary_bones,
    }
