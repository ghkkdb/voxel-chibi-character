"""Reference clay-chibi character builder: Warm Clay Apron Artisan."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kits.base_humanoid import build_base_humanoid, compute_joint_positions
from kits.garment_kit import (
    build_apron_with_bow,
    build_chunky_boots,
    build_cropped_pants,
    build_rolled_sleeve_shirt,
)
from kits.hair_kit import build_hair_cap, create_hair_clump
from kits.material_kit import create_clay_material


def build_character(spec: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    repo_root = Path(context["repoRoot"])
    baseline_path = repo_root / "styles" / "clay-chibi" / "assets" / "clay-chibi-baseline.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    master_ctx = context.get("baseMaster")
    if master_ctx and isinstance(master_ctx.get("baseline"), dict):
        baseline = {**baseline, **master_ctx["baseline"]}

    pal = {**baseline.get("defaultPalette", {}), **spec.get("palette", {})}
    # Create or recolor master materials cleanly from character palette
    skin_mat = create_clay_material("Mat_Skin", pal["skin"], roughness=0.76, subsurface=0.05)
    hair_mat = create_clay_material("Mat_Hair", pal["hair"], roughness=0.78, subsurface=0.02)
    shirt_mat = create_clay_material("Mat_Shirt", pal["shirt"], roughness=0.82, subsurface=0.02)
    apron_mat = create_clay_material("Mat_Apron", pal["apron"], roughness=0.82, subsurface=0.02)
    pants_mat = create_clay_material("Mat_Pants", pal["pants"], roughness=0.82, subsurface=0.02)
    boot_mat = create_clay_material("Mat_Boot", pal["boot"], roughness=0.74, subsurface=0.01)
    sole_mat = create_clay_material("Mat_Sole", pal["sole"], roughness=0.85, subsurface=0.0)
    eye_mat = create_clay_material("Mat_Eye", pal["eye"], roughness=0.55, subsurface=0.0)
    brow_mat = create_clay_material("Mat_Brow", pal["brow"], roughness=0.78, subsurface=0.0)
    blush_mat = create_clay_material("Mat_Blush", pal["blush"], roughness=0.82, subsurface=0.02)
    mouth_mat = create_clay_material("Mat_Mouth", pal["mouth"], roughness=0.78, subsurface=0.0)

    if master_ctx is not None:
        metrics = compute_joint_positions(baseline)
        H = metrics["height"]
        j = metrics["joints"]
        hrx = metrics["headWidth"] * 0.50
        hry = metrics["headDepth"] * 0.50
        hrz = (H - j["head"]["head"][2]) * 0.44
        hc = (0.0, -0.01 * H, metrics["headCenterZ"])
        meshes = [master_ctx["baseBody"]]
        if master_ctx.get("faceFeatures") is not None:
            meshes.append(master_ctx["faceFeatures"])
    else:
        humanoid = build_base_humanoid(
            baseline,
            skin_mat=skin_mat,
            eye_mat=eye_mat,
            brow_mat=brow_mat,
            blush_mat=blush_mat,
            mouth_mat=mouth_mat,
        )
        metrics = humanoid["metrics"]
        H = metrics["height"]
        hc = humanoid["headCenter"]
        hrx, hry, hrz = humanoid["headRadii"]
        meshes = list(humanoid["parts"].values())

    # Fuller sculpted clay hair cap + parted fluffy bangs + sideburns clearing ears + rear curls
    meshes.append(
        build_hair_cap(
            "Hair_Cap",
            hc,
            (hrx, hry, hrz),
            hair_mat,
            scale_mul=(1.10, 1.10, 1.09),
        )
    )

    bang_defs = [
        ("Hair_Bang_CenterL", [(-0.004 * H, hc[1] - hry * 0.42, hc[2] + hrz * 1.04, 1.18), (-0.075 * H, hc[1] - hry * 0.98, hc[2] + hrz * 0.64, 1.08), (-0.145 * H, hc[1] - hry * 0.88, hc[2] + hrz * 0.26, 0.34)]),
        ("Hair_Bang_CenterR", [(0.008 * H, hc[1] - hry * 0.45, hc[2] + hrz * 1.04, 1.16), (0.082 * H, hc[1] - hry * 0.98, hc[2] + hrz * 0.60, 1.04), (0.140 * H, hc[1] - hry * 0.88, hc[2] + hrz * 0.24, 0.34)]),
        ("Hair_Bang_Sweep", [(-0.015 * H, hc[1] - hry * 0.56, hc[2] + hrz * 1.02, 1.12), (0.025 * H, hc[1] - hry * 1.04, hc[2] + hrz * 0.54, 0.92), (0.052 * H, hc[1] - hry * 0.98, hc[2] + hrz * 0.32, 0.30)]),
        ("Hair_Bang_ForeheadL", [(-0.055 * H, hc[1] - hry * 0.64, hc[2] + hrz * 0.94, 0.96), (-0.125 * H, hc[1] - hry * 0.84, hc[2] + hrz * 0.54, 0.84), (-0.168 * H, hc[1] - hry * 0.58, hc[2] + hrz * 0.20, 0.28)]),
        ("Hair_Ahoge_Top", [(0.005 * H, hc[1] - hry * 0.20, hc[2] + hrz * 1.05, 0.90), (-0.032 * H, hc[1] - hry * 0.36, hc[2] + hrz * 1.24, 0.72), (-0.070 * H, hc[1] - hry * 0.26, hc[2] + hrz * 1.18, 0.20)]),
    ]
    for hname, pts in bang_defs:
        meshes.append(create_hair_clump(hname, pts, hair_mat, bevel_depth=0.040 * H))

    for side, sign in (("L", 1.0), ("R", -1.0)):
        meshes.append(
            create_hair_clump(
                f"Hair_Side_{side}",
                [
                    (sign * hrx * 0.68, hc[1] - hry * 0.08, hc[2] + hrz * 0.90, 1.04),
                    (sign * hrx * 1.06, hc[1] - hry * 0.20, hc[2] + hrz * 0.42, 0.94),
                    (sign * hrx * 1.05, hc[1] - hry * 0.14, hc[2] + hrz * 0.12, 0.30),
                ],
                hair_mat,
                bevel_depth=0.040 * H,
            )
        )
        meshes.append(
            create_hair_clump(
                f"Hair_Back_{side}",
                [
                    (sign * hrx * 0.44, hc[1] + hry * 0.62, hc[2] + hrz * 0.72, 1.18),
                    (sign * hrx * 0.58, hc[1] + hry * 1.02, hc[2] + hrz * 0.10, 1.08),
                    (sign * hrx * 0.42, hc[1] + hry * 0.94, hc[2] - hrz * 0.50, 0.36),
                ],
                hair_mat,
                bevel_depth=0.052 * H,
                weight_group=f"hair_back_{side}",
            )
        )
    meshes.append(
        create_hair_clump(
            "Hair_Back_Center",
            [
                (0.0, hc[1] + hry * 0.68, hc[2] + hrz * 0.72, 1.16),
                (0.010 * H, hc[1] + hry * 1.05, hc[2] + hrz * 0.12, 1.08),
                (-0.008 * H, hc[1] + hry * 0.96, hc[2] - hrz * 0.52, 0.40),
            ],
            hair_mat,
            bevel_depth=0.052 * H,
        )
    )

    # Garments: rolled sleeve shirt, olive pocket apron + rear bow, cropped pants, chunky treaded boots
    meshes.extend(build_rolled_sleeve_shirt(metrics, shirt_mat))
    meshes.extend(build_apron_with_bow(metrics, apron_mat))
    meshes.extend(build_cropped_pants(metrics, pants_mat))
    meshes.extend(build_chunky_boots(metrics, boot_mat, sole_mat))

    waist_z = metrics["joints"]["hips"]["tail"][2]
    secondary_bones = [
        {
            "name": "hair_back_L",
            "parent": "head",
            "head": [hrx * 0.48, hc[1] + hry * 0.72, hc[2] + hrz * 0.25],
            "tail": [hrx * 0.44, hc[1] + hry * 0.90, hc[2] - hrz * 0.45],
            "stiffness": 95,
            "damping": 14,
            "maxAngle": 0.18,
        },
        {
            "name": "hair_back_R",
            "parent": "head",
            "head": [-hrx * 0.48, hc[1] + hry * 0.72, hc[2] + hrz * 0.25],
            "tail": [-hrx * 0.44, hc[1] + hry * 0.90, hc[2] - hrz * 0.45],
            "stiffness": 95,
            "damping": 14,
            "maxAngle": 0.18,
        },
        {
            "name": "bow_L",
            "parent": "hips",
            "head": [0.012 * H, 0.145 * H, waist_z - 0.005 * H],
            "tail": [0.038 * H, 0.165 * H, waist_z - 0.075 * H],
            "stiffness": 70,
            "damping": 10,
            "maxAngle": 0.28,
            "axis": [1, 0, 0],
        },
        {
            "name": "bow_R",
            "parent": "hips",
            "head": [-0.012 * H, 0.145 * H, waist_z - 0.005 * H],
            "tail": [-0.038 * H, 0.165 * H, waist_z - 0.075 * H],
            "stiffness": 70,
            "damping": 10,
            "maxAngle": 0.28,
            "axis": [1, 0, 0],
        },
    ]

    return {
        "meshes": meshes,
        "baseline": baseline,
        "secondaryBones": secondary_bones,
    }
