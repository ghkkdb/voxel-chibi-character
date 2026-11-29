"""Clean clay garment builders: rolled-sleeve shirts, pocket aprons with back bows, pants, and treaded boots."""

from __future__ import annotations

import math
from typing import Any

from .base_humanoid import _create_bmesh_capsule


def _smooth_bevel(obj: Any, solidify: float = 0.0, subsurf: int = 1) -> None:
    for poly in obj.data.polygons:
        poly.use_smooth = True
    if solidify > 0:
        smod = obj.modifiers.new("Solidify", "SOLIDIFY")
        smod.thickness = solidify
        smod.offset = 1.0
    if subsurf > 0:
        sub = obj.modifiers.new("Subsurf", "SUBSURF")
        sub.levels = subsurf
        sub.render_levels = subsurf


def build_rolled_sleeve_shirt(
    metrics: dict[str, Any],
    shirt_mat: Any,
    *,
    collar_mat: Any = None,
) -> list[Any]:
    """Build a rounded clay shirt torso, collar trim, upper A-pose sleeves, and puffed rolled cuffs."""
    import bpy
    import bmesh
    from mathutils import Vector

    H = metrics["height"]
    j = metrics["joints"]
    created: list[Any] = []

    # Shirt torso shell from hip top to neck base (fuller upper chest seals collar & shoulder join)
    shirt_torso = _create_bmesh_capsule(
        "Shirt_Torso",
        (0.0, 0.0, j["hips"]["head"][2] + 0.012 * H),
        (0.0, 0.0, j["neck"]["head"][2] + 0.008 * H),
        0.128 * H,
        0.114 * H,
        shirt_mat,
        segments=16,
        rings=5,
        subsurf=0,
    )
    created.append(shirt_torso)

    # Collar ring
    collar_mesh = bpy.data.meshes.new("Shirt_Collar")
    collar_obj = bpy.data.objects.new("Shirt_Collar", collar_mesh)
    bpy.context.collection.objects.link(collar_obj)
    bm = bmesh.new()
    segs = 20
    cz = j["neck"]["head"][2] + 0.015 * H
    for i in range(segs):
        a0 = 2 * math.pi * i / segs
        a1 = 2 * math.pi * (i + 1) / segs
        r_in, r_out = 0.056 * H, 0.078 * H
        dip0 = -0.018 * H * max(0.0, -math.sin(a0))
        dip1 = -0.018 * H * max(0.0, -math.sin(a1))
        v0 = bm.verts.new((r_in * math.cos(a0), r_in * math.sin(a0), cz + dip0))
        v1 = bm.verts.new((r_out * math.cos(a0), r_out * math.sin(a0), cz + dip0 - 0.010 * H))
        v2 = bm.verts.new((r_out * math.cos(a1), r_out * math.sin(a1), cz + dip1 - 0.010 * H))
        v3 = bm.verts.new((r_in * math.cos(a1), r_in * math.sin(a1), cz + dip1))
        bm.faces.new((v0, v1, v2, v3))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(collar_mesh)
    bm.free()
    collar_obj.data.materials.append(collar_mat or shirt_mat)
    _smooth_bevel(collar_obj, solidify=0.012 * H, subsurf=1)
    created.append(collar_obj)

    # A-pose rolled sleeves + thick rounded cuff rings extending slightly inward into shoulder torso
    for side in ("L", "R"):
        sh_in = Vector(j[f"shoulder.{side}"]["head"]).lerp(Vector(j[f"upper_arm.{side}"]["head"]), 0.45)
        sh = Vector(j[f"upper_arm.{side}"]["head"])
        elb = Vector(j[f"forearm.{side}"]["head"])
        cuff_end = sh.lerp(elb, 0.88)
        sleeve = _create_bmesh_capsule(
            f"Sleeve_{side}",
            tuple(sh_in),
            tuple(cuff_end),
            0.058 * H,
            0.058 * H,
            shirt_mat,
            segments=12,
            rings=5,
            subsurf=0,
        )
        cuff = _create_bmesh_capsule(
            f"Sleeve_Cuff_{side}",
            tuple(sh.lerp(elb, 0.72)),
            tuple(sh.lerp(elb, 0.94)),
            0.062 * H,
            0.060 * H,
            shirt_mat,
            segments=10,
            rings=3,
            subsurf=0,
        )
        created.extend([sleeve, cuff])

    return created


def build_apron_with_bow(
    metrics: dict[str, Any],
    apron_mat: Any,
    *,
    strap_mat: Any = None,
) -> list[Any]:
    """Build clay bib apron with front pocket, shoulder straps, waist tie, and tied rear bow."""
    import bpy
    import bmesh
    from mathutils import Vector

    H = metrics["height"]
    j = metrics["joints"]
    created: list[Any] = []
    strap_mat = strap_mat or apron_mat

    hip_z = j["hips"]["head"][2]
    waist_z = j["hips"]["tail"][2]
    chest_z = j["chest"]["head"][2]

    # Front bib + skirt panel wrapped in front of torso
    apron_mesh = bpy.data.meshes.new("Apron_Panel")
    apron_obj = bpy.data.objects.new("Apron_Panel", apron_mesh)
    bpy.context.collection.objects.link(apron_obj)
    bm = bmesh.new()

    rows = [
        (chest_z + 0.055 * H, 0.072 * H, 0.118 * H),
        (waist_z + 0.020 * H, 0.095 * H, 0.130 * H),
        (waist_z - 0.015 * H, 0.125 * H, 0.142 * H),
        (hip_z - 0.015 * H, 0.140 * H, 0.146 * H),
    ]
    cols = 7
    grid = []
    for z, half_w, depth_y in rows:
        row_verts = []
        for c in range(cols):
            u = (c / (cols - 1)) * 2.0 - 1.0  # -1..1
            x = u * half_w
            y = -depth_y * math.cos(u * 0.52)
            row_verts.append(bm.verts.new((x, y, z)))
        grid.append(row_verts)
    for r in range(len(rows) - 1):
        for c in range(cols - 1):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(apron_mesh)
    bm.free()
    apron_obj.data.materials.append(apron_mat)
    _smooth_bevel(apron_obj, solidify=0.012 * H, subsurf=1)
    created.append(apron_obj)

    # Raised rounded-U front pocket clearly proud of apron panel (flat sculpted clay patch)
    pocket_mesh = bpy.data.meshes.new("Apron_Pocket")
    pocket_obj = bpy.data.objects.new("Apron_Pocket", pocket_mesh)
    bpy.context.collection.objects.link(pocket_obj)
    bm_p = bmesh.new()
    bmesh.ops.create_cube(bm_p, size=1.0)
    bmesh.ops.subdivide_edges(bm_p, edges=bm_p.edges[:], cuts=2, use_grid_fill=True)
    for v in bm_p.verts:
        nx, ny, nz = v.co.x * 2.0, v.co.y * 2.0, v.co.z * 2.0
        bottom_round = 1.0 - 0.22 * max(0.0, -nz) * (nx * nx)
        v.co = Vector((
            v.co.x * 0.120 * H * bottom_round,
            -0.149 * H + v.co.y * 0.018 * H,
            waist_z - 0.044 * H + v.co.z * 0.078 * H,
        ))
    bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)
    bm_p.to_mesh(pocket_mesh)
    bm_p.free()
    pocket_obj.data.materials.append(apron_mat)
    _smooth_bevel(pocket_obj, solidify=0.0, subsurf=1)
    created.append(pocket_obj)

    # Smooth 5-point NURBS curve shoulder straps routing cleanly over shoulders & outside collar
    neck_z = j["neck"]["head"][2]
    for side, sign in (("L", 1.0), ("R", -1.0)):
        curve_data = bpy.data.curves.new(f"Apron_Strap_{side}_Curve", type="CURVE")
        curve_data.dimensions = "3D"
        curve_data.resolution_u = 8
        curve_data.bevel_depth = 0.0095 * H
        curve_data.bevel_resolution = 2
        curve_data.extrude = 0.0040 * H
        curve_data.use_fill_caps = True

        spline = curve_data.splines.new(type="NURBS")
        ctrl_pts = [
            (sign * 0.068 * H, -0.123 * H, chest_z + 0.044 * H),
            (sign * 0.080 * H, -0.106 * H, chest_z + 0.088 * H),
            (sign * 0.090 * H, -0.006 * H, neck_z + 0.026 * H),
            (sign * 0.084 * H, 0.106 * H, chest_z + 0.082 * H),
            (sign * 0.068 * H, 0.138 * H, waist_z + 0.002 * H),
        ]
        spline.points.add(len(ctrl_pts) - 1)
        for idx, (px, py, pz) in enumerate(ctrl_pts):
            spline.points[idx].co = (px, py, pz, 1.0)
        spline.use_endpoint_u = True
        spline.order_u = min(4, len(ctrl_pts))

        strap_obj = bpy.data.objects.new(f"Apron_Strap_{side}", curve_data)
        bpy.context.collection.objects.link(strap_obj)
        bpy.ops.object.select_all(action="DESELECT")
        strap_obj.select_set(True)
        bpy.context.view_layer.objects.active = strap_obj
        bpy.ops.object.convert(target="MESH")
        for poly in strap_obj.data.polygons:
            poly.use_smooth = True
        strap_obj.data.materials.append(strap_mat)
        created.append(strap_obj)

    # Continuous waist belt wrap outside trousers + rear bow knot + ribbon tails
    belt_mesh = bpy.data.meshes.new("Apron_Belt")
    belt_obj = bpy.data.objects.new("Apron_Belt", belt_mesh)
    bpy.context.collection.objects.link(belt_obj)
    bm_b = bmesh.new()
    segs = 22
    for i in range(segs):
        a0 = 2 * math.pi * i / segs
        a1 = 2 * math.pi * (i + 1) / segs
        rx, ry = 0.144 * H, 0.138 * H
        v0 = bm_b.verts.new((rx * math.cos(a0), ry * math.sin(a0), waist_z + 0.012 * H))
        v1 = bm_b.verts.new((rx * math.cos(a0), ry * math.sin(a0), waist_z - 0.012 * H))
        v2 = bm_b.verts.new((rx * math.cos(a1), ry * math.sin(a1), waist_z - 0.012 * H))
        v3 = bm_b.verts.new((rx * math.cos(a1), ry * math.sin(a1), waist_z + 0.012 * H))
        bm_b.faces.new((v0, v1, v2, v3))
    bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
    bm_b.to_mesh(belt_mesh)
    bm_b.free()
    belt_obj.data.materials.append(strap_mat)
    _smooth_bevel(belt_obj, solidify=0.012 * H, subsurf=0)
    created.append(belt_obj)

    bow_y = 0.152 * H
    created.append(
        _create_bmesh_capsule(
            "Apron_Bow_Knot",
            (0.0, bow_y, waist_z - 0.008 * H),
            (0.0, bow_y, waist_z + 0.010 * H),
            0.018 * H,
            0.018 * H,
            strap_mat,
            segments=8,
            rings=3,
            subsurf=0,
        )
    )
    for side, sign in (("L", 1.0), ("R", -1.0)):
        created.append(
            _create_bmesh_capsule(
                f"Apron_Bow_Loop_{side}",
                (sign * 0.010 * H, bow_y, waist_z),
                (sign * 0.056 * H, bow_y + 0.012 * H, waist_z + 0.008 * H),
                0.012 * H,
                0.020 * H,
                strap_mat,
                segments=8,
                rings=4,
                subsurf=0,
            )
        )
        created.append(
            _create_bmesh_capsule(
                f"Apron_Bow_Tail_{side}",
                (sign * 0.010 * H, bow_y + 0.004 * H, waist_z - 0.006 * H),
                (sign * 0.036 * H, bow_y + 0.020 * H, waist_z - 0.075 * H),
                0.011 * H,
                0.015 * H,
                strap_mat,
                segments=8,
                rings=4,
                subsurf=0,
            )
        )

    return created


def build_cropped_pants(metrics: dict[str, Any], pants_mat: Any) -> list[Any]:
    """Build rounded trousers covering pelvis down to upper boots."""
    H = metrics["height"]
    j = metrics["joints"]
    created: list[Any] = []

    created.append(
        _create_bmesh_capsule(
            "Pants_Pelvis",
            (0.0, 0.0, j["hips"]["head"][2] - 0.030 * H),
            (0.0, 0.0, j["hips"]["tail"][2] + 0.005 * H),
            0.132 * H,
            0.130 * H,
            pants_mat,
            segments=14,
            rings=4,
            subsurf=0,
        )
    )
    for side in ("L", "R"):
        hip = j[f"thigh.{side}"]["head"]
        knee = j[f"thigh.{side}"]["tail"]
        cuff_z = j[f"shin.{side}"]["tail"][2] + 0.040 * H
        created.append(
            _create_bmesh_capsule(
                f"Pants_Leg_{side}",
                tuple(hip),
                (knee[0], knee[1], cuff_z),
                0.066 * H,
                0.058 * H,
                pants_mat,
                segments=10,
                rings=5,
                subsurf=0,
            )
        )
    return created


def build_chunky_boots(
    metrics: dict[str, Any],
    boot_mat: Any,
    sole_mat: Any,
) -> list[Any]:
    """Build rounded clay boots with top collar cuff and chunky flat treaded soles grounded at Z=0."""
    import bpy
    import bmesh
    from mathutils import Vector

    H = metrics["height"]
    j = metrics["joints"]
    created: list[Any] = []

    for side in ("L", "R"):
        fx = j[f"foot.{side}"]["head"][0]
        ankle_z = j[f"foot.{side}"]["head"][2]
        sole_h = 0.024 * H

        # Boot upper shaft + cuff (starts above sole bottom so Boot_Sole sits flush at Z=0)
        created.append(
            _create_bmesh_capsule(
                f"Boot_Shaft_{side}",
                (fx, 0.0, sole_h * 1.25),
                (fx, 0.0, ankle_z + 0.060 * H),
                0.055 * H,
                0.062 * H,
                boot_mat,
                segments=10,
                rings=4,
                subsurf=0,
            )
        )

        # Rounded boot toe box seated deeply into sole (zero skin poke-through)
        toe_mesh = bpy.data.meshes.new(f"Boot_Toe_{side}")
        toe_obj = bpy.data.objects.new(f"Boot_Toe_{side}", toe_mesh)
        bpy.context.collection.objects.link(toe_obj)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
        for v in bm.verts:
            v.co = Vector((
                fx + v.co.x * 0.064 * H,
                -0.028 * H + v.co.y * 0.096 * H,
                sole_h * 0.55 + 0.028 * H + max(-0.85, v.co.z) * 0.036 * H,
            ))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(toe_mesh)
        bm.free()
        toe_obj.data.materials.append(boot_mat)
        _smooth_bevel(toe_obj, solidify=0.0, subsurf=0)
        created.append(toe_obj)

        sole_mesh = bpy.data.meshes.new(f"Boot_Sole_{side}")
        sole_obj = bpy.data.objects.new(f"Boot_Sole_{side}", sole_mesh)
        bpy.context.collection.objects.link(sole_obj)
        bm_s = bmesh.new()
        bmesh.ops.create_uvsphere(bm_s, u_segments=14, v_segments=8, radius=1.0)
        for v in bm_s.verts:
            z_clamped = max(-1.0, min(1.0, v.co.z))
            # Flatten bottom tread cleanly to Z=0.0 and cover bare foot sole completely
            z_pos = 0.0 if z_clamped < -0.20 else (z_clamped + 0.20) / 1.20 * (sole_h + 0.006 * H)
            v.co = Vector((
                fx + v.co.x * 0.068 * H,
                -0.026 * H + v.co.y * 0.104 * H,
                z_pos,
            ))
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        bm_s.to_mesh(sole_mesh)
        bm_s.free()
        sole_obj.data.materials.append(sole_mat)
        for poly in sole_obj.data.polygons:
            poly.use_smooth = True
        created.append(sole_obj)

    return created
