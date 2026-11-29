import { EXPRESSION_NAMES, EXPRESSION_DEFAULTS, LAYER_NAMES } from './driver-interface.mjs';

const MORPH_ALIAS = {
  Happy: ['happy', 'smile', 'joy'],
  Angry: ['angry', 'anger'],
  Crying: ['crying', 'sad', 'sorrow', 'tears'],
  Scared: ['scared', 'surprised', 'shock'],
  Confused: ['confused', 'think'],
  Hungry: ['hungry', 'mouth_open', 'open'],
  Closed: ['closed', 'blink', 'eyes_closed']
};

/**
 * Drives glTF BlendShapes (morphTargetDictionary / morphTargetInfluences) across any skinned/static mesh.
 */
export function createMorphTargetExpressionDriver(rig, config = {}) {
  const morphMeshes = [];
  const availableTargets = new Set();

  rig.traverse(obj => {
    if (obj.isMesh && obj.morphTargetDictionary && obj.morphTargetInfluences) {
      morphMeshes.push(obj);
      for (const name of Object.keys(obj.morphTargetDictionary)) {
        availableTargets.add(name);
      }
    }
  });

  if (!morphMeshes.length) {
    throw new Error('morph-target driver found no meshes with morphTargetDictionary');
  }

  let current = config.default ?? 'Normal';
  const enabled = new Set(EXPRESSION_DEFAULTS[current] ?? []);
  let blinkEnabled = config.autoBlink !== false;
  let blinkTime = -1;
  let blinkWait = 3.2;
  let blinkFrame = 'open';
  let previewBlink = false;

  function findMorphIndices(mesh, names) {
    const dict = mesh.morphTargetDictionary;
    const lowered = new Map(Object.entries(dict).map(([k, v]) => [k.toLowerCase(), v]));
    const hits = [];
    for (const candidate of names) {
      const idx = lowered.get(candidate.toLowerCase());
      if (idx !== undefined) hits.push(idx);
    }
    return hits;
  }

  function applyMorphs() {
    for (const mesh of morphMeshes) {
      mesh.morphTargetInfluences.fill(0);
      if (current !== 'Normal') {
        const aliases = MORPH_ALIAS[current] ?? [current.toLowerCase()];
        for (const idx of findMorphIndices(mesh, aliases)) {
          mesh.morphTargetInfluences[idx] = 1;
        }
      }
      if (current === 'Normal' && blinkFrame !== 'open') {
        const weight = blinkFrame === 'half' ? 0.55 : 1.0;
        for (const idx of findMorphIndices(mesh, ['blink', 'blink_l', 'blink_r', 'closed', 'eyes_closed'])) {
          mesh.morphTargetInfluences[idx] = Math.max(mesh.morphTargetInfluences[idx], weight);
        }
      }
      for (const layer of enabled) {
        for (const idx of findMorphIndices(mesh, [layer, `layer_${layer}`])) {
          mesh.morphTargetInfluences[idx] = 1;
        }
      }
    }
  }

  applyMorphs();

  return {
    driver: 'morph-target',
    supported: true,
    set(name) {
      if (!Object.hasOwn(EXPRESSION_NAMES, name)) throw new Error(`Unknown expression: ${name}`);
      current = name;
      enabled.clear();
      for (const k of EXPRESSION_DEFAULTS[name] ?? []) enabled.add(k);
      blinkTime = -1;
      blinkWait = 3.2;
      previewBlink = false;
      blinkFrame = 'open';
      applyMorphs();
    },
    toggle(key, value) {
      if (!Object.hasOwn(LAYER_NAMES, key)) throw new Error(`Unknown layer: ${key}`);
      if (value) enabled.add(key);
      else enabled.delete(key);
      applyMorphs();
    },
    setBlinkEnabled(value) {
      blinkEnabled = Boolean(value);
      blinkTime = -1;
      blinkWait = 3.2;
      previewBlink = false;
      blinkFrame = 'open';
      applyMorphs();
    },
    previewBlink(value) {
      if (current !== 'Normal') return;
      previewBlink = Boolean(value);
      blinkTime = -1;
      blinkFrame = value ? 'shut' : 'open';
      applyMorphs();
    },
    blink() {
      if (current === 'Normal') {
        previewBlink = false;
        blinkTime = 0;
        blinkFrame = 'half';
        applyMorphs();
      }
    },
    update(dt) {
      if (current !== 'Normal' || previewBlink || !Number.isFinite(dt) || dt <= 0) return false;
      if (blinkTime < 0) {
        if (!blinkEnabled) return false;
        blinkWait -= dt;
        if (blinkWait > 0) return false;
        blinkTime = 0;
      } else {
        blinkTime += dt;
      }
      const next = blinkTime < 0.055 ? 'half' : blinkTime < 0.135 ? 'shut' : blinkTime < 0.215 ? 'half' : 'open';
      const changed = next !== blinkFrame;
      if (changed) {
        blinkFrame = next;
        applyMorphs();
      }
      if (next === 'open') {
        blinkTime = -1;
        blinkWait = 3.0 + Math.random() * 1.8;
      }
      return changed;
    },
    get state() {
      return {
        driver: 'morph-target',
        expression: current,
        layers: [...enabled],
        blinkEnabled,
        blinkFrame,
        previewBlink,
        availableTargets: [...availableTargets]
      };
    },
    stats() {
      return {
        driver: 'morph-target',
        supported: true,
        targetCount: availableTargets.size,
        visibleAddedTriangles: 0,
        visibleAddedMeshes: 0
      };
    }
  };
}
