"""Unified headless build entry point invoked inside Blender by runner.py."""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any

# Ensure repo root is importable when Blender runs this script directly
_REPO_ROOT = Path(__file__).resolve().parents[3]
_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from pipeline.auto_rig import attach_garments_to_master_rig, auto_rig_character
from pipeline.bake_actions import bake_standard_actions
from pipeline.export_glb import export_rigged_glb, export_static_glb
from pipeline.render_views import render_turnaround_and_closeups
from pipeline.scene_bootstrap import load_base_master, load_spec, reset_scene


def _resolve_base_master_path(spec: dict[str, Any], project_dir: Path) -> Path | None:
    if "baseMaster" in spec:
        ref = spec["baseMaster"]
    elif spec.get("styleId"):
        style_json = _REPO_ROOT / "styles" / str(spec["styleId"]) / "style.json"
        if style_json.is_file():
            style_data = json.loads(style_json.read_text(encoding="utf-8-sig"))
            ref = style_data.get("baseMaster")
        else:
            ref = None
    else:
        ref = None
    if not ref:
        return None
    cand = Path(str(ref))
    if cand.is_absolute():
        return cand
    if (project_dir / cand).is_file():
        return (project_dir / cand).resolve()
    return (_REPO_ROOT / cand).resolve()


def _dedupe_meshes(candidates: list[Any]) -> list[Any]:
    out: list[Any] = []
    seen: set[int] = set()
    for obj in candidates:
        if obj is not None and getattr(obj, "type", None) == "MESH" and id(obj) not in seen:
            seen.add(id(obj))
            out.append(obj)
    return out


def _load_project_builder(build_model_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("project_build_model", str(build_model_path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load project builder: {build_model_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "build_character"):
        raise AttributeError(f"{build_model_path} must define build_character(spec, context)")
    return mod


def execute_build(project_dir: Path, mode: str = "rigged", render_views: bool = False) -> dict[str, Any]:
    spec_path = project_dir / "character-spec.json"
    spec = load_spec(spec_path)
    char_id = spec["id"]
    out_dir = project_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    master_path = _resolve_base_master_path(spec, project_dir)
    master_ctx = load_base_master(master_path, fps=24) if master_path is not None else None
    if master_ctx is None:
        reset_scene(fps=24)

    builder = _load_project_builder(project_dir / "source" / "build_model.py")
    context: dict[str, Any] = {"repoRoot": _REPO_ROOT, "projectDir": project_dir, "mode": mode}
    if master_ctx is not None:
        context["baseMaster"] = master_ctx
    build_result = builder.build_character(spec, context)

    built_meshes = list(build_result.get("meshes", []))
    if master_ctx is not None:
        mesh_objects = _dedupe_meshes([master_ctx["baseBody"], master_ctx.get("faceFeatures"), *built_meshes])
    else:
        mesh_objects = _dedupe_meshes(built_meshes)

    if not mesh_objects:
        raise RuntimeError("build_character() returned zero mesh objects")
    baseline = build_result.get("baseline") or (master_ctx.get("baseline") if master_ctx else None)
    secondary_bones = build_result.get("secondaryBones", [])

    # Render views BEFORE rigging/pose or on clean resting mesh
    renders = None
    if render_views:
        renders = render_turnaround_and_closeups(
            mesh_objects,
            out_dir / "renders",
            height=float(baseline.get("height", 1.1344)) if baseline else 1.1344,
        )

    static_glb = export_static_glb(mesh_objects, out_dir / f"{char_id}.glb")
    summary: dict[str, Any] = {
        "id": char_id,
        "styleId": spec.get("styleId"),
        "backend": "blender-bpy",
        "mode": mode,
        "usedBaseMaster": bool(master_ctx),
        "staticGlb": str(static_glb),
        "renders": renders,
    }

    if mode == "rigged":
        if master_ctx is not None:
            extra_meshes = [
                m
                for m in built_meshes
                if m not in (master_ctx["baseBody"], master_ctx.get("faceFeatures"))
            ]
            rig_info = attach_garments_to_master_rig(
                master_ctx["armature"],
                master_ctx["baseBody"],
                extra_meshes,
                face_features=master_ctx.get("faceFeatures"),
                baseline=baseline,
                secondary_bones=secondary_bones,
            )
        else:
            rig_info = auto_rig_character(mesh_objects, baseline=baseline, secondary_bones=secondary_bones)
        clips = bake_standard_actions(
            rig_info["armature"],
            rig_info["hipToKnee"],
            include_menu_actions=bool(spec.get("menuActions")),
        )
        rigged_glb = export_rigged_glb(
            rig_info["armature"],
            mesh_objects,
            out_dir / f"{char_id}-rigged.glb",
            extras={"standardPhysics": rig_info["standardPhysics"], "styleId": spec.get("styleId", "")},
        )
        spec["standardPhysics"] = rig_info["standardPhysics"]
        spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        rig_meta = {
            "bones": rig_info["bones"],
            "boneCount": rig_info["boneCount"],
            "vertices": rig_info["vertices"],
            "maxWeightError": rig_info["maxWeightError"],
            "clips": clips,
            "hipToKnee": rig_info["hipToKnee"],
        }
        (out_dir / "rig-info.json").write_text(json.dumps(rig_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        summary["riggedGlb"] = str(rigged_glb)
        summary["rigInfo"] = rig_meta

    (out_dir / "build-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    raw = argv if argv is not None else sys.argv
    if "--" in raw:
        raw = raw[raw.index("--") + 1 :]
    else:
        raw = raw[1:]

    parser = argparse.ArgumentParser(description="Headless Blender character builder")
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--mode", choices=["preview", "static", "rigged"], default="rigged")
    parser.add_argument("--render-views", action="store_true")
    args = parser.parse_args(raw)

    result = execute_build(args.project.resolve(), mode=args.mode, render_views=args.render_views)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
