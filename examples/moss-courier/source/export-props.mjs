import { writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { Box3, Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { GLTFExporter } from '../assets/playground/vendor/exporters/GLTFExporter.js';
import { createMenuProp, createStoolProp, createDiningMenuProp, createDiningTableProp } from './menu-actions/action-props.mjs';

// The exporter assembles GLB bytes through FileReader. For these untextured props,
// only its Blob-to-ArrayBuffer path is needed in Node.
globalThis.FileReader ??= class {
  async readAsArrayBuffer(blob) {
    this.result = await blob.arrayBuffer();
    this.onloadend();
  }
};

for (const [name, prop] of [
  ['moss-menu.glb', createMenuProp()],
  ['moss-stool.glb', createStoolProp()],
  ['moss-dining-menu.glb', createDiningMenuProp()],
  ['moss-dining-table.glb', createDiningTableProp()],
]) {
  const bytes = await new GLTFExporter().parseAsync(prop, { binary: true });
  const { scene } = await new GLTFLoader().parseAsync(bytes, '');
  const sourceBounds = new Box3().setFromObject(prop);
  const importedBounds = new Box3().setFromObject(scene);
  assert(sourceBounds.min.distanceTo(importedBounds.min) < 1e-6, name);
  assert(sourceBounds.max.distanceTo(importedBounds.max) < 1e-6, name);
  writeFileSync(new URL(name, import.meta.url), Buffer.from(bytes));
  const dimensions = importedBounds.getSize(new Vector3()).toArray();
  console.log(name, dimensions.map(size => size.toFixed(3)).join(' × '));
}
