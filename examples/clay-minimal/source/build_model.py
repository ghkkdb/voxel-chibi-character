"""Minimal high-craft clay-chibi showcase dressed directly onto the Hunyuan 3D mannequin master."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from kits.base_humanoid import compute_joint_positions
from kits.material_kit import create_clay_material
from kits.shell_garment_kit import (
    build_unified_sculpted_hair,
    extract_body_shell,
    extract_boundary_trim,
)


def build_character(spec: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    repo_root = Path(context["repoRoot"])
    baseline_path = repo_root / "styles" / "clay-chibi" / "assets" / "clay-chibi-baseline.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))

    master_ctx = context.get("baseMaster")
    if master_ctx is None:
        raise RuntimeError("clay-minimal requires baseMaster (styles/clay-chibi/assets/base-master.blend)")
    if isinstance(master_ctx.get("baseline"), dict):
        baseline = {**baseline, **master_ctx["baseline"]}

    base_body = master_ctx["baseBody"]
    face_features = master_ctx.get("faceFeatures")
    metrics = compute_joint_positions(baseline)
    H = metrics["height"]

    pal = {**baseline.get("defaultPalette", {}), **spec.get("palette", {})}
    # Recolor master skin/face materials cleanly (keep subtle SSS within clay-matte range without EEVEE noise)
    create_clay_material("Mat_Skin", pal.get("skin", "#f1d4bd"), roughness=0.78, subsurface=0.02, specular=0.22)
    create_clay_material("Mat_Eye", pal.get("eye", "#2b1e18"), roughness=0.30, subsurface=0.0, specular=0.35, clamp_roughness=False)
    create_clay_material("Mat_Brow", pal.get("brow", "#5d3b2b"), roughness=0.78, subsurface=0.0)
    create_clay_material("Mat_Blush", pal.get("blush", "#ec9a88"), roughness=0.85, subsurface=0.01)
    create_clay_material("Mat_Mouth", pal.get("mouth", "#8b5044"), roughness=0.78, subsurface=0.0)

    # Create refined matte clay outfit & hair materials
    hair_mat = create_clay_material("Mat_Hair", pal.get("hair", "#7c4c34"), roughness=0.78, subsurface=0.01, specular=0.22)
    tee_mat = create_clay_material("Mat_Tee", pal.get("tee", "#f4ede1"), roughness=0.82, subsurface=0.01, specular=0.20)
    collar_mat = create_clay_material("Mat_Collar", pal.get("collar", "#e5dac8"), roughness=0.84, subsurface=0.0, specular=0.18)
    shorts_mat = create_clay_material("Mat_Shorts", pal.get("shorts", "#6b8478"), roughness=0.83, subsurface=0.0, specular=0.20)
    sock_mat = create_clay_material("Mat_Sock", pal.get("sock", "#f6f2ea"), roughness=0.84, subsurface=0.0, specular=0.18)
    shoe_mat = create_clay_material("Mat_Shoe", pal.get("shoe", "#b96b47"), roughness=0.74, subsurface=0.0, specular=0.24)
    sole_mat = create_clay_material("Mat_Sole", pal.get("sole", "#ece5d8"), roughness=0.84, subsurface=0.0, specular=0.18)

    meshes: list[Any] = [base_body]
    if face_features is not None:
        meshes.append(face_features)

    # ------------------------------------------------------------------
    # 1. Unified Voxel-Smoothed Clay Hair Sculpture (zero glued tubes!)
    # ------------------------------------------------------------------
    meshes.append(build_unified_sculpted_hair(base_body, "Hair_Sculpt", hair_mat, H, target_tris=2400))

    # ------------------------------------------------------------------
    # 2. Minimal Crewneck T-Shirt + Smooth Ribbed Collar & Cuffs
    # ------------------------------------------------------------------
    def select_tee(c: Any) -> bool:
        u, v, w = c.x / H, c.y / H, c.z / H
        if w < 0.305 or abs(u) > 0.184 or w > 0.585:
            return False
        neck_r = math.sqrt((u / 0.088) ** 2 + ((v - 0.015) / 0.075) ** 2)
        front_dip = 0.032 * max(0.0, -(v - 0.015) / 0.075)
        if neck_r < 1.15 and w > (0.562 - front_dip):
            return False
        return True

    def flare_tee(co: Any) -> tuple[float, float, float]:
        w = co.z / H
        if w < 0.398:
            t = max(0.0, min(1.0, (0.398 - w) / 0.078))
            r_xy = math.hypot(co.x, co.y)
            if r_xy > 1e-4:
                push = t * 0.0095 * H
                return (co.x + (co.x / r_xy) * push, co.y + (co.y / r_xy) * push, co.z)
        return (co.x, co.y, co.z)

    tee_obj = extract_body_shell(
        base_body,
        "Garment_Tee",
        select_tee,
        tee_mat,
        offset=0.0095 * H,
        hem_tuck=0.0075 * H,
        smooth_iters=7,
        boundary_smooth_iters=14,
        flare_fn=flare_tee,
        bisect_bottom_z=0.322 * H,
    )
    meshes.append(tee_obj)

    meshes.append(
        extract_boundary_trim(
            tee_obj,
            "Garment_Collar",
            lambda mid: mid.z > 0.500 * H and abs(mid.x) < 0.110 * H,
            collar_mat,
            radius=0.0070 * H,
            loop_points=20,
            radial_gain=1.012,
        )
    )
    meshes.append(
        extract_boundary_trim(
            tee_obj,
            "Garment_Cuff_L",
            lambda mid: mid.x > 0.145 * H and mid.z > 0.380 * H,
            collar_mat,
            radius=0.0056 * H,
            loop_points=16,
            radial_gain=1.012,
        )
    )
    meshes.append(
        extract_boundary_trim(
            tee_obj,
            "Garment_Cuff_R",
            lambda mid: mid.x < -0.145 * H and mid.z > 0.380 * H,
            collar_mat,
            radius=0.0056 * H,
            loop_points=16,
            radial_gain=1.012,
        )
    )

    # ------------------------------------------------------------------
    # 3. Cozy Mid-Thigh Shorts (tucked smoothly under Tee waistband)
    # ------------------------------------------------------------------
    def select_shorts(c: Any) -> bool:
        u, _v, w = c.x / H, c.y / H, c.z / H
        return 0.154 <= w <= 0.352 and abs(u) <= 0.168

    def shorts_offset(co: Any) -> float:
        w = co.z / H
        if w > 0.295:
            t = max(0.0, min(1.0, (w - 0.295) / 0.045))
            return (0.0080 - 0.0060 * t) * H
        return 0.0080 * H

    def flare_shorts(co: Any) -> tuple[float, float, float]:
        w = co.z / H
        if w < 0.218 and abs(co.x) > 0.012 * H:
            t = max(0.0, min(1.0, (0.218 - w) / 0.048))
            leg_cx = math.copysign(0.071 * H, co.x)
            dx = co.x - leg_cx
            dy = co.y
            r = math.hypot(dx, dy)
            if r > 1e-4:
                push = t * 0.0045 * H
                return (co.x + (dx / r) * push, co.y + (dy / r) * push, co.z)
        return (co.x, co.y, co.z)

    meshes.append(
        extract_body_shell(
            base_body,
            "Garment_Shorts",
            select_shorts,
            shorts_mat,
            offset=shorts_offset,
            hem_tuck=0.0070 * H,
            smooth_iters=4,
            boundary_smooth_iters=14,
            flare_fn=flare_shorts,
            bisect_bottom_z=0.170 * H,
        )
    )

    # ------------------------------------------------------------------
    # 4. Ankle Socks + Smooth Rolled Cuffs & Crisp Two-Tone Slip-On Sneakers
    # ------------------------------------------------------------------
    for side, sign in (("L", 1.0), ("R", -1.0)):
        sock_obj = extract_body_shell(
            base_body,
            f"Garment_Sock_{side}",
            lambda c, s=sign: 0.036 <= (c.z / H) <= 0.098 and (c.x * s) > 0.005 * H,
            sock_mat,
            offset=0.0050 * H,
            hem_tuck=0.0040 * H,
            smooth_iters=3,
            boundary_smooth_iters=12,
        )
        meshes.append(sock_obj)
        meshes.append(
            extract_boundary_trim(
                sock_obj,
                f"Garment_Cuff_Sock_{side}",
                lambda mid: mid.z > 0.078 * H,
                sock_mat,
                radius=0.0050 * H,
                loop_points=14,
                radial_gain=1.015,
            )
        )

        shoe_obj = extract_body_shell(
            base_body,
            f"Garment_Shoe_{side}",
            lambda c, s=sign: (c.x * s) > 0.005 * H and (c.z / H) <= 0.048,
            shoe_mat,
            offset=0.0095 * H,
            hem_tuck=0.0065 * H,
            smooth_iters=4,
            boundary_smooth_iters=14,
            flatten_bottom_z=0.0,
            clean_cut_z=0.0185 * H,
            secondary_material=sole_mat,
            secondary_face_fn=lambda c: c.z <= 0.0185 * H,
        )
        meshes.append(shoe_obj)
        meshes.append(
            extract_boundary_trim(
                shoe_obj,
                f"Garment_Shoe_Collar_{side}",
                lambda mid: mid.z > 0.032 * H,
                shoe_mat,
                radius=0.0042 * H,
                loop_points=16,
                radial_gain=1.015,
            )
        )

    secondary_bones = [
        {
            "name": "hair_back_L",
            "parent": "head",
            "head": [0.065 * H, 0.145 * H, 0.790 * H],
            "tail": [0.065 * H, 0.165 * H, 0.625 * H],
            "stiffness": 95.0,
            "damping": 14.0,
            "maxAngle": 0.18,
        },
        {
            "name": "hair_back_R",
            "parent": "head",
            "head": [-0.065 * H, 0.145 * H, 0.790 * H],
            "tail": [-0.065 * H, 0.165 * H, 0.625 * H],
            "stiffness": 95.0,
            "damping": 14.0,
            "maxAngle": 0.18,
        },
    ]

    return {
        "meshes": meshes,
        "baseline": baseline,
        "secondaryBones": secondary_bones,
    }
