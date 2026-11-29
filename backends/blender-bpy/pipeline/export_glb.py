"""Export static and rigged glTF 2.0 (.glb) assets from Blender with version-safe operator filtering."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .compat import filter_operator_kwargs


def _select_objects(objs: list[Any]) -> None:
    import bpy

    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        if obj is not None:
            obj.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]


def export_static_glb(mesh_objects: list[Any], out_path: str | Path) -> Path:
    import bpy

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    _select_objects(mesh_objects)
    raw_kwargs = {
        "filepath": str(out),
        "export_format": "GLB",
        "use_selection": True,
        "export_yup": True,
        "export_apply": True,
        "export_animations": False,
        "export_skins": False,
        "export_morph": False,
        "export_extras": True,
        "export_image_format": "AUTO",
    }
    kwargs = filter_operator_kwargs(bpy.ops.export_scene.gltf, raw_kwargs)
    bpy.ops.export_scene.gltf(**kwargs)
    return out


def export_rigged_glb(
    armature: Any,
    mesh_objects: list[Any],
    out_path: str | Path,
    *,
    extras: dict[str, Any] | None = None,
) -> Path:
    import bpy

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if extras:
        for k, v in extras.items():
            armature[k] = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v

    _select_objects([armature, *mesh_objects])
    raw_kwargs = {
        "filepath": str(out),
        "export_format": "GLB",
        "use_selection": True,
        "export_yup": True,
        "export_apply": False,
        "export_animations": True,
        "export_nla_strips": True,
        "export_skins": True,
        "export_all_influences": False,
        "export_morph": True,
        "export_morph_normal": True,
        "export_extras": True,
        "export_image_format": "AUTO",
    }
    kwargs = filter_operator_kwargs(bpy.ops.export_scene.gltf, raw_kwargs)
    bpy.ops.export_scene.gltf(**kwargs)
    return out
