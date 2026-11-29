import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { copyDirSync } from '../core/utils/fs-copy.mjs';

const ROOT = path.resolve(fileURLToPath(new URL('../', import.meta.url)));

function parseArgs(argv) {
  const positionals = [];
  let styleId = 'clay-chibi';
  let preview = false;
  let menuActions = false;

  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--style') styleId = argv[++i];
    else if (a.startsWith('--style=')) styleId = a.slice(8);
    else if (a === '--preview') preview = true;
    else if (a === '--menu-actions') menuActions = true;
    else if (a.startsWith('-')) throw new Error(`Unknown option: ${a}`);
    else positionals.push(a);
  }

  const [target, id, label, port = '4192'] = positionals;
  if (!target || !id || !label || !/^[a-z][a-z0-9-]*$/.test(id) || !/^\d+$/.test(port) || +port < 1024 || +port > 65535) {
    throw new Error(
      'Usage: node scripts/scaffold-character.mjs <new-project> <slug> <display-name> [port 1024..65535] [--style clay-chibi|voxel-chibi] [--preview] [--menu-actions]'
    );
  }
  return { target, id, label, port, styleId, preview, menuActions };
}

function buildStarterScript(styleId, baselineRel) {
  return `"""Starter ${styleId} character model script for headless blender-bpy pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kits.base_humanoid import build_base_humanoid, compute_joint_positions
from kits.garment_kit import (
    build_apron_with_bow,
    build_chunky_boots,
    build_cropped_pants,
    build_rolled_sleeve_shirt,
)
from kits.hair_kit import build_hair_cap, create_hair_clump
from kits.material_kit import create_clay_material


def build_character(spec: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    repo_root = Path(context["repoRoot"])
    baseline_path = repo_root / "${baselineRel.replaceAll('\\', '/')}"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    master_ctx = context.get("baseMaster")
    if master_ctx and isinstance(master_ctx.get("baseline"), dict):
        baseline = {**baseline, **master_ctx["baseline"]}

    pal = {**baseline.get("defaultPalette", {}), **spec.get("palette", {})}
    skin_mat = create_clay_material("Mat_Skin", pal["skin"], roughness=0.76, subsurface=0.05)
    hair_mat = create_clay_material("Mat_Hair", pal["hair"], roughness=0.78, subsurface=0.02)
    shirt_mat = create_clay_material("Mat_Shirt", pal["shirt"], roughness=0.82, subsurface=0.02)
    apron_mat = create_clay_material("Mat_Apron", pal["apron"], roughness=0.82, subsurface=0.02)
    pants_mat = create_clay_material("Mat_Pants", pal["pants"], roughness=0.82, subsurface=0.02)
    boot_mat = create_clay_material("Mat_Boot", pal["boot"], roughness=0.74, subsurface=0.01)
    sole_mat = create_clay_material("Mat_Sole", pal["sole"], roughness=0.85, subsurface=0.0)
    eye_mat = create_clay_material("Mat_Eye", pal["eye"], roughness=0.55, subsurface=0.0)
    brow_mat = create_clay_material("Mat_Brow", pal["brow"], roughness=0.78, subsurface=0.0)
    blush_mat = create_clay_material("Mat_Blush", pal["blush"], roughness=0.82, subsurface=0.02)
    mouth_mat = create_clay_material("Mat_Mouth", pal["mouth"], roughness=0.78, subsurface=0.0)

    if master_ctx is not None:
        metrics = compute_joint_positions(baseline)
        H = metrics["height"]
        j = metrics["joints"]
        hrx = metrics["headWidth"] * 0.50
        hry = metrics["headDepth"] * 0.50
        hrz = (H - j["head"]["head"][2]) * 0.44
        hc = (0.0, -0.01 * H, metrics["headCenterZ"])
        meshes = [master_ctx["baseBody"]]
        if master_ctx.get("faceFeatures") is not None:
            meshes.append(master_ctx["faceFeatures"])
    else:
        humanoid = build_base_humanoid(
            baseline,
            skin_mat=skin_mat,
            eye_mat=eye_mat,
            brow_mat=brow_mat,
            blush_mat=blush_mat,
            mouth_mat=mouth_mat,
        )
        metrics = humanoid["metrics"]
        H = metrics["height"]
        hc = humanoid["headCenter"]
        hrx, hry, hrz = humanoid["headRadii"]
        meshes = list(humanoid["parts"].values())

    meshes.append(build_hair_cap("Hair_Cap", hc, (hrx, hry, hrz), hair_mat, scale_mul=(1.10, 1.10, 1.09)))
    bang_defs = [
        ("Hair_Bang_CenterL", [(-0.004 * H, hc[1] - hry * 0.42, hc[2] + hrz * 1.04, 1.18), (-0.075 * H, hc[1] - hry * 0.98, hc[2] + hrz * 0.64, 1.08), (-0.145 * H, hc[1] - hry * 0.88, hc[2] + hrz * 0.26, 0.34)]),
        ("Hair_Bang_CenterR", [(0.008 * H, hc[1] - hry * 0.45, hc[2] + hrz * 1.04, 1.16), (0.082 * H, hc[1] - hry * 0.98, hc[2] + hrz * 0.60, 1.04), (0.140 * H, hc[1] - hry * 0.88, hc[2] + hrz * 0.24, 0.34)]),
        ("Hair_Bang_Sweep", [(-0.015 * H, hc[1] - hry * 0.56, hc[2] + hrz * 1.02, 1.12), (0.025 * H, hc[1] - hry * 1.04, hc[2] + hrz * 0.54, 0.92), (0.052 * H, hc[1] - hry * 0.98, hc[2] + hrz * 0.32, 0.30)]),
    ]
    for hname, pts in bang_defs:
        meshes.append(create_hair_clump(hname, pts, hair_mat, bevel_depth=0.040 * H))

    for side, sign in (("L", 1.0), ("R", -1.0)):
        meshes.append(
            create_hair_clump(
                f"Hair_Side_{side}",
                [
                    (sign * hrx * 0.68, hc[1] - hry * 0.08, hc[2] + hrz * 0.90, 1.04),
                    (sign * hrx * 1.06, hc[1] - hry * 0.20, hc[2] + hrz * 0.42, 0.94),
                    (sign * hrx * 1.05, hc[1] - hry * 0.14, hc[2] + hrz * 0.12, 0.30),
                ],
                hair_mat,
                bevel_depth=0.040 * H,
            )
        )
        meshes.append(
            create_hair_clump(
                f"Hair_Back_{side}",
                [
                    (sign * hrx * 0.44, hc[1] + hry * 0.64, hc[2] + hrz * 0.70, 1.18),
                    (sign * hrx * 0.56, hc[1] + hry * 1.02, hc[2] + hrz * 0.10, 1.08),
                    (sign * hrx * 0.42, hc[1] + hry * 0.94, hc[2] - hrz * 0.50, 0.38),
                ],
                hair_mat,
                bevel_depth=0.052 * H,
                weight_group=f"hair_back_{side}",
            )
        )
    meshes.append(
        create_hair_clump(
            "Hair_Back_Center",
            [
                (0.0, hc[1] + hry * 0.68, hc[2] + hrz * 0.72, 1.16),
                (0.010 * H, hc[1] + hry * 1.05, hc[2] + hrz * 0.12, 1.08),
                (-0.008 * H, hc[1] + hry * 0.96, hc[2] - hrz * 0.52, 0.40),
            ],
            hair_mat,
            bevel_depth=0.052 * H,
        )
    )

    meshes.extend(build_rolled_sleeve_shirt(metrics, shirt_mat))
    meshes.extend(build_apron_with_bow(metrics, apron_mat))
    meshes.extend(build_cropped_pants(metrics, pants_mat))
    meshes.extend(build_chunky_boots(metrics, boot_mat, sole_mat))

    secondary_bones = [
        {
            "name": "hair_back_L",
            "parent": "head",
            "head": [hrx * 0.45, hc[1] + hry * 0.72, hc[2] + hrz * 0.25],
            "tail": [hrx * 0.45, hc[1] + hry * 0.90, hc[2] - hrz * 0.35],
            "stiffness": 95,
            "damping": 14,
            "maxAngle": 0.18,
        },
        {
            "name": "hair_back_R",
            "parent": "head",
            "head": [-hrx * 0.45, hc[1] + hry * 0.72, hc[2] + hrz * 0.25],
            "tail": [-hrx * 0.45, hc[1] + hry * 0.90, hc[2] - hrz * 0.35],
            "stiffness": 95,
            "damping": 14,
            "maxAngle": 0.18,
        },
    ]
    return {"meshes": meshes, "baseline": baseline, "secondaryBones": secondary_bones}
`;
}

function buildPreviewServer(port) {
  return `import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(fileURLToPath(new URL('../', import.meta.url)));
const port = Number(process.env.PORT || ${port});
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.css': 'text/css; charset=utf-8'
};

http.createServer((req, res) => {
  const reqPath = decodeURIComponent((req.url || '/').split('?')[0]);
  if (reqPath === '/') {
    res.writeHead(302, { Location: '/preview/index.html' });
    res.end();
    return;
  }
  const full = path.resolve(root, '.' + reqPath);
  if (!full.startsWith(root + path.sep) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) {
    res.writeHead(404);
    res.end('Not found');
    return;
  }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(full)] || 'application/octet-stream' });
  fs.createReadStream(full).pipe(res);
}).listen(port, '127.0.0.1', () => console.log('Preview server: http://localhost:' + port + '/preview/index.html'));
`;
}

export function scaffoldCharacter(opts) {
  const stylePath = path.join(ROOT, 'styles', opts.styleId, 'style.json');
  if (!fs.existsSync(stylePath)) {
    throw new Error(`Unknown style "${opts.styleId}". Available styles: ${fs.readdirSync(path.join(ROOT, 'styles')).join(', ')}`);
  }
  const styleCfg = JSON.parse(fs.readFileSync(stylePath, 'utf8'));

  if (styleCfg.backend === 'three-procedural') {
    const legacyArgs = [opts.target, opts.id, opts.label, opts.port];
    if (opts.preview) legacyArgs.push('--preview');
    else if (opts.menuActions) legacyArgs.push('--menu-actions');
    const out = execFileSync(
      process.execPath,
      [path.join(ROOT, 'skills/voxel-chibi-character/scripts/scaffold.mjs'), ...legacyArgs],
      { encoding: 'utf8' }
    );
    return JSON.parse(out.trim().splitlines?.().at(-1) || out.trim());
  }

  const outDir = path.resolve(opts.target);
  if (fs.existsSync(outDir)) {
    throw new Error(`Target already exists; choose a new directory: ${outDir}`);
  }

  const baselineFile = styleCfg.baseline || 'styles/clay-chibi/assets/clay-chibi-baseline.json';
  const baselineAbs = path.join(ROOT, baselineFile);
  const baselineData = fs.existsSync(baselineAbs) ? JSON.parse(fs.readFileSync(baselineAbs, 'utf8')) : {};

  fs.mkdirSync(path.join(outDir, 'source'), { recursive: true });
  fs.mkdirSync(path.join(outDir, 'output'), { recursive: true });
  fs.mkdirSync(path.join(outDir, 'preview'), { recursive: true });

  // Copy style-agnostic runtime & bundled Three.js
  copyDirSync(path.join(ROOT, 'core/runtime'), path.join(outDir, 'preview'));
  fs.renameSync(path.join(outDir, 'preview/universal-viewer.html'), path.join(outDir, 'preview/index.html'));
  fs.renameSync(path.join(outDir, 'preview/universal-viewer.mjs'), path.join(outDir, 'preview/viewer.mjs'));
  fs.writeFileSync(path.join(outDir, 'preview/server.mjs'), buildPreviewServer(opts.port), 'utf8');
  copyDirSync(path.join(ROOT, 'skills/voxel-chibi-character/assets/dependencies/three'), path.join(outDir, 'node_modules/three'));

  const buildMode = opts.preview ? 'preview' : 'rigged';
  const runnerPath = path.join(ROOT, 'backends/blender-bpy/runner.py').replaceAll('\\', '/');
  const validatorPath = path.join(ROOT, 'core/validation/validate-glb-contract.mjs').replaceAll('\\', '/');
  const buildHtmlPath = path.join(ROOT, 'scripts/build_html.py').replaceAll('\\', '/');
  const buildPlayPath = path.join(ROOT, 'scripts/build_playground.py').replaceAll('\\', '/');

  const spec = {
    schemaVersion: 2,
    id: opts.id,
    label: opts.label,
    styleId: opts.styleId,
    backend: 'blender-bpy',
    styleBaseline: baselineData.id || `${opts.styleId}-default`,
    renderProfile: styleCfg.renderProfile || 'clay-matte',
    reference: null,
    identityFeatures: [],
    partStructure: [],
    palette: baselineData.defaultPalette || {},
    scopeReview: { kept: [], excluded: [], explicitlyRequestedProps: [], basis: 'Pending reference review' },
    revisionState: {
      schemaVersion: 1,
      currentModel: null,
      adoptedModel: null,
      requirements: [],
      decisions: [],
      openIssues: [],
      lastCheck: null
    },
    iteration: { changed: [], preserved: [], affected: [] },
    delivery: {
      mode: opts.preview ? 'preview' : 'final',
      status: opts.preview ? 'appearance-preview' : 'pending'
    },
    expressions: {
      driver: styleCfg.expressionDriver || 'morph-target',
      template: `${opts.styleId}-default`,
      default: 'Normal',
      autoBlink: !opts.preview,
      targetMesh: 'Face_Features',
      bakedInGlb: !opts.preview
    },
    dynamics: {
      mode: opts.preview ? 'static' : 'lightweight',
      requiredByDefault: !opts.preview,
      selected: [],
      omitted: []
    },
    standardPhysics: null,
    menuActions: Boolean(opts.menuActions),
    limitations: [
      'Template scaffolded; customize source/build_model.py from character reference before final acceptance.',
      'Requires Blender 4.2 LTS+ to build GLBs and turnaround renders.'
    ]
  };

  fs.writeFileSync(path.join(outDir, 'character-spec.json'), JSON.stringify(spec, null, 2) + '\n', 'utf8');
  fs.writeFileSync(path.join(outDir, 'source/build_model.py'), buildStarterScript(opts.styleId, baselineFile), 'utf8');

  const glbFile = opts.preview ? `output/${opts.id}.glb` : `output/${opts.id}-rigged.glb`;
  const pkg = {
    name: `${opts.id}-${opts.styleId}`,
    private: true,
    type: 'module',
    scripts: {
      'check:blender': `python -X utf8 "${runnerPath}" --check`,
      build: `python -X utf8 "${runnerPath}" --project . --mode ${buildMode}`,
      'build:preview': `python -X utf8 "${runnerPath}" --project . --mode preview --render-views`,
      render: `python -X utf8 "${runnerPath}" --project . --mode ${buildMode} --render-views`,
      validate: `node "${validatorPath}" "${glbFile}" --style ${opts.styleId} --spec character-spec.json --mode ${buildMode}`,
      pack: `python -X utf8 "${buildHtmlPath}" --project . --output "output/${opts.id}.html" --title "${opts.label}"`,
      'pack:playground': `python -X utf8 "${buildPlayPath}" --spec character-spec.json --glb-override "${glbFile}" --output "output/${opts.id}-playground.html" --title "${opts.label}"`,
      start: 'node preview/server.mjs'
    },
    dependencies: {
      three: '0.180.0'
    }
  };
  fs.writeFileSync(path.join(outDir, 'package.json'), JSON.stringify(pkg, null, 2) + '\n', 'utf8');

  return {
    project: outDir,
    styleId: opts.styleId,
    backend: 'blender-bpy',
    mode: buildMode,
    preview: `http://localhost:${opts.port}/preview/index.html`,
    next: 'Edit source/build_model.py and character-spec.json, run `npm run render` (requires Blender 4.2 LTS+), inspect output/renders/, then run `npm run validate` and `npm run pack`.'
  };
}

if (process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url))) {
  const info = scaffoldCharacter(parseArgs(process.argv.slice(2)));
  console.log(JSON.stringify(info, null, 2));
}
