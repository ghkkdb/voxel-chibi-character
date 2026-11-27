import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { AnimationMixer, Box3, LoopOnce, Scene, Triangle, Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HairPhysics } from './hair-physics.mjs';
import { createActionProps } from './menu-actions/action-props.mjs';

const bytes = readFileSync(new URL('./moss-courier-rigged.glb', import.meta.url));
const glb = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
const { scene, animations } = await new GLTFLoader().parseAsync(glb, '');
assert.deepEqual(animations.map(clip => clip.name), ['Idle', 'Rig_Test', 'Read_Menu', 'Sit_Down', 'Sit_Read_Menu', 'Dine_Read_Menu']);

const mixer = new AnimationMixer(scene);
function pose(name, time) {
  mixer.stopAllAction();
  const clip = animations.find(candidate => candidate.name === name);
  const action = mixer.clipAction(clip).reset().setLoop(LoopOnce, 1);
  action.clampWhenFinished = true;
  action.play();
  mixer.setTime(time);
  scene.updateMatrixWorld(true);
}
const bone = name => scene.getObjectByName(name);
const position = name => bone(name).getWorldPosition(new Vector3());
pose('Read_Menu', 0);
const standingHand = position('handL');
pose('Read_Menu', 1.4);
assert(bone('head').rotation.x > .32, 'Menu pose must visibly tilt down');
assert(position('handL').z > standingHand.z + .20, 'Menu pose must bring the hands forward');
assert(Math.abs(position('handL').y - position('handR').y) < 1e-4, 'Hands must reach the menu at the same height');

pose('Sit_Down', 0);
const standingFeet = ['footL', 'footR'].map(position);
const standingHips = position('hips');
for (const time of [.2, .5, 1, 1.5]) {
  pose('Sit_Down', time);
  ['footL', 'footR'].forEach((name, index) => {
    assert(position(name).distanceTo(standingFeet[index]) < .001, `${name} must stay planted`);
  });
}
assert(position('hips').y < standingHips.y - .45, 'Hips must descend to seat height');
assert(position('shinL').z > position('hips').z + .45, 'Knees must be forward of the seated hips');
const seatedHips = position('hips');
const seatedHand = position('handL');
const seatedHead = bone('head').quaternion.clone();
pose('Sit_Read_Menu', 1.5);
assert(position('handL').distanceTo(seatedHand) < .001, 'Reading must start from the settled seated pose');
pose('Sit_Read_Menu', 3);
assert(position('handL').distanceTo(seatedHand) > .1, 'Reading must lift the hands from the seated pose');
assert(bone('head').rotation.x > .32, 'Seated reading must visibly tilt the head down');
assert(position('hips').distanceTo(seatedHips) < .001, 'Hips must stay on the seat while reading');
['footL', 'footR'].forEach((name, i) => {
  assert(position(name).distanceTo(standingFeet[i]) < .001, `${name} must stay planted while reading`);
});
pose('Sit_Read_Menu', 6);
assert(position('hips').distanceTo(seatedHips) < .001);
assert(position('handL').distanceTo(seatedHand) < .001);
assert(bone('head').quaternion.angleTo(seatedHead) < .001, 'Finish ready to play the original stand-up transition');
const dining = createActionProps(new Scene(), scene);
const tabletop = new Box3().setFromObject(dining.table);
const stoolBounds = new Box3().setFromObject(dining.stool);
const farSeatBounds = new Box3().setFromObject(dining.oppositeStool);
assert(tabletop.getSize(new Vector3()).z >= 1.5, 'Two-person table needs usable depth');
assert(stoolBounds.max.z < tabletop.min.z && farSeatBounds.min.z > tabletop.max.z, 'Seats must face each other across the table');
const forearmMeshes = ['Arm', 'GloveCuff', 'Sleeve'];
function lowestOverTable(mesh) {
  mesh.skeleton.update();
  const vertices = Array.from({length: mesh.geometry.attributes.position.count}, (_, i) =>
    mesh.getVertexPosition(i, new Vector3()).applyMatrix4(mesh.matrixWorld));
  let lowest = Infinity;
  const edgeZ = tabletop.min.z;
  const indices = mesh.geometry.index;
  for (let i = 0; i < indices.count; i += 3) {
    for (let corner = 0; corner < 3; corner++) {
      const a = vertices[indices.getX(i + corner)];
      const b = vertices[indices.getX(i + (corner + 1) % 3)];
      if (a.z >= edgeZ) lowest = Math.min(lowest, a.y);
      if ((a.z < edgeZ) !== (b.z < edgeZ)) {
        lowest = Math.min(lowest, a.y + (b.y - a.y) * (edgeZ - a.z) / (b.z - a.z));
      }
    }
  }
  return lowest;
}
const checksTableContact = ['RoseCoat_TPose_Rigged', 'BlueRibbon_TPose_Rigged'].some(name => scene.getObjectByName(name));
const headMeshes = ['Head', 'Face', 'Hair', 'Fringe', 'Clips', 'Bob_L', 'Bob_R']
  .map(name => scene.getObjectByName(name))
  .filter(mesh => mesh?.isSkinnedMesh);
assert(headMeshes.length >= 3, 'Dining clearance must test the actual skinned face');
function checkHeadClearance(book, time) {
  book.updateWorldMatrix(true, true);
  const worldBook = new Box3().setFromObject(book).expandByScalar(.012);
  const face = new Triangle();
  const corner = [face.a, face.b, face.c];
  const parts = [];
  book.traverse(part => {
    if (!part.isMesh) return;
    part.geometry.computeBoundingBox();
    const scale = part.getWorldScale(new Vector3());
    const margin = .012 / Math.min(scale.x, scale.y, scale.z);
    parts.push({
      toLocal: part.matrixWorld.clone().invert(),
      bounds: part.geometry.boundingBox.clone().expandByScalar(margin),
      world: new Box3().setFromObject(part).expandByScalar(.012),
    });
  });
  for (const mesh of headMeshes) {
    mesh.skeleton.update();
    const positions = Array.from({length: mesh.geometry.attributes.position.count}, (_, i) =>
      mesh.getVertexPosition(i, new Vector3()).applyMatrix4(mesh.matrixWorld));
    const bounds = new Box3().setFromPoints(positions);
    if (!worldBook.intersectsBox(bounds)) continue;
    for (const part of parts) {
      if (!part.world.intersectsBox(bounds)) continue;
      const points = positions.map(v => v.clone().applyMatrix4(part.toLocal));
      for (let i = 0; i < mesh.geometry.index.count; i += 3) {
        for (let j = 0; j < 3; j++) corner[j].copy(points[mesh.geometry.index.getX(i + j)]);
        assert(!part.bounds.intersectsTriangle(face), `Menu meets ${mesh.name} at ${time.toFixed(2)} s`);
      }
    }
  }
}
for (let frame = 0; frame <= 144; frame++) {
  const time = frame / 24;
  pose('Dine_Read_Menu', time);
  dining.update('Dine_Read_Menu', time, 6, 1.5);
  assert(dining.table.visible && dining.stool.visible && dining.oppositeStool.visible && !dining.menu.visible);
  ['footL', 'footR'].forEach((name, index) => {
    assert(position(name).distanceTo(standingFeet[index]) < .001, `${name} must stay planted at the table`);
  });
  if (time >= 1.5) assert(position('hips').distanceTo(seatedHips) < .001);
  if (dining.diningMenu.visible) checkHeadClearance(dining.diningMenu, time);
  if (checksTableContact) {
    for (const side of ['L', 'R']) {
      const clearance = forearmMeshes.map(name => {
        const mesh = scene.getObjectByName(name + '_' + side);
        return mesh ? lowestOverTable(mesh) - tabletop.max.y : Infinity;
      });
      assert(Math.min(...clearance) > -.010, `Forearm ${side} intersects the tabletop at ${time.toFixed(2)} s`);
      if (time >= 2.6 && time <= 4.9) {
        assert(Math.min(clearance[0], clearance[1]) < .027, `Hand ${side} must rest on the tabletop`);
      }
    }
  }
  if (time >= 2.6 && time <= 4.9) {
    const book = new Box3().setFromObject(dining.diningMenu);
    assert(dining.diningMenu.visible && book.getSize(new Vector3()).x >= 1.10, 'Dining scene requires a larger menu');
    // Check the tilted covers and page edges against the tabletop.
    dining.diningMenu.traverse(part => {
      if (!part.isMesh) return;
      const coordinates = part.geometry.attributes.position;
      for (let i = 0; i < coordinates.count; i++) {
        const p = part.localToWorld(new Vector3().fromBufferAttribute(coordinates, i));
        assert(p.y > tabletop.max.y, 'The open menu must clear the tabletop');
      }
    });
    for (const [name, side] of [['handL', 1], ['handR', -1]]) {
      const grip = bone(name).localToWorld(new Vector3(side * .085, 0, 0));
      dining.diningMenu.worldToLocal(grip);
      assert(side * grip.x > .32 && side * grip.x < .46, 'Each hand must reach a lower page corner');
      assert(Math.abs(grip.y + .196) < .005 && Math.abs(grip.z + .062) < .005);
    }
  }
}
assert(!dining.diningMenu.visible, 'The menu is lowered at the end');
mixer.stopAllAction();
scene.updateMatrixWorld(true);

const physics = new HairPhysics(scene);
const spec = JSON.parse(readFileSync(new URL('../character-spec.json', import.meta.url), 'utf8'));
assert.equal(physics.states.length, spec.accessories.dynamics.length);
const names = spec.observedDynamicMeshes ?? ['Bob_L', 'Bob_R', 'Acc_Scarf_L', 'Acc_Scarf_R'];
const observedMeshes = names.map(name => {
  const mesh = scene.getObjectByName(name);
  assert(mesh?.isSkinnedMesh, name);
  return mesh;
});

function vertices(mesh) {
  mesh.skeleton.update();
  return Array.from({ length: mesh.geometry.attributes.position.count }, (_, i) =>
    mesh.getVertexPosition(i, new Vector3()));
}

function maxDisplacement(before, after) {
  return Math.max(...after.map((point, i) => point.distanceTo(before[i])));
}

const rest = observedMeshes.map(vertices);
physics.kick(1.8);
for (let i = 0; i < 12; i++) physics.update(1 / 120);
const displacement = Object.fromEntries(observedMeshes.map((mesh, i) => {
  const max = maxDisplacement(rest[i], vertices(mesh));
  assert(max > 0.002, `${mesh.name} vertices did not follow its spring`);
  return [mesh.name, max];
}));
assert(physics.metrics.finite);
for (const { angle, maxAngle } of physics.states) assert(Math.abs(angle) <= maxAngle);
for (let i = 0; i < 360; i++) physics.update(1 / 120);
observedMeshes.forEach((mesh, i) => assert(maxDisplacement(rest[i], vertices(mesh)) < 1e-4));
physics.enabled = false;
physics.kick(1.8);
physics.update(1 / 30);
observedMeshes.forEach((mesh, i) => assert(maxDisplacement(rest[i], vertices(mesh)) < 1e-6));
console.log('Character spring tests passed', displacement);
