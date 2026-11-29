"""Pure-Python unit tests for blender-bpy pipeline, math helpers, packaging, and schemas."""

from __future__ import annotations

import json
from pathlib import Path
import py_compile
import sys
import tempfile
import types
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = REPO_ROOT / "backends" / "blender-bpy"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import runner
from kits.base_humanoid import compute_joint_positions
from kits.material_kit import (
    clamp_clay_roughness,
    hex_to_linear_rgba,
    rasterize_clay_face_rgba,
    rasterize_clay_hair_textures,
)
from pipeline.auto_rig import CANONICAL_PARENTS, GARMENT_ALLOWED_BONES, build_standard_physics_payload
from pipeline.bake_actions import compute_sit_root_offset_blender
from pipeline.compat import filter_operator_kwargs, resolve_eevee_engine, set_principled_input
from pipeline.render_views import decode_png_rgba, encode_png_rgba, stitch_contact_sheet


class TestBlenderPipelineUnits(unittest.TestCase):
    def test_all_python_files_compile(self) -> None:
        targets = list((REPO_ROOT / "backends" / "blender-bpy").rglob("*.py")) + list((REPO_ROOT / "scripts").glob("*.py"))
        self.assertGreaterEqual(len(targets), 15)
        for path in targets:
            py_compile.compile(str(path), doraise=True)

    def test_runner_version_parsing_and_missing_check(self) -> None:
        self.assertEqual(runner.parse_blender_version("Blender 4.2.3 LTS\n"), (4, 2, 3))
        self.assertEqual(runner.parse_blender_version("Blender 4.3.0"), (4, 3, 0))
        self.assertIsNone(runner.parse_blender_version("not blender"))
        self.assertIsNone(runner.find_blender(REPO_ROOT / "nonexistent" / "blender.exe"))

        info = runner.check_environment(REPO_ROOT / "nonexistent" / "blender.exe")
        if not info["found"]:
            self.assertEqual(info["setupDoc"], "docs/blender-setup.md")
            self.assertEqual(info["recommended"], "4.2 LTS")

    def test_compat_shims(self) -> None:
        class MockSocket:
            def __init__(self, v=0.0):
                self.default_value = v

        bsdf = types.SimpleNamespace(inputs={
            "Base Color": MockSocket(),
            "Roughness": MockSocket(),
            "Specular IOR Level": MockSocket(),
            "Subsurface Weight": MockSocket(),
        })
        self.assertTrue(set_principled_input(bsdf, "Specular", 0.25))
        self.assertEqual(bsdf.inputs["Specular IOR Level"].default_value, 0.25)
        self.assertTrue(set_principled_input(bsdf, "Subsurface", 0.04))
        self.assertEqual(bsdf.inputs["Subsurface Weight"].default_value, 0.04)
        self.assertFalse(set_principled_input(bsdf, "NonExistentSocket", 1.0))

        mock_bpy = types.SimpleNamespace(
            types=types.SimpleNamespace(
                RenderSettings=types.SimpleNamespace(
                    bl_rna=types.SimpleNamespace(
                        properties={
                            "engine": types.SimpleNamespace(
                                enum_items=[types.SimpleNamespace(identifier="BLENDER_EEVEE_NEXT"), types.SimpleNamespace(identifier="CYCLES")]
                            )
                        }
                    )
                )
            )
        )
        self.assertEqual(resolve_eevee_engine(mock_bpy), "BLENDER_EEVEE_NEXT")

        mock_op = types.SimpleNamespace(
            get_rna_type=lambda: types.SimpleNamespace(properties={"filepath": None, "export_format": None, "export_yup": None})
        )
        filtered = filter_operator_kwargs(mock_op, {"filepath": "a.glb", "export_format": "GLB", "removed_flag": True})
        self.assertEqual(filtered, {"filepath": "a.glb", "export_format": "GLB"})

    def test_material_kit_helpers(self) -> None:
        rgba = hex_to_linear_rgba("#ffffff")
        self.assertAlmostEqual(rgba[0], 1.0, places=5)
        self.assertAlmostEqual(rgba[3], 1.0, places=5)
        black = hex_to_linear_rgba("#000")
        self.assertEqual(black, (0.0, 0.0, 0.0, 1.0))
        self.assertEqual(clamp_clay_roughness(0.1), 0.70)
        self.assertEqual(clamp_clay_roughness(0.99), 0.88)

        pixels = rasterize_clay_face_rgba(width=32, height=32)
        self.assertEqual(len(pixels), 32 * 32 * 4)
        self.assertTrue(all(0.0 <= p <= 1.0 for p in pixels))

        color_px, normal_px = rasterize_clay_hair_textures(
            width=32,
            height=32,
            base_hex="#282423",
            highlight_hex="#433B38",
        )
        self.assertEqual(len(color_px), 32 * 32 * 4)
        self.assertEqual(len(normal_px), 32 * 32 * 4)
        self.assertTrue(all(0.0 <= p <= 1.0 for p in color_px))
        self.assertTrue(all(0.0 <= p <= 1.0 for p in normal_px))
        # Valley AO at u=0 (x=0) should be visibly darker than sunlit ridge peak near u=0.5 (x=16)
        row = 11
        edge_idx = (row * 32 + 0) * 4
        mid_idx = (row * 32 + 16) * 4
        self.assertLess(sum(color_px[edge_idx : edge_idx + 3]), sum(color_px[mid_idx : mid_idx + 3]))
        # Tangent-space normal Z channel must point outward (> 0.5) across the entire map
        self.assertTrue(all(normal_px[i + 2] > 0.5 for i in range(0, len(normal_px), 4)))

    def test_clay_baseline_joint_math_and_rig_contract(self) -> None:
        baseline = json.loads((REPO_ROOT / "styles" / "clay-chibi" / "assets" / "clay-chibi-baseline.json").read_text(encoding="utf-8"))
        info = compute_joint_positions(baseline)
        self.assertAlmostEqual(info["height"], 1.1344, places=4)
        self.assertGreater(info["hipToKnee"], 0.05)

        joints = info["joints"]
        for bone_name in CANONICAL_PARENTS:
            self.assertIn(bone_name, joints)
        self.assertAlmostEqual(joints["upper_arm.L"]["head"][0], -joints["upper_arm.R"]["head"][0], places=6)
        self.assertAlmostEqual(joints["foot.L"]["head"][0], -joints["foot.R"]["head"][0], places=6)
        self.assertGreater(joints["foot.L"]["head"][2], 0.0)

        payload = build_standard_physics_payload([
            {"name": "hair_back_L", "stiffness": 999, "damping": 1, "maxAngle": 2.0, "axis": [3, 0, 4]},
        ])
        self.assertEqual(payload["version"], 1)
        self.assertEqual(payload["bones"][0]["stiffness"], 400.0)
        self.assertEqual(payload["bones"][0]["damping"], 2.0)
        self.assertEqual(payload["bones"][0]["maxAngle"], 0.6)
        self.assertEqual(payload["bones"][0]["axis"], [0.6, 0.0, 0.8])

        self.assertIn("Shirt_Strap_L", GARMENT_ALLOWED_BONES)
        self.assertIn("Shirt_Strap_R", GARMENT_ALLOWED_BONES)
        self.assertNotIn("head", GARMENT_ALLOWED_BONES["Shirt_Strap_L"])
        self.assertNotIn("head", GARMENT_ALLOWED_BONES["Shirt_Strap_R"])

    def test_sit_root_offset_keeps_feet_planted(self) -> None:
        d = 0.25
        self.assertEqual(compute_sit_root_offset_blender(d, 0.0), (0.0, 0.0, 0.0))
        dx, dy, dz = compute_sit_root_offset_blender(d, 90.0)
        self.assertAlmostEqual(dx, 0.0, places=6)
        self.assertAlmostEqual(dy, d, places=6)
        self.assertAlmostEqual(dz, -d, places=6)

    def test_png_codec_and_contact_sheet_stitching(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p1 = tdir / "a.png"
            p2 = tdir / "b.png"
            rgba_red = bytes([220, 80, 60, 255] * (8 * 8))
            rgba_blue = bytes([60, 110, 220, 255] * (8 * 8))
            p1.write_bytes(encode_png_rgba(8, 8, rgba_red))
            p2.write_bytes(encode_png_rgba(8, 8, rgba_blue))

            w, h, dec = decode_png_rgba(p1.read_bytes())
            self.assertEqual((w, h), (8, 8))
            self.assertEqual(bytes(dec[:4]), bytes([220, 80, 60, 255]))

            sheet = stitch_contact_sheet([p1, p2], tdir / "sheet.png", cols=2)
            sw, sh, sdec = decode_png_rgba(sheet.read_bytes())
            self.assertEqual((sw, sh), (16, 8))
            self.assertEqual(bytes(sdec[0:4]), bytes([220, 80, 60, 255]))
            self.assertEqual(bytes(sdec[8 * 4 : 8 * 4 + 4]), bytes([60, 110, 220, 255]))

    def test_clay_artisan_spec_and_style_pack_contract(self) -> None:
        style = json.loads((REPO_ROOT / "styles" / "clay-chibi" / "style.json").read_text(encoding="utf-8"))
        spec = json.loads((REPO_ROOT / "examples" / "clay-artisan" / "character-spec.json").read_text(encoding="utf-8"))
        self.assertEqual(style["backend"], "blender-bpy")
        self.assertEqual(style.get("baseMaster"), "styles/clay-chibi/assets/base-master.blend")
        self.assertEqual(spec["styleId"], "clay-chibi")
        self.assertEqual(spec["backend"], "blender-bpy")
        self.assertEqual(spec["renderProfile"], "clay-matte")
        self.assertEqual(spec["standardPhysics"]["version"], 1)
        self.assertEqual(len(spec["standardPhysics"]["bones"]), 4)

    def test_clay_base_master_and_loader_resolution(self) -> None:
        from pipeline import build_base_master, build_character

        style = json.loads((REPO_ROOT / "styles" / "clay-chibi" / "style.json").read_text(encoding="utf-8"))
        master_rel = style["baseMaster"]
        master_path = REPO_ROOT / master_rel
        hunyuan_path = REPO_ROOT / "styles" / "clay-chibi" / "assets" / "base-mannequin-hunyuan.glb"
        preview_path = REPO_ROOT / "styles" / "clay-chibi" / "assets" / "base-master-preview.png"
        self.assertTrue(master_path.is_file(), f"Missing {master_path}")
        self.assertTrue(hunyuan_path.is_file(), f"Missing {hunyuan_path}")
        self.assertTrue(preview_path.is_file(), f"Missing {preview_path}")
        self.assertIn("examples/clay-minimal", style.get("examples", []))

        loaded_baseline = build_base_master._load_baseline(
            REPO_ROOT / "styles" / "clay-chibi" / "assets" / "clay-chibi-baseline.json"
        )
        self.assertAlmostEqual(loaded_baseline["aPoseDeg"], 45.0, places=4)
        self.assertAlmostEqual(loaded_baseline["shoulderRatio"], 0.505, places=4)
        self.assertAlmostEqual(loaded_baseline["shoulderXRatio"], 0.125, places=4)
        self.assertIn("exactJointRatios", loaded_baseline)

        joints_info = compute_joint_positions(loaded_baseline)
        self.assertGreater(joints_info["hipToKnee"], 0.08)

        minimal_spec = json.loads((REPO_ROOT / "examples" / "clay-minimal" / "character-spec.json").read_text(encoding="utf-8"))
        self.assertEqual(minimal_spec["id"], "clay-minimal")
        self.assertEqual(minimal_spec["styleId"], "clay-chibi")
        self.assertEqual(minimal_spec["standardPhysics"]["version"], 1)
        self.assertEqual(len(minimal_spec["standardPhysics"]["bones"]), 2)

        resolved = build_character._resolve_base_master_path(
            {"id": "probe", "styleId": "clay-chibi"},
            REPO_ROOT / "examples" / "clay-minimal",
        )
        self.assertEqual(resolved, master_path.resolve())


if __name__ == "__main__":
    unittest.main()
