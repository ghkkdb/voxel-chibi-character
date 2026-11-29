"""Material builders for warm matte clay PBR and procedural facial atlases."""

from __future__ import annotations

import math
import re
from typing import Any

from pipeline.compat import set_principled_input


def _srgb_channel_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    """Convert #RRGGBB (or #RGB) sRGB hex string to Blender linear RGBA tuple."""
    clean = hex_color.strip()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", clean):
        clean = "#" + "".join(ch * 2 for ch in clean[1:])
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", clean):
        raise ValueError(f"Expected #RRGGBB color, got: {hex_color}")
    r = _srgb_channel_to_linear(int(clean[1:3], 16) / 255.0)
    g = _srgb_channel_to_linear(int(clean[3:5], 16) / 255.0)
    b = _srgb_channel_to_linear(int(clean[5:7], 16) / 255.0)
    return (r, g, b, float(alpha))


def hex_to_srgb_float(hex_color: str) -> tuple[float, float, float]:
    clean = hex_color.strip()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", clean):
        clean = "#" + "".join(ch * 2 for ch in clean[1:])
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", clean):
        raise ValueError(f"Expected #RRGGBB color, got: {hex_color}")
    return (
        int(clean[1:3], 16) / 255.0,
        int(clean[3:5], 16) / 255.0,
        int(clean[5:7], 16) / 255.0,
    )


def clamp_clay_roughness(roughness: float) -> float:
    return max(0.70, min(0.88, float(roughness)))


def create_clay_material(
    name: str,
    hex_color: str,
    *,
    roughness: float = 0.78,
    subsurface: float = 0.03,
    specular: float = 0.25,
    metallic: float = 0.0,
    clamp_roughness: bool = True,
) -> Any:
    """Create a warm matte vinyl/clay PBR material in Blender."""
    import bpy

    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    set_principled_input(bsdf, "Base Color", hex_to_linear_rgba(hex_color))
    final_rough = clamp_clay_roughness(roughness) if clamp_roughness else max(0.05, min(1.0, float(roughness)))
    set_principled_input(bsdf, "Roughness", final_rough)
    set_principled_input(bsdf, "Metallic", float(metallic))
    set_principled_input(bsdf, "Specular", float(specular))
    set_principled_input(bsdf, "Subsurface", float(subsurface))
    set_principled_input(bsdf, "Subsurface Scale", 0.02)
    return mat


def rasterize_clay_face_rgba(
    width: int = 512,
    height: int = 512,
    *,
    skin_hex: str = "#f5d7c1",
    eye_hex: str = "#2d201a",
    brow_hex: str = "#6a4534",
    blush_hex: str = "#ee9a88",
    mouth_hex: str = "#8a4d41",
) -> list[float]:
    """Generate flat RGBA float array (bottom-to-top for Blender Image.pixels) with bean eyes, brows, blush, smile."""
    sr, sg, sb = hex_to_srgb_float(skin_hex)
    er, eg, eb = hex_to_srgb_float(eye_hex)
    br, bg, bb = hex_to_srgb_float(brow_hex)
    pr, pg, pb = hex_to_srgb_float(blush_hex)
    mr, mg, mb = hex_to_srgb_float(mouth_hex)

    pixels = [0.0] * (width * height * 4)
    for y in range(height):
        v = y / max(1, height - 1)  # 0 bottom, 1 top in Blender Image coordinates
        for x in range(width):
            u = x / max(1, width - 1)
            r, g, b = sr, sg, sb

            # Soft oval blush
            for cx in (0.24, 0.76):
                d2 = ((u - cx) / 0.068) ** 2 + ((v - 0.39) / 0.036) ** 2
                if d2 < 1.0:
                    t = 0.45 * (1.0 - d2)
                    r = r * (1 - t) + pr * t
                    g = g * (1 - t) + pg * t
                    b = b * (1 - t) + pb * t

            # Bean eyes (centered around v=0.50)
            for cx in (0.34, 0.66):
                d2 = ((u - cx) / 0.040) ** 2 + ((v - 0.50) / 0.056) ** 2
                if d2 < 1.0:
                    t = min(1.0, (1.0 - math.sqrt(d2)) * 5.0)
                    r = r * (1 - t) + er * t
                    g = g * (1 - t) + eg * t
                    b = b * (1 - t) + eb * t

                # Small curved eyebrows above eyes
                brow_y = 0.625 - 0.8 * (u - cx) ** 2
                if abs(u - cx) <= 0.048 and abs(v - brow_y) <= 0.011:
                    r, g, b = br, bg, bb

            # Gentle arc smile near v=0.33
            mouth_y = 0.325 + 1.8 * (u - 0.50) ** 2
            if abs(u - 0.50) <= 0.052 and abs(v - mouth_y) <= 0.009:
                r, g, b = mr, mg, mb

            idx = (y * width + x) * 4
            pixels[idx] = r
            pixels[idx + 1] = g
            pixels[idx + 2] = b
            pixels[idx + 3] = 1.0
    return pixels


def create_face_atlas_material(
    name: str = "Mat_Clay_Face",
    *,
    skin_hex: str = "#f5d7c1",
    eye_hex: str = "#2d201a",
    brow_hex: str = "#6a4534",
    blush_hex: str = "#ee9a88",
    mouth_hex: str = "#8a4d41",
    size: int = 256,
) -> Any:
    """Create a matte clay material backed by an embedded procedural face texture."""
    import bpy

    img_name = f"{name}_Texture"
    img = bpy.data.images.get(img_name)
    if img is None:
        img = bpy.data.images.new(img_name, width=size, height=size, alpha=True)
    img.pixels.foreach_set(
        rasterize_clay_face_rgba(
            size,
            size,
            skin_hex=skin_hex,
            eye_hex=eye_hex,
            brow_hex=brow_hex,
            blush_hex=blush_hex,
            mouth_hex=mouth_hex,
        )
    )
    img.pack()

    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    set_principled_input(bsdf, "Roughness", 0.78)
    set_principled_input(bsdf, "Metallic", 0.0)
    set_principled_input(bsdf, "Specular", 0.22)
    set_principled_input(bsdf, "Subsurface", 0.03)
    return mat


def rasterize_clay_hair_textures(
    width: int = 256,
    height: int = 256,
    *,
    base_hex: str = "#282423",
    highlight_hex: str | None = None,
    ridge_count: int = 4,
    ao_strength: float = 0.42,
    highlight_strength: float = 0.38,
    normal_amplitude: float = 0.35,
) -> tuple[list[float], list[float]]:
    """Generate (color_rgba, tangent_normal_rgba) float buffers for strand-UV sculpted clay hair."""
    br, bg, bb = hex_to_srgb_float(base_hex)
    if highlight_hex:
        hr, hg, hb = hex_to_srgb_float(highlight_hex)
    else:
        hr = min(1.0, br * 1.42 + 0.09)
        hg = min(1.0, bg * 1.38 + 0.08)
        hb = min(1.0, bb * 1.34 + 0.07)

    color_pixels = [0.0] * (width * height * 4)
    normal_pixels = [0.0] * (width * height * 4)

    def _hair_height(u: float, v: float) -> float:
        rib_arch = math.sin(math.pi * max(0.0, min(1.0, u)))
        end_fade = math.sin(math.pi * max(0.0, min(1.0, v))) ** 0.45
        comb = 0.5 + 0.5 * math.cos(2.0 * math.pi * ridge_count * (u - 0.5))
        return normal_amplitude * (0.040 * rib_arch + 0.022 * comb * end_fade)

    eps_u = 1.0 / max(16.0, float(width))
    eps_v = 1.0 / max(16.0, float(height))

    for y in range(height):
        v = y / max(1, height - 1)
        end_fade = math.sin(math.pi * v) ** 0.45
        root_tip_ao = 0.88 + 0.12 * math.sin(math.pi * (0.12 + 0.76 * v))
        band_v = math.exp(-(((v - 0.36) / 0.19) ** 2))
        for x in range(width):
            u = x / max(1, width - 1)
            rib_arch = math.sin(math.pi * u)
            valley_ao = 1.0 - ao_strength * (1.0 - (rib_arch ** 0.55))
            comb_wave = math.cos(2.0 * math.pi * ridge_count * (u - 0.5))
            comb_tint = 1.0 + 0.075 * comb_wave * end_fade

            sheen = highlight_strength * band_v * (rib_arch ** 0.8) * (0.55 + 0.45 * comb_wave)
            factor = valley_ao * comb_tint * root_tip_ao
            cr = max(0.0, min(1.0, br * factor * (1.0 - sheen) + hr * sheen))
            cg = max(0.0, min(1.0, bg * factor * (1.0 - sheen) + hg * sheen))
            cb = max(0.0, min(1.0, bb * factor * (1.0 - sheen) + hb * sheen))

            dh_du = (_hair_height(min(1.0, u + eps_u), v) - _hair_height(max(0.0, u - eps_u), v)) / (2.0 * eps_u)
            dh_dv = (_hair_height(u, min(1.0, v + eps_v)) - _hair_height(u, max(0.0, v - eps_v))) / (2.0 * eps_v)
            nx, ny, nz = -dh_du, -dh_dv, 1.0
            n_len = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            nx /= n_len
            ny /= n_len
            nz /= n_len

            idx = (y * width + x) * 4
            color_pixels[idx] = cr
            color_pixels[idx + 1] = cg
            color_pixels[idx + 2] = cb
            color_pixels[idx + 3] = 1.0

            normal_pixels[idx] = 0.5 + 0.5 * nx
            normal_pixels[idx + 1] = 0.5 + 0.5 * ny
            normal_pixels[idx + 2] = 0.5 + 0.5 * nz
            normal_pixels[idx + 3] = 1.0

    return color_pixels, normal_pixels


def create_clay_hair_material(
    name: str,
    base_hex: str,
    highlight_hex: str | None = None,
    *,
    roughness: float = 0.72,
    specular: float = 0.25,
    subsurface: float = 0.01,
    normal_strength: float = 0.34,
    ridge_count: int = 6,
    ao_strength: float = 0.38,
    highlight_strength: float = 0.30,
    size: int = 512,
) -> Any:
    """Create a sculpted matte clay hair PBR material with valley AO, highlight band, and soft comb normals."""
    import bpy

    color_px, normal_px = rasterize_clay_hair_textures(
        width=size,
        height=size,
        base_hex=base_hex,
        highlight_hex=highlight_hex,
        ridge_count=ridge_count,
        ao_strength=ao_strength,
        highlight_strength=highlight_strength,
    )

    c_name = f"{name}_Color"
    c_img = bpy.data.images.get(c_name)
    if c_img is None:
        c_img = bpy.data.images.new(c_name, width=size, height=size, alpha=True)
    c_img.pixels.foreach_set(color_px)
    c_img.pack()

    n_name = f"{name}_Normal"
    n_img = bpy.data.images.get(n_name)
    if n_img is None:
        n_img = bpy.data.images.new(n_name, width=size, height=size, alpha=True)
    n_img.colorspace_settings.name = "Non-Color"
    n_img.pixels.foreach_set(normal_px)
    n_img.pack()

    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    for node in list(nt.nodes):
        if node.type in {"TEX_IMAGE", "NORMAL_MAP"}:
            nt.nodes.remove(node)

    c_tex = nt.nodes.new("ShaderNodeTexImage")
    c_tex.image = c_img
    nt.links.new(c_tex.outputs["Color"], bsdf.inputs["Base Color"])

    n_tex = nt.nodes.new("ShaderNodeTexImage")
    n_tex.image = n_img
    n_map = nt.nodes.new("ShaderNodeNormalMap")
    n_map.inputs["Strength"].default_value = float(normal_strength)
    nt.links.new(n_tex.outputs["Color"], n_map.inputs["Color"])
    nt.links.new(n_map.outputs["Normal"], bsdf.inputs["Normal"])

    set_principled_input(bsdf, "Roughness", clamp_clay_roughness(roughness))
    set_principled_input(bsdf, "Metallic", 0.0)
    set_principled_input(bsdf, "Specular", float(specular))
    set_principled_input(bsdf, "Subsurface", float(subsurface))
    set_principled_input(bsdf, "Subsurface Scale", 0.015)
    return mat
