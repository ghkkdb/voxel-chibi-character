import { createNoopExpressionDriver } from './driver-interface.mjs';

/**
 * Adapter wrapping the legacy voxel overlay expression module (expressions.mjs).
 * Expects config.attachFn (e.g. attachExpressions) and optional config.palette / config.profile.
 */
export function createOverlayExpressionDriver(rig, config = {}) {
  const attachFn = config.attachFn;
  if (typeof attachFn !== 'function') {
    return createNoopExpressionDriver('overlay');
  }
  const api = attachFn(rig, config.palette ?? {}, config.profile);
  api.set(config.default ?? 'Normal');
  if (config.autoBlink === false) api.setBlinkEnabled(false);

  return {
    driver: 'overlay',
    supported: true,
    set: name => api.set(name),
    toggle: (key, val) => api.toggle(key, val),
    setBlinkEnabled: val => api.setBlinkEnabled(val),
    blink: () => api.blink(),
    previewBlink: val => api.previewBlink(val),
    update: dt => api.update(dt),
    setColor: hex => api.setColor?.(hex),
    get state() { return { driver: 'overlay', ...api.state }; },
    stats: () => ({ driver: 'overlay', supported: true, ...api.stats() })
  };
}
