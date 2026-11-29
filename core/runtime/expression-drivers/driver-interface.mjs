export const EXPRESSION_NAMES = {
  Normal: '普通',
  Happy: '开心',
  Angry: '生气',
  Crying: '哭泣',
  Scared: '害怕',
  Confused: '困惑',
  Hungry: '馋了',
  Closed: '闭眼'
};

export const EXPRESSION_DEFAULTS = {
  Normal: [],
  Happy: ['blush'],
  Angry: ['anger'],
  Crying: ['tears'],
  Scared: ['sweat'],
  Confused: [],
  Hungry: ['spark', 'drool'],
  Closed: []
};

export const LAYER_NAMES = {
  blush: '腮红',
  tears: '眼泪',
  sweat: '汗滴',
  anger: '怒气',
  spark: '饥饿闪光',
  drool: '口水'
};

export function createNoopExpressionDriver(driverName = 'none') {
  let current = 'Normal';
  const enabled = new Set();
  let blinkEnabled = true;
  return {
    driver: driverName,
    supported: false,
    set(name) {
      if (!Object.hasOwn(EXPRESSION_NAMES, name)) throw new Error(`Unknown expression: ${name}`);
      current = name;
      enabled.clear();
      for (const k of EXPRESSION_DEFAULTS[name] ?? []) enabled.add(k);
    },
    toggle(key, value) {
      if (!Object.hasOwn(LAYER_NAMES, key)) throw new Error(`Unknown layer: ${key}`);
      if (value) enabled.add(key);
      else enabled.delete(key);
    },
    setBlinkEnabled(v) { blinkEnabled = Boolean(v); },
    blink() {},
    previewBlink() {},
    update() { return false; },
    get state() {
      return {
        driver: driverName,
        expression: current,
        layers: [...enabled],
        blinkEnabled,
        blinkFrame: 'open',
        previewBlink: false
      };
    },
    stats() {
      return {
        driver: driverName,
        supported: false,
        visibleAddedTriangles: 0,
        visibleAddedMeshes: 0
      };
    }
  };
}
