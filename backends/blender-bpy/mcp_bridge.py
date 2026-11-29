"""Optional live-Blender / MCP reload helper using the exact same clean rebuild pipeline."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

_BACKEND_ROOT = Path(__file__).resolve().parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from pipeline.build_character import execute_build


def reload_project(project_dir: str | Path, mode: str = "preview", render_views: bool = False) -> dict[str, Any]:
    """Rebuild the project from a clean scene inside an active Blender GUI/MCP session."""
    return execute_build(Path(project_dir).resolve(), mode=mode, render_views=render_views)
