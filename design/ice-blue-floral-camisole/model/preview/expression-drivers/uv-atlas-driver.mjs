import * as THREE from 'three';
import { EXPRESSION_NAMES, EXPRESSION_DEFAULTS, LAYER_NAMES } from './driver-interface.mjs';

/**
 * Procedural Canvas / UV-Atlas facial expression driver for smooth matte clay and low-poly rigs.
 * Renders warm stylized bean eyes, brows, gentle mouth, blush and emotion emblems onto a CanvasTexture
 * applied to the face patch mesh (or shifts UV offset when pre-baked atlas mode is configured).
 */
export function createUvAtlasExpressionDriver(rig, config = {}) {
  const targetNames = [config.targetMesh, 'Face_Overlay', 'Face', 'Head_Face', 'face'].filter(Boolean);
  let targetMesh = null;
  rig.traverse(obj => {
    if (!targetMesh && obj.isMesh && targetNames.some(n => obj.name === n || obj.name.toLowerCase() === n.toLowerCase())) {
      targetMesh = obj;
    }
  });
  if (!targetMesh) {
    throw new Error('uv-atlas driver requires a Face / Face_Overlay / Head_Face mesh');
  }

  const size = Number(config.textureSize) || 512;
  const palette = {
    skin: config.palette?.skin ?? '#f5dccb',
    eye: config.palette?.eye ?? config.palette?.dark ?? '#2f221d',
    brow: config.palette?.brow ?? '#634133',
    blush: config.palette?.blush ?? '#f09e8d',
    mouth: config.palette?.mouth ?? '#8c4f44',
    tear: '#56c2f5',
    anger: '#e84142',
    sweat: '#7cd8ff',
    spark: '#f7d24b'
  };

  let current = config.default ?? 'Normal';
  const enabled = new Set(EXPRESSION_DEFAULTS[current] ?? []);
  let blinkEnabled = config.autoBlink !== false;
  let blinkTime = -1;
  let blinkWait = 3.2;
  let blinkFrame = 'open';
  let previewBlink = false;

  const canvas = typeof document !== 'undefined' ? document.createElement('canvas') : null;
  let texture = null;
  let originalMap = null;

  if (canvas) {
    canvas.width = size;
    canvas.height = size;
    texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.flipY = false;
    const mat = Array.isArray(targetMesh.material) ? targetMesh.material[0] : targetMesh.material;
    originalMap = mat?.map ?? null;
    if (mat) {
      const cloned = mat.clone();
      cloned.map = texture;
      cloned.transparent = Boolean(config.transparentOverlay);
      if (cloned.roughness !== undefined) cloned.roughness = Math.max(cloned.roughness, 0.72);
      targetMesh.material = cloned;
    }
  }

  function drawFace() {
    if (!canvas || !texture) return;
    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    if (!config.transparentOverlay) {
      ctx.fillStyle = palette.skin;
      ctx.fillRect(0, 0, w, h);
    }

    const effective = current === 'Normal' && blinkFrame === 'shut'
      ? 'Closed'
      : current === 'Normal' && blinkFrame === 'half'
        ? 'HalfBlink'
        : current;

    const lx = w * 0.34;
    const rx = w * 0.66;
    const ey = h * 0.50;
    const erx = w * 0.042;
    const ery = w * 0.056;

    // Eyebrows
    ctx.strokeStyle = palette.brow;
    ctx.lineCap = 'round';
    ctx.lineWidth = w * 0.022;
    for (const [cx, side] of [[lx, -1], [rx, 1]]) {
      ctx.beginPath();
      if (effective === 'Angry') {
        ctx.moveTo(cx - side * w * 0.06, ey - h * 0.14);
        ctx.lineTo(cx + side * w * 0.06, ey - h * 0.09);
      } else if (effective === 'Crying' || effective === 'Scared') {
        ctx.moveTo(cx - side * w * 0.06, ey - h * 0.10);
        ctx.lineTo(cx + side * w * 0.06, ey - h * 0.14);
      } else {
        ctx.moveTo(cx - w * 0.045, ey - h * 0.11);
        ctx.quadraticCurveTo(cx, ey - h * 0.13, cx + w * 0.045, ey - h * 0.11);
      }
      ctx.stroke();
    }

    // Eyes
    ctx.fillStyle = palette.eye;
    ctx.strokeStyle = palette.eye;
    ctx.lineWidth = w * 0.024;
    for (const cx of [lx, rx]) {
      if (effective === 'Closed' || effective === 'HalfBlink') {
        ctx.beginPath();
        const yOff = effective === 'HalfBlink' ? ey + ery * 0.25 : ey + ery * 0.4;
        ctx.moveTo(cx - erx * 1.15, yOff);
        ctx.lineTo(cx + erx * 1.15, yOff);
        ctx.stroke();
      } else if (effective === 'Happy') {
        ctx.beginPath();
        ctx.arc(cx, ey + ery * 0.25, erx * 1.1, Math.PI * 1.1, Math.PI * 1.9);
        ctx.stroke();
      } else if (effective === 'Scared') {
        ctx.beginPath();
        ctx.arc(cx, ey, erx * 1.15, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#ffffff';
        ctx.beginPath();
        ctx.arc(cx, ey, erx * 0.55, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = palette.eye;
      } else {
        ctx.beginPath();
        ctx.ellipse(cx, ey, erx, ery, 0, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Gentle mouth
    ctx.strokeStyle = palette.mouth;
    ctx.lineWidth = w * 0.020;
    ctx.beginPath();
    const my = h * 0.68;
    if (effective === 'Angry' || effective === 'Scared' || effective === 'Crying') {
      ctx.arc(w * 0.5, my + h * 0.03, w * 0.055, Math.PI * 1.15, Math.PI * 1.85);
    } else if (effective === 'Hungry') {
      ctx.ellipse(w * 0.5, my + h * 0.01, w * 0.045, h * 0.035, 0, 0, Math.PI * 2);
    } else if (effective === 'Confused') {
      ctx.moveTo(w * 0.44, my + h * 0.01);
      ctx.lineTo(w * 0.56, my - h * 0.01);
    } else {
      ctx.arc(w * 0.5, my - h * 0.01, w * 0.055, Math.PI * 0.15, Math.PI * 0.85);
    }
    ctx.stroke();

    // Optional layers
    if (enabled.has('blush') || current === 'Normal') {
      ctx.fillStyle = palette.blush;
      ctx.globalAlpha = enabled.has('blush') ? 0.82 : 0.45;
      for (const cx of [w * 0.24, w * 0.76]) {
        ctx.beginPath();
        ctx.ellipse(cx, h * 0.60, w * 0.058, h * 0.032, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    }

    if (enabled.has('tears')) {
      ctx.fillStyle = palette.tear;
      for (const cx of [lx, rx]) {
        ctx.fillRect(cx - w * 0.016, ey + ery * 0.9, w * 0.032, h * 0.14);
      }
    }
    if (enabled.has('sweat')) {
      ctx.fillStyle = palette.sweat;
      ctx.beginPath();
      ctx.arc(w * 0.84, h * 0.24, w * 0.035, 0, Math.PI * 2);
      ctx.fill();
    }
    if (enabled.has('anger')) {
      ctx.strokeStyle = palette.anger;
      ctx.lineWidth = w * 0.022;
      ctx.beginPath();
      ctx.moveTo(w * 0.80, h * 0.18);
      ctx.lineTo(w * 0.88, h * 0.26);
      ctx.moveTo(w * 0.88, h * 0.18);
      ctx.lineTo(w * 0.80, h * 0.26);
      ctx.stroke();
    }
    if (enabled.has('spark')) {
      ctx.fillStyle = palette.spark;
      ctx.beginPath();
      ctx.arc(w * 0.83, h * 0.22, w * 0.03, 0, Math.PI * 2);
      ctx.fill();
    }
    if (enabled.has('drool')) {
      ctx.fillStyle = palette.tear;
      ctx.beginPath();
      ctx.ellipse(w * 0.54, my + h * 0.06, w * 0.018, h * 0.04, 0, 0, Math.PI * 2);
      ctx.fill();
    }

    texture.needsUpdate = true;
  }

  function displayBlink(frame) {
    blinkFrame = frame;
    drawFace();
  }

  function resetBlink() {
    blinkTime = -1;
    blinkWait = 3.2;
    previewBlink = false;
    displayBlink('open');
  }

  drawFace();

  return {
    driver: 'uv-atlas',
    supported: true,
    set(name) {
      if (!Object.hasOwn(EXPRESSION_NAMES, name)) throw new Error(`Unknown expression: ${name}`);
      current = name;
      enabled.clear();
      for (const layer of EXPRESSION_DEFAULTS[name] ?? []) enabled.add(layer);
      resetBlink();
    },
    toggle(key, value) {
      if (!Object.hasOwn(LAYER_NAMES, key)) throw new Error(`Unknown layer: ${key}`);
      if (value) enabled.add(key);
      else enabled.delete(key);
      drawFace();
    },
    setBlinkEnabled(value) {
      blinkEnabled = Boolean(value);
      resetBlink();
    },
    previewBlink(value) {
      if (current !== 'Normal') return;
      previewBlink = Boolean(value);
      blinkTime = -1;
      displayBlink(value ? 'shut' : 'open');
    },
    blink() {
      if (current === 'Normal') {
        previewBlink = false;
        blinkTime = 0;
        displayBlink('half');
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
      if (changed) displayBlink(next);
      if (next === 'open') {
        blinkTime = -1;
        blinkWait = 3.0 + Math.random() * 1.8;
      }
      return changed;
    },
    dispose() {
      texture?.dispose();
      if (originalMap && targetMesh?.material) {
        targetMesh.material.map = originalMap;
      }
    },
    get state() {
      return {
        driver: 'uv-atlas',
        expression: current,
        layers: [...enabled],
        blinkEnabled,
        blinkFrame,
        previewBlink
      };
    },
    stats() {
      return {
        driver: 'uv-atlas',
        supported: true,
        targetMesh: targetMesh.name,
        visibleAddedTriangles: 0,
        visibleAddedMeshes: 0
      };
    }
  };
}
