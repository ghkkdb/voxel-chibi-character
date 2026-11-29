"""Auto-rig an external single-mesh clay/Hunyuan3D GLB onto the canonical 20-bone Character_Rig.

Usage (headless Blender 4.2 LTS+):
    blender --background --factory-startup --python-exit-code 1 \
        --python backends/blender-bpy/pipeline/rig_external_glb.py -- \
        --input character.glb --output-dir output --slug my-char \
        --target-tris 24500 --texture-size 2048 --render-views
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any

_PIPELINE_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _PIPELINE_DIR.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from pipeline.auto_rig import CANONICAL_PARENTS, _point_to_segment_distance
from pipeline.bake_actions import bake_standard_actions
from pipeline.compat import filter_operator_kwargs
from pipeline.render_views import render_turnaround_and_closeups
from pipeline.scene_bootstrap import reset_scene


DEFAULT_HUNYUAN_CLOTHED_JOINT_RATIOS: dict[str, dict[str, list[float]]] = {
    "root": {"head": [0.000, 0.000, 0.000], "tail": [0.000, 0.000, 0.050]},
    "hips": {"head": [0.000, 0.006, 0.240], "tail": [0.000, 0.006, 0.365]},
    "spine": {"head": [0.000, 0.006, 0.365], "tail": [0.000, 0.006, 0.485]},
    "chest": {"head": [0.000, 0.006, 0.485], "tail": [0.000, 0.008, 0.610]},
    "neck": {"head": [0.000, 0.008, 0.610], "tail": [0.000, 0.012, 0.672]},
    "head": {"head": [0.000, 0.012, 0.672], "tail": [0.000, 0.012, 0.990]},
    "shoulder.L": {"head": [0.042, 0.008, 0.574], "tail": [0.118, 0.008, 0.568]},
    "upper_arm.L": {"head": [0.118, 0.008, 0.568], "tail": [0.168, 0.009, 0.460]},
    "forearm.L": {"head": [0.168, 0.009, 0.460], "tail": [0.212, 0.006, 0.362]},
    "hand.L": {"head": [0.212, 0.006, 0.362], "tail": [0.252, 0.002, 0.305]},
    "shoulder.R": {"head": [-0.042, 0.008, 0.574], "tail": [-0.118, 0.008, 0.568]},
    "upper_arm.R": {"head": [-0.118, 0.008, 0.568], "tail": [-0.168, 0.009, 0.460]},
    "forearm.R": {"head": [-0.168, 0.009, 0.460], "tail": [-0.212, 0.006, 0.362]},
    "hand.R": {"head": [-0.212, 0.006, 0.362], "tail": [-0.252, 0.002, 0.305]},
    "thigh.L": {"head": [0.070, 0.004, 0.240], "tail": [0.069, 0.002, 0.145]},
    "shin.L": {"head": [0.069, 0.002, 0.145], "tail": [0.068, 0.004, 0.055]},
    "foot.L": {"head": [0.068, 0.004, 0.055], "tail": [0.068, -0.070, 0.022]},
    "thigh.R": {"head": [-0.070, 0.004, 0.240], "tail": [-0.069, 0.002, 0.145]},
    "shin.R": {"head": [-0.069, 0.002, 0.145], "tail": [-0.068, 0.004, 0.055]},
    "foot.R": {"head": [-0.068, 0.004, 0.055], "tail": [-0.068, -0.070, 0.022]},
}


def _ss(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _strip_groups(v: Any, vgroups: dict[str, Any], idx_to_name: dict[int, str], drop_names: set[str]) -> float:
    """Remove specified vertex groups from a vertex and return total removed weight."""
    removed = 0.0
    hits: list[str] = []
    for g in list(v.groups):
        bname = idx_to_name.get(g.group)
        if bname in drop_names and g.weight > 0.0:
            hits.append(bname)
            removed += float(g.weight)
    for bname in hits:
        vgroups[bname].remove([v.index])
    return removed


def _scale_groups(
    v: Any,
    vgroups: dict[str, Any],
    idx_to_name: dict[int, str],
    target_names: set[str],
    keep_factor: float,
) -> float:
    """Scale specified vertex groups by keep_factor in [0, 1] and return total removed weight."""
    keep = max(0.0, min(1.0, float(keep_factor)))
    if keep >= 0.999:
        return 0.0
    if keep <= 1e-4:
        return _strip_groups(v, vgroups, idx_to_name, target_names)
    removed = 0.0
    updates: list[tuple[str, float]] = []
    for g in list(v.groups):
        bname = idx_to_name.get(g.group)
        if bname in target_names and g.weight > 0.0:
            w_old = float(g.weight)
            w_new = w_old * keep
            updates.append((bname, w_new))
            removed += w_old - w_new
    for bname, w_new in updates:
        if w_new > 1e-5:
            vgroups[bname].add([v.index], w_new, "REPLACE")
        else:
            vgroups[bname].remove([v.index])
    return removed


def _compute_symmetry_center_x(mesh_obj: Any, min_z: float, H: float) -> float:
    """Find true anatomical X centerline from symmetric legs and upper head bands."""
    band_midpoints: list[float] = []
    mw = mesh_obj.matrix_world
    world_verts = [mw @ v.co for v in mesh_obj.data.vertices]
    for z0, z1 in ((0.10, 0.22), (0.80, 0.96)):
        lo_z = min_z + z0 * H
        hi_z = min_z + z1 * H
        xs = [co.x for co in world_verts if lo_z <= co.z <= hi_z]
        if xs:
            band_midpoints.append(0.5 * (min(xs) + max(xs)))
    if band_midpoints:
        return sum(band_midpoints) / float(len(band_midpoints))
    xs_all = [co.x for co in world_verts]
    return 0.5 * (min(xs_all) + max(xs_all)) if xs_all else 0.0


def _dress_arm_gap_x(zr: float) -> float:
    """Exact anatomical X air-gap midpoint between A-line dress and arms for z/H in [0.24, 0.485]."""
    if zr <= 0.300:
        return 0.215
    if zr <= 0.380:
        return 0.215 - (zr - 0.300) * (0.040 / 0.080)
    return 0.175 - (zr - 0.380) * (0.027 / 0.105)


def _prepare_external_mesh(
    glb_path: Path,
    *,
    target_tris: int = 24500,
    texture_size: int = 2048,
) -> tuple[Any, float]:
    """Import, join, center on symmetry X, ground to Z=0, weld UV seams cleanly while preserving custom normals, decimate, and cap textures."""
    import bpy
    import bmesh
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

    char_obj = bpy.context.view_layer.objects.active
    char_obj.name = "Character_Mesh"
    char_obj.data.name = "Character_Mesh"
    if char_obj.data.shape_keys:
        char_obj.shape_key_clear()

    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    zs = [v.co.z for v in char_obj.data.vertices]
    min_z = min(zs)
    max_z = max(zs)
    H = max(1e-4, max_z - min_z)
    cx = _compute_symmetry_center_x(char_obj, min_z, H)
    shift = Vector((-cx, 0.0, -min_z))
    for v in char_obj.data.vertices:
        v.co += shift

    # Keep an untouched reference with Hunyuan3D custom split normals before seam welding & decimation
    orig_ref = char_obj.copy()
    orig_ref.data = char_obj.data.copy()
    orig_ref.name = "OrigNormalsRef_Temp"
    bpy.context.collection.objects.link(orig_ref)

    # Clear custom normals & weld glTF split UV-seam vertices so Bone Heat and decimation stay watertight (zero pinholes)
    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    bpy.context.view_layer.objects.active = char_obj
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:
        pass

    bm = bmesh.new()
    bm.from_mesh(char_obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(char_obj.data)
    bm.free()

    for poly in char_obj.data.polygons:
        poly.use_smooth = True

    # Protect legs/shorts/neck creases from coarse elongated triangles during collapse decimation
    cur_tris = sum(max(1, len(p.vertices) - 2) for p in char_obj.data.polygons)
    if target_tris > 0 and cur_tris > target_tris:
        prot_vg = char_obj.vertex_groups.new(name="__DecimateProtect")
        prot_idxs = [
            v.index
            for v in char_obj.data.vertices
            if (v.co.z <= 0.255 * H) or (0.610 * H <= v.co.z <= 0.680 * H)
        ]
        if prot_idxs:
            prot_vg.add(prot_idxs, 1.0, "REPLACE")

        dec = char_obj.modifiers.new(name="CompactDecimate", type="DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = max(0.05, float(target_tris) / float(cur_tris))
        dec.use_collapse_triangulate = True
        if prot_idxs:
            dec.vertex_group = prot_vg.name
            dec.invert_vertex_group = True
            dec.vertex_group_factor = 0.72
        bpy.ops.object.modifier_apply(modifier=dec.name)
        vg_prot = char_obj.vertex_groups.get("__DecimateProtect")
        if vg_prot is not None:
            char_obj.vertex_groups.remove(vg_prot)
        for poly in char_obj.data.polygons:
            poly.use_smooth = True

    # Transfer crisp custom normals from untouched original onto watertight welded+decimated mesh
    dt = char_obj.modifiers.new(name="TransferOrigNormals", type="DATA_TRANSFER")
    dt.object = orig_ref
    dt.use_loop_data = True
    dt.data_types_loops = {"CUSTOM_NORMAL"}
    dt.loop_mapping = "POLYINTERP_LNORPROJ"
    bpy.ops.object.datalayout_transfer(modifier=dt.name)
    bpy.ops.object.modifier_apply(modifier=dt.name)

    orig_data = orig_ref.data
    bpy.data.objects.remove(orig_ref, do_unlink=True)
    if orig_data.users == 0:
        bpy.data.meshes.remove(orig_data)

    min_z_after = min(v.co.z for v in char_obj.data.vertices)
    if abs(min_z_after) > 1e-6:
        for v in char_obj.data.vertices:
            v.co.z -= min_z_after
    H = max(1e-4, max(v.co.z for v in char_obj.data.vertices))

    if texture_size > 0:
        for img in bpy.data.images:
            w, h = int(img.size[0]), int(img.size[1])
            if w > texture_size or h > texture_size:
                scale_f = min(float(texture_size) / float(w), float(texture_size) / float(h))
                nw = max(64, int(round(w * scale_f)))
                nh = max(64, int(round(h * scale_f)))
                img.scale(nw, nh)
                img.pack()

    return char_obj, H


def _build_canonical_armature(joint_ratios: dict[str, dict[str, list[float]]], H: float) -> Any:
    """Create canonical 20-bone Character_Rig scaled by character height H."""
    import bpy
    from mathutils import Vector

    arm_data = bpy.data.armatures.new("Character_Rig_Data")
    arm_obj = bpy.data.objects.new("Character_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj

    bpy.ops.object.mode_set(mode="EDIT")
    edit_bones: dict[str, Any] = {}
    for bname, parent_name in CANONICAL_PARENTS.items():
        jr = joint_ratios[bname]
        eb = arm_data.edit_bones.new(bname)
        eb.head = Vector(jr["head"]) * H
        eb.tail = Vector(jr["tail"]) * H
        eb.roll = 0.0
        eb.use_connect = False
        if parent_name:
            eb.parent = edit_bones[parent_name]
        edit_bones[bname] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def _bind_and_clean_single_mesh_weights(arm_obj: Any, char_obj: Any, H: float) -> tuple[str, float]:
    """Bind watertight Character_Mesh via ARMATURE_AUTO and run 4 surgical weight cleanup passes."""
    import bpy
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    skinning_method = "ARMATURE_AUTO"
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    except Exception:
        skinning_method = "DISTANCE_FALLBACK"

    has_weights = any(
        len(v.groups) > 0 and any(g.weight > 1e-4 for g in v.groups)
        for v in char_obj.data.vertices
    )
    if not has_weights:
        skinning_method = "DISTANCE_FALLBACK"
        arm_mod = next((m for m in char_obj.modifiers if m.type == "ARMATURE"), None)
        if arm_mod is None:
            arm_mod = char_obj.modifiers.new(name="Armature", type="ARMATURE")
        arm_mod.object = arm_obj
        char_obj.parent = arm_obj
        vgroups_fb = {b: char_obj.vertex_groups.get(b) or char_obj.vertex_groups.new(name=b) for b in CANONICAL_PARENTS}
        segs = {b.name: (tuple(b.head_local), tuple(b.tail_local)) for b in arm_obj.data.bones}
        sharpness = 26.0 / max(0.25, H)
        for v in char_obj.data.vertices:
            p = (float(v.co.x), float(v.co.y), float(v.co.z))
            scored = sorted(
                ((b, math.exp(-sharpness * _point_to_segment_distance(p, *segs[b]))) for b in CANONICAL_PARENTS),
                key=lambda item: item[1],
                reverse=True,
            )[:4]
            tot = sum(w for _, w in scored) or 1.0
            for b, w in scored:
                vgroups_fb[b].add([v.index], w / tot, "REPLACE")

    mesh = char_obj.data
    vgroups = {bname: char_obj.vertex_groups.get(bname) or char_obj.vertex_groups.new(name=bname) for bname in CANONICAL_PARENTS}
    idx_to_name = {vg.index: name for name, vg in vgroups.items()}

    # Build left-half BVH to detect fused front-right ponytail cleanly
    bm_left = bmesh.new()
    bm_left.from_mesh(mesh)
    bm_left.verts.ensure_lookup_table()
    drop_r = [v for v in bm_left.verts if v.co.x < -0.005 * H]
    if drop_r:
        bmesh.ops.delete(bm_left, geom=drop_r, context="VERTS")
    bm_left.verts.ensure_lookup_table()
    bm_left.faces.ensure_lookup_table()
    left_bvh = BVHTree.FromBMesh(bm_left)
    bm_left.free()

    pony_masks: dict[int, float] = {}
    for v in mesh.vertices:
        p = v.co
        if p.x < -0.065 * H and 0.430 * H <= p.z <= 0.740 * H:
            loc, _norm, _idx, dist_sym = left_bvh.find_nearest(Vector((-float(p.x), float(p.y), float(p.z))))
            if loc is not None:
                pm = _ss(0.014 * H, 0.024 * H, float(dist_sym))
                if pm > 0.05:
                    pony_masks[v.index] = pm

    z_hip = 0.240 * H
    z_knee = 0.145 * H
    z_ankle = 0.055 * H
    head_mask_bones = {
        "shoulder.L", "upper_arm.L", "forearm.L", "hand.L",
        "shoulder.R", "upper_arm.R", "forearm.R", "hand.R",
        "chest", "spine",
    }
    pony_arm_bones = {"shoulder.R", "upper_arm.R", "forearm.R", "hand.R"}
    arm_all_bones = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L", "shoulder.R", "upper_arm.R", "forearm.R", "hand.R"}
    lower_body_bones = {"hips", "spine", "chest", "neck", "head", "thigh.L", "shin.L", "foot.L", "thigh.R", "shin.R", "foot.R"}

    for v in mesh.vertices:
        p = v.co
        x, y, z = float(p.x), float(p.y), float(p.z)
        zr = z / H
        axr = abs(x) / H
        pm = pony_masks.get(v.index, 0.0)

        # Pass 1a: Legs & shorts (z <= 0.255*H)
        if z <= 0.255 * H and axr < 0.185:
            side = "L" if x >= 0.0 else "R"
            opp = "R" if side == "L" else "L"
            drop = {f"thigh.{opp}", f"shin.{opp}", f"foot.{opp}", *arm_all_bones}
            _strip_groups(v, vgroups, idx_to_name, drop)
            w_leg_pool = sum(
                float(g.weight)
                for g in v.groups
                if idx_to_name.get(g.group) in ("hips", f"thigh.{side}", f"shin.{side}", f"foot.{side}")
            )
            if w_leg_pool > 1e-6:
                t_z = 1.0 - _ss(z_hip - 0.050 * H, z_hip + 0.020 * H, z)
                crotch_zone = _ss(z_hip - 0.072 * H, z_hip - 0.042 * H, z)
                t_x = 1.0 - crotch_zone * (1.0 - _ss(0.004 * H, 0.040 * H, abs(x)))
                t_leg = t_z * t_x
                w_leg = w_leg_pool * t_leg
                t_knee = _ss(z_knee - 0.022 * H, z_knee + 0.022 * H, z)
                t_ankle = _ss(z_ankle - 0.016 * H, z_ankle + 0.016 * H, z)
                t_weights = {
                    "hips": w_leg_pool * (1.0 - t_leg),
                    f"thigh.{side}": w_leg * t_knee,
                    f"shin.{side}": w_leg * (1.0 - t_knee) * t_ankle,
                    f"foot.{side}": w_leg * (1.0 - t_knee) * (1.0 - t_ankle),
                }
                for bname, w_val in t_weights.items():
                    if w_val > 1e-5:
                        vgroups[bname].add([v.index], w_val, "REPLACE")
                    else:
                        vgroups[bname].remove([v.index])

        # Lower skirt hem (0.255..0.295*H): keep clean of leg pulling
        elif 0.255 * H < z <= 0.295 * H and axr < 0.205:
            rem = _strip_groups(v, vgroups, idx_to_name, {"thigh.L", "shin.L", "foot.L", "thigh.R", "shin.R", "foot.R"})
            if rem > 1e-6:
                vgroups["hips"].add([v.index], rem, "ADD")

        # Pass 1b: Open air-gap dress-vs-arm isolation for lower skirt (0.240*H <= z <= 0.395*H)
        if 0.240 * H <= z <= 0.395 * H:
            gap_x = _dress_arm_gap_x(zr)
            if axr <= gap_x:
                drop_arm = {"upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R", "shoulder.L", "shoulder.R"}
                rem = _strip_groups(v, vgroups, idx_to_name, drop_arm)
                if rem > 1e-6:
                    t_torso = _ss(0.285 * H, 0.455 * H, z)
                    vgroups["hips"].add([v.index], rem * (1.0 - t_torso), "ADD")
                    vgroups["spine"].add([v.index], rem * t_torso * 0.65, "ADD")
                    vgroups["chest"].add([v.index], rem * t_torso * 0.35, "ADD")
            elif axr > gap_x + 0.008 and pm < 0.10:
                side = "L" if x >= 0.0 else "R"
                rem = _strip_groups(v, vgroups, idx_to_name, lower_body_bones)
                if rem > 1e-6:
                    target_arm = f"forearm.{side}" if z >= 0.365 * H else f"hand.{side}"
                    vgroups[target_arm].add([v.index], rem, "ADD")

        # Smooth attenuation ramps across fused upper-arm/dress bridge (0.395*H < z <= 0.560*H)
        elif 0.395 * H < z <= 0.560 * H and pm < 0.10:
            gap_x = _dress_arm_gap_x(min(zr, 0.485))
            x_keep = _ss(gap_x - 0.026, gap_x + 0.024, axr)
            y_keep = 1.0 - 0.85 * _ss(0.045 * H, 0.080 * H, abs(y))
            y_blend = 1.0 - _ss(0.145, 0.180, axr)
            arm_keep = x_keep * (1.0 - y_blend * (1.0 - y_keep))

            t_chest = _ss(0.395 * H, 0.515 * H, z)
            rem = _scale_groups(
                v,
                vgroups,
                idx_to_name,
                {"upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R"},
                arm_keep,
            )
            if z < 0.460 * H and axr <= gap_x - 0.015:
                rem += _scale_groups(
                    v,
                    vgroups,
                    idx_to_name,
                    {"shoulder.L", "shoulder.R"},
                    _ss(0.395 * H, 0.460 * H, z),
                )
            if rem > 1e-6:
                vgroups["spine"].add([v.index], rem * (1.0 - t_chest) * 0.65, "ADD")
                vgroups["chest"].add([v.index], rem * (0.35 + 0.65 * t_chest), "ADD")

            if axr >= gap_x + 0.020 and z < 0.465 * H:
                side = "L" if x >= 0.0 else "R"
                rem_tr = _scale_groups(v, vgroups, idx_to_name, {"hips", "spine"}, _ss(0.415 * H, 0.465 * H, z))
                if rem_tr > 1e-6:
                    target_arm = f"upper_arm.{side}" if z >= 0.430 * H else f"forearm.{side}"
                    vgroups[target_arm].add([v.index], rem_tr, "ADD")

        # Pass 2: Rigid head & smooth neck blend
        if z >= 0.675 * H:
            rem = _strip_groups(v, vgroups, idx_to_name, head_mask_bones)
            if rem > 1e-6:
                vgroups["head"].add([v.index], rem, "ADD")
        elif 0.615 * H <= z < 0.675 * H:
            t_hd = _ss(0.615 * H, 0.675 * H, z)
            rem = _scale_groups(v, vgroups, idx_to_name, arm_all_bones, 1.0 - t_hd)
            if rem > 1e-6:
                vgroups["head"].add([v.index], rem * t_hd, "ADD")
                vgroups["neck"].add([v.index], rem * (1.0 - t_hd) * 0.7, "ADD")
                vgroups["chest"].add([v.index], rem * (1.0 - t_hd) * 0.3, "ADD")

        # Pass 3: Protect fused front-right ponytail from right-arm dragging
        if pm > 0.05:
            removed_r = 0.0
            for bname in pony_arm_bones:
                vg_idx = vgroups[bname].index
                w_cur = 0.0
                for g in v.groups:
                    if g.group == vg_idx:
                        w_cur = float(g.weight)
                        break
                if w_cur > 1e-6:
                    if pm >= 0.90:
                        vgroups[bname].remove([v.index])
                        removed_r += w_cur
                    else:
                        drop_amt = w_cur * pm
                        vgroups[bname].add([v.index], w_cur - drop_amt, "REPLACE")
                        removed_r += drop_amt
            if removed_r > 1e-6:
                if z >= 0.665 * H:
                    vgroups["head"].add([v.index], removed_r, "ADD")
                elif z >= 0.610 * H:
                    t_up = _ss(0.610 * H, 0.665 * H, z)
                    vgroups["head"].add([v.index], removed_r * (0.65 * t_up), "ADD")
                    vgroups["neck"].add([v.index], removed_r * (0.35 + 0.20 * math.sin(math.pi * t_up)), "ADD")
                    vgroups["chest"].add([v.index], removed_r * max(0.0, 0.65 * (1.0 - t_up) - 0.20 * math.sin(math.pi * t_up)), "ADD")
                else:
                    vgroups["chest"].add([v.index], removed_r * 0.85, "ADD")
                    vgroups["spine"].add([v.index], removed_r * 0.15, "ADD")

    # Pass 4: Crisp wrist crease & normalize <= 4 weights
    for side, sign in (("L", 1.0), ("R", -1.0)):
        fore_vg = vgroups[f"forearm.{side}"]
        hand_vg = vgroups[f"hand.{side}"]
        fore_bone = arm_obj.data.bones.get(f"forearm.{side}")
        hand_bone = arm_obj.data.bones.get(f"hand.{side}")
        if fore_bone is None or hand_bone is None:
            continue
        fore_idx = fore_vg.index
        hand_idx = hand_vg.index
        w0 = hand_bone.head_local.copy()
        u_wrist = (fore_bone.tail_local - fore_bone.head_local).normalized()
        for v in mesh.vertices:
            if v.co.x * sign <= 0.165 * H:
                continue
            w_f = 0.0
            w_h = 0.0
            for g in v.groups:
                if g.group == fore_idx:
                    w_f = float(g.weight)
                elif g.group == hand_idx:
                    w_h = float(g.weight)
            tot_fh = w_f + w_h
            if tot_fh <= 0.05:
                continue
            a = float((v.co - w0).dot(u_wrist))
            t_hand = _ss(-0.015 * H, 0.010 * H, a)
            fore_vg.add([v.index], tot_fh * (1.0 - t_hand), "REPLACE")
            hand_vg.add([v.index], tot_fh * t_hand, "REPLACE")

    mesh.update()
    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    bpy.context.view_layer.objects.active = char_obj
    if len(char_obj.vertex_groups) > 0:
        try:
            bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.45, repeat=2)
        except RuntimeError:
            bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
            try:
                bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.45, repeat=2)
            finally:
                bpy.ops.object.mode_set(mode="OBJECT")

        # Re-enforce hard separations after smoothing so weights never leak across open air gaps or leg split
        for v in mesh.vertices:
            x, z = float(v.co.x), float(v.co.z)
            if z <= 0.240 * H and abs(x) > 0.008 * H:
                side = "L" if x >= 0.0 else "R"
                opp = "R" if side == "L" else "L"
                drop_leg = {f"thigh.{opp}", f"shin.{opp}", f"foot.{opp}", *arm_all_bones}
                rem = _strip_groups(v, vgroups, idx_to_name, drop_leg)
                if rem > 1e-6:
                    if z >= z_knee:
                        vgroups[f"thigh.{side}"].add([v.index], rem, "ADD")
                    elif z >= z_ankle:
                        vgroups[f"shin.{side}"].add([v.index], rem, "ADD")
                    else:
                        vgroups[f"foot.{side}"].add([v.index], rem, "ADD")
            elif 0.240 * H <= z <= 0.390 * H and (abs(x) / H) <= _dress_arm_gap_x(z / H) - 0.005:
                rem = _strip_groups(v, vgroups, idx_to_name, arm_all_bones)
                if rem > 1e-6:
                    t_sp = _ss(0.285 * H, 0.390 * H, z)
                    vgroups["hips"].add([v.index], rem * (1.0 - t_sp), "ADD")
                    vgroups["spine"].add([v.index], rem * t_sp, "ADD")
            elif z >= 0.680 * H:
                rem = _strip_groups(v, vgroups, idx_to_name, head_mask_bones)
                if rem > 1e-6:
                    vgroups["head"].add([v.index], rem, "ADD")

        mesh.update()
        bpy.ops.object.vertex_group_limit_total(limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    segs = {b.name: (tuple(b.head_local), tuple(b.tail_local)) for b in arm_obj.data.bones}
    max_weight_err = 0.0
    for v in mesh.vertices:
        w_sum = sum(float(g.weight) for g in v.groups)
        if w_sum <= 1e-6:
            p = (float(v.co.x), float(v.co.y), float(v.co.z))
            nearest = min(segs, key=lambda b: _point_to_segment_distance(p, *segs[b]))
            vgroups[nearest].add([v.index], 1.0, "REPLACE")
            w_sum = 1.0
        max_weight_err = max(max_weight_err, abs(w_sum - 1.0))

    return skinning_method, max_weight_err


def _export_compact_glb(
    objs: list[Any],
    out_path: Path,
    *,
    rigged: bool,
    jpeg_quality: int = 90,
) -> int:
    import bpy

    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        if obj is not None:
            obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    raw_kwargs: dict[str, Any] = {
        "filepath": str(out_path),
        "export_format": "GLB",
        "use_selection": True,
        "export_yup": True,
        "export_apply": not rigged,
        "export_animations": rigged,
        "export_nla_strips": rigged,
        "export_skins": rigged,
        "export_all_influences": False,
        "export_morph": False,
        "export_extras": True,
        "export_image_format": "JPEG",
        "export_jpeg_quality": int(jpeg_quality),
    }
    kwargs = filter_operator_kwargs(bpy.ops.export_scene.gltf, raw_kwargs)
    bpy.ops.export_scene.gltf(**kwargs)
    return out_path.stat().st_size


def rig_external_glb(
    input_glb: Path,
    output_dir: Path,
    slug: str,
    *,
    target_tris: int = 24500,
    texture_size: int = 2048,
    render_views: bool = False,
) -> dict[str, Any]:
    """Import an external single-mesh GLB, rig onto canonical Character_Rig, bake clips, and export."""
    reset_scene(fps=24)
    char_obj, H = _prepare_external_mesh(
        input_glb,
        target_tris=target_tris,
        texture_size=texture_size,
    )
    arm_obj = _build_canonical_armature(DEFAULT_HUNYUAN_CLOTHED_JOINT_RATIOS, H)

    static_glb = output_dir / f"{slug}.glb"
    static_bytes = _export_compact_glb([char_obj], static_glb, rigged=False)

    skinning_method, max_weight_err = _bind_and_clean_single_mesh_weights(arm_obj, char_obj, H)
    clips = bake_standard_actions(arm_obj, hip_to_knee=0.095 * H, fps=24)

    renders: dict[str, Any] = {}
    if render_views:
        renders = render_turnaround_and_closeups([char_obj], output_dir / "renders", height=H)

    arm_obj["standardPhysics"] = json.dumps({"version": 1, "bones": []})
    rigged_glb = output_dir / f"{slug}-rigged.glb"
    rigged_bytes = _export_compact_glb([arm_obj, char_obj], rigged_glb, rigged=True)

    tris = sum(max(1, len(p.vertices) - 2) for p in char_obj.data.polygons)
    return {
        "input": str(input_glb),
        "slug": slug,
        "height": round(H, 4),
        "triangles": int(tris),
        "vertices": len(char_obj.data.vertices),
        "boneCount": len(arm_obj.data.bones),
        "skinningMethod": skinning_method,
        "maxWeightError": max_weight_err,
        "clips": clips,
        "staticGlb": str(static_glb),
        "staticBytes": static_bytes,
        "riggedGlb": str(rigged_glb),
        "riggedBytes": rigged_bytes,
        "renders": renders,
    }


def main(argv: list[str] | None = None) -> int:
    raw = sys.argv[sys.argv.index("--") + 1 :] if (argv is None and "--" in sys.argv) else (argv or [])
    parser = argparse.ArgumentParser(description="Rig external single-mesh GLB onto canonical Character_Rig")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--target-tris", type=int, default=24500)
    parser.add_argument("--texture-size", type=int, default=2048)
    parser.add_argument("--render-views", action="store_true")
    args = parser.parse_args(raw)

    summary = rig_external_glb(
        args.input.resolve(),
        args.output_dir.resolve(),
        args.slug,
        target_tris=args.target_tris,
        texture_size=args.texture_size,
        render_views=args.render_views,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
