"""Unified offline single-file HTML packager supporting both three-procedural and blender-bpy projects."""

from __future__ import annotations

import argparse
import base64
import html as html_tools
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
LEGACY_BUILD_HTML = REPO_ROOT / "skills" / "voxel-chibi-character" / "scripts" / "build_html.py"
BUNDLED_THREE = REPO_ROOT / "skills" / "voxel-chibi-character" / "assets" / "dependencies" / "three"

IMPORT_RE = re.compile(r"""(?m)^\s*(?:(?:import|export)\s+(?:[^;]*?\s+from\s*)?|import\s*)["']([^"']+)["']""")


def _bundle_esm(entry_path: Path, project: Path, three_root: Path, overrides: dict[Path, str] | None = None) -> tuple[str, dict[str, str]]:
    modules: dict[str, str] = {}
    overrides = overrides or {}

    def walk(path: Path) -> str:
        resolved = path.resolve()
        if resolved.is_relative_to(three_root):
            key = "packed/three/" + resolved.relative_to(three_root).as_posix()
        elif resolved.is_relative_to(project):
            key = "packed/project/" + resolved.relative_to(project).as_posix()
        else:
            key = "packed/core/" + resolved.name
        if key in modules:
            return key
        modules[key] = ""
        source = overrides.get(resolved) or resolved.read_text(encoding="utf-8")

        def replace(match: re.Match[str]) -> str:
            spec = match.group(1)
            if spec == "three":
                target = three_root / "build" / "three.module.js"
            elif spec.startswith("three/addons/"):
                target = three_root / "examples" / "jsm" / spec.removeprefix("three/addons/")
            elif spec.startswith("."):
                target = resolved.parent / spec
            else:
                raise ValueError(f"Unbundled module import in {resolved.name}: {spec}")
            mapped = walk(target)
            return match.group(0).replace(spec, mapped)

        transformed = IMPORT_RE.sub(replace, source)
        modules[key] = "data:text/javascript;base64," + base64.b64encode(transformed.encode("utf-8")).decode("ascii")
        return key

    entry_key = walk(entry_path)
    return entry_key, modules


def _validate_and_encode_glb(glb_path: Path) -> tuple[str, dict]:
    raw = glb_path.read_bytes()
    if len(raw) < 28 or raw[:4] != b"glTF":
        raise ValueError(f"Expected valid GLB 2.0 binary: {glb_path}")
    json_len = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + json_len].decode("utf-8"))
    for res in doc.get("buffers", []) + doc.get("images", []):
        if res.get("uri") and not str(res["uri"]).startswith("data:"):
            raise ValueError(f"{glb_path.name} references external resource {res['uri']}; embed inside GLB first")
    return base64.b64encode(raw).decode("ascii"), doc


def build_blender_offline_html(project: Path, output: Path, title: str | None = None) -> Path:
    spec_path = project / "character-spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    model_id = spec["id"]

    preview_dir = project / "preview"
    html_src = preview_dir / "index.html"
    viewer_src = preview_dir / "viewer.mjs"
    if not html_src.is_file():
        html_src = REPO_ROOT / "core" / "runtime" / "universal-viewer.html"
    if not viewer_src.is_file():
        viewer_src = REPO_ROOT / "core" / "runtime" / "universal-viewer.mjs"

    three_root = (project / "node_modules" / "three").resolve()
    if not three_root.is_dir():
        three_root = BUNDLED_THREE.resolve()

    viewer_code = viewer_src.read_text(encoding="utf-8")
    viewer_code = re.sub(r"/\*\s*ONLINE_LOAD_START\s*\*/[\s\S]*?/\*\s*ONLINE_LOAD_END\s*\*/", "const loadOnlineData = null;", viewer_code)
    if ".loadAsync(" in viewer_code or "fetch(" in viewer_code:
        raise ValueError("Bundled universal viewer still contains external network loading calls")

    entry_key, modules = _bundle_esm(viewer_src, project, three_root, {viewer_src.resolve(): viewer_code})

    out_dir = project / "output"
    rigged_path = out_dir / f"{model_id}-rigged.glb"
    static_path = out_dir / f"{model_id}.glb"
    data_payload: dict[str, object] = {"spec": spec}
    if rigged_path.is_file():
        data_payload["rigged"], _ = _validate_and_encode_glb(rigged_path)
    if static_path.is_file():
        data_payload["static"], _ = _validate_and_encode_glb(static_path)
    if "rigged" not in data_payload and "static" not in data_payload:
        raise FileNotFoundError(f"No built GLB found in {out_dir} for {model_id}")

    html = html_src.read_text(encoding="utf-8")
    html = re.sub(r'<script type="importmap">.*?</script>', "", html, flags=re.S)
    html = re.sub(r'<script type="module"\s+src=["\'][^"\']+["\']\s*></script>', "", html)
    if title:
        safe_title = html_tools.escape(title)
        html = re.sub(r"<title>.*?</title>", f"<title>{safe_title} · Offline Preview</title>", html, flags=re.S)

    importmap_tag = '<script type="importmap">' + json.dumps({"imports": modules}, ensure_ascii=False) + "</script>"
    data_tag = '<script id="model-data" type="application/json">' + json.dumps(data_payload, ensure_ascii=False).replace("<", "\\u003c") + "</script>"
    boot_tag = f'<script type="module">import {json.dumps(entry_key)};</script>'

    html = html.replace("</head>", f"{importmap_tag}\n</head>")
    html = html.replace("</body>", f"{data_tag}\n{boot_tag}\n</body>")

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="Unified offline HTML packager for multi-style character projects")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--title", help="Display title override")
    args = parser.parse_args()

    project = args.project.resolve()
    spec_path = project / "character-spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    backend = spec.get("backend") or ("three-procedural" if (project / "character" / "rig-viewer.mjs").is_file() else "blender-bpy")

    if backend == "three-procedural":
        cmd = [sys.executable, str(LEGACY_BUILD_HTML), "--project", str(project), "--output", str(args.output.resolve())]
        if args.title:
            cmd.extend(["--title", args.title])
        subprocess.run(cmd, check=True)
        return 0

    out = build_blender_offline_html(project, args.output.resolve(), args.title)
    print(str(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
