"""Headless Blender 4.2+ high-poly AI GLB optimizer: Decimate vs QuadriFlow + Cycles Bake comparison."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
import time
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[3]
_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from kits.base_humanoid import DEFAULT_BASELINE, compute_joint_positions
from pipeline.auto_rig import CANONICAL_PARENTS
from pipeline.bake_actions import bake_standard_actions
from pipeline.compat import filter_operator_kwargs, resolve_eevee_engine, set_principled_input
from pipeline.export_glb import export_rigged_glb, export_static_glb
from pipeline.render_views import stitch_contact_sheet
from pipeline.scene_bootstrap import reset_scene


def fit_armature_baseline_to_bounds(bounds_size: tuple[float, float, float]) -> dict[str, Any]:
    """Fit canonical humanoid proportions to the actual imported mesh bounding box."""
    width_x, _depth_y, height = bounds_size
    half_span_ratio = max(0.24, min(0.38, (width_x * 0.5) / max(1e-5, height)))
    sh_x_ratio = 0.095
    a_deg = 42.0
    cos_a = math.cos(math.radians(a_deg))
    reach_along = max(0.14, (half_span_ratio * 0.96 - sh_x_ratio) / max(1e-4, cos_a))
    return {
        **DEFAULT_BASELINE,
        "id": "clay-retopo-fitted",
        "height": float(height),
        "aPoseDeg": a_deg,
        "shoulderRatio": 0.525,
        "shoulderXRatio": sh_x_ratio,
        "upperArmRatio": reach_along * 0.40,
        "forearmRatio": reach_along * 0.36,
        "handRatio": reach_along * 0.24,
    }


def _count_mesh_stats(obj: Any) -> dict[str, int]:
    mesh = obj.data
    polys = len(mesh.polygons)
    quads = sum(1 for p in mesh.polygons if len(p.vertices) == 4)
    tris = sum(max(1, len(p.vertices) - 2) for p in mesh.polygons)
    return {"vertices": len(mesh.vertices), "polygons": polys, "quads": quads, "triangles": tris}


def _world_bbox(obj: Any) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    from mathutils import Vector

    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    bmin = (min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))
    bmax = (max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))
    size = (bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2])
    return bmin, bmax, size


def _import_and_normalize_source(input_glb: Path) -> tuple[Any, dict[str, Any]]:
    import bpy

    bpy.ops.import_scene.gltf(filepath=str(input_glb))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh objects imported from {input_glb}")

    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    if len(meshes) > 1:
        bpy.ops.object.join()

    src = bpy.context.view_layer.objects.active
    src.name = "Source_HighPoly"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove leftover empties from glTF hierarchy
    for obj in list(bpy.context.scene.objects):
        if obj != src and obj.type == "EMPTY":
            bpy.data.objects.remove(obj, do_unlink=True)

    bmin, bmax, size = _world_bbox(src)
    cx = (bmin[0] + bmax[0]) * 0.5
    cy = (bmin[1] + bmax[1]) * 0.5
    src.location = (-cx, -cy, -bmin[2])
    bpy.ops.object.select_all(action="DESELECT")
    src.select_set(True)
    bpy.context.view_layer.objects.active = src
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bmin, bmax, size = _world_bbox(src)
    stats = _count_mesh_stats(src)
    return src, {"boundsMin": list(bmin), "boundsMax": list(bmax), "size": list(size), **stats}


def _duplicate_object(src: Any, new_name: str) -> Any:
    import bpy

    dup = src.copy()
    dup.data = src.data.copy()
    dup.name = new_name
    dup.data.name = f"{new_name}_Mesh"
    dup.hide_viewport = False
    dup.hide_render = False
    bpy.context.collection.objects.link(dup)
    return dup


def _setup_studio_rig(height: float) -> Any:
    import bpy

    scene = bpy.context.scene
    scene.render.engine = resolve_eevee_engine(bpy)
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 16
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False

    lights = [
        ("Cmp_Key", (1.6 * height, -2.0 * height, 2.2 * height), 55.0 * height * height, 1.5 * height, (1.0, 0.96, 0.90)),
        ("Cmp_Fill", (-1.9 * height, -1.6 * height, 1.4 * height), 25.0 * height * height, 1.8 * height, (0.90, 0.94, 1.0)),
        ("Cmp_Rim", (0.0, 2.2 * height, 1.9 * height), 22.0 * height * height, 1.4 * height, (1.0, 0.97, 0.92)),
    ]
    from mathutils import Vector

    for name, loc, energy, size, color in lights:
        if bpy.data.objects.get(name):
            continue
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = loc
        direction = Vector((0.0, 0.0, height * 0.52)) - Vector(loc)
        lobj.rotation_mode = "QUATERNION"
        lobj.rotation_quaternion = direction.to_track_quat("-Z", "Y")

    cam_obj = bpy.data.objects.get("Cmp_Cam")
    if cam_obj is None:
        cam_data = bpy.data.cameras.new("Cmp_Cam")
        cam_data.lens = 50.0
        cam_obj = bpy.data.objects.new("Cmp_Cam", cam_data)
        cam_obj.rotation_mode = "QUATERNION"
        bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def _render_four_views(target_obj: Any, all_meshes: list[Any], out_dir: Path, prefix: str, height: float) -> list[Path]:
    import bpy
    from mathutils import Vector

    for m in all_meshes:
        visible = m == target_obj
        m.hide_render = not visible
        m.hide_viewport = not visible

    cam_obj = _setup_studio_rig(height)
    scene = bpy.context.scene
    mid_z = height * 0.52
    dist = height * 1.95
    close_dist = height * 0.78
    views = [
        ("front", (0.0, -dist, mid_z), (0.0, 0.0, mid_z)),
        ("three_left", (dist * 0.62, -dist * 0.78, mid_z + height * 0.12), (0.0, 0.0, mid_z)),
        ("closeup_face", (0.0, -close_dist, height * 0.80), (0.0, 0.0, height * 0.79)),
        ("closeup_hands", (height * 0.32, -close_dist * 0.78, height * 0.36), (height * 0.22, 0.0, height * 0.34)),
    ]

    paths: list[Path] = []
    for name, loc, tgt in views:
        v_loc = Vector(loc)
        v_tgt = Vector(tgt)
        cam_obj.location = v_loc
        cam_obj.rotation_quaternion = (v_tgt - v_loc).to_track_quat("-Z", "Y")
        p = out_dir / f"{prefix}_{name}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        paths.append(p)
    return paths


def _downscale_cloned_materials(obj: Any, tex_size: int = 1024) -> None:
    import bpy

    for slot in obj.material_slots:
        if not slot.material:
            continue
        mat = slot.material.copy()
        mat.name = f"{slot.material.name}_LowPoly"
        slot.material = mat
        if not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image is not None:
                img_copy = node.image.copy()
                img_copy.name = f"{node.image.name}_{tex_size}"
                if img_copy.size[0] > tex_size or img_copy.size[1] > tex_size:
                    img_copy.scale(tex_size, tex_size)
                img_copy.pack()
                node.image = img_copy


def _apply_decimate(src: Any, target_tris: int) -> Any:
    import bpy

    dec = _duplicate_object(src, "LowPoly_Decimate")
    src_tris = _count_mesh_stats(dec)["triangles"]
    ratio = min(1.0, max(0.002, float(target_tris) / max(1, src_tris)))

    bpy.ops.object.select_all(action="DESELECT")
    dec.select_set(True)
    bpy.context.view_layer.objects.active = dec

    mod = dec.modifiers.new(name="DecimateCollapse", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = False
    bpy.ops.object.modifier_apply(modifier=mod.name)

    for poly in dec.data.polygons:
        poly.use_smooth = True
    _downscale_cloned_materials(dec, tex_size=1024)
    return dec


def _apply_quad_remesh_and_bake(src: Any, target_tris: int, height: float, tex_size: int = 1024) -> tuple[Any, str]:
    import bpy

    quad_obj = _duplicate_object(src, "LowPoly_Quad")
    quad_obj.data.materials.clear()

    bpy.ops.object.select_all(action="DESELECT")
    quad_obj.select_set(True)
    bpy.context.view_layer.objects.active = quad_obj

    # Watertight manifold pre-pass for QuadriFlow stability
    vmod = quad_obj.modifiers.new(name="VoxelManifold", type="REMESH")
    vmod.mode = "VOXEL"
    vmod.voxel_size = max(0.0025, height / 150.0)
    vmod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=vmod.name)

    # Clean potential non-manifold pinch vertices/edges and unify normals before QuadriFlow
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.select_all(action="DESELECT")
    try:
        bpy.ops.mesh.select_non_manifold()
        bpy.ops.mesh.delete(type="VERT")
    except Exception:
        pass
    bpy.ops.mesh.select_all(action="SELECT")
    try:
        bpy.ops.mesh.fill_holes(sides=4)
    except Exception:
        pass
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    remesh_method = "quadriflow"
    try:
        q_kwargs = filter_operator_kwargs(
            bpy.ops.object.quadriflow_remesh,
            {
                "use_mesh_symmetry": True,
                "use_preserve_sharp": False,
                "use_preserve_boundary": False,
                "preserve_attributes": False,
                "smooth_normals": True,
                "mode": "FACES",
                "target_faces": max(1500, int(target_tris // 2)),
                "seed": 0,
            },
        )
        res = bpy.ops.object.quadriflow_remesh(**q_kwargs)
        actual_tris = _count_mesh_stats(quad_obj)["triangles"]
        if "FINISHED" not in res or len(quad_obj.data.polygons) < 500 or actual_tris > target_tris * 1.25:
            raise RuntimeError(f"QuadriFlow did not reach target budget: res={res}, tris={actual_tris}")
    except Exception as exc:
        remesh_method = f"voxel-decimate-fallback ({exc})"
        cur_tris = _count_mesh_stats(quad_obj)["triangles"]
        dmod = quad_obj.modifiers.new(name="FallbackDecimate", type="DECIMATE")
        dmod.decimate_type = "COLLAPSE"
        dmod.ratio = min(1.0, max(0.005, float(target_tris) / max(1, cur_tris)))
        dmod.use_collapse_triangulate = False
        bpy.ops.object.modifier_apply(modifier=dmod.name)

    for poly in quad_obj.data.polygons:
        poly.use_smooth = True

    # Smart UV project after remeshing
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.015)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Prepare clean baked PBR material & images
    mat = bpy.data.materials.new(name="Mat_Baked_Clay")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    quad_obj.data.materials.append(mat)

    def make_bake_img(img_name: str, colorspace: str) -> tuple[Any, Any]:
        img = bpy.data.images.new(img_name, width=tex_size, height=tex_size, alpha=False)
        try:
            img.colorspace_settings.name = colorspace
        except Exception:
            pass
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        return img, tex

    img_color, node_color = make_bake_img("Bake_BaseColor", "sRGB")
    img_rough, node_rough = make_bake_img("Bake_Roughness", "Non-Color")
    img_norm, node_norm = make_bake_img("Bake_Normal", "Non-Color")

    # Bake selected-to-active under Cycles CPU with disconnected target nodes (avoids circular dependency)
    scene = bpy.context.scene
    prev_engine = scene.render.engine
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False

    src.hide_render = False
    src.hide_viewport = False
    quad_obj.hide_render = False
    quad_obj.hide_viewport = False

    bpy.ops.object.select_all(action="DESELECT")
    src.select_set(True)
    quad_obj.select_set(True)
    bpy.context.view_layer.objects.active = quad_obj

    bake_base_kwargs = {
        "use_selected_to_active": True,
        "cage_extrusion": height * 0.012,
        "max_ray_distance": height * 0.025,
        "margin": 12,
    }

    for node, btype, _extra in (
        (node_color, "DIFFUSE", {"pass_filter": {"COLOR"}}),
        (node_rough, "ROUGHNESS", {}),
        (node_norm, "NORMAL", {"normal_space": "TANGENT"}),
    ):
        for n in nt.nodes:
            n.select = False
        node.select = True
        nt.nodes.active = node
        if btype == "DIFFUSE":
            scene.render.bake.use_pass_direct = False
            scene.render.bake.use_pass_indirect = False
            scene.render.bake.use_pass_color = True
        elif btype == "NORMAL":
            scene.render.bake.normal_space = "TANGENT"
        bpy.ops.object.bake(type=btype, **bake_base_kwargs)

    for img in (img_color, img_rough, img_norm):
        img.pack()

    # Wire baked images cleanly into Principled BSDF
    nt.links.new(node_color.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(node_rough.outputs["Color"], bsdf.inputs["Roughness"])
    set_principled_input(bsdf, "Metallic", 0.0)
    norm_map = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(node_norm.outputs["Color"], norm_map.inputs["Color"])
    nt.links.new(norm_map.outputs["Normal"], bsdf.inputs["Normal"])

    scene.render.engine = prev_engine
    return quad_obj, remesh_method


def _point_seg_dist(p: tuple[float, float, float], a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    ax, ay, az = a
    bx, by, bz = b
    px, py, pz = p
    abx, aby, abz = bx - ax, by - ay, bz - az
    ab2 = abx * abx + aby * aby + abz * abz
    if ab2 < 1e-10:
        return math.sqrt((px - ax) ** 2 + (py - ay) ** 2 + (pz - az) ** 2)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby + (pz - az) * abz) / ab2))
    return math.sqrt((px - (ax + t * abx)) ** 2 + (py - (ay + t * aby)) ** 2 + (pz - (az + t * abz)) ** 2)


def rig_monolithic_mesh(mesh_obj: Any, bounds_size: tuple[float, float, float], arm_name: str) -> dict[str, Any]:
    """Rig a single monolithic clay character mesh onto the canonical 20-bone humanoid Armature."""
    import bpy
    from mathutils import Vector

    baseline = fit_armature_baseline_to_bounds(bounds_size)
    info = compute_joint_positions(baseline)
    joints = info["joints"]
    H = info["height"]

    arm_data = bpy.data.armatures.new(f"{arm_name}_Data")
    arm_obj = bpy.data.objects.new(arm_name, arm_data)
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

    mesh_obj.hide_viewport = False
    mesh_obj.hide_render = False
    skinning_method = "ARMATURE_AUTO"

    try:
        bpy.ops.object.select_all(action="DESELECT")
        mesh_obj.select_set(True)
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")

        # Verify bone heat actually weighted vertices
        weighted = 0
        for v in mesh_obj.data.vertices:
            if sum(g.weight for g in v.groups) > 1e-4:
                weighted += 1
        if weighted < len(mesh_obj.data.vertices) * 0.92:
            raise RuntimeError(f"Bone heat only weighted {weighted}/{len(mesh_obj.data.vertices)} vertices")
    except Exception as exc:
        skinning_method = f"regional-distance-fallback ({exc})"
        mesh_obj.parent = arm_obj
        if not any(m.type == "ARMATURE" for m in mesh_obj.modifiers):
            amod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
            amod.object = arm_obj
        mesh_obj.vertex_groups.clear()
        vgroups = {b: mesh_obj.vertex_groups.new(name=b) for b in CANONICAL_PARENTS}
        segments = {b: (tuple(joints[b]["head"]), tuple(joints[b]["tail"])) for b in CANONICAL_PARENTS}
        sharpness = 26.0 / max(0.3, H)
        head_z_cut = joints["head"]["head"][2]
        sh_z_cut = joints["upper_arm.L"]["head"][2] + 0.04 * H

        for v in mesh_obj.data.vertices:
            wco = mesh_obj.matrix_world @ v.co
            p = (wco.x, wco.y, wco.z)
            if p[2] > head_z_cut + 0.03 * H:
                vgroups["head"].add([v.index], 1.0, "REPLACE")
                continue
            candidates = ["hips", "spine", "chest", "neck", "head"]
            if p[2] < sh_z_cut:
                if p[0] > 0.02 * H:
                    candidates.extend(["shoulder.L", "upper_arm.L", "forearm.L", "hand.L", "thigh.L", "shin.L", "foot.L"])
                elif p[0] < -0.02 * H:
                    candidates.extend(["shoulder.R", "upper_arm.R", "forearm.R", "hand.R", "thigh.R", "shin.R", "foot.R"])
                else:
                    candidates.extend(["thigh.L", "thigh.R"])
            scored = sorted(((b, math.exp(-sharpness * _point_seg_dist(p, *segments[b]))) for b in candidates), key=lambda kv: kv[1], reverse=True)[:4]
            tot = sum(w for _, w in scored) or 1.0
            for b, w in scored:
                vgroups[b].add([v.index], w / tot, "REPLACE")

    # Enforce glTF 4-influence limit and normalize weights
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    if len(mesh_obj.vertex_groups) > 0:
        bpy.ops.object.vertex_group_limit_total(limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    return {
        "armature": arm_obj,
        "boneCount": len(arm_data.bones),
        "hipToKnee": info["hipToKnee"],
        "skinningMethod": skinning_method,
    }


def _export_optimized_glb(arm_obj: Any, mesh_obj: Any, out_path: Path, use_jpeg: bool = True) -> Path:
    import bpy

    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    img_fmt = "AUTO"
    if use_jpeg:
        try:
            prop = bpy.ops.export_scene.gltf.get_rna_type().properties.get("export_image_format")
            if prop and any(item.identifier == "JPEG" for item in prop.enum_items):
                img_fmt = "JPEG"
        except Exception:
            img_fmt = "AUTO"

    raw_kwargs = {
        "filepath": str(out_path),
        "export_format": "GLB",
        "use_selection": True,
        "export_yup": True,
        "export_apply": False,
        "export_animations": True,
        "export_nla_strips": True,
        "export_skins": True,
        "export_all_influences": False,
        "export_extras": True,
        "export_image_format": img_fmt,
        "export_jpeg_quality": 88,
    }
    kwargs = filter_operator_kwargs(bpy.ops.export_scene.gltf, raw_kwargs)
    bpy.ops.export_scene.gltf(**kwargs)
    return out_path


def run_optimization(input_glb: Path, output_dir: Path, target_tris: int = 12000) -> dict[str, Any]:
    import bpy

    t0 = time.time()
    output_dir.mkdir(parents=True, exist_ok=True)
    renders_dir = output_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)

    reset_scene(fps=24)
    src_obj, src_stats = _import_and_normalize_source(input_glb)
    height = src_stats["size"][2]
    all_meshes = [src_obj]

    # Render original 998k views
    orig_views = _render_four_views(src_obj, all_meshes, renders_dir, "orig", height)

    # Method A: Collapse Decimate
    t_dec0 = time.time()
    dec_obj = _apply_decimate(src_obj, target_tris)
    all_meshes.append(dec_obj)
    dec_stats = _count_mesh_stats(dec_obj)
    dec_views = _render_four_views(dec_obj, all_meshes, renders_dir, "dec", height)
    dec_time = time.time() - t_dec0

    # Method B: Watertight Voxel + QuadriFlow + Cycles Bake
    t_quad0 = time.time()
    quad_obj, remesh_method = _apply_quad_remesh_and_bake(src_obj, target_tris, height, tex_size=1024)
    all_meshes.append(quad_obj)
    quad_stats = _count_mesh_stats(quad_obj)
    quad_views = _render_four_views(quad_obj, all_meshes, renders_dir, "quad", height)
    quad_time = time.time() - t_quad0

    # Stitch 3-column comparison grid (rows: front, 3/4, face, hands)
    grid_paths = []
    for row_idx in range(4):
        grid_paths.extend([orig_views[row_idx], dec_views[row_idx], quad_views[row_idx]])
    comparison_sheet = stitch_contact_sheet(grid_paths, output_dir / "comparison-sheet.png", cols=3)

    # Rig & export Method A
    dec_rig = rig_monolithic_mesh(dec_obj, tuple(src_stats["size"]), "Rig_Decimated")
    dec_clips = bake_standard_actions(dec_rig["armature"], dec_rig["hipToKnee"], include_menu_actions=False)
    dec_glb = _export_optimized_glb(dec_rig["armature"], dec_obj, output_dir / "decimated-rigged.glb", use_jpeg=True)
    dec_bytes = dec_glb.stat().st_size

    # Remove Method A rig & actions before rigging Method B so glTF never exports duplicate clips
    bpy.data.objects.remove(dec_obj, do_unlink=True)
    bpy.data.objects.remove(dec_rig["armature"], do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)

    # Rig & export Method B
    quad_rig = rig_monolithic_mesh(quad_obj, tuple(src_stats["size"]), "Rig_QuadRemesh")
    quad_clips = bake_standard_actions(quad_rig["armature"], quad_rig["hipToKnee"], include_menu_actions=False)
    quad_glb = _export_optimized_glb(quad_rig["armature"], quad_obj, output_dir / "quad-remeshed-rigged.glb", use_jpeg=True)

    # Export clean static quad GLB too
    quad_obj.hide_viewport = False
    quad_obj.hide_render = False
    export_static_glb([quad_obj], output_dir / "quad-remeshed.glb")

    # Save clean reusable .blend base template (remove Source_HighPoly to keep .blend light)
    bpy.data.objects.remove(src_obj, do_unlink=True)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    blend_path = output_dir / "clay-retopo-base.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    orig_bytes = input_glb.stat().st_size
    quad_bytes = quad_glb.stat().st_size

    report = {
        "source": {
            "path": str(input_glb),
            "bytes": orig_bytes,
            **src_stats,
        },
        "decimated": {
            "glb": str(dec_glb),
            "bytes": dec_bytes,
            "sizeReductionRatio": round(orig_bytes / max(1, dec_bytes), 2),
            **dec_stats,
            "skinningMethod": dec_rig["skinningMethod"],
            "bones": dec_rig["boneCount"],
            "clips": dec_clips,
            "seconds": round(dec_time, 2),
        },
        "quadRemeshed": {
            "glb": str(quad_glb),
            "blendBase": str(blend_path),
            "blendBytes": blend_path.stat().st_size,
            "bytes": quad_bytes,
            "sizeReductionRatio": round(orig_bytes / max(1, quad_bytes), 2),
            "remeshMethod": remesh_method,
            **quad_stats,
            "skinningMethod": quad_rig["skinningMethod"],
            "bones": quad_rig["boneCount"],
            "clips": quad_clips,
            "seconds": round(quad_time, 2),
        },
        "comparisonSheet": str(comparison_sheet),
        "totalSeconds": round(time.time() - t0, 2),
    }
    (output_dir / "comparison-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    raw = argv if argv is not None else sys.argv
    if "--" in raw:
        raw = raw[raw.index("--") + 1 :]
    else:
        raw = raw[1:]

    parser = argparse.ArgumentParser(description="Optimize high-poly AI GLB via Decimate & QuadriFlow+Bake")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--target-tris", type=int, default=12000)
    args = parser.parse_args(raw)

    report = run_optimization(args.input.resolve(), args.output_dir.resolve(), target_tris=args.target_tris)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
