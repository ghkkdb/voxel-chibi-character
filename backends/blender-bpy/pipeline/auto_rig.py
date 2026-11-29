"""Automatic canonical humanoid armature builder, deterministic skinning, and secondary physics declaration."""

from __future__ import annotations

import math
from typing import Any

from kits.base_humanoid import compute_joint_positions

CANONICAL_PARENTS: dict[str, str | None] = {
    "root": None,
    "hips": "root",
    "spine": "hips",
    "chest": "spine",
    "neck": "chest",
    "head": "neck",
    "shoulder.L": "chest",
    "upper_arm.L": "shoulder.L",
    "forearm.L": "upper_arm.L",
    "hand.L": "forearm.L",
    "shoulder.R": "chest",
    "upper_arm.R": "shoulder.R",
    "forearm.R": "upper_arm.R",
    "hand.R": "forearm.R",
    "thigh.L": "hips",
    "shin.L": "thigh.L",
    "foot.L": "shin.L",
    "thigh.R": "hips",
    "shin.R": "thigh.R",
    "foot.R": "shin.R",
}


def build_standard_physics_payload(secondary_bones: list[dict[str, Any]]) -> dict[str, Any]:
    """Build validated StandardPhysics v1 config for character-spec.json & glTF extras."""
    bones_out = []
    for item in secondary_bones:
        stiffness = max(10.0, min(400.0, float(item.get("stiffness", 75.0))))
        damping = max(2.0, min(60.0, float(item.get("damping", 11.0))))
        max_angle = max(0.005, min(0.6, float(item.get("maxAngle", 0.22))))
        entry: dict[str, Any] = {
            "name": str(item["name"]),
            "stiffness": stiffness,
            "damping": damping,
            "maxAngle": max_angle,
        }
        if item.get("axis"):
            ax = item["axis"]
            mag = math.sqrt(sum(v * v for v in ax))
            if mag >= 1e-3:
                entry["axis"] = [round(v / mag, 6) for v in ax]
        bones_out.append(entry)
    return {"version": 1, "bones": bones_out}


def _point_to_segment_distance(p: tuple[float, float, float], a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    ax, ay, az = a
    bx, by, bz = b
    px, py, pz = p
    abx, aby, abz = bx - ax, by - ay, bz - az
    ab2 = abx * abx + aby * aby + abz * abz
    if ab2 < 1e-10:
        return math.sqrt((px - ax) ** 2 + (py - ay) ** 2 + (pz - az) ** 2)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby + (pz - az) * abz) / ab2))
    qx, qy, qz = ax + t * abx, ay + t * aby, az + t * abz
    return math.sqrt((px - qx) ** 2 + (py - qy) ** 2 + (pz - qz) ** 2)


def _infer_allowed_bones(obj_name: str) -> list[str]:
    low = obj_name.lower()
    if low in ("head", "nose", "face_features", "hair_cap") or low.startswith(("ear_", "hat_", "clip_")):
        return ["head"]
    if low == "neck":
        return ["neck", "head", "chest"]
    if low == "shirt_collar":
        return ["chest", "neck"]
    if low in ("torso_base", "shirt_torso", "apron_panel", "apron_pocket", "apron_belt"):
        return ["hips", "spine", "chest"]
    if low.startswith("apron_strap_"):
        side = "L" if obj_name.endswith("_L") else "R"
        return ["hips", "spine", "chest", f"shoulder.{side}"]
    if low == "apron_bow_knot":
        return ["hips", "spine"]
    if low.startswith(("apron_bow_loop_", "apron_bow_tail_")):
        side = "L" if obj_name.endswith("_L") else "R"
        return ["hips", f"bow_{side}"]
    if low.startswith("sleeve_cuff_") or low.startswith("sleeve_"):
        side = "L" if obj_name.endswith("_L") else "R"
        return [f"shoulder.{side}", f"upper_arm.{side}", f"forearm.{side}"]
    if low.startswith("arm_"):
        side = "L" if obj_name.endswith("_L") else "R"
        return [f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"]
    if low.startswith("hand_"):
        side = "L" if obj_name.endswith("_L") else "R"
        return [f"hand.{side}"]
    if low == "pants_pelvis":
        return ["hips", "thigh.L", "thigh.R"]
    if low.startswith(("leg_", "pants_leg_")):
        side = "L" if obj_name.endswith("_L") else "R"
        return ["hips", f"thigh.{side}", f"shin.{side}"]
    if low.startswith("boot_"):
        side = "L" if obj_name.endswith("_L") else "R"
        return [f"foot.{side}"]
    if low.startswith("hair_back_"):
        side = "L" if obj_name.endswith("_L") else "R"
        return ["head", f"hair_back_{side}"]
    if low.startswith("hair_side_"):
        side = "L" if obj_name.endswith("_L") else "R"
        return ["head", f"hair_side_{side}"]
    if low.startswith("hair_"):
        return ["head"]
    return ["hips", "spine", "chest", "head"]


def auto_rig_character(
    mesh_objects: list[Any],
    baseline: dict[str, Any] | None = None,
    secondary_bones: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Create canonical Armature, add optional dynamic bones, and assign deterministic normalized weights."""
    import bpy
    from mathutils import Vector

    info = compute_joint_positions(baseline)
    joints = info["joints"]
    secondary = list(secondary_bones or [])

    arm_data = bpy.data.armatures.new("Character_Armature")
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

    all_segments: dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]] = {
        k: (tuple(v["head"]), tuple(v["tail"])) for k, v in joints.items()
    }

    for sec in secondary:
        sname = sec["name"]
        parent_name = sec.get("parent", "head")
        eb = arm_data.edit_bones.new(sname)
        eb.head = Vector(sec["head"])
        eb.tail = Vector(sec["tail"])
        eb.roll = 0.0
        eb.use_connect = False
        eb.parent = edit_bones.get(parent_name, edit_bones["head"])
        edit_bones[sname] = eb
        all_segments[sname] = (tuple(sec["head"]), tuple(sec["tail"]))

    bpy.ops.object.mode_set(mode="OBJECT")

    sharpness = max(16.0, 28.0 / max(0.3, info["height"]))
    max_weight_error = 0.0
    total_vertices = 0

    for obj in mesh_objects:
        if obj.type != "MESH":
            continue
        # Evaluate modifiers on preview/deform meshes except keep Shape Keys intact!
        if not obj.data.shape_keys and len(obj.modifiers) > 0:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            for mod in list(obj.modifiers):
                try:
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                except Exception:
                    pass
            obj.select_set(False)

        obj.parent = arm_obj
        arm_mod = obj.modifiers.new(name="Armature", type="ARMATURE")
        arm_mod.object = arm_obj

        explicit_bone = obj.get("rig_bone")
        allowed = [explicit_bone] if explicit_bone and explicit_bone in all_segments else _infer_allowed_bones(obj.name)
        allowed = [b for b in allowed if b in all_segments] or ["hips"]

        # Preserve pre-authored tip weight groups (e.g. from hair_kit)
        pre_groups: dict[str, dict[int, float]] = {}
        for vg in obj.vertex_groups:
            if vg.name in all_segments:
                pre_groups[vg.name] = {}
                for v in obj.data.vertices:
                    for g in v.groups:
                        if g.group == vg.index:
                            pre_groups[vg.name][v.index] = g.weight
        obj.vertex_groups.clear()

        vgroups = {b: obj.vertex_groups.new(name=b) for b in allowed}
        # If object has pre-authored secondary group, blend smoothly with parent bone
        sec_override = next((b for b in allowed if b in pre_groups), None)

        for v in obj.data.vertices:
            total_vertices += 1
            if len(allowed) == 1:
                vgroups[allowed[0]].add([v.index], 1.0, "REPLACE")
                continue

            if sec_override is not None:
                tip_w = max(0.0, min(1.0, pre_groups[sec_override].get(v.index, 0.0)))
                root_bone = next((b for b in allowed if b != sec_override), allowed[0])
                vgroups[root_bone].add([v.index], 1.0 - tip_w, "REPLACE")
                if tip_w > 1e-5:
                    vgroups[sec_override].add([v.index], tip_w, "REPLACE")
                continue

            co = (v.co.x, v.co.y, v.co.z)
            # Transform local vertex coordinates into armature/world frame
            wco = obj.matrix_world @ v.co
            p = (wco.x, wco.y, wco.z)
            raw_weights: list[tuple[str, float]] = []
            for b in allowed:
                seg_a, seg_b = all_segments[b]
                dist = _point_to_segment_distance(p, seg_a, seg_b)
                raw_weights.append((b, math.exp(-sharpness * dist)))
            raw_weights.sort(key=lambda item: item[1], reverse=True)
            top4 = raw_weights[:4]
            total_w = sum(w for _, w in top4)
            if total_w <= 1e-12:
                vgroups[allowed[0]].add([v.index], 1.0, "REPLACE")
            else:
                norm_sum = 0.0
                for b, w in top4:
                    nw = w / total_w
                    norm_sum += nw
                    vgroups[b].add([v.index], nw, "REPLACE")
                max_weight_error = max(max_weight_error, abs(norm_sum - 1.0))

    standard_physics = build_standard_physics_payload(secondary)
    return {
        "armature": arm_obj,
        "bones": list(arm_data.bones.keys()),
        "boneCount": len(arm_data.bones),
        "vertices": total_vertices,
        "maxWeightError": max_weight_error,
        "standardPhysics": standard_physics,
        "hipToKnee": info["hipToKnee"],
    }


DEFORMABLE_GARMENT_PREFIXES = (
    "Shirt_",
    "Sleeve_",
    "Apron_Panel",
    "Apron_Strap_",
    "Apron_Belt",
    "Pants_",
    "Garment_Tee",
    "Garment_Collar",
    "Garment_Cuff",
    "Garment_Shorts",
    "Garment_Sock",
)

GARMENT_ALLOWED_BONES: dict[str, set[str]] = {
    "Garment_Tee": {
        "hips",
        "spine",
        "chest",
        "neck",
        "shoulder.L",
        "upper_arm.L",
        "shoulder.R",
        "upper_arm.R",
    },
    "Garment_Collar": {"spine", "chest", "neck", "shoulder.L", "shoulder.R"},
    "Garment_Cuff_L": {"shoulder.L", "upper_arm.L"},
    "Garment_Cuff_R": {"shoulder.R", "upper_arm.R"},
    "Garment_Shorts": {"hips", "spine", "thigh.L", "thigh.R"},
    "Garment_Sock_L": {"shin.L", "foot.L"},
    "Garment_Cuff_Sock_L": {"shin.L"},
    "Garment_Sock_R": {"shin.R", "foot.R"},
    "Garment_Cuff_Sock_R": {"shin.R"},
    "Shirt_Strap_L": {"spine", "chest", "neck", "shoulder.L", "upper_arm.L"},
    "Shirt_Strap_R": {"spine", "chest", "neck", "shoulder.R", "upper_arm.R"},
}


def attach_garments_to_master_rig(
    arm_obj: Any,
    base_body: Any,
    extra_meshes: list[Any],
    *,
    face_features: Any = None,
    baseline: dict[str, Any] | None = None,
    secondary_bones: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Attach clothing/hair/accessory meshes onto pre-rigged Character_Rig via DATA_TRANSFER + rigid binding."""
    import bpy
    from mathutils import Vector

    from kits.base_humanoid import compute_joint_positions

    info = compute_joint_positions(baseline)
    arm_data = arm_obj.data
    arm_obj.hide_viewport = False
    arm_obj.hide_render = False

    secondary = [dict(sb) for sb in (secondary_bones or []) if isinstance(sb, dict) and sb.get("name")]

    # Add any secondary physics bones onto the master armature
    if secondary:
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.mode_set(mode="EDIT")
        edit_bones = arm_data.edit_bones
        for sb in secondary:
            bname = sb["name"]
            if bname in edit_bones:
                continue
            eb = edit_bones.new(bname)
            eb.head = Vector(sb["head"])
            eb.tail = Vector(sb["tail"])
            eb.roll = 0.0
            eb.use_connect = False
            parent_name = sb.get("parent")
            if parent_name and parent_name in edit_bones:
                eb.parent = edit_bones[parent_name]
        bpy.ops.object.mode_set(mode="OBJECT")

    bone_segments = {
        b.name: (tuple(arm_obj.matrix_world @ b.head_local), tuple(arm_obj.matrix_world @ b.tail_local))
        for b in arm_data.bones
    }
    all_bone_names = list(arm_data.bones.keys())
    sharpness = 26.0 / max(0.25, info["height"])

    base_body.hide_viewport = False
    base_body.hide_render = False
    if len(base_body.vertex_groups) > 0:
        bpy.ops.object.select_all(action="DESELECT")
        base_body.select_set(True)
        bpy.context.view_layer.objects.active = base_body
        bpy.ops.object.vertex_group_limit_total(limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    sec_hair_names = [sb["name"] for sb in secondary if "hair" in sb["name"].lower() and sb["name"] in bone_segments]
    sec_apron_names = [
        sb["name"]
        for sb in secondary
        if any(tok in sb["name"].lower() for tok in ("apron", "bow")) and sb["name"] in bone_segments
    ]

    # Process Garment_Tee before cuffs so Garment_Cuff_L/R can transfer masked sleeve weights from it directly
    ordered_meshes = sorted(
        extra_meshes,
        key=lambda o: 0 if (o is not None and getattr(o, "name", "") == "Garment_Tee") else 1,
    )
    tee_obj = next((o for o in ordered_meshes if o is not None and getattr(o, "name", "") == "Garment_Tee"), None)

    for obj in ordered_meshes:
        if obj is None or obj.type != "MESH" or obj in (base_body, face_features):
            continue
        obj.hide_viewport = False
        obj.hide_render = False

        # Apply generative geometry modifiers before binding (skip if Shape Keys present)
        has_shape_keys = bool(obj.data and obj.data.shape_keys and len(obj.data.shape_keys.key_blocks) > 0)
        if not has_shape_keys:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            for mod in list(obj.modifiers):
                if mod.type in {"SOLIDIFY", "SUBSURF"}:
                    bpy.ops.object.modifier_apply(modifier=mod.name)

        # Strip existing armature modifiers & vertex groups before rebinding cleanly
        for mod in list(obj.modifiers):
            if mod.type == "ARMATURE":
                obj.modifiers.remove(mod)
        obj.vertex_groups.clear()

        arm_mod = obj.modifiers.new(name="Armature", type="ARMATURE")
        arm_mod.object = arm_obj
        obj.parent = arm_obj

        name = obj.name
        if name.startswith(DEFORMABLE_GARMENT_PREFIXES):
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            transfer_src = tee_obj if (name in ("Garment_Cuff_L", "Garment_Cuff_R") and tee_obj is not None) else base_body
            dt = obj.modifiers.new(name="WeightTransfer", type="DATA_TRANSFER")
            dt.object = transfer_src
            dt.use_vert_data = True
            dt.data_types_verts = {"VGROUP_WEIGHTS"}
            dt.vert_mapping = "POLYINTERP_NEAREST"
            bpy.ops.object.datalayout_transfer(modifier=dt.name)
            bpy.ops.object.modifier_apply(modifier=dt.name)

            allowed = GARMENT_ALLOWED_BONES.get(name)
            if allowed is not None:
                for vg in list(obj.vertex_groups):
                    if vg.name not in allowed:
                        obj.vertex_groups.remove(vg)

            if name == "Garment_Shorts" or name.startswith("Pants_"):
                vg_map = {vg.name: vg for vg in obj.vertex_groups}
                idx_to_vg = {vg.index: vg for vg in obj.vertex_groups}
                wmat = obj.matrix_world
                for v in obj.data.vertices:
                    wp = wmat @ v.co
                    if abs(wp.x) <= 0.008:
                        continue
                    side = "L" if wp.x > 0.0 else "R"
                    opp = "R" if side == "L" else "L"
                    opp_names = (f"thigh.{opp}", f"shin.{opp}", f"foot.{opp}")
                    removed_w = 0.0
                    present_opp = []
                    for g in v.groups:
                        vg_hit = idx_to_vg.get(g.group)
                        if vg_hit is not None and vg_hit.name in opp_names:
                            removed_w += g.weight
                            present_opp.append(vg_hit)
                    if removed_w > 0.0 or present_opp:
                        for vg_hit in present_opp:
                            vg_hit.remove([v.index])
                        if removed_w > 1e-6:
                            dest_name = "hips" if wp.z > 0.245 else f"thigh.{side}"
                            if dest_name not in bone_segments:
                                dest_name = "hips" if "hips" in bone_segments else all_bone_names[0]
                            dest_vg = vg_map.get(dest_name) or obj.vertex_groups.new(name=dest_name)
                            vg_map[dest_name] = dest_vg
                            idx_to_vg[dest_vg.index] = dest_vg
                            dest_vg.add([v.index], removed_w, "ADD")
                obj.data.update()

            # Fallback guard for any vertex left unweighted after DATA_TRANSFER or bone masking
            zero_verts = [
                v
                for v in obj.data.vertices
                if not v.groups or sum(g.weight for g in v.groups) < 1e-6
            ]
            if zero_verts:
                candidates = (
                    [b for b in all_bone_names if b in allowed and b in bone_segments]
                    if allowed is not None
                    else (_infer_allowed_bones(name, all_bone_names) or ["chest", "spine"])
                )
                vgroups = {
                    b: obj.vertex_groups.get(b) or obj.vertex_groups.new(name=b)
                    for b in candidates
                    if b in bone_segments
                }
                if vgroups:
                    wmat = obj.matrix_world
                    for v in zero_verts:
                        wp = wmat @ v.co
                        p = (wp.x, wp.y, wp.z)
                        scored = sorted(
                            ((b, math.exp(-sharpness * _point_to_segment_distance(p, *bone_segments[b]))) for b in vgroups),
                            key=lambda kv: kv[1],
                            reverse=True,
                        )[:4]
                        tot = sum(w for _, w in scored) or 1.0
                        for b, w in scored:
                            vgroups[b].add([v.index], w / tot, "REPLACE")
        elif name.startswith(("Boot_", "Garment_Shoe_")):
            target_bone = "foot.L" if ".L" in name or name.endswith("_L") else ("foot.R" if ".R" in name or name.endswith("_R") else "foot.L")
            if target_bone not in bone_segments:
                target_bone = "hips"
            vg = obj.vertex_groups.new(name=target_bone)
            idx_list = [v.index for v in obj.data.vertices]
            if idx_list:
                vg.add(idx_list, 1.0, "REPLACE")
        elif name.startswith("Hair_"):
            if name == "Hair_Sculpt" and sec_hair_names and "head" in bone_segments:
                vgroups = {
                    b: obj.vertex_groups.new(name=b)
                    for b in ("head", *sec_hair_names)
                    if b in bone_segments
                }
                wmat = obj.matrix_world
                H_val = float(info["height"])
                left_sec = next((b for b in sec_hair_names if b.endswith("_L") or b.endswith(".L")), None)
                right_sec = next((b for b in sec_hair_names if b.endswith("_R") or b.endswith(".R")), None)
                for v in obj.data.vertices:
                    wp = wmat @ v.co
                    if wp.y > 0.085 * H_val and wp.z < 0.740 * H_val:
                        y_t = min(1.0, max(0.0, (wp.y - 0.085 * H_val) / (0.065 * H_val)))
                        z_t = min(1.0, max(0.0, (0.740 * H_val - wp.z) / (0.095 * H_val)))
                        sway_w = 0.35 * y_t * z_t
                        sec_b = left_sec if wp.x >= 0.0 else right_sec
                        if sec_b and sec_b in vgroups and sway_w > 1e-4:
                            vgroups["head"].add([v.index], 1.0 - sway_w, "REPLACE")
                            vgroups[sec_b].add([v.index], sway_w, "REPLACE")
                        else:
                            vgroups["head"].add([v.index], 1.0, "REPLACE")
                    else:
                        vgroups["head"].add([v.index], 1.0, "REPLACE")
            else:
                matched_hair = [b for b in sec_hair_names if b.lower() == name.lower() or name.lower().startswith(b.lower())]
                if not matched_hair and (name.endswith("_L") or name.endswith(".L")):
                    matched_hair = [b for b in sec_hair_names if "back" in name.lower() and (b.endswith("_L") or b.endswith(".L"))]
                elif not matched_hair and (name.endswith("_R") or name.endswith(".R")):
                    matched_hair = [b for b in sec_hair_names if "back" in name.lower() and (b.endswith("_R") or b.endswith(".R"))]

                if matched_hair:
                    candidates = ["head", *matched_hair]
                    vgroups = {b: obj.vertex_groups.new(name=b) for b in candidates if b in bone_segments}
                    wmat = obj.matrix_world
                    for v in obj.data.vertices:
                        wp = wmat @ v.co
                        p = (wp.x, wp.y, wp.z)
                        scored = sorted(
                            ((b, math.exp(-sharpness * _point_to_segment_distance(p, *bone_segments[b]))) for b in vgroups),
                            key=lambda kv: kv[1],
                            reverse=True,
                        )[:4]
                        tot = sum(w for _, w in scored) or 1.0
                        for b, w in scored:
                            vgroups[b].add([v.index], w / tot, "REPLACE")
                else:
                    vg = obj.vertex_groups.new(name="head")
                    idx_list = [v.index for v in obj.data.vertices]
                    if idx_list:
                        vg.add(idx_list, 1.0, "REPLACE")
        elif name.startswith("Apron_Bow_"):
            if name == "Apron_Bow_Knot":
                vg = obj.vertex_groups.new(name="hips")
                idx_list = [v.index for v in obj.data.vertices]
                if idx_list:
                    vg.add(idx_list, 1.0, "REPLACE")
            else:
                if name.endswith("_L") or name.endswith(".L"):
                    side_apron = [b for b in sec_apron_names if b.endswith("_L") or b.endswith(".L")]
                elif name.endswith("_R") or name.endswith(".R"):
                    side_apron = [b for b in sec_apron_names if b.endswith("_R") or b.endswith(".R")]
                else:
                    side_apron = list(sec_apron_names)
                if side_apron:
                    candidates = ["hips", *side_apron]
                    vgroups = {b: obj.vertex_groups.new(name=b) for b in candidates if b in bone_segments}
                    wmat = obj.matrix_world
                    for v in obj.data.vertices:
                        wp = wmat @ v.co
                        p = (wp.x, wp.y, wp.z)
                        scored = sorted(
                            ((b, math.exp(-sharpness * _point_to_segment_distance(p, *bone_segments[b]))) for b in vgroups),
                            key=lambda kv: kv[1],
                            reverse=True,
                        )[:4]
                        tot = sum(w for _, w in scored) or 1.0
                        for b, w in scored:
                            vgroups[b].add([v.index], w / tot, "REPLACE")
                else:
                    vg = obj.vertex_groups.new(name="hips")
                    idx_list = [v.index for v in obj.data.vertices]
                    if idx_list:
                        vg.add(idx_list, 1.0, "REPLACE")
        elif name == "Apron_Pocket":
            vg = obj.vertex_groups.new(name="hips" if "hips" in bone_segments else all_bone_names[0])
            idx_list = [v.index for v in obj.data.vertices]
            if idx_list:
                vg.add(idx_list, 1.0, "REPLACE")
        else:
            candidates = [b for b in _infer_allowed_bones(name, all_bone_names) if b in bone_segments]
            if not candidates:
                candidates = [b for b in all_bone_names if b in bone_segments]
            vgroups = {b: obj.vertex_groups.new(name=b) for b in candidates}
            wmat = obj.matrix_world
            for v in obj.data.vertices:
                wp = wmat @ v.co
                p = (wp.x, wp.y, wp.z)
                scored = sorted(
                    ((b, math.exp(-sharpness * _point_to_segment_distance(p, *bone_segments[b]))) for b in candidates),
                    key=lambda kv: kv[1],
                    reverse=True,
                )[:4]
                tot = sum(w for _, w in scored) or 1.0
                for b, w in scored:
                    vgroups[b].add([v.index], w / tot, "REPLACE")

        if len(obj.vertex_groups) > 0:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.vertex_group_limit_total(limit=4)
            bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    # Audit vertices & maxWeightError across baseBody + faceFeatures + extra_meshes
    unique_meshes: list[Any] = []
    seen_ids: set[int] = set()
    for m in [base_body, face_features, *extra_meshes]:
        if m is not None and m.type == "MESH" and id(m) not in seen_ids:
            seen_ids.add(id(m))
            unique_meshes.append(m)

    total_vertices = 0
    max_weight_error = 0.0
    for m in unique_meshes:
        for v in m.data.vertices:
            total_vertices += 1
            s = sum(g.weight for g in v.groups)
            err = abs(1.0 - s)
            if err > max_weight_error:
                max_weight_error = err

    return {
        "armature": arm_obj,
        "bones": list(arm_data.bones.keys()),
        "boneCount": len(arm_data.bones),
        "vertices": total_vertices,
        "maxWeightError": max_weight_error,
        "standardPhysics": build_standard_physics_payload(secondary),
        "hipToKnee": info["hipToKnee"],
    }
