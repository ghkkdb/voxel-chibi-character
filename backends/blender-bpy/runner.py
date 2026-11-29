"""Blender 4.2+ CLI discovery and headless execution wrapper.

Pure standard-library Python so it runs under system Python (e.g. 3.13) even before Blender is installed.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

MIN_BLENDER_VERSION = (4, 2, 0)
RECOMMENDED_VERSION = "4.2 LTS"
SETUP_DOC = "docs/blender-setup.md"


def _candidate_paths() -> list[Path]:
    candidates: list[Path] = []
    if sys.platform.startswith("win"):
        roots = [
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Blender Foundation",
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Blender Foundation",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Blender Foundation",
            Path(r"C:\Blender Foundation"),
            Path(r"D:\Blender Foundation"),
            Path(r"E:\Blender Foundation"),
            Path(r"D:\Program Files\Blender Foundation"),
            Path(r"C:\Program Files (x86)\Steam\steamapps\common\Blender"),
            Path(r"D:\SteamLibrary\steamapps\common\Blender"),
        ]
        versions = ["Blender 4.2", "Blender 4.3", "Blender 4.4", "Blender 4.5", "Blender 4.1", "Blender"]
        for root in roots:
            if not str(root) or not root.exists():
                continue
            for ver in versions:
                exe = root / ver / "blender.exe"
                if exe.is_file():
                    candidates.append(exe)
            for child in sorted(root.glob("Blender*/blender.exe"), reverse=True):
                if child not in candidates:
                    candidates.append(child)
    elif sys.platform == "darwin":
        candidates.extend([
            Path("/Applications/Blender.app/Contents/MacOS/Blender"),
            Path.home() / "Applications/Blender.app/Contents/MacOS/Blender",
        ])
    else:
        candidates.extend([
            Path("/usr/bin/blender"),
            Path("/usr/local/bin/blender"),
            Path("/snap/bin/blender"),
        ])
    return candidates


def find_blender(explicit_path: str | Path | None = None) -> Path | None:
    """Locate Blender executable from explicit arg, BLENDER_BIN, PATH, or standard install dirs."""
    if explicit_path:
        p = Path(explicit_path).expanduser()
        return p if p.is_file() else None

    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin:
        p = Path(env_bin).expanduser()
        if p.is_file():
            return p

    on_path = shutil.which("blender")
    if on_path:
        return Path(on_path)

    for candidate in _candidate_paths():
        if candidate.is_file():
            return candidate
    return None


def parse_blender_version(output_text: str) -> tuple[int, int, int] | None:
    match = re.search(r"Blender\s+(\d+)\.(\d+)(?:\.(\d+))?", output_text)
    if not match:
        return None
    return (int(match.group(1)), int(match.group(2)), int(match.group(3) or 0))


def check_blender_version(exe: Path) -> dict[str, Any]:
    proc = subprocess.run(
        [str(exe), "--version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )
    raw = (proc.stdout or "") + "\n" + (proc.stderr or "")
    parsed = parse_blender_version(raw)
    supported = parsed is not None and parsed >= MIN_BLENDER_VERSION
    return {
        "found": True,
        "executable": str(exe),
        "version": list(parsed) if parsed else None,
        "versionText": ".".join(map(str, parsed)) if parsed else raw.strip().splitlines()[0] if raw.strip() else "unknown",
        "supported": supported,
        "recommended": RECOMMENDED_VERSION,
        "exitCode": proc.returncode,
    }


def check_environment(explicit_path: str | Path | None = None) -> dict[str, Any]:
    exe = find_blender(explicit_path)
    if not exe:
        return {
            "found": False,
            "supported": False,
            "recommended": RECOMMENDED_VERSION,
            "setupDoc": SETUP_DOC,
            "message": (
                f"未检测到 Blender（推荐安装 Blender {RECOMMENDED_VERSION}）。"
                f"请设置 BLENDER_BIN 环境变量或将 blender 加入 PATH，安装与验证步骤见 {SETUP_DOC}。"
            ),
        }
    return check_blender_version(exe)


def run_blender_script(
    script_path: str | Path,
    script_args: list[str] | None = None,
    *,
    blender_path: str | Path | None = None,
    timeout: int = 300,
    cwd: str | Path | None = None,
) -> dict[str, Any]:
    env_info = check_environment(blender_path)
    if not env_info.get("found"):
        raise FileNotFoundError(env_info["message"])
    if not env_info.get("supported"):
        raise RuntimeError(
            f"检测到 Blender {env_info.get('versionText')}，但最低要求 >= {'.'.join(map(str, MIN_BLENDER_VERSION))}（推荐 {RECOMMENDED_VERSION}）。"
        )

    exe = env_info["executable"]
    cmd = [
        exe,
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        str(Path(script_path).resolve()),
        "--",
        *(script_args or []),
    ]
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )
    if proc.returncode != 0:
        tail = "\n".join((proc.stdout + "\n" + proc.stderr).splitlines()[-40:])
        raise RuntimeError(f"Blender exited with code {proc.returncode}:\n{tail}")
    return {
        "ok": True,
        "blender": env_info,
        "command": cmd,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Blender 4.2+ CLI runner for multi-style character builds")
    parser.add_argument("--check", action="store_true", help="Check Blender installation and print JSON status")
    parser.add_argument("--blender", help="Explicit path to blender executable")
    parser.add_argument("--project", help="Character project directory (contains character-spec.json & source/build_model.py)")
    parser.add_argument("--script", help="Run a Blender Python pipeline script directly instead of build_character.py")
    parser.add_argument("--mode", choices=["preview", "static", "rigged"], default="rigged")
    parser.add_argument("--render-views", action="store_true", help="Render 8-view turnaround + closeups")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("extra_args", nargs=argparse.REMAINDER, help="Arguments forwarded to --script after '--'")
    args = parser.parse_args(argv)

    if args.check:
        info = check_environment(args.blender)
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0 if info.get("found") and info.get("supported") else 1

    if args.script:
        script_path = Path(args.script).resolve()
        forwarded = [a for a in list(args.extra_args or []) if a != "--"]
        try:
            res = run_blender_script(script_path, forwarded, blender_path=args.blender, timeout=args.timeout)
            print(res["stdout"])
            return 0
        except Exception as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
            return 1

    if not args.project:
        parser.error("--project is required unless --check or --script is specified")

    build_script = Path(__file__).resolve().parent / "pipeline" / "build_character.py"
    script_args = ["--project", str(Path(args.project).resolve()), "--mode", args.mode]
    if args.render_views:
        script_args.append("--render-views")

    try:
        res = run_blender_script(build_script, script_args, blender_path=args.blender, timeout=args.timeout)
        print(res["stdout"])
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
