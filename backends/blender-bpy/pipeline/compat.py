"""Compatibility helpers across Blender 4.2 LTS through 4.5+."""

from __future__ import annotations

from typing import Any

PRINCIPLED_ALIASES: dict[str, tuple[str, ...]] = {
    "Base Color": ("Base Color",),
    "Metallic": ("Metallic",),
    "Roughness": ("Roughness",),
    "Specular": ("Specular IOR Level", "Specular"),
    "Subsurface": ("Subsurface Weight", "Subsurface"),
    "Subsurface Scale": ("Subsurface Scale",),
    "Coat": ("Coat Weight", "Clearcoat"),
    "Emission Color": ("Emission Color", "Emission"),
    "Emission Strength": ("Emission Strength",),
    "Alpha": ("Alpha",),
}


def resolve_eevee_engine(bpy_mod: Any) -> str:
    """Select BLENDER_EEVEE_NEXT (4.2-4.5) or BLENDER_EEVEE (4.x/5.x fallback) safely."""
    try:
        render_cls = bpy_mod.types.RenderSettings
        prop = render_cls.bl_rna.properties.get("engine")
        items = [item.identifier for item in prop.enum_items] if prop else []
    except Exception:
        items = []

    for candidate in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        if candidate in items:
            return candidate
    return "BLENDER_EEVEE_NEXT"


def set_principled_input(bsdf_node: Any, logical_name: str, value: Any) -> bool:
    """Assign a Principled BSDF socket across Blender 4.x naming variations."""
    candidates = PRINCIPLED_ALIASES.get(logical_name, (logical_name,))
    inputs = getattr(bsdf_node, "inputs", {})
    for name in candidates:
        sock = inputs.get(name) if hasattr(inputs, "get") else None
        if sock is None:
            try:
                sock = inputs[name]
            except Exception:
                sock = None
        if sock is not None:
            sock.default_value = value
            return True
    return False


def filter_operator_kwargs(op: Any, kwargs: dict[str, Any]) -> dict[str, Any]:
    """Filter operator kwargs against actual RNA properties to survive minor glTF exporter flag shifts."""
    try:
        rna = op.get_rna_type()
        supported = set(rna.properties.keys())
    except Exception:
        return dict(kwargs)
    return {k: v for k, v in kwargs.items() if k in supported}
