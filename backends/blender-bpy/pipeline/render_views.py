"""Automated studio turnaround (8-view) & local closeup renderer + pure-stdlib PNG contact sheet stitcher."""

from __future__ import annotations

import math
from pathlib import Path
import struct
from typing import Any
import zlib

from .compat import resolve_eevee_engine


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def decode_png_rgba(png_bytes: bytes) -> tuple[int, int, bytearray]:
    """Decode standard 8-bit RGB/RGBA non-interlaced PNG using Python stdlib only."""
    if png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG signature")
    pos = 8
    width = height = bit_depth = color_type = 0
    idat_chunks: list[bytes] = []
    while pos + 8 <= len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        data = png_bytes[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, comp, flt, interlace = struct.unpack(">IIBBBBB", data)
            if bit_depth != 8 or color_type not in (2, 6) or interlace != 0:
                raise ValueError(f"Unsupported PNG format: depth={bit_depth}, type={color_type}, interlace={interlace}")
        elif ctype == b"IDAT":
            idat_chunks.append(data)
        elif ctype == b"IEND":
            break

    bpp = 4 if color_type == 6 else 3
    stride = width * bpp
    raw = zlib.decompress(b"".join(idat_chunks))
    out = bytearray(width * height * 4)
    prev_row = bytearray(stride)

    src = 0
    for y in range(height):
        ftype = raw[src]
        src += 1
        row = bytearray(raw[src : src + stride])
        src += stride
        if ftype == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev_row[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev_row[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev_row[i]
                c = prev_row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(a, b, c)) & 0xFF
        elif ftype != 0:
            raise ValueError(f"Unsupported PNG filter type: {ftype}")
        prev_row = row

        dst_row = y * width * 4
        if bpp == 4:
            out[dst_row : dst_row + width * 4] = row
        else:
            for x in range(width):
                s = x * 3
                d = dst_row + x * 4
                out[d] = row[s]
                out[d + 1] = row[s + 1]
                out[d + 2] = row[s + 2]
                out[d + 3] = 255
    return width, height, out


def encode_png_rgba(width: int, height: int, rgba: bytes | bytearray) -> bytes:
    """Encode raw RGBA bytes into a valid PNG byte stream using Python stdlib only."""
    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    rows = bytearray()
    row_bytes = width * 4
    for y in range(height):
        rows.append(0)
        start = y * row_bytes
        rows.extend(rgba[start : start + row_bytes])
    idat = zlib.compress(bytes(rows), level=6)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def stitch_contact_sheet(image_paths: list[Path], out_path: Path, cols: int = 4) -> Path:
    """Stitch multiple equal-size PNGs into a grid contact sheet without Pillow."""
    existing = [p for p in image_paths if p.is_file()]
    if not existing:
        raise ValueError("No images available to stitch contact sheet")
    decoded = [decode_png_rgba(p.read_bytes()) for p in existing]
    cell_w, cell_h, _ = decoded[0]
    rows = math.ceil(len(decoded) / cols)
    sheet_w = cols * cell_w
    sheet_h = rows * cell_h
    canvas = bytearray([242, 235, 225, 255] * (sheet_w * sheet_h))

    for idx, (w, h, pixels) in enumerate(decoded):
        if w != cell_w or h != cell_h:
            continue
        gx = (idx % cols) * cell_w
        gy = (idx // cols) * cell_h
        for y in range(h):
            src_start = y * w * 4
            dst_start = ((gy + y) * sheet_w + gx) * 4
            canvas[dst_start : dst_start + w * 4] = pixels[src_start : src_start + w * 4]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(encode_png_rgba(sheet_w, sheet_h, canvas))
    return out_path


def configure_studio_world(scene: Any) -> None:
    """Configure a dual-path World shader: warm cream backdrop for camera, low ambient for crisp soft shadows."""
    import bpy

    if scene.world is None:
        scene.world = bpy.data.worlds.new("StudioWorld")
    world = scene.world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg_lit = nt.nodes.new("ShaderNodeBackground")
    bg_cam = nt.nodes.new("ShaderNodeBackground")

    bg_lit.inputs[0].default_value = (0.95, 0.90, 0.86, 1.0)
    bg_lit.inputs[1].default_value = 0.30
    bg_cam.inputs[0].default_value = (0.90, 0.88, 0.85, 1.0)
    bg_cam.inputs[1].default_value = 1.0

    nt.links.new(lp.outputs["Is Camera Ray"], mix_sh.inputs["Fac"])
    nt.links.new(bg_lit.outputs["Background"], mix_sh.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])


def _setup_studio_lights(height: float) -> list[Any]:
    import bpy

    lights = []
    specs = [
        ("Studio_Key", "AREA", (1.4 * height, -2.0 * height, 2.3 * height), 210.0 * height * height, 1.7 * height, (1.0, 0.96, 0.91)),
        ("Studio_Fill", "AREA", (-1.9 * height, -1.5 * height, 1.2 * height), 85.0 * height * height, 2.2 * height, (0.92, 0.95, 1.0)),
        ("Studio_Rim", "AREA", (0.0, 2.1 * height, 1.9 * height), 105.0 * height * height, 1.5 * height, (1.0, 0.97, 0.91)),
    ]
    for name, ltype, loc, energy, size, color in specs:
        ldata = bpy.data.lights.new(name=name, type=ltype)
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = loc
        direction = bpy.data.objects.new(f"{name}_Target", None)
        direction.location = (0.0, 0.0, height * 0.52)
        bpy.context.collection.objects.link(direction)
        c = lobj.constraints.new("TRACK_TO")
        c.target = direction
        c.track_axis = "TRACK_NEGATIVE_Z"
        c.up_axis = "UP_Y"
        lights.extend([lobj, direction])
    return lights


def _cleanup_render_objects(scene: Any, objs: list[Any]) -> None:
    import bpy

    scene.camera = None
    for obj in objs:
        if obj is None:
            continue
        data = obj.data
        obj_type = obj.type
        bpy.data.objects.remove(obj, do_unlink=True)
        if data and getattr(data, "users", 0) == 0:
            if obj_type == "CAMERA":
                bpy.data.cameras.remove(data)
            elif obj_type == "LIGHT":
                bpy.data.lights.remove(data)


def render_turnaround_and_closeups(
    mesh_objects: list[Any],
    out_dir: str | Path,
    *,
    height: float = 1.1344,
    resolution: int = 512,
    samples: int = 32,
) -> dict[str, Any]:
    """Render 8-view turnaround + 5 local closeups and stitch into contact sheets."""
    import bpy
    from mathutils import Vector

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = resolve_eevee_engine(bpy)
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = samples
        if hasattr(scene.eevee, "use_raytracing"):
            try:
                scene.eevee.use_raytracing = False
            except Exception:
                pass
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False

    configure_studio_world(scene)
    created_lights = _setup_studio_lights(height)
    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    cam_obj.rotation_mode = "QUATERNION"
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    mid_z = height * 0.52
    dist = height * 1.95
    turnaround_views = [
        ("front", (0.0, -dist, mid_z), (0.0, 0.0, mid_z)),
        ("back", (0.0, dist, mid_z), (0.0, 0.0, mid_z)),
        ("right", (-dist, 0.0, mid_z), (0.0, 0.0, mid_z)),
        ("left", (dist, 0.0, mid_z), (0.0, 0.0, mid_z)),
        ("three_left", (dist * 0.62, -dist * 0.78, mid_z + height * 0.12), (0.0, 0.0, mid_z)),
        ("three_right", (-dist * 0.62, -dist * 0.78, mid_z + height * 0.12), (0.0, 0.0, mid_z)),
        ("top", (0.0, -0.08 * dist, mid_z + dist * 1.05), (0.0, 0.0, mid_z)),
        ("bottom", (0.0, -0.15 * dist, -dist * 0.85), (0.0, 0.0, mid_z * 0.6)),
    ]

    close_dist = height * 0.78
    closeup_views = [
        ("closeup_face", (0.0, -close_dist, height * 0.80), (0.0, 0.0, height * 0.79)),
        ("closeup_collar", (close_dist * 0.45, -close_dist * 0.78, height * 0.60), (0.0, 0.0, height * 0.56)),
        ("closeup_hands", (height * 0.34, -close_dist * 0.75, height * 0.38), (height * 0.24, 0.0, height * 0.35)),
        ("closeup_back_waist", (0.0, close_dist * 0.85, height * 0.44), (0.0, 0.0, height * 0.41)),
        ("closeup_boots", (close_dist * 0.38, -close_dist * 0.75, height * 0.16), (0.0, 0.0, height * 0.09)),
    ]

    def aim_camera(loc: tuple[float, float, float], tgt: tuple[float, float, float]) -> None:
        v_loc = Vector(loc)
        v_tgt = Vector(tgt)
        cam_obj.location = v_loc
        cam_obj.rotation_quaternion = (v_tgt - v_loc).to_track_quat("-Z", "Y")

    rendered_turnaround: list[Path] = []
    for name, loc, tgt in turnaround_views:
        aim_camera(loc, tgt)
        img_path = out / f"{name}.png"
        scene.render.filepath = str(img_path)
        bpy.ops.render.render(write_still=True)
        rendered_turnaround.append(img_path)

    rendered_closeups: list[Path] = []
    for name, loc, tgt in closeup_views:
        aim_camera(loc, tgt)
        img_path = out / f"{name}.png"
        scene.render.filepath = str(img_path)
        bpy.ops.render.render(write_still=True)
        rendered_closeups.append(img_path)

    sheet_8 = stitch_contact_sheet(rendered_turnaround, out / "turnaround-8view.png", cols=4)
    sheet_close = stitch_contact_sheet(rendered_closeups, out / "closeups-sheet.png", cols=3)

    _cleanup_render_objects(scene, [cam_obj, *created_lights])

    return {
        "turnaroundViews": [str(p) for p in rendered_turnaround],
        "closeupViews": [str(p) for p in rendered_closeups],
        "turnaroundSheet": str(sheet_8),
        "closeupsSheet": str(sheet_close),
    }
