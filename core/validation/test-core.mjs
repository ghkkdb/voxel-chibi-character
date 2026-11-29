import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { validateGlbContract } from './validate-glb-contract.mjs';
import { scaffoldCharacter } from '../../scripts/scaffold-character.mjs';
import {
  captureArmFrames,
  applyArmSwing,
  captureLegFrames,
  applyLegSwing,
  applyArmWave,
  captureBodyFrames,
  applyLocomotionPose,
  computeFootTarget,
  computeStrideOmega
} from '../runtime/arm-motion.mjs';
import { createKeyboardController, computeMoveVector } from '../runtime/keyboard-controller.mjs';

const ROOT = path.resolve(fileURLToPath(new URL('../../', import.meta.url)));
const work = path.join(ROOT, '.smoke', `core-test-${Date.now()}`);
const py = process.env.VOXEL_PYTHON || 'python';

try {
  // 1. Validate existing voxel rigged baselines pass unified contract
  const sw = validateGlbContract(
    path.join(ROOT, 'skills/voxel-chibi-character/assets/silver-wolf-refined-dynamics/silver-wolf-rigged.glb'),
    { styleId: 'voxel-chibi', mode: 'rigged' }
  );
  assert.equal(sw.pass, true, `Silver Wolf GLB failed contract: ${sw.errors.join('; ')}`);
  assert.equal(sw.triangles, 3186);
  assert.equal(sw.joints, 43);
  assert(sw.maxWeightError < 1e-6);

  const moss = validateGlbContract(
    path.join(ROOT, 'examples/moss-courier/output/moss-courier-rigged.glb'),
    { styleId: 'voxel-chibi', mode: 'rigged' }
  );
  assert.equal(moss.pass, true, `Moss GLB failed contract: ${moss.errors.join('; ')}`);
  assert.equal(moss.triangles, 1718);
  assert(moss.animations.includes('Dine_Read_Menu'));

  // 2. Verify raw 1M-tri unrigged reference GLB fails clay-chibi game-ready contract cleanly (if present locally)
  const rawRefGlb = 'd:\\Downloads\\20261128214446_0a69e590.glb';
  let rawRefChecked = false;
  if (fs.existsSync(rawRefGlb)) {
    rawRefChecked = true;
    const rawReport = validateGlbContract(rawRefGlb, { styleId: 'clay-chibi', mode: 'rigged' });
    assert.equal(rawReport.pass, false);
    assert(rawReport.errors.some(e => e.includes('Triangle count')), 'Expected triangle budget rejection');
    assert(rawReport.errors.some(e => e.includes('GLB size')), 'Expected size budget rejection');
    assert(rawReport.errors.some(e => e.includes('requires at least 1 skin')), 'Expected missing skin rejection');
  }

  // 3. Test unified scaffold for both clay-chibi (blender-bpy) and voxel-chibi (three-procedural)
  fs.mkdirSync(work, { recursive: true });
  const clayProj = path.join(work, 'clay-demo');
  const clayRes = scaffoldCharacter({
    target: clayProj,
    id: 'clay-demo',
    label: '测试黏土角色',
    port: '4291',
    styleId: 'clay-chibi',
    preview: false,
    menuActions: false
  });
  assert.equal(clayRes.backend, 'blender-bpy');
  assert(fs.existsSync(path.join(clayProj, 'source/build_model.py')));
  assert(fs.existsSync(path.join(clayProj, 'preview/index.html')));
  assert(fs.existsSync(path.join(clayProj, 'preview/viewer.mjs')));
  assert(fs.existsSync(path.join(clayProj, 'preview/server.mjs')));
  assert(fs.existsSync(path.join(clayProj, 'node_modules/three/build/three.module.js')));

  const claySpec = JSON.parse(fs.readFileSync(path.join(clayProj, 'character-spec.json'), 'utf8'));
  assert.equal(claySpec.schemaVersion, 2);
  assert.equal(claySpec.styleId, 'clay-chibi');
  assert.equal(claySpec.backend, 'blender-bpy');
  assert.equal(claySpec.renderProfile, 'clay-matte');

  const voxelProj = path.join(work, 'voxel-demo');
  scaffoldCharacter({
    target: voxelProj,
    id: 'voxel-demo',
    label: '测试体素角色',
    port: '4292',
    styleId: 'voxel-chibi',
    preview: false,
    menuActions: false
  });
  assert(fs.existsSync(path.join(voxelProj, 'character/model.mjs')));
  assert(fs.existsSync(path.join(voxelProj, 'character/rig.html')));
  assert(fs.existsSync(path.join(voxelProj, 'node_modules/three/build/three.module.js')));

  // 4. Test offline HTML & Playground packaging on synthetic blender-bpy project using a valid rigged GLB
  const syntheticGlb = path.join(clayProj, 'output/clay-demo-rigged.glb');
  fs.copyFileSync(path.join(ROOT, 'examples/moss-courier/output/moss-courier-rigged.glb'), syntheticGlb);
  claySpec.standardPhysics = {
    version: 1,
    bones: [{ name: 'neck', stiffness: 80, damping: 12, maxAngle: 0.15 }]
  };
  fs.writeFileSync(path.join(clayProj, 'character-spec.json'), JSON.stringify(claySpec, null, 2));

  const specCheck = validateGlbContract(syntheticGlb, {
    styleId: 'clay-chibi',
    specPath: path.join(clayProj, 'character-spec.json'),
    mode: 'rigged'
  });
  assert.equal(specCheck.pass, true, `Synthetic contract failed: ${specCheck.errors.join('; ')}`);

  const offlineHtml = path.join(clayProj, 'output/clay-demo.html');
  execFileSync(py, ['-X', 'utf8', path.join(ROOT, 'scripts/build_html.py'), '--project', clayProj, '--output', offlineHtml, '--title', '测试黏土角色'], {
    stdio: 'pipe'
  });
  const htmlContent = fs.readFileSync(offlineHtml, 'utf8');
  assert(htmlContent.includes('<script type="importmap">'), 'Offline HTML missing importmap');
  assert(htmlContent.includes('<script id="model-data" type="application/json">'), 'Offline HTML missing model-data');
  assert(!htmlContent.includes('.loadAsync(') && !htmlContent.includes('fetch('), 'Offline HTML leaked network calls');

  const pgHtml = path.join(clayProj, 'output/clay-demo-pg.html');
  execFileSync(py, ['-X', 'utf8', path.join(ROOT, 'scripts/build_playground.py'), '--spec', path.join(clayProj, 'character-spec.json'), '--output', pgHtml, '--title', '测试黏土角色'], {
    stdio: 'pipe'
  });
  const pgContent = fs.readFileSync(pgHtml, 'utf8');
  assert(pgContent.includes('"standardPhysics"'), 'Playground HTML missing injected standardPhysics');
  assert(pgContent.includes('"clay-matte"'), 'Playground HTML missing renderProfile');
  assert(pgContent.includes('id="manualControl"'), 'Playground HTML missing #manualControl button');
  assert(pgContent.includes('id="singleManualControl"'), 'Playground HTML missing #singleManualControl button');
  assert(pgContent.includes('id="controlHud"'), 'Playground HTML missing #controlHud banner');
  const pgImportMatch = pgContent.match(/<script type="importmap">([\s\S]*?)<\/script>/);
  assert(pgImportMatch, 'Playground HTML missing importmap');
  const pgImports = JSON.parse(pgImportMatch[1]).imports;
  const decodeDataJs = key => Buffer.from(pgImports[key].split(',', 2)[1], 'base64').toString('utf8');
  const pgAppJs = decodeDataJs('pg/app/app.mjs');
  const pgArmJs = decodeDataJs('pg/app/arm-motion.mjs');
  const pgKbJs = decodeDataJs('pg/app/keyboard-controller.mjs');
  assert(pgAppJs.includes('applyLegSwing') && pgArmJs.includes('applyLegSwing'), 'Playground HTML missing patched applyLegSwing runtime');
  assert(pgAppJs.includes('applyArmWave') && pgArmJs.includes('applyArmWave'), 'Playground HTML missing patched applyArmWave runtime');
  assert(pgAppJs.includes('applyLocomotionPose') && pgArmJs.includes('applyLocomotionPose'), 'Playground HTML missing full-body locomotion runtime');
  assert(pgAppJs.includes('createKeyboardController') && pgKbJs.includes('createKeyboardController'), 'Playground HTML missing keyboard controller runtime');

  // 5. Verify rig-agnostic Run/Walk/Wave & full-body locomotion across BOTH Blender (clay-minimal) and Three.js (moss-courier) rigs
  const loader = new GLTFLoader();
  const norm = s => s.toLowerCase().replace(/[._\-\s]/g, '');
  const gaitResults = {};
  for (const [label, glbRel] of [
    ['clayMinimal', 'examples/clay-minimal/output/clay-minimal-rigged.glb'],
    ['mossCourier', 'examples/moss-courier/output/moss-courier-rigged.glb']
  ]) {
    const buf = fs.readFileSync(path.join(ROOT, glbRel));
    const { scene: rig } = await loader.parseAsync(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength), '');
    const boneMap = new Map();
    rig.traverse(o => { if (o.isBone) boneMap.set(norm(o.name), o); });
    const boneFn = n => boneMap.get(norm(n));
    const armFrames = captureArmFrames(rig, boneFn);
    const legFrames = captureLegFrames(rig, boneFn);
    const bodyFrames = captureBodyFrames(rig, boneFn);
    const bundle = { armFrames, legFrames, bodyFrames, restPos: bodyFrames.restPos };
    assert.equal(legFrames.length, 4, `${label}: expected 4 leg frames`);
    assert(armFrames.length >= 4, `${label}: expected >= 4 arm frames`);

    const hips = boneFn('hips'), chest = boneFn('chest');
    const thighL = boneFn('thigh.L'), shinL = boneFn('shin.L'), footL = boneFn('foot.L');
    const thighR = boneFn('thigh.R'), shinR = boneFn('shin.R'), footR = boneFn('foot.R');
    const shL = boneFn('shoulder.L'), handL = boneFn('hand.L');
    const shR = boneFn('shoulder.R'), handR = boneFn('hand.R');
    const bindChestLeanZ = new T.Vector3(0, 1, 0).applyQuaternion(chest.getWorldQuaternion(new T.Quaternion())).z;

    for (const phase of [0, 0.5, 1.0, 1.57, 2.3, 3.14, 4.1, 4.71, 5.6]) {
      applyLocomotionPose(rig, bundle, { phase, runBlend: 1, speedBlend: 1, turnBank: 0, airBlend: 0 });
      rig.updateMatrixWorld(true);
      const hp = hips.getWorldPosition(new T.Vector3());
      for (const [tB, sB, fB, sTag] of [[thighL, shinL, footL, 'L'], [thighR, shinR, footR, 'R']]) {
        const tp = tB.getWorldPosition(new T.Vector3());
        const sp = sB.getWorldPosition(new T.Vector3());
        const fp = fB.getWorldPosition(new T.Vector3());
        assert(fp.y < hp.y - 0.04, `${label} ${sTag} foot flipped near/above hips at phase ${phase}: footY=${fp.y}, hipY=${hp.y}`);
        assert(fp.y < sp.y, `${label} ${sTag} shin pointing upward at phase ${phase}: footY=${fp.y}, shinY=${sp.y}`);
        const thighPitch = Math.atan2(sp.z - tp.z, -(sp.y - tp.y));
        const shinPitch = Math.atan2(fp.z - sp.z, -(fp.y - sp.y));
        assert(
          shinPitch <= thighPitch + 0.02,
          `${label} ${sTag} knee bent forward at phase ${phase}: shinPitch=${shinPitch} > thighPitch=${thighPitch}`
        );
      }
    }
    applyLocomotionPose(rig, bundle, { phase: Math.PI, runBlend: 1, speedBlend: 1 });
    rig.updateMatrixWorld(true);
    const runChestLeanZ = new T.Vector3(0, 1, 0).applyQuaternion(chest.getWorldQuaternion(new T.Quaternion())).z;
    const hipsYawX = new T.Vector3(0, 0, 1).applyQuaternion(hips.getWorldQuaternion(new T.Quaternion())).x;
    const chestYawX = new T.Vector3(0, 0, 1).applyQuaternion(chest.getWorldQuaternion(new T.Quaternion())).x;
    assert(runChestLeanZ - bindChestLeanZ > 0.08, `${label} chest failed to pitch forward in run`);
    assert(hipsYawX > 0.05 && chestYawX < -0.05, `${label} missing hip/chest counter-twist in run`);

    if (label === 'clayMinimal') {
      const boxM = new T.Box3().setFromObject(rig);
      const scalePg = 4.0 / boxM.getSize(new T.Vector3()).y;
      const meta = legFrames.meta;
      for (const [gMode, rbVal, kbSpeed, stanceFrac] of [['walk', 0, 2.05, 0.56], ['run', 1, 3.45, 0.40]]) {
        const omega = computeStrideOmega(meta.legLen, scalePg, kbSpeed, rbVal);
        const stanceZs = [];
        const footTargets = [];
        const hipYs = [];
        let minHandRelHipZ = Infinity;
        let maxKneeRad = 0;
        let maxStanceKneeRad = 0;
        let stancePlanted = false;
        const N = 64;
        for (let i = 0; i < N; i++) {
          const u = i / N;
          footTargets.push(computeFootTarget(u, meta, rbVal, 1, 0));
          applyLocomotionPose(rig, bundle, { phase: u * Math.PI * 2, runBlend: rbVal, speedBlend: 1 });
          rig.updateMatrixWorld(true);
          const hp = hips.getWorldPosition(new T.Vector3());
          const tp = thighL.getWorldPosition(new T.Vector3());
          const sp = shinL.getWorldPosition(new T.Vector3());
          const fLp = footL.getWorldPosition(new T.Vector3());
          const fRp = footR.getWorldPosition(new T.Vector3());
          hipYs.push(hp.y);
          const lowest = Math.min(fLp.y - meta.soleOffsetY, fRp.y - meta.soleOffsetY);
          if (gMode === 'walk') {
            assert(lowest >= -0.006 && lowest <= 0.008, `clayMinimal walk foot floated/sank at u=${u}: lowest=${lowest}`);
          } else if (u < stanceFrac) {
            if (lowest >= -0.006 && lowest <= 0.008) stancePlanted = true;
          }
          if (u >= 0.08 && u <= stanceFrac - 0.08) stanceZs.push({ u, z: fLp.z });
          minHandRelHipZ = Math.min(
            minHandRelHipZ,
            handL.getWorldPosition(new T.Vector3()).z - hp.z
          );
          const thighPitch = Math.atan2(sp.z - tp.z, -(sp.y - tp.y));
          const shinPitch = Math.atan2(fLp.z - sp.z, -(fLp.y - sp.y));
          const kneeRad = thighPitch - shinPitch;
          maxKneeRad = Math.max(maxKneeRad, kneeRad);
          if (u < stanceFrac) maxStanceKneeRad = Math.max(maxStanceKneeRad, kneeRad);
        }
        let maxTgtDy = 0, maxTgtD2z = 0, maxHipD2y = 0;
        for (let i = 0; i < N; i++) {
          const nxt = (i + 1) % N;
          const prv = (i - 1 + N) % N;
          maxTgtDy = Math.max(maxTgtDy, Math.abs(footTargets[nxt].y - footTargets[i].y));
          maxTgtD2z = Math.max(maxTgtD2z, Math.abs(footTargets[nxt].z - 2 * footTargets[i].z + footTargets[prv].z));
          maxHipD2y = Math.max(maxHipD2y, Math.abs(hipYs[nxt] - 2 * hipYs[i] + hipYs[prv]));
        }
        assert(maxTgtDy < 0.012, `clayMinimal ${gMode} foot Y discontinuity: maxTgtDy=${maxTgtDy}`);
        assert(maxTgtD2z < 0.012, `clayMinimal ${gMode} foot Z C1 kink: maxTgtD2z=${maxTgtD2z}`);
        assert(maxHipD2y < 0.0025, `clayMinimal ${gMode} hip Y jerk spike: maxHipD2y=${maxHipD2y}`);
        assert(maxStanceKneeRad < 1.05, `clayMinimal ${gMode} stance knee bent too deep: ${maxStanceKneeRad}`);
        assert(maxKneeRad < 1.45, `clayMinimal ${gMode} swing knee over-folded: ${maxKneeRad}`);
        if (gMode === 'run') assert(stancePlanted, 'clayMinimal run stance never planted sole solidly on floor');
        const dZ = stanceZs[0].z - stanceZs[stanceZs.length - 1].z;
        const dU = stanceZs[stanceZs.length - 1].u - stanceZs[0].u;
        const footSpeedPg = (dZ / (dU * (2 * Math.PI / omega))) * scalePg;
        const slipRatio = kbSpeed / footSpeedPg;
        assert(slipRatio >= 0.90 && slipRatio <= 1.12, `clayMinimal ${gMode} slipRatio out of bounds: ${slipRatio}`);
        assert(minHandRelHipZ < -0.05, `clayMinimal ${gMode} arm failed to swing behind hips: ${minHandRelHipZ}`);
      }
    }

    for (const wTime of [0, 0.24, 0.48, 0.72, 0.96]) {
      applyArmWave(rig, armFrames, wTime);
      rig.updateMatrixWorld(true);
      const shp = shR.getWorldPosition(new T.Vector3());
      const hndp = handR.getWorldPosition(new T.Vector3());
      const shLp = shL.getWorldPosition(new T.Vector3());
      const hndLp = handL.getWorldPosition(new T.Vector3());
      assert(hndp.y > shp.y, `${label} right hand did not raise during wave at t=${wTime}: handY=${hndp.y}, shY=${shp.y}`);
      if (label === 'clayMinimal') {
        assert(hndp.y > shp.y + 0.08, `${label} right hand raised too low during wave at t=${wTime}: ${hndp.y}`);
        assert(hndp.x < -0.245, `${label} right hand clipped head envelope at t=${wTime}: handR.x=${hndp.x}`);
        assert(hndLp.y < shLp.y - 0.14, `${label} non-waving left arm did not relax at t=${wTime}: handL.y=${hndLp.y}`);
        assert(hndLp.x < 0.26, `${label} left arm stuck in wide A-pose at t=${wTime}: handL.x=${hndLp.x}`);
      }
    }
    gaitResults[label] = true;
  }

  // 6. Verify Playground autonomous keyboard movement controller (inertia, banking, phase continuity, bounds)
  const mvFwd = computeMoveVector(new Set(['KeyW']), { x: 0, z: -1 });
  assert.equal(mvFwd.moving, true);
  assert(Math.abs(mvFwd.x) < 1e-6 && mvFwd.z < -0.99);
  const mvRot = computeMoveVector(new Set(['ArrowRight']), { x: 1, z: 0 });
  assert(Math.abs(mvRot.x) < 1e-6 && mvRot.z > 0.99);

  const mockActor = {
    id: 1,
    state: 'idle',
    walkRate: 1,
    slot: { position: new T.Vector3(0, 0, 0), rotation: { y: 0 } }
  };
  const mockCamera = { position: new T.Vector3(0, 5, 10) };
  const mockControls = { target: new T.Vector3(0, 1, 0) };
  let activeBounds = { type: 'circle', radius: 13.5 };
  let physicsKicks = 0;
  let resets = 0;
  const kb = createKeyboardController({
    getActor: () => mockActor,
    getMode: () => 'playground',
    getBounds: () => activeBounds,
    getCamera: () => mockCamera,
    getControls: () => mockControls,
    setAction: (a, act) => { a.state = act; },
    kickPhysics: () => { physicsKicks++; },
    onReset: () => { resets++; },
    targetElement: null
  });
  kb.pressKey('KeyW');
  assert.equal(kb.isEnabled(), true, 'WASD should auto-enable keyboard control');
  const camZ0 = mockCamera.position.z;
  const tgtZ0 = mockControls.target.z;
  const snap1 = kb.update(1 / 120);
  assert(snap1.speed > 0 && snap1.speed < 1.0, 'Acceleration must ramp smoothly instead of teleporting');
  for (let i = 0; i < 30; i++) kb.update(1 / 120);
  assert.equal(mockActor.state, 'walk');
  assert(mockActor.locomotion.speedBlend > 0.85, 'Walk speedBlend should ramp up smoothly');
  assert(mockActor.locomotion.runBlend < 0.1, 'Walk runBlend should stay low');
  assert(mockActor.slot.position.z < -0.35, 'KeyW should move actor forward along camera XZ');
  assert(Math.abs((mockCamera.position.z - camZ0) - mockActor.slot.position.z) < 1e-6, 'Camera must track actor displacement');
  assert(Math.abs((mockControls.target.z - tgtZ0) - mockActor.slot.position.z) < 1e-6, 'Orbit target must track actor displacement');

  const phaseBeforeRun = mockActor.locomotion.phase;
  const walkZ = mockActor.slot.position.z;
  kb.pressKey('ShiftLeft');
  const snapRunStart = kb.update(1 / 120);
  assert(snapRunStart.phase >= phaseBeforeRun, 'Walk->Run transition must preserve continuous stride phase');
  for (let i = 0; i < 35; i++) kb.update(1 / 120);
  assert.equal(mockActor.state, 'run');
  assert(mockActor.locomotion.runBlend > 0.75, 'Sprint runBlend must blend smoothly toward 1');
  const runDelta = Math.abs(mockActor.slot.position.z - walkZ);
  assert(runDelta > Math.abs(walkZ) * 1.6, 'ShiftLeft should accelerate cleanly into sprint speed');

  // Corner left turn should induce negative turnBank
  kb.releaseKey('KeyW');
  kb.pressKey('KeyA');
  for (let i = 0; i < 10; i++) kb.update(1 / 120);
  assert(mockActor.locomotion.turnBank < -0.05, `Turning left should induce corner bank: turnBank=${mockActor.locomotion.turnBank}`);

  // Smooth deceleration back to idle
  kb.releaseKey('KeyA');
  kb.releaseKey('ShiftLeft');
  const decelSnap = kb.update(1 / 120);
  assert(decelSnap.speed > 0.5, 'Releasing keys must decelerate smoothly with inertia');
  for (let i = 0; i < 60; i++) kb.update(1 / 120);
  assert.equal(mockActor.state, 'idle', 'After smooth deceleration actor settles to idle');
  assert(mockActor.locomotion.speedBlend < 0.05, 'After stopping speedBlend decays toward 0');

  kb.pressKey('Space');
  for (let i = 0; i < 40; i++) kb.update(1 / 120);
  assert(mockActor.slot.position.y > 0.5, 'Space should arc character upward');
  assert(mockActor.locomotion.airBlend > 0.5, 'Airborne jump raises airBlend');
  for (let i = 0; i < 65; i++) kb.update(1 / 120);
  assert.equal(mockActor.slot.position.y, 0, 'Character should land cleanly at y=0');
  assert.equal(physicsKicks, 1, 'Landing from jump should trigger kickPhysics');

  kb.pressKey('KeyE');
  assert.equal(mockActor.state, 'wave', 'KeyE while stationary should trigger wave');

  activeBounds = { type: 'box', minX: -5, maxX: 5, minZ: -5, maxZ: 5 };
  kb.pressKey('KeyW');
  kb.pressKey('ShiftLeft');
  for (let i = 0; i < 240; i++) kb.update(1 / 120);
  assert(mockActor.slot.position.z >= -5.0001 && mockActor.slot.position.z <= 5.0001, 'Box bounds clamp Z');
  assert(Math.abs((mockCamera.position.z - camZ0) - mockActor.slot.position.z) < 1e-6, 'Camera stops cleanly at boundary clamp');

  kb.pressKey('KeyR');
  assert.equal(resets, 1);
  assert.equal(mockActor.slot.position.z, 0);
  assert.equal(mockActor.state, 'idle');
  assert.equal(mockActor.locomotion, null);
  kb.dispose();

  console.log(
    JSON.stringify(
      {
        pass: true,
        silverWolfContract: { pass: sw.pass, triangles: sw.triangles, joints: sw.joints },
        mossContract: { pass: moss.pass, triangles: moss.triangles, joints: moss.joints },
        rawRefRejected: rawRefChecked,
        scaffoldClay: true,
        scaffoldVoxel: true,
        offlineHtmlBundled: true,
        playgroundBundledWithStandardPhysics: true,
        gaitKinematicsVerified: gaitResults,
        keyboardControllerVerified: true
      },
      null,
      2
    )
  );
} finally {
  fs.rmSync(work, { recursive: true, force: true });
}
