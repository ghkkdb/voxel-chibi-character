"""Clean Blender scene bootstrap and character-spec loader."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_spec(spec_path: str | Path) -> dict[str, Any]:
    path = Path(spec_path)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or "id" not in data:
        raise ValueError(f"Invalid character-spec.json: {path}")
    return data


def reset_scene(fps: int = 24, view_transform: str = "AgX") -> None:
    """Reset the active Blender scene to a clean, deterministic state."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = fps * 4

    try:
        scene.view_settings.view_transform = view_transform
    except Exception:
        try:
            scene.view_settings.view_transform = "Standard"
        except Exception:
            pass
    try:
        scene.view_settings.look = "None"
    except Exception:
        pass

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.95, 0.89, 0.81, 1.0)
        bg.inputs[1].default_value = 1.25


def load_base_master(blend_path: str | Path, fps: int = 24) -> dict[str, Any]:
    """Load a pre-rigged sculpted base-master.blend and return core objects + baseline."""
    import bpy

    resolved = Path(blend_path).resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Base master .blend not found: {resolved}")

    bpy.ops.wm.open_mainfile(filepath=str(resolved))
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = int(fps)
    scene.render.fps_base = 1.0
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        pass
    try:
        scene.view_settings.look = "None"
    except Exception:
        pass

    arm_obj = bpy.data.objects.get("Character_Rig")
    base_body = bpy.data.objects.get("Base_Body")
    face_features = bpy.data.objects.get("Face_Features")
    if arm_obj is None or arm_obj.type != "ARMATURE":
        raise RuntimeError(f"Expected ARMATURE 'Character_Rig' in {resolved}")
    if base_body is None or base_body.type != "MESH":
        raise RuntimeError(f"Expected MESH 'Base_Body' in {resolved}")

    for obj in (arm_obj, base_body, face_features):
        if obj is not None:
            obj.hide_viewport = False
            obj.hide_render = False

    raw_baseline = arm_obj.get("clay_baseline")
    baseline = json.loads(raw_baseline) if isinstance(raw_baseline, str) and raw_baseline.strip() else {}
    return {
        "armature": arm_obj,
        "baseBody": base_body,
        "faceFeatures": face_features,
        "baseline": baseline,
    }
