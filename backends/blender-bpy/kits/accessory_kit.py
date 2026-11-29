"""Reusable clay accessory builders with anchor metadata and dynamic chain declarations."""

from __future__ import annotations

from typing import Any

from .base_humanoid import _create_bmesh_capsule


def create_button(
    name: str,
    position: tuple[float, float, float],
    radius: float,
    material: Any,
) -> Any:
    import bpy
    import bmesh
    from mathutils import Vector

    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
    px, py, pz = position
    for v in bm.verts:
        v.co = Vector((px + v.co.x * radius, py + v.co.y * radius * 0.45, pz + v.co.z * radius))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    if material is not None:
        obj.data.materials.append(material)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def create_strap_segment(
    name: str,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    radius: float,
    material: Any,
) -> Any:
    return _create_bmesh_capsule(name, p0, p1, radius, radius, material, segments=8, rings=4)
