"""使用暖陶素体母版构建浅蓝碎花侧马尾角色。"""

from __future__ import annotations

import math
import random
from array import array
from typing import Any

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from kits.hair_kit import create_hair_clump
from kits.material_kit import create_clay_material
from kits.shell_garment_kit import extract_body_shell

Point = tuple[float, float, float]
Ring = list[Point]
TAU = math.tau


def ring_mesh(
    name: str,
    rings: list[Ring],
    material: Any,
    *,
    cap_start: bool = False,
    cap_end: bool = False,
    uv: bool = False,
) -> Any:
    """
    将等采样截面连接为平滑网格，可封口或生成一圈连续 UV。

    Args:
        name (str): 网格和对象名称。
        rings (list[Ring]): 依构造方向排列的等长闭合截面。
        material (Any): Blender 材质。
        cap_start (bool): 是否封闭第一个截面。
        cap_end (bool): 是否封闭最后一个截面。
        uv (bool): 是否写入沿截面周长展开的 UV。

    Returns:
        Any: 已链接到场景的 Blender 网格对象。
    """
    import bmesh

    count = len(rings[0])
    vertices = [vertex for ring in rings for vertex in ring]
    faces = []
    for row in range(len(rings) - 1):
        for column in range(count):
            next_column = (column + 1) % count
            faces.append((
                row * count + column, row * count + next_column,
                (row + 1) * count + next_column, (row + 1) * count + column,
            ))
    if cap_start:
        faces.append(tuple(reversed(range(count))))
    if cap_end:
        faces.append(tuple(range((len(rings) - 1) * count, len(rings) * count)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    if uv:
        uv_data = mesh.uv_layers.new(name="布料展开").data
        for poly in mesh.polygons:
            row, column = divmod(poly.index, count)
            u0, u1 = column / count, (column + 1) / count
            v0, v1 = row / (len(rings) - 1), (row + 1) / (len(rings) - 1)
            for loop, tex_coord in zip(poly.loop_indices, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)), strict=True):
                uv_data[loop].uv = tex_coord
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(material)
    for poly in mesh.polygons:
        poly.use_smooth = len(poly.vertices) < count
    return obj


def bead(name: str, center: Point, scale: Point, material: Any, tilt: float = 0.0) -> Any:
    """
    构造低面数的圆润扣子、布结或装饰。

    Args:
        name (str): 对象名称。
        center (Point): 物件在场景中的中心。
        scale (Point): 椭球沿三个轴的半径。
        material (Any): Blender 材质。
        tilt (float): 物件在正视平面中的倾角，单位为弧度。

    Returns:
        Any: 已应用缩放及旋转的网格对象。
    """
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=4, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler.y = tilt
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.data.materials.append(material)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def clay_curve(name: str, points: list[tuple[float, float, float, float]], material: Any, depth: float) -> Any:
    """
    用低分段圆头曲线塑造细鬓发、边缘或窄带。

    Args:
        name (str): 对象名称。
        points (list[tuple[float, float, float, float]]): 含半径倍率的路径控制点。
        material (Any): Blender 材质。
        depth (float): 默认横截面半径。

    Returns:
        Any: 已封口的 Blender 网格对象。
    """
    bpy.ops.object.select_all(action="DESELECT")
    return create_hair_clump(name, points, material, bevel_depth=depth, resolution_u=3, bevel_resolution=0)


def floral_material(palette: dict[str, str]) -> Any:
    """
    绘制可随 GLB 嵌入的碎花布料纹样。

    Args:
        palette (dict[str, str]): 衣身、花瓣与叶片的十六进制基色。

    Returns:
        Any: 含内嵌色彩图的哑光布料材质。
    """
    size = 512
    palette_bytes = {key: bytes.fromhex(palette[key][1:]) + b"\xff" for key in ("topBase", "floralBlue", "foliage", "laceAndHairBow")}
    pixels = bytearray(palette_bytes["topBase"] * (size * size))
    rng = random.Random(20913)

    def ellipse(cx: float, cy: float, rx: float, ry: float, rgba: bytes) -> None:
        """
        在纹样缓冲区填充一枚可绕边界的椭圆。

        Args:
            cx (float): 椭圆中心横坐标。
            cy (float): 椭圆中心纵坐标。
            rx (float): 横向半径。
            ry (float): 纵向半径。
            rgba (bytes): 四通道填充色。
        """
        for y in range(math.floor(cy - ry), math.ceil(cy + ry) + 1):
            for x in range(math.floor(cx - rx), math.ceil(cx + rx) + 1):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    offset = ((y % size) * size + x % size) * 4
                    pixels[offset:offset + 4] = rgba

    for row in range(6):
        for col in range(17):
            x = (col + 0.30 * (row % 2) + rng.uniform(0.12, 0.74)) * size / 17
            z = (row + rng.uniform(0.19, 0.78)) * size / 6
            scale = rng.uniform(0.72, 1.34)
            phase = rng.uniform(0, TAU)
            for petal in range(5):
                angle = phase + petal * TAU / 5
                ellipse(
                    x + math.cos(angle) * 2.3 * scale, z + math.sin(angle) * 7.1 * scale,
                    1.6 * scale, 4.3 * scale, palette_bytes["floralBlue"],
                )
            ellipse(x, z, 1.15 * scale, 2.6 * scale, palette_bytes["laceAndHairBow"])
            ellipse(x + 4.8 * scale, z - 9.1 * scale, 1.3 * scale, 5.6 * scale, palette_bytes["foliage"])
            ellipse(x + 6.8 * scale, z - 5.2 * scale, 1.5 * scale, 3.5 * scale, palette_bytes["foliage"])

    image = bpy.data.images.new("碎花布料", width=size, height=size, alpha=True)
    image.pixels.foreach_set(array("f", (channel / 255.0 for channel in pixels)))
    image.update()
    image.pack()
    material = create_clay_material("Mat_Floral", palette["topBase"], roughness=0.83, subsurface=0.0)
    nodes = material.node_tree.nodes
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    material.node_tree.links.new(texture.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    return material


def build_hair(body_surface: BVHTree, material: Any, ribbon: Any) -> tuple[list[Any], list[dict[str, Any]]]:
    """
    构建中分雕塑发型及位于右侧肩背后的单束弹簧马尾。

    Args:
        body_surface (BVHTree): 用于拟合真实颅骨轮廓的母版表面。
        material (Any): 炭黑棕头发材质。
        ribbon (Any): 象牙白发结材质。

    Returns:
        tuple[list[Any], list[dict[str, Any]]]: 发型网格与一根马尾动态骨规格。
    """
    rings = []
    center = Vector((0.0, 0.006, 0.889))
    for row in range(16):
        fraction = max(0.003, row / 15)
        ring = []
        for index in range(58):
            angle = -math.pi + TAU * index / 58
            side = abs(angle)
            edge = 1.23 + 0.38 * math.sin(min(side, 1.05))
            edge -= 0.29 * math.exp(-((side - 1.62) / 0.53) ** 2)
            edge += 0.81 * max(0.0, (side - 1.86) / (math.pi - 1.86)) ** 0.84
            polar = fraction * edge
            furrow = (angle + math.copysign(0.49 * fraction, angle)) * 10.0
            radial = Vector((
                0.200 * math.sin(polar) * math.sin(angle),
                -0.209 * math.sin(polar) * math.cos(angle),
                0.255 * math.cos(polar),
            ))
            direction = radial.normalized()
            _point, _normal, _index, head_radius = body_surface.ray_cast(center, direction)
            clearance = 0.018 + 0.0090 * math.sin(polar) * math.cos(furrow)
            clearance -= 0.005 * max(0.0, 1.0 - side / 0.15)
            if head_radius is not None:
                radius = max(head_radius + clearance, radial.length + clearance * 0.3)
            else:
                radius = radial.length + clearance
            ring.append(tuple(center + direction * radius))
        rings.append(ring)
    rings.append([tuple(center + (Vector(v) - center) * 0.926) for v in rings[-1]])
    hair = [ring_mesh("Hair_Crown", rings, material, cap_start=True)]
    for sign, side in ((-1.0, "R"), (1.0, "L")):
        hair.append(clay_curve(f"Hair_FaceLock_{side}", [
            (sign * 0.126, -0.123, 1.003, 0.36),
            (sign * 0.171, -0.140, 0.944, 0.94),
            (sign * 0.180, -0.121, 0.854, 0.82),
            (sign * 0.167, -0.125, 0.784, 0.48),
            (sign * 0.139, -0.137, 0.745 + (0.014 if side == "L" else 0.0), 0.03),
        ], material, 0.024))

    # +Y 指向背部。先向后绕过肩关节，再顺右侧背部垂落。
    anchor = (-0.185, 0.155, 0.757)
    hair.append(create_hair_clump("Hair_Ponytail_R", [
        (*anchor, 0.32),
        (-0.231, 0.198, 0.708, 0.74),
        (-0.249, 0.244, 0.626, 1.12),
        (-0.238, 0.289, 0.520, 1.02),
        (-0.213, 0.298, 0.419, 0.68),
        (-0.169, 0.274, 0.362, 0.035),
    ], material, bevel_depth=0.050, resolution_u=5, bevel_resolution=2))
    hair.append(create_hair_clump("Hair_Ponytail_R_Ridge", [
        (-0.185, 0.168, 0.745, 0.14),
        (-0.236, 0.237, 0.692, 0.68),
        (-0.240, 0.288, 0.608, 0.86),
        (-0.224, 0.318, 0.505, 0.78),
        (-0.199, 0.317, 0.430, 0.50),
        (-0.163, 0.284, 0.373, 0.02),
    ], material, bevel_depth=0.030, resolution_u=4, bevel_resolution=1))
    hair.extend([
        bead("Hair_Bow_Knot", (-0.208, 0.155, 0.751), (0.027, 0.025, 0.029), ribbon, -0.32),
        bead("Hair_Bow_Outer_Loop", (-0.251, 0.151, 0.784), (0.063, 0.029, 0.036), ribbon, 0.56),
        bead("Hair_Bow_Inner_Loop", (-0.180, 0.198, 0.775), (0.052, 0.033, 0.034), ribbon, -0.76),
        clay_curve("Hair_Bow_Outer_Tail", [
            (-0.213, 0.153, 0.752, 0.72), (-0.242, 0.148, 0.714, 0.94), (-0.275, 0.136, 0.687, 0.54),
        ], ribbon, 0.021),
        clay_curve("Hair_Bow_Inner_Tail", [
            (-0.198, 0.168, 0.747, 0.72), (-0.201, 0.171, 0.715, 0.94), (-0.216, 0.161, 0.691, 0.54),
        ], ribbon, 0.018),
    ])
    return hair, [{
        "name": "hair_ponytail_R", "parent": "head",
        "head": list(anchor), "tail": [-0.221, 0.297, 0.432],
        "stiffness": 78, "damping": 10, "maxAngle": 0.12,
    }]


def build_top(body_surface: BVHTree, fabric: Any, lace: Any, tie: Any) -> list[Any]:
    """
    构建有厚度的浅蓝碎花上衣、前领边、扣子和两侧细肩带。

    Args:
        body_surface (BVHTree): 用于保证衣片贴合并覆盖的母版表面。
        fabric (Any): 碎花衣身材质。
        lace (Any): 象牙白领边材质。
        tie (Any): 灰蓝肩带与纽扣材质。

    Returns:
        list[Any]: 可向母版传递骨骼权重的衣片与小件。
    """
    count = 52
    rings = []
    for row in range(10):
        t = row / 9
        ring = []
        for index in range(count):
            angle = -math.pi + TAU * index / count
            across, front = math.sin(angle), math.cos(angle)
            z_neck = 0.557 + 0.010 * max(0.0, -front) - 0.038 * abs(across) ** 3
            z_hem = 0.273 + 0.030 * max(0.0, front) ** 110 + 0.010 * abs(across) ** 3
            z = z_hem * (1.0 - t) + z_neck * t
            radius_x = 0.183 * (1.0 - t) + 0.132 * t
            radius_y = 0.125 + 0.027 * math.sin(math.pi * t) - 0.016 * t
            radial = Vector((across * radius_x, -front * radius_y, 0.0))
            center = Vector((0.0, 0.014, z))
            direction = radial.normalized()
            _point, _normal, _index, body_radius = body_surface.ray_cast(center, direction)
            folds = 0.0038 * math.sin(13 * angle + 2 * t) * math.sin(math.pi * (0.14 + 0.70 * t))
            clearance = 0.025 * (1.0 - t) + 0.012 * t
            radius = max(radial.length, (body_radius or 0.0) + clearance) + folds
            ring.append(tuple(center + direction * radius))
        rings.append(ring)
    top = ring_mesh("Garment_Tee", rings, fabric, uv=True)
    lining = top.modifiers.new("衣片厚度", "SOLIDIFY")
    lining.thickness = 0.006
    lining.offset = -1.0

    # 前领和后领分别成为连续曲线，在肩带接点处并拢。
    edge = rings[-1]
    trim_rings: list[Ring] = [[], [], [], [], [], []]
    for idx, (x, y, z) in enumerate(edge):
        angle = -math.pi + TAU * idx / count
        front = max(0.0, math.cos(angle))
        scallop = front * (0.002 + 0.0040 * (0.5 + 0.5 * math.cos(idx * math.pi / 2)))
        for section, ring in enumerate(trim_rings):
            phase = TAU * section / 6
            radial = 0.002 + 0.0043 * math.cos(phase)
            ring.append((x + radial * math.sin(angle), y - radial * math.cos(angle), z - scallop + 0.0055 * math.sin(phase)))
    # 环形倒角用重复的首截面闭合，不在领口端盖上补面。
    rim_sections = [[section[idx] for section in trim_rings] for idx in range(count)]
    rim_sections.append(rim_sections[0])
    rim = ring_mesh("Garment_Collar", rim_sections, lace)
    pieces = [top, rim]

    # 前领的象牙白花边沿衣片曲面铺设，跳过中排部分面片形成真实的镂孔。
    lace_vertices = []
    lace_faces = []
    arc = list(range(16, 37))
    for row, blend in enumerate((0.0, 0.23, 0.49, 0.78)):
        for column, index in enumerate(arc):
            angle = -math.pi + TAU * index / count
            sag = (0.83 + 0.17 * math.cos(column * math.pi / 2)) if row == 3 else 1.0
            point = Vector(edge[index]).lerp(Vector(rings[-2][index]), blend * sag)
            point += Vector((0.006 * math.sin(angle), -0.006 * math.cos(angle), 0.0))
            lace_vertices.append(tuple(point))
            if row and column and not (row == 2 and column % 4 == 2):
                end = row * len(arc) + column
                lace_faces.append((end - len(arc) - 1, end - 1, end, end - len(arc)))
    lace_mesh = bpy.data.meshes.new("Garment_Collar_Lace")
    lace_mesh.from_pydata(lace_vertices, [], lace_faces)
    lace_obj = bpy.data.objects.new("Garment_Collar_Lace", lace_mesh)
    bpy.context.collection.objects.link(lace_obj)
    lace_mesh.materials.append(lace)
    for poly in lace_mesh.polygons:
        poly.use_smooth = True
    thickness = lace_obj.modifiers.new("花边厚度", "SOLIDIFY")
    thickness.thickness = 0.0028
    thickness.offset = -1.0
    pieces.append(lace_obj)

    for side, sign in (("L", 1), ("R", -1)):
        pieces.append(clay_curve(f"Apron_Strap_{side}", [
            (*edge[count // 2 + sign * 6], 0.8),
            (sign * 0.103, -0.082, 0.597, 1.0),
            (sign * 0.123, -0.003, 0.649, 1.0),
            (sign * 0.119, 0.084, 0.642, 1.0),
            (*edge[(count - sign * 6) % count], 0.82),
        ], tie, 0.0083))
        for direction, suffix in ((-1, "In"), (1, "Out")):
            pieces.append(clay_curve(f"Apron_Strap_Tie_{suffix}_{side}", [
                (sign * 0.122, -0.025, 0.628, 0.82),
                (sign * (0.122 + direction * 0.036), -0.042, 0.648, 0.98),
                (sign * (0.122 + direction * 0.037), -0.062, 0.630, 0.90),
                (sign * 0.122, -0.027, 0.626, 0.66),
                (sign * (0.122 + direction * 0.013), -0.078, 0.591, 0.60),
            ], tie, 0.0058))

    front = [ring[count // 2] for ring in rings]
    pieces.append(clay_curve("Garment_Tee_Placket", [
        (0.0, y - 0.0038, z, 0.52 if i == 0 else 1.0) for i, (_x, y, z) in enumerate(front)
    ], fabric, 0.0058))
    for idx in (5, 6, 7, 8):
        _x, y, z = front[idx]
        pieces.append(bead(f"Garment_Tee_Button_{idx}", (0.0, y - 0.0089, z), (0.0076, 0.0037, 0.0076), tie))
    return pieces


def build_shoe(side: str, center_x: float, upper: Any, sole: Any) -> list[Any]:
    """
    构建包脚圆头鞋、横带和平底浅纹。

    Args:
        side (str): 鞋对应的母版脚骨左右标记。
        center_x (float): 脚掌中心 X 坐标。
        upper (Any): 雾蓝鞋面材质。
        sole (Any): 暖米色鞋底材质。

    Returns:
        list[Any]: 绑到单侧脚骨的鞋面、鞋底及其细节。
    """
    count = 28
    outsole_rings = []
    for z, rx, ry in ((0.0018, 0.050, 0.082), (0.005, 0.055, 0.087), (0.016, 0.055, 0.087), (0.020, 0.052, 0.084)):
        outsole_rings.append([
            (center_x + rx * math.sin(a), -0.001 - ry * math.cos(a), z)
            for a in (TAU * index / count for index in range(count))
        ])
    pieces = [ring_mesh(f"Garment_Shoe_Sole_{side}", outsole_rings, sole, cap_start=True, cap_end=True)]

    upper_rings = []
    for z, rx, ry, cy, lift in (
        (0.015, 0.053, 0.085, -0.002, 0.0), (0.027, 0.055, 0.084, -0.003, 0.009),
        (0.047, 0.050, 0.072, 0.005, 0.011), (0.053, 0.045, 0.052, 0.028, 0.012),
        (0.052, 0.040, 0.048, 0.028, 0.012),
    ):
        upper_rings.append([
            (center_x + rx * math.sin(a), cy - ry * math.cos(a), z + 0.5 * lift * (1.0 - math.cos(a)))
            for a in (TAU * index / count for index in range(count))
        ])
    shoe = ring_mesh(f"Garment_Shoe_Upper_{side}", upper_rings, upper, cap_start=True)
    lining = shoe.modifiers.new("鞋口内边", "SOLIDIFY")
    lining.thickness = 0.0035
    pieces.append(shoe)
    pieces.append(clay_curve(f"Garment_Shoe_Strap_{side}", [
        (center_x - 0.045, -0.028, 0.042, 0.86),
        (center_x - 0.035, -0.027, 0.078, 1.0),
        (center_x, -0.027, 0.095, 1.0),
        (center_x + 0.035, -0.028, 0.078, 1.0),
        (center_x + 0.045, -0.028, 0.042, 0.86),
    ], upper, 0.0070))
    for row, y in enumerate((-0.052, -0.033, -0.014, 0.018, 0.037, 0.055)):
        width = 0.037 * math.sqrt(1.0 - (y / 0.082) ** 2)
        pieces.append(bead(f"Garment_Shoe_Tread_{row}_{side}", (center_x, y, 0.0024), (width, 0.0034, 0.0024), sole))
    return pieces


def build_character(spec: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """
    在已载入的粘土母版上搭建可导出的角色、服装与马尾。

    Args:
        spec (dict[str, Any]): 包含当前角色调色板的项目配置。
        context (dict[str, Any]): 构建管线提供的母版、场景和路径。

    Returns:
        dict[str, Any]: 待绑定及导出的网格、母版比例与动态骨规格。

    Raises:
        RuntimeError: 构建管线未加载预绑骨母版时抛出。
    """
    master = context.get("baseMaster")
    if master is None:
        raise RuntimeError("此角色需要加载指定的 base-master.blend 母版。")

    palette = spec["palette"]
    recipe = {
        "Mat_Skin": ("skin", 0.78), "Mat_Eye": ("iris", 0.46),
        "Mat_Brow": ("hairBase", 0.80), "Mat_Blush": ("blush", 0.82),
        "Mat_Mouth": ("lip", 0.78), "Mat_Hair": ("hairBase", 0.76),
        "Mat_Ivory": ("laceAndHairBow", 0.86), "Mat_Ties": ("tieAndButtons", 0.79),
        "Mat_Shorts": ("shorts", 0.83), "Mat_Shoe": ("shoeUpper", 0.79),
        "Mat_Outsole": ("outsole", 0.83),
    }
    materials = {}
    for name, (key, roughness) in recipe.items():
        materials[name] = create_clay_material(
            name, palette[key], roughness=roughness, subsurface=0.02 if name == "Mat_Skin" else 0.0,
            clamp_roughness=name != "Mat_Eye",
        )

    body = master["baseBody"]
    body_surface = BVHTree.FromPolygons(
        [body.matrix_world @ vertex.co for vertex in body.data.vertices],
        [tuple(poly.vertices) for poly in body.data.polygons],
    )
    mesh, physics = build_hair(body_surface, materials["Mat_Hair"], materials["Mat_Ivory"])
    mesh.extend(build_top(body_surface, floral_material(palette), materials["Mat_Ivory"], materials["Mat_Ties"]))
    mesh.append(extract_body_shell(
        body, "Garment_Shorts",
        lambda c: 0.203 <= c.z <= 0.365 and abs(c.x) <= 0.179,
        materials["Mat_Shorts"], offset=0.0089, hem_tuck=0.0048, smooth_iters=4,
        boundary_smooth_iters=10, bisect_bottom_z=0.220,
    ))
    for side, center in (("L", 0.078), ("R", -0.078)):
        mesh.extend(build_shoe(side, center, materials["Mat_Shoe"], materials["Mat_Outsole"]))
    return {"meshes": mesh, "baseline": master["baseline"], "secondaryBones": physics}
