import { createNoopExpressionDriver, EXPRESSION_NAMES, LAYER_NAMES } from './driver-interface.mjs';
import { createOverlayExpressionDriver } from './overlay-driver.mjs';
import { createUvAtlasExpressionDriver } from './uv-atlas-driver.mjs';
import { createMorphTargetExpressionDriver } from './morph-target-driver.mjs';

export { EXPRESSION_NAMES, LAYER_NAMES, createNoopExpressionDriver };

function hasMorphTargets(rig) {
  let found = false;
  rig.traverse(obj => {
    if (!found && obj.isMesh && obj.morphTargetDictionary && Object.keys(obj.morphTargetDictionary).length > 0) {
      found = true;
    }
  });
  return found;
}

function hasNamedMesh(rig, names) {
  let found = false;
  const set = new Set(names.filter(Boolean).map(n => n.toLowerCase()));
  rig.traverse(obj => {
    if (!found && obj.isMesh && set.has(obj.name.toLowerCase())) {
      found = true;
    }
  });
  return found;
}

/**
 * Factory selecting the matching expression driver from spec config with safe graceful fallback.
 */
export function createExpressionDriver(rig, config = {}) {
  const requested = config.driver ?? 'auto';
  if (requested === 'none') {
    return createNoopExpressionDriver('none');
  }
  if (requested === 'overlay') {
    return createOverlayExpressionDriver(rig, config);
  }
  if (requested === 'morph-target') {
    if (hasMorphTargets(rig)) {
      return createMorphTargetExpressionDriver(rig, config);
    }
    if (hasNamedMesh(rig, [config.targetMesh, 'Face_Overlay', 'Face', 'Head_Face'])) {
      return createUvAtlasExpressionDriver(rig, config);
    }
    return createNoopExpressionDriver('morph-target(unavailable)');
  }
  if (requested === 'uv-atlas') {
    if (hasNamedMesh(rig, [config.targetMesh, 'Face_Overlay', 'Face', 'Head_Face'])) {
      return createUvAtlasExpressionDriver(rig, config);
    }
    return createNoopExpressionDriver('uv-atlas(unavailable)');
  }

  // Auto-detection order: morph targets -> overlay -> uv-atlas -> noop
  if (hasMorphTargets(rig)) return createMorphTargetExpressionDriver(rig, config);
  if (typeof config.attachFn === 'function' && rig.getObjectByName('Face') && rig.getObjectByName('head')) {
    return createOverlayExpressionDriver(rig, config);
  }
  if (hasNamedMesh(rig, [config.targetMesh, 'Face_Overlay', 'Face', 'Head_Face'])) {
    return createUvAtlasExpressionDriver(rig, config);
  }
  return createNoopExpressionDriver('none');
}
