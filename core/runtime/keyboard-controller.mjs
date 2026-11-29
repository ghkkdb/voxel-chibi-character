import { computeStrideOmega } from './arm-motion.mjs';

const MOVE_CODES = new Set([
  'KeyW',
  'KeyA',
  'KeyS',
  'KeyD',
  'ArrowUp',
  'ArrowLeft',
  'ArrowDown',
  'ArrowRight'
]);

const STATUS_LABEL = '⌨ 键盘控制中 · WASD/方向键 移动 · Shift 奔跑 · Space 跳跃 · E 挥手 · R 复位 · Esc 退出';

function hasKey(keys, code) {
  if (!keys) return false;
  return typeof keys.has === 'function' ? keys.has(code) : Boolean(keys[code]);
}

function isTypingTarget() {
  const active = globalThis.document?.activeElement;
  if (!active) return false;
  const tag = String(active.tagName || '').toUpperCase();
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || Boolean(active.isContentEditable);
}

/**
 * Compute normalized horizontal movement direction relative to camera forward XZ.
 * Forward (+W/Up) moves along cameraForwardXZ; Right (+D/Right) follows (F x Up) = (-fz, fx).
 */
export function computeMoveVector(keys, cameraForwardXZ) {
  const fwd = (hasKey(keys, 'KeyW') || hasKey(keys, 'ArrowUp') ? 1 : 0)
    - (hasKey(keys, 'KeyS') || hasKey(keys, 'ArrowDown') ? 1 : 0);
  const side = (hasKey(keys, 'KeyD') || hasKey(keys, 'ArrowRight') ? 1 : 0)
    - (hasKey(keys, 'KeyA') || hasKey(keys, 'ArrowLeft') ? 1 : 0);

  if (fwd === 0 && side === 0) {
    return { x: 0, z: 0, moving: false };
  }

  let fx = Number(cameraForwardXZ?.x ?? 0);
  let fz = Number(cameraForwardXZ?.z ?? -1);
  const flen = Math.hypot(fx, fz);
  if (flen > 1e-6) {
    fx /= flen;
    fz /= flen;
  } else {
    fx = 0;
    fz = -1;
  }

  const rx = -fz;
  const rz = fx;
  const mx = fwd * fx + side * rx;
  const mz = fwd * fz + side * rz;
  const mlen = Math.hypot(mx, mz);
  if (mlen <= 1e-6) {
    return { x: 0, z: 0, moving: false };
  }
  return { x: mx / mlen, z: mz / mlen, moving: true };
}

function resolveCameraForwardXZ(camera, controls) {
  if (camera?.position && controls?.target) {
    const fx = controls.target.x - camera.position.x;
    const fz = controls.target.z - camera.position.z;
    const flen = Math.hypot(fx, fz);
    if (flen > 1e-6) {
      return { x: fx / flen, z: fz / flen };
    }
  }
  return { x: 0, z: -1 };
}

function clampPosition(x, z, bounds) {
  if (!bounds) return { x, z };
  if (bounds.type === 'circle') {
    const radius = Math.max(0.5, Number(bounds.radius) || 13.5);
    const dist = Math.hypot(x, z);
    if (dist > radius) {
      const s = radius / dist;
      return { x: x * s, z: z * s };
    }
    return { x, z };
  }
  if (bounds.type === 'box') {
    const minX = Number.isFinite(bounds.minX) ? bounds.minX : -Infinity;
    const maxX = Number.isFinite(bounds.maxX) ? bounds.maxX : Infinity;
    const minZ = Number.isFinite(bounds.minZ) ? bounds.minZ : -Infinity;
    const maxZ = Number.isFinite(bounds.maxZ) ? bounds.maxZ : Infinity;
    return {
      x: Math.max(minX, Math.min(maxX, x)),
      z: Math.max(minZ, Math.min(maxZ, z))
    };
  }
  return { x, z };
}

/**
 * Create a smooth keyboard locomotion controller for Playground actors (both crowd and solo inspect mode).
 */
export function createKeyboardController({
  getActor,
  getMode,
  getBounds,
  getCamera,
  getControls,
  setAction,
  kickPhysics,
  onToggle,
  onReset,
  onSyncCrowd,
  targetElement = globalThis.window
} = {}) {
  let enabled = false;
  const keys = new Set();
  let jumpY = 0;
  let jumpVel = 0;
  let isJumping = false;
  let heading = 0;
  let lastState = 'idle';
  let moveSpeed = 0;
  let velX = 0;
  let velZ = 0;
  let speedBlend = 0;
  let runBlend = 0;
  let turnBank = 0;
  let airBlend = 0;
  let phase = 0;

  function resetMotionState(actor) {
    jumpY = 0;
    jumpVel = 0;
    isJumping = false;
    moveSpeed = 0;
    velX = 0;
    velZ = 0;
    speedBlend = 0;
    runBlend = 0;
    turnBank = 0;
    airBlend = 0;
    phase = 0;
    if (actor) {
      actor.locomotion = null;
    }
  }

  function setEnabled(next) {
    const target = Boolean(next);
    if (target === enabled) return enabled;
    enabled = target;
    if (!enabled) {
      keys.clear();
      const actor = getActor?.();
      resetMotionState(actor);
      if (actor) {
        if (actor.slot?.position) {
          actor.slot.position.y = 0;
        }
        if (actor.state === 'walk' || actor.state === 'run') {
          setAction?.(actor, 'idle');
        }
        lastState = actor.state || 'idle';
      }
    } else {
      const actor = getActor?.();
      heading = actor?.slot?.rotation?.y ?? 0;
    }
    onToggle?.(enabled, STATUS_LABEL);
    return enabled;
  }

  function clearKeys() {
    keys.clear();
  }

  function handleCodeDown(code, event) {
    if (isTypingTarget()) return;
    if (getMode?.() === 'table') return;

    if (MOVE_CODES.has(code)) {
      const actor = getActor?.();
      if (!actor) return;
      if (!enabled) setEnabled(true);
      keys.add(code);
      event?.preventDefault?.();
      return;
    }

    if (!enabled) return;

    if (code === 'ShiftLeft' || code === 'ShiftRight') {
      keys.add(code);
      return;
    }

    if (code === 'Space') {
      event?.preventDefault?.();
      if (!isJumping) {
        isJumping = true;
        jumpVel = 7.2;
      }
      return;
    }

    if (code === 'KeyE') {
      const actor = getActor?.();
      const camFwd = resolveCameraForwardXZ(getCamera?.(), getControls?.());
      const dir = computeMoveVector(keys, camFwd);
      if (actor && !dir.moving && !isJumping) {
        setAction?.(actor, 'wave');
        lastState = 'wave';
      }
      return;
    }

    if (code === 'KeyR') {
      event?.preventDefault?.();
      keys.clear();
      heading = 0;
      const actor = getActor?.();
      resetMotionState(actor);
      if (actor) {
        actor.slot?.position?.set?.(0, 0, 0);
        if (actor.slot?.rotation) actor.slot.rotation.y = 0;
        setAction?.(actor, 'idle');
        lastState = 'idle';
        onReset?.(actor);
        onSyncCrowd?.(actor);
      }
      return;
    }

    if (code === 'Escape') {
      event?.preventDefault?.();
      setEnabled(false);
    }
  }

  function handleCodeUp(code) {
    keys.delete(code);
  }

  const onKeyDown = e => handleCodeDown(e.code, e);
  const onKeyUp = e => handleCodeUp(e.code);
  const onBlur = () => clearKeys();
  const onVisibilityChange = () => {
    if (globalThis.document?.hidden) clearKeys();
  };

  if (targetElement?.addEventListener) {
    targetElement.addEventListener('keydown', onKeyDown);
    targetElement.addEventListener('keyup', onKeyUp);
    targetElement.addEventListener('blur', onBlur);
  }
  if (globalThis.document?.addEventListener) {
    globalThis.document.addEventListener('visibilitychange', onVisibilityChange);
  }

  function update(dt) {
    const step = Math.min(0.05, Math.max(0, Number(dt) || 0));
    if (!enabled || getMode?.() === 'table') return null;
    const actor = getActor?.();
    if (!actor?.slot) return null;

    const camera = getCamera?.();
    const controls = getControls?.();
    const camFwd = resolveCameraForwardXZ(camera, controls);
    const dir = computeMoveVector(keys, camFwd);
    const sprint = keys.has('ShiftLeft') || keys.has('ShiftRight');
    const targetSpeed = dir.moving ? (sprint ? 3.45 : 2.05) : 0;
    const targetVX = dir.x * targetSpeed;
    const targetVZ = dir.z * targetSpeed;

    const rate = dir.moving ? 20.0 : 18.0;
    const dvx = targetVX - velX;
    const dvz = targetVZ - velZ;
    const dvLen = Math.hypot(dvx, dvz);
    const maxDv = rate * step;
    if (dvLen <= maxDv) {
      velX = targetVX;
      velZ = targetVZ;
    } else if (dvLen > 1e-8) {
      const s = maxDv / dvLen;
      velX += dvx * s;
      velZ += dvz * s;
    }
    const curSpeed = Math.hypot(velX, velZ);
    moveSpeed = curSpeed;

    const prevX = actor.slot.position.x;
    const prevZ = actor.slot.position.z;
    const clamped = clampPosition(prevX + velX * step, prevZ + velZ * step, getBounds?.(actor));
    actor.slot.position.x = clamped.x;
    actor.slot.position.z = clamped.z;

    const dx = clamped.x - prevX;
    const dz = clamped.z - prevZ;
    if ((dx !== 0 || dz !== 0) && controls?.target && camera?.position) {
      controls.target.x += dx;
      controls.target.z += dz;
      camera.position.x += dx;
      camera.position.z += dz;
    }

    let turnDelta = 0;
    if (dir.moving || curSpeed > 0.25) {
      const moveDirX = dir.moving ? dir.x : velX / curSpeed;
      const moveDirZ = dir.moving ? dir.z : velZ / curSpeed;
      const targetYaw = Math.atan2(moveDirX, moveDirZ);
      const curYaw = actor.slot.rotation.y;
      const diff = Math.atan2(Math.sin(targetYaw - curYaw), Math.cos(targetYaw - curYaw));
      const maxTurn = 11.5 * step;
      turnDelta = Math.max(-maxTurn, Math.min(maxTurn, diff));
      actor.slot.rotation.y = curYaw + turnDelta;
      heading = actor.slot.rotation.y;
    }

    const rawBank = step > 1e-6 && curSpeed > 0.2
      ? Math.max(-1, Math.min(1, (-turnDelta / (11.5 * step)) * Math.min(1, curSpeed / 4.2)))
      : 0;
    turnBank += (rawBank - turnBank) * Math.min(1, step * 10.0);

    const targetSB = Math.min(1, curSpeed / 1.75);
    speedBlend += (targetSB - speedBlend) * Math.min(1, step * 10.0);
    if (!dir.moving && curSpeed < 0.02 && speedBlend < 0.01) speedBlend = 0;

    const targetRB = dir.moving ? (sprint ? 1 : 0) : (curSpeed > 2.6 ? 1 : 0);
    runBlend += (targetRB - runBlend) * Math.min(1, step * 6.5);

    const targetAB = isJumping ? 1 : 0;
    airBlend += (targetAB - airBlend) * Math.min(1, step * 12.0);
    if (!isJumping && airBlend < 0.01) airBlend = 0;

    if (speedBlend > 0.01) {
      const legLen = actor.legFrames?.meta?.legLen ?? 0.2044;
      const actorScale = actor.scale ?? (4.0 / 1.1844);
      const omega = computeStrideOmega(legLen, actorScale, curSpeed, runBlend);
      phase += step * Math.max(2.0 * speedBlend, omega);
    }

    if (isJumping) {
      jumpVel -= 22.0 * step;
      jumpY += jumpVel * step;
      if (jumpY <= 0) {
        jumpY = 0;
        jumpVel = 0;
        isJumping = false;
        kickPhysics?.(actor);
      }
    }
    actor.slot.position.y = jumpY;

    actor.locomotion = {
      active: speedBlend > 0.01 || airBlend > 0.01,
      phase,
      speedBlend,
      runBlend,
      turnBank,
      airBlend
    };

    if (dir.moving) {
      const desired = sprint ? 'run' : 'walk';
      if (actor.state !== desired) {
        setAction?.(actor, desired);
      }
      actor.walkRate = sprint ? 1.08 : 1.0;
    } else if (!isJumping && curSpeed < 0.08 && (actor.state === 'walk' || actor.state === 'run')) {
      setAction?.(actor, 'idle');
    }
    lastState = actor.state || 'idle';

    onSyncCrowd?.(actor);
    return {
      enabled,
      moving: dir.moving,
      sprint,
      isJumping,
      heading,
      state: lastState,
      speed: moveSpeed,
      speedBlend,
      runBlend,
      turnBank,
      airBlend,
      phase
    };
  }

  function dispose() {
    if (targetElement?.removeEventListener) {
      targetElement.removeEventListener('keydown', onKeyDown);
      targetElement.removeEventListener('keyup', onKeyUp);
      targetElement.removeEventListener('blur', onBlur);
    }
    if (globalThis.document?.removeEventListener) {
      globalThis.document.removeEventListener('visibilitychange', onVisibilityChange);
    }
  }

  return {
    setEnabled,
    isEnabled: () => enabled,
    pressKey: code => handleCodeDown(code, null),
    releaseKey: code => handleCodeUp(code),
    clearKeys,
    update,
    getStatusLabel: () => STATUS_LABEL,
    dispose
  };
}
