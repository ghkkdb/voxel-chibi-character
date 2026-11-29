import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const CORE_DIR = path.resolve(fileURLToPath(new URL('../', import.meta.url)));
const REPO_ROOT = path.resolve(CORE_DIR, '..');

function loadJson(filePath) {
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

function normalizeBoneName(name) {
  return String(name || '').toLowerCase().replace(/[._\-\s]/g, '');
}

const COMP_SIZES = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
const TYPE_COUNTS = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT2: 4, MAT3: 9, MAT4: 16 };

function readAccessorArray(glbJson, binBuf, accessorIndex) {
  const acc = glbJson.accessors?.[accessorIndex];
  if (!acc) throw new Error(`Missing accessor ${accessorIndex}`);
  if (acc.bufferView === undefined) {
    return new Float32Array(acc.count * TYPE_COUNTS[acc.type]);
  }
  const bv = glbJson.bufferViews[acc.bufferView];
  const compCount = TYPE_COUNTS[acc.type];
  const compBytes = COMP_SIZES[acc.componentType];
  const stride = bv.byteStride || (compCount * compBytes);
  const baseOffset = (bv.byteOffset || 0) + (acc.byteOffset || 0);
  const out = new Float32Array(acc.count * compCount);

  for (let i = 0; i < acc.count; i++) {
    const start = baseOffset + i * stride;
    for (let c = 0; c < compCount; c++) {
      const p = start + c * compBytes;
      let v = 0;
      if (acc.componentType === 5126) v = binBuf.readFloatLE(p);
      else if (acc.componentType === 5123) v = acc.normalized ? binBuf.readUInt16LE(p) / 65535 : binBuf.readUInt16LE(p);
      else if (acc.componentType === 5121) v = acc.normalized ? binBuf.readUInt8(p) / 255 : binBuf.readUInt8(p);
      else if (acc.componentType === 5125) v = binBuf.readUInt32LE(p);
      else if (acc.componentType === 5122) v = acc.normalized ? Math.max(-1, binBuf.readInt16LE(p) / 32767) : binBuf.readInt16LE(p);
      else if (acc.componentType === 5120) v = acc.normalized ? Math.max(-1, binBuf.readInt8(p) / 127) : binBuf.readInt8(p);
      out[i * compCount + c] = v;
    }
  }
  return out;
}

export function parseGlbBinary(filePath) {
  const buf = fs.readFileSync(filePath);
  if (buf.byteLength < 28) throw new Error('File too small to be a valid GLB');
  const magic = buf.toString('ascii', 0, 4);
  if (magic !== 'glTF') throw new Error(`Invalid GLB magic: ${magic}`);
  const version = buf.readUInt32LE(4);
  if (version !== 2) throw new Error(`Unsupported glTF version: ${version}`);
  const declaredLen = buf.readUInt32LE(8);
  if (declaredLen !== buf.byteLength) {
    throw new Error(`GLB length mismatch: header=${declaredLen}, actual=${buf.byteLength}`);
  }
  const jsonLen = buf.readUInt32LE(12);
  const jsonType = buf.readUInt32LE(16);
  if (jsonType !== 0x4e4f534a || 20 + jsonLen > buf.byteLength) {
    throw new Error('Corrupt GLB JSON chunk');
  }
  const json = JSON.parse(buf.subarray(20, 20 + jsonLen).toString('utf8'));
  let bin = Buffer.alloc(0);
  const binHeaderOffset = 20 + jsonLen;
  if (binHeaderOffset + 8 <= buf.byteLength) {
    const binLen = buf.readUInt32LE(binHeaderOffset);
    const binType = buf.readUInt32LE(binHeaderOffset + 4);
    if (binType !== 0x004e4942 || binHeaderOffset + 8 + binLen > buf.byteLength) {
      throw new Error('Corrupt GLB BIN chunk');
    }
    bin = buf.subarray(binHeaderOffset + 8, binHeaderOffset + 8 + binLen);
  }
  return { json, bin, byteLength: buf.byteLength };
}

export function validateGlbContract(glbPath, options = {}) {
  const contract = loadJson(path.join(CORE_DIR, 'contracts/skeleton-contract.json'));
  const styleId = options.styleId || null;
  let styleConfig = null;
  if (styleId) {
    const stylePath = path.join(REPO_ROOT, 'styles', styleId, 'style.json');
    if (!fs.existsSync(stylePath)) {
      throw new Error(`Unknown style pack: ${styleId} (missing ${stylePath})`);
    }
    styleConfig = loadJson(stylePath);
  }
  const spec = options.specPath ? loadJson(options.specPath) : null;
  const mode = options.mode || (spec?.delivery?.mode === 'preview' || spec?.dynamics?.mode === 'static' ? 'static' : 'rigged');

  const errors = [];
  const warnings = [];
  const { json, bin, byteLength } = parseGlbBinary(glbPath);

  // 1. Self-contained resources check
  for (const res of [...(json.buffers || []), ...(json.images || [])]) {
    if (res.uri && !res.uri.startsWith('data:')) {
      errors.push(`External resource URI found (must be embedded in GLB): ${res.uri}`);
    }
  }
  const unsupportedExts = (json.extensionsRequired || []).filter(ext =>
    ['KHR_draco_mesh_compression', 'EXT_meshopt_compression', 'KHR_texture_basisu'].includes(ext)
  );
  if (unsupportedExts.length) {
    errors.push(`Unsupported required compression extensions for offline viewer: ${unsupportedExts.join(', ')}`);
  }

  // 2. Geometry stats & bounds
  let triangles = 0;
  let vertices = 0;
  let primitiveCount = 0;
  const morphTargets = new Set();
  const bbMin = [Infinity, Infinity, Infinity];
  const bbMax = [-Infinity, -Infinity, -Infinity];
  let maxWeightError = 0;
  let maxJointIndex = -1;
  let skinnedPrimitives = 0;

  for (const mesh of (json.meshes || [])) {
    for (const prim of (mesh.primitives || [])) {
      primitiveCount++;
      const posIdx = prim.attributes?.POSITION;
      if (posIdx === undefined) {
        errors.push(`Primitive in mesh "${mesh.name || '?'}" lacks POSITION attribute`);
        continue;
      }
      const posAcc = json.accessors[posIdx];
      vertices += posAcc.count;
      if (Array.isArray(posAcc.min) && Array.isArray(posAcc.max)) {
        for (let i = 0; i < 3; i++) {
          bbMin[i] = Math.min(bbMin[i], posAcc.min[i]);
          bbMax[i] = Math.max(bbMax[i], posAcc.max[i]);
        }
      } else {
        const arr = readAccessorArray(json, bin, posIdx);
        for (let i = 0; i < arr.length; i += 3) {
          for (let a = 0; a < 3; a++) {
            bbMin[a] = Math.min(bbMin[a], arr[i + a]);
            bbMax[a] = Math.max(bbMax[a], arr[i + a]);
          }
        }
      }
      triangles += prim.indices !== undefined ? json.accessors[prim.indices].count / 3 : posAcc.count / 3;

      const targetNames = mesh.extras?.targetNames || prim.extras?.targetNames || [];
      for (const t of targetNames) morphTargets.add(String(t));

      if (prim.attributes?.WEIGHTS_0 !== undefined && prim.attributes?.JOINTS_0 !== undefined) {
        skinnedPrimitives++;
        const weights = readAccessorArray(json, bin, prim.attributes.WEIGHTS_0);
        const joints = readAccessorArray(json, bin, prim.attributes.JOINTS_0);
        for (let i = 0; i < weights.length; i += 4) {
          const sum = weights[i] + weights[i + 1] + weights[i + 2] + weights[i + 3];
          maxWeightError = Math.max(maxWeightError, Math.abs(sum - 1));
          for (let j = 0; j < 4; j++) {
            if (weights[i + j] > 0) maxJointIndex = Math.max(maxJointIndex, joints[i + j]);
          }
        }
      }
    }
  }

  if (!Number.isFinite(bbMin[1]) || !Number.isFinite(bbMax[1])) {
    errors.push('No valid geometry bounds found in GLB');
  }
  const size = bbMax.map((v, i) => v - bbMin[i]);
  const height = size[1];
  const centerX = (bbMin[0] + bbMax[0]) / 2;

  if (height <= 0 || !Number.isFinite(height)) {
    errors.push(`Invalid model height: ${height}`);
  } else {
    const groundTol = contract.coordinates.gltf.groundToleranceRatio * height;
    if (Math.abs(bbMin[1]) > groundTol) {
      errors.push(`Model is not grounded near y=0 (minY=${bbMin[1].toFixed(4)}, tolerance=±${groundTol.toFixed(4)})`);
    }
    const centerTol = contract.coordinates.gltf.centerXToleranceRatio * height;
    if (Math.abs(centerX) > centerTol) {
      warnings.push(`Model X center is off-axis (centerX=${centerX.toFixed(4)}, tolerance=±${centerTol.toFixed(4)})`);
    }
  }

  // 3. Budget checks from style.json
  const budgets = styleConfig?.budgets;
  if (budgets) {
    if (budgets.maxTriangles && triangles > budgets.maxTriangles) {
      errors.push(`Triangle count ${Math.round(triangles)} exceeds ${styleId} budget ${budgets.maxTriangles}`);
    }
    if (budgets.maxGlbBytes && byteLength > budgets.maxGlbBytes) {
      errors.push(`GLB size ${byteLength} bytes exceeds ${styleId} budget ${budgets.maxGlbBytes} bytes`);
    }
    if (budgets.maxMaterials && (json.materials?.length || 0) > budgets.maxMaterials) {
      errors.push(`Material count ${json.materials?.length || 0} exceeds ${styleId} budget ${budgets.maxMaterials}`);
    }
  }

  // 4. Rigging & bone contract
  const allNodes = json.nodes || [];
  const normalizedNodeNames = new Set(allNodes.map(n => normalizeBoneName(n.name)));
  const skins = json.skins || [];
  const totalJoints = skins.reduce((acc, s) => Math.max(acc, s.joints?.length || 0), 0);
  const clipNames = (json.animations || []).map(a => a.name || '(unnamed)');

  if (mode === 'rigged') {
    if (skins.length === 0) {
      errors.push('Rigged mode requires at least 1 skin in GLB');
    }
    if (skinnedPrimitives === 0) {
      errors.push('Rigged mode requires skinned primitives (JOINTS_0 + WEIGHTS_0)');
    }
    if (maxWeightError > contract.skinning.maxWeightSumError) {
      errors.push(`Skinning weight sum error ${maxWeightError.toExponential(2)} exceeds ${contract.skinning.maxWeightSumError}`);
    }
    if (skins.length > 0 && maxJointIndex >= totalJoints) {
      errors.push(`JOINTS_0 index ${maxJointIndex} out of bounds for skin with ${totalJoints} joints`);
    }
    const missingBones = contract.requiredCanonicalBones.filter(
      boneName => !normalizedNodeNames.has(normalizeBoneName(boneName))
    );
    if (missingBones.length) {
      errors.push(`Missing required canonical humanoid bones: ${missingBones.join(', ')}`);
    }
    if (clipNames.length === 0) {
      warnings.push('Rigged GLB contains 0 embedded animation clips');
    }
  }

  // 5. Spec metadata cross-checks (standardPhysics & expression driver)
  const physicsSpec = spec?.standardPhysics || json.nodes?.[0]?.extras?.standardPhysics;
  if (mode === 'rigged' && physicsSpec?.bones?.length) {
    const missingPhysBones = physicsSpec.bones
      .map(b => b.name)
      .filter(name => !normalizedNodeNames.has(normalizeBoneName(name)));
    if (missingPhysBones.length) {
      errors.push(`standardPhysics references missing GLB bones: ${missingPhysBones.join(', ')}`);
    }
  }

  if (mode === 'rigged' && spec?.expressions?.driver === 'morph-target' && morphTargets.size === 0) {
    warnings.push('Spec requests morph-target expression driver, but GLB contains 0 morph targets (runtime will fall back)');
  }

  return {
    pass: errors.length === 0,
    file: glbPath,
    styleId,
    mode,
    bytes: byteLength,
    triangles: Math.round(triangles),
    vertices,
    meshes: json.meshes?.length || 0,
    primitives: primitiveCount,
    materials: json.materials?.length || 0,
    textures: json.textures?.length || 0,
    skins: skins.length,
    joints: totalJoints,
    animations: clipNames,
    morphTargets: [...morphTargets],
    maxWeightError,
    bounds: { min: bbMin, max: bbMax, size },
    warnings,
    errors
  };
}

if (process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url))) {
  const args = process.argv.slice(2);
  let glbPath = null;
  let styleId = null;
  let specPath = null;
  let mode = null;

  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === '--style') styleId = args[++i];
    else if (a === '--spec') specPath = args[++i];
    else if (a === '--mode') mode = args[++i];
    else if (a === '--json') continue;
    else if (!a.startsWith('-')) glbPath = a;
  }

  if (!glbPath) {
    console.error('Usage: node core/validation/validate-glb-contract.mjs <file.glb> [--style <id>] [--spec <character-spec.json>] [--mode preview|static|rigged]');
    process.exit(2);
  }

  try {
    const result = validateGlbContract(path.resolve(glbPath), { styleId, specPath, mode });
    console.log(JSON.stringify(result, null, 2));
    process.exit(result.pass ? 0 : 1);
  } catch (err) {
    console.error(JSON.stringify({ pass: false, error: err.message }, null, 2));
    process.exit(1);
  }
}
