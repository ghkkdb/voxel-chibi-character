import { StandardPhysics, validateStandardPhysics } from './standard-physics.mjs';

/**
 * Bridges declarative StandardPhysics configs (from character-spec.json or glTF extras)
 * and optional custom physics instances under a unified lifecycle interface.
 */
export function createPhysicsAdapter(rig, spec = {}, customPhysics = null) {
  let standard = null;
  const rawConfig = spec?.standardPhysics ?? rig?.userData?.standardPhysics ?? null;
  if (rawConfig && Array.isArray(rawConfig.bones) && rawConfig.bones.length > 0) {
    const validated = validateStandardPhysics(rawConfig);
    standard = new StandardPhysics(rig, validated);
  }

  let enabled = true;
  return {
    get enabled() { return enabled; },
    set enabled(v) {
      enabled = Boolean(v);
      if (standard) standard.enabled = enabled;
      if (customPhysics) customPhysics.enabled = enabled;
    },
    get activeCount() {
      return (standard?.states.length ?? 0) + (customPhysics?.chains?.length ?? 0);
    },
    reset() {
      standard?.reset();
      customPhysics?.reset?.();
    },
    kick() {
      if (!enabled) return;
      standard?.kick();
      customPhysics?.kick?.();
    },
    update(dt) {
      if (!enabled) return;
      standard?.update(dt);
      customPhysics?.update?.(dt);
    },
    get metrics() {
      return {
        standard: standard?.metrics ?? null,
        custom: customPhysics?.metrics ?? null
      };
    }
  };
}
