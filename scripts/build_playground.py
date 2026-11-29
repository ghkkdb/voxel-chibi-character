"""Unified offline playground packager supporting legacy HTML sources, raw GLBs, and v2 character specs."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import re
import struct
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
LEGACY_SCRIPTS = REPO_ROOT / "skills" / "voxel-chibi-character" / "scripts"
PLAYGROUND_TEMPLATE = REPO_ROOT / "skills" / "voxel-chibi-character" / "assets" / "playground" / "model-playground.html"
CORE_ARM_MOTION = REPO_ROOT / "core" / "runtime" / "arm-motion.mjs"
CORE_KB_CONTROLLER = REPO_ROOT / "core" / "runtime" / "keyboard-controller.mjs"

if str(LEGACY_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(LEGACY_SCRIPTS))

import build_playground as legacy_pg  # type: ignore  # noqa: E402


def _validate_glb_bytes(glb_bytes: bytes, label: str) -> None:
    if len(glb_bytes) < 28 or glb_bytes[:4] != b"glTF":
        raise ValueError(f"Expected valid GLB 2.0 file: {label}")
    json_len = struct.unpack_from("<I", glb_bytes, 12)[0]
    doc = json.loads(glb_bytes[20 : 20 + json_len].decode("utf-8"))
    for res in doc.get("buffers", []) + doc.get("images", []):
        if res.get("uri") and not str(res["uri"]).startswith("data:"):
            raise ValueError(f"{label} references external resource {res['uri']}; embed inside GLB first")


def _patch_playground_importmap(html_text: str) -> str:
    """Upgrade embedded playground HTML/CSS, arm-motion.mjs, keyboard-controller.mjs, and app.mjs."""
    arm_src = CORE_ARM_MOTION.read_text(encoding="utf-8")
    arm_src_pg = re.sub(r"from\s+['\"]three['\"]", "from 'pg/three/build/three.module.js'", arm_src)
    kb_src = CORE_KB_CONTROLLER.read_text(encoding="utf-8")
    kb_src_pg = re.sub(r"from\s+['\"]three['\"]", "from 'pg/three/build/three.module.js'", kb_src)
    kb_src_pg = re.sub(r"from\s+['\"]\./arm-motion\.mjs['\"]", "from 'pg/app/arm-motion.mjs'", kb_src_pg)

    hud_css = (
        ".control-hud{position:absolute;bottom:74px;left:50%;transform:translateX(-50%);"
        "padding:6px 14px;border-radius:999px;background:#fcfdf7ed;border:1px solid #dbe3d1;"
        "color:#3d4d35;font-size:12px;font-weight:600;box-shadow:0 6px 24px #33462e14;z-index:3;"
        "white-space:nowrap;pointer-events:none}"
        "body.blue-hour .control-hud{background:#132030ee;border-color:#3a516c;color:#d9e4ed}"
        ".single-mode .control-hud{left:calc((100% - 300px)/2)}"
        "@media(max-width:1050px){.single-mode .control-hud{left:calc((100% - 252px)/2)}}"
        "@media(max-width:760px){.control-hud{display:none!important}}"
        ".table-mode .control-hud{display:none}"
        "#manualControl.active,#singleManualControl.active{background:#e3eedf;border-color:#39785f;color:#275941;font-weight:700}"
        "body.blue-hour #manualControl.active,body.blue-hour #singleManualControl.active{background:#315256;border-color:#75b4a1;color:#d7f2dc}"
        "</style>"
    )
    html_out, hc1 = re.subn(r"</style>", lambda _m: hud_css, html_text, count=1)
    html_out, hc2 = re.subn(
        r'<button id="randomAll" class="active">自由漫游</button>',
        '<button id="randomAll" class="active">自由漫游</button><button id="manualControl">⌨ 键盘控制</button>',
        html_out,
        count=1,
    )
    html_out, hc3 = re.subn(
        r'<button data-action="bind">绑定姿态</button></div>',
        '<button data-action="bind">绑定姿态</button></div><button id="singleManualControl" style="width:100%;margin-top:6px">⌨ 键盘自主控制：关</button>',
        html_out,
        count=1,
    )
    html_out, hc4 = re.subn(
        r'<div class="bottom-tools">',
        '<div id="controlHud" class="control-hud" hidden></div><div class="bottom-tools">',
        html_out,
        count=1,
    )
    if (hc1, hc2, hc3, hc4) != (1, 1, 1, 1):
        raise RuntimeError(f"Unexpected playground HTML markup patch counts: {(hc1, hc2, hc3, hc4)}")

    pat = r'(<script type="importmap">)(.*?)(</script>)'
    m = re.search(pat, html_out, flags=re.S)
    if not m:
        raise ValueError("Playground template missing <script type='importmap'>")
    mapping = json.loads(m.group(2))
    imports = mapping["imports"]

    imports["pg/app/arm-motion.mjs"] = "data:text/javascript;base64," + base64.b64encode(arm_src_pg.encode("utf-8")).decode("ascii")
    imports["pg/app/keyboard-controller.mjs"] = "data:text/javascript;base64," + base64.b64encode(kb_src_pg.encode("utf-8")).decode("ascii")

    app_b64 = imports["pg/app/app.mjs"].split(",", 1)[1]
    app_js = base64.b64decode(app_b64).decode("utf-8")

    app_js_next, c1 = re.subn(
        r"import\s*\{\s*captureArmFrames\s*,\s*applyArmSwing\s*\}\s*from\s*['\"]pg/app/arm-motion\.mjs['\"]\s*;",
        "import {captureArmFrames,applyArmSwing,captureLegFrames,applyLegSwing,applyArmWave,captureBodyFrames,applyLocomotionPose} from 'pg/app/arm-motion.mjs';import {createKeyboardController} from 'pg/app/keyboard-controller.mjs';",
        app_js,
        count=1,
    )
    app_js_next, c2 = re.subn(
        r"new T\.CircleGeometry\(5,64\)",
        "new T.CircleGeometry(15,64)",
        app_js_next,
        count=1,
    )
    app_js_next, c3 = re.subn(
        r"e\.armFrames\s*=\s*captureArmFrames\(rig\s*,\s*n\s*=>\s*bone\(e\s*,\s*n\)\s*\)\s*;",
        "e.armFrames=captureArmFrames(rig,n=>bone(e,n));e.legFrames=captureLegFrames(rig,n=>bone(e,n));e.bodyFrames=captureBodyFrames(rig,n=>bone(e,n));e.locoBlend=0;e.runBlend=0;e.locomotion=null;e.wasLoco=false;",
        app_js_next,
        count=1,
    )
    set_action_repl = (
        "function setAction(e,action){"
        "const prev=e.state;"
        "if(['run','walk'].includes(action)&&!e.hasRun)action='idle';"
        "const stayGait=['idle','walk','run'].includes(prev)&&['idle','walk','run'].includes(action)&&e.hasRun;"
        "if(!stayGait)e.physicsReset=true;"
        "e.state=action;e.actionTime=0;"
        "if(!stayGait){e.gaitTime=0;e.locoBlend=0;e.rig.position.copy(e.rest[0][1]);}"
        "if(action==='bind'){resetPose(e);}"
        "else if(action.startsWith('clip:')){playClip(e,action.slice(5));}"
        "else if(!stayGait){playClip(e,e.clips.find(c=>/idle/i.test(c.name))?.name??'');}"
        "else if(action==='idle'&&!e.locomotion?.active){const idle=e.clips.find(c=>/idle/i.test(c.name));if(idle){e.mixer.stopAllAction();e.mixer.clipAction(idle).reset().play();}}"
        "if(action==='drop'||action==='jump'){e.dropHeight=Number($('dropHeight').value)||6;frameSingle(e,'three',e.dropHeight*e.scale);}"
        "if(mode==='single'&&selected===e)syncInspectorState();"
        "}"
    )
    app_js_next, c_set = re.subn(
        r"function setAction\(e,action\)\{.*?if\(mode==='single'&&selected===e\)syncInspectorState\(\);\s*\}",
        lambda _m: set_action_repl,
        app_js_next,
        count=1,
        flags=re.S,
    )
    motion_pose_repl = (
        "function motionPose(e,t,kind,dt){"
        "const b={armFrames:e.armFrames,legFrames:e.legFrames,bodyFrames:e.bodyFrames,restPos:e.rest[0][1]};"
        "if(e.locomotion?.active){applyLocomotionPose(e.rig,b,e.locomotion);return;}"
        "const step=dt||1/120;"
        "e.locoBlend=Math.min(1,(e.locoBlend??0)+step*7.5);"
        "const tr=kind==='run'?1:0;"
        "e.runBlend=(e.runBlend??tr)+(tr-(e.runBlend??tr))*Math.min(1,step*6.5);"
        "const phase=t*(9.2+2.4*e.runBlend);"
        "applyLocomotionPose(e.rig,b,{phase,runBlend:e.runBlend,speedBlend:e.locoBlend,time:t});"
        "}"
    )
    app_js_next, c4 = re.subn(
        r"function motionPose\(e,t,kind\)\{.*?e\.rig\.position\.y=e\.rest\[0\]\[1\]\.y\+\(kind==='walk'\?\.025:\.055\)\*\(1-Math\.cos\(phase\*2\)\);\s*\}",
        lambda _m: motion_pose_repl,
        app_js_next,
        count=1,
        flags=re.S,
    )
    update_actor_repl = (
        "if(e.locomotion?.active&&['idle','walk','run'].includes(e.state)){e.wasLoco=true;motionPose(e,e.gaitTime,e.state,dt);}"
        "else{if(e.wasLoco){e.wasLoco=false;e.rig.position.copy(e.rest[0][1]);if(e.state==='idle'){const idle=e.clips.find(c=>/idle/i.test(c.name));if(idle){e.mixer.stopAllAction();e.mixer.clipAction(idle).reset().play();}else resetPose(e);}}"
        "if(e.state==='run'||e.state==='walk'){e.gaitTime+=dt*(e.state==='walk'?(e.walkRate??1):1);motionPose(e,e.gaitTime,e.state,dt);}else{e.locoBlend=0;}}"
    )
    app_js_next, c_upd = re.subn(
        r"if\(e\.state==='run'\|\|e\.state==='walk'\)\{e\.gaitTime\+=dt\*\(e\.state==='walk'\?\(e\.walkRate\?\?1\):1\);motionPose\(e,e\.gaitTime,e\.state\);\}",
        lambda _m: update_actor_repl,
        app_js_next,
        count=1,
    )
    app_js_next, c5 = re.subn(
        r"if\s*\(\s*e\.state\s*===\s*'wave'\s*\)\s*\{[^}]*\}",
        "if(e.state==='wave'){applyArmWave(e.rig,e.armFrames,e.actionTime);}",
        app_js_next,
        count=1,
    )
    kb_init = (
        "const keyboardActor=()=>mode==='single'?selected:(selected&&selected.display?selected:entries.find(x=>x.display)||entries[0]||null);"
        "const keyboard=createKeyboardController({"
        "getActor:keyboardActor,"
        "getMode:()=>mode,"
        "getBounds:()=>mode==='single'?{type:'circle',radius:13.5}:{type:'box',minX:-(worldRadius-1.5),maxX:worldRadius-1.5,minZ:-(worldRadius-1.5),maxZ:worldRadius-1.5},"
        "getCamera:()=>camera,"
        "getControls:()=>controls,"
        "setAction:(a,act)=>{settings.paused=false;setAction(a,act);},"
        "kickPhysics,"
        "onReset:a=>{a.slot.position.set(0,0,0);a.slot.rotation.y=0;mode==='single'?frameSingle(a):frameAll();},"
        "onSyncCrowd:a=>{const ag=crowd.agents.get(a.id);if(ag){ag.x=a.slot.position.x;ag.z=a.slot.position.z;ag.vx=0;ag.vz=0;}},"
        "onToggle:()=>{if(keyboard.isEnabled()){settings.paused=false;}refreshUI();}"
        "});"
    )
    app_js_next, c6 = re.subn(
        r"function\s+updateCrowd\(dt\)\{\s*const\s+active=new Set\(entries\.filter\(e=>e\.display&&e\.hasRun\)\.map\(e=>e\.id\)\);crowd\.update\(dt,active\);\s*for\(const e of entries\)\{const a=crowd\.agents\.get\(e\.id\);if\(!a\|\|!active\.has\(e\.id\)\)continue;",
        lambda _m: kb_init + "function updateCrowd(dt){const active=new Set(entries.filter(e=>e.display&&e.hasRun).map(e=>e.id));crowd.update(dt,active);for(const e of entries){const a=crowd.agents.get(e.id);if(!a||!active.has(e.id))continue;if(keyboard.isEnabled()&&e===keyboardActor())continue;",
        app_js_next,
        count=1,
        flags=re.S,
    )
    app_js_next, c7 = re.subn(
        r"const\s+gridSize=mode==='single'\?14:",
        "const gridSize=mode==='single'?30:",
        app_js_next,
        count=1,
    )
    app_js_next, c8 = re.subn(
        r"\$\('randomAll'\)\.classList\.toggle\('active',settings\.random\);",
        "$('randomAll').classList.toggle('active',settings.random);const kbOn=keyboard.isEnabled()&&mode!=='table';$('manualControl').classList.toggle('active',kbOn);$('manualControl').textContent=kbOn?'⌨ 键盘控制：开':'⌨ 键盘控制';$('singleManualControl').classList.toggle('active',kbOn);$('singleManualControl').textContent=kbOn?'⌨ 键盘自主控制：开':'⌨ 键盘自主控制：关';$('controlHud').hidden=!kbOn||!entries.length;$('controlHud').textContent=keyboard.getStatusLabel();",
        app_js_next,
        count=1,
    )
    app_js_next, c9 = re.subn(
        r"\$\('randomAll'\)\.onclick=\(\)=>\{[^}]*\};",
        lambda m: m.group(0) + "$('manualControl').onclick=$('singleManualControl').onclick=()=>keyboard.setEnabled(!keyboard.isEnabled());",
        app_js_next,
        count=1,
    )
    app_js_next, c10 = re.subn(
        r"if\(mode==='playground'&&settings\.random\)updateCrowd\(1/120\);for\(const e of entries\)",
        "if(mode==='playground'&&settings.random)updateCrowd(1/120);keyboard.update(1/120);for(const e of entries)",
        app_js_next,
        count=1,
    )
    app_js_next, c11 = re.subn(
        r"renderer,camera,controls,scene,ready:true\};",
        "renderer,camera,controls,scene,keyboard,ready:true};",
        app_js_next,
        count=1,
    )

    counts = (c1, c2, c3, c_set, c4, c_upd, c5, c6, c7, c8, c9, c10, c11)
    if counts != (1,) * 13:
        raise RuntimeError(f"Unexpected pg/app/app.mjs patch counts: {counts}")

    imports["pg/app/app.mjs"] = "data:text/javascript;base64," + base64.b64encode(app_js_next.encode("utf-8")).decode("ascii")
    return re.sub(pat, lambda match: match.group(1) + json.dumps(mapping) + match.group(3), html_out, flags=re.S)


def build_from_spec(output: Path, title: str, spec_path: Path, glb_path: Path | None = None) -> Path:
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    char_id = spec["id"]
    if glb_path is None:
        out_dir = spec_path.parent / "output"
        rigged = out_dir / f"{char_id}-rigged.glb"
        static = out_dir / f"{char_id}.glb"
        glb_path = rigged if rigged.is_file() else static
    if not glb_path.is_file():
        raise FileNotFoundError(f"GLB file not found: {glb_path}")

    glb_bytes = glb_path.read_bytes()
    _validate_glb_bytes(glb_bytes, glb_path.name)
    encoded = base64.b64encode(glb_bytes).decode("ascii")

    record: dict[str, object] = {
        "name": title or spec.get("label") or char_id,
        "source": glb_path.name,
        "glb": encoded,
        "palette": spec.get("palette") or {},
        "styleId": spec.get("styleId"),
        "renderProfile": spec.get("renderProfile"),
        "expression": None,
        "physics": None,
    }
    if spec.get("standardPhysics") and spec["standardPhysics"].get("bones"):
        record["standardPhysics"] = spec["standardPhysics"]

    payload = {
        "version": 1,
        "models": [record],
        "settings": {"scene": "studio", "random": False},
        "openSingle": True,
    }
    template = _patch_playground_importmap(PLAYGROUND_TEMPLATE.read_text(encoding="utf-8"))
    output.parent.mkdir(parents=True, exist_ok=True)
    rendered = re.sub(
        r'(<script id="library-data" type="application/json">).*?(</script>)',
        lambda m: m[1] + json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c") + m[2],
        template,
        flags=re.S,
    )
    output.write_text(rendered, encoding="utf-8")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="Unified offline playground packager")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--source-html", type=Path)
    group.add_argument("--glb", type=Path)
    group.add_argument("--spec", type=Path, help="v2 character-spec.json (auto-injects standardPhysics & metadata)")
    parser.add_argument("--glb-override", type=Path, help="Explicit GLB path when using --spec")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--title", required=True)
    args = parser.parse_args()

    if args.spec:
        out = build_from_spec(args.output.resolve(), args.title, args.spec.resolve(), args.glb_override.resolve() if args.glb_override else None)
        print(str(out))
        return 0

    print(legacy_pg.build(args.output.resolve(), args.title, args.source_html, args.glb))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
