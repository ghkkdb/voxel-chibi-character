import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { getRenderProfile } from './render-profiles.mjs';
import { createPhysicsAdapter } from './physics-adapter.mjs';
import { createExpressionDriver, EXPRESSION_NAMES, LAYER_NAMES } from './expression-drivers/index.mjs';
import {
  captureArmFrames,
  captureLegFrames,
  captureBodyFrames,
  applyLocomotionPose
} from './arm-motion.mjs';

const $ = id => document.getElementById(id);

function base64ToBuffer(b64) {
  const clean = b64.replace(/^data:[^,]*,/, '');
  const bytes = Uint8Array.from(atob(clean), c => c.charCodeAt(0));
  return bytes.buffer;
}

/* ONLINE_LOAD_START */
async function loadOnlineData(specOverride) {
  let spec = specOverride;
  if (!spec) {
    const res = await fetch('../character-spec.json');
    if (!res.ok) throw new Error('无法读取 character-spec.json');
    spec = await res.json();
  }
  const id = spec.id;
  const previewOnly = spec.delivery?.mode === 'preview' || spec.dynamics?.mode === 'static';
  const candidates = previewOnly
    ? [`../output/${id}.glb`, `../output/${id}-rigged.glb`, `./${id}.glb`]
    : [`../output/${id}-rigged.glb`, `../output/${id}.glb`, `./${id}-rigged.glb`, `./${id}.glb`];

  const loader = new GLTFLoader();
  let gltf = null;
  let loadedFrom = '';
  let lastErr = null;
  for (const url of candidates) {
    try {
      gltf = await loader.loadAsync(url);
      loadedFrom = url;
      break;
    } catch (err) {
      lastErr = err;
    }
  }
  if (!gltf) throw lastErr || new Error('未找到可加载的 GLB 模型');
  return { spec, gltf, loadedFrom };
}
/* ONLINE_LOAD_END */

async function loadOfflineData() {
  const el = $('model-data');
  if (!el) return null;
  const payload = JSON.parse(el.textContent);
  const spec = payload.spec ?? {};
  const b64 = payload.rigged || payload.static;
  if (!b64) throw new Error('离线模型数据缺失');
  const gltf = await new GLTFLoader().parseAsync(base64ToBuffer(b64), '');
  return { spec, gltf, loadedFrom: payload.rigged ? 'embedded:rigged' : 'embedded:static', payload };
}

async function main() {
  const offline = await loadOfflineData();
  const data = offline ?? (typeof loadOnlineData === 'function' ? await loadOnlineData() : null);
  if (!data) throw new Error('未能初始化模型数据');

  const { spec, gltf, loadedFrom } = data;
  const profile = getRenderProfile(spec.renderProfile || (spec.styleId === 'voxel-chibi' ? 'voxel-flat' : 'clay-matte'));

  if ($('charTitle')) $('charTitle').textContent = spec.label || spec.id || '角色预览';
  if ($('charSubtitle')) {
    $('charSubtitle').textContent = `${spec.styleId || 'custom'} · ${spec.backend || 'glb'} · ${spec.delivery?.mode || 'final'}`;
  }

  const host = $('view');
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = profile.toneMapping === 'ACESFilmic' ? THREE.ACESFilmicToneMapping : THREE.NoToneMapping;
  renderer.toneMappingExposure = profile.toneMappingExposure ?? 1.0;
  renderer.setClearColor(profile.background || '#f2ebe1');
  host.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(profile.background || '#f2ebe1');

  const L = profile.lighting;
  const hemi = new THREE.HemisphereLight(L.hemiSky, L.hemiGround, L.hemiIntensity);
  scene.add(hemi);

  const key = new THREE.DirectionalLight(L.keyColor, L.keyIntensity);
  key.position.set(...L.keyPosition);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.bias = -0.0005;
  scene.add(key);

  const fill = new THREE.DirectionalLight(L.fillColor, L.fillIntensity);
  fill.position.set(...L.fillPosition);
  scene.add(fill);

  if (L.rimColor) {
    const rim = new THREE.DirectionalLight(L.rimColor, L.rimIntensity ?? 0.5);
    rim.position.set(...(L.rimPosition || [0, 4, -4]));
    scene.add(rim);
  }

  const rig = gltf.scene;
  scene.add(rig);

  let triangles = 0;
  let meshCount = 0;
  const bones = [];
  const boneMap = new Map();
  const restState = [];
  const norm = s => s.toLowerCase().replace(/[._\-\s]/g, '');

  rig.traverse(obj => {
    restState.push([obj, obj.position.clone(), obj.quaternion.clone(), obj.scale.clone()]);
    if (obj.isBone) {
      bones.push(obj);
      boneMap.set(norm(obj.name), obj);
    }
    if (obj.isMesh) {
      meshCount++;
      obj.castShadow = true;
      obj.receiveShadow = true;
      triangles += (obj.geometry.index ? obj.geometry.index.count : obj.geometry.attributes.position.count) / 3;
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const m of mats) {
        if (m && profile.flatShading && m.flatShading !== undefined) {
          m.flatShading = true;
          m.needsUpdate = true;
        }
      }
    }
  });

  rig.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(rig);
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  const height = Math.max(size.y, 0.5);

  const floor = new THREE.Mesh(
    new THREE.CircleGeometry(height * 1.4, 48),
    new THREE.MeshStandardMaterial({ color: profile.floorColor || '#e7ded1', roughness: 0.95, metalness: 0 })
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = box.min.y - 0.002;
  floor.receiveShadow = true;
  scene.add(floor);

  const camera = new THREE.PerspectiveCamera(34, 1, 0.02, height * 40);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.target.copy(center);

  function setView(name) {
    const dist = (height * 0.65) / Math.tan((camera.fov * Math.PI) / 360);
    const dirs = {
      front: [0, 0.05, 1],
      back: [0, 0.05, -1],
      right: [1, 0.05, 0],
      left: [-1, 0.05, 0],
      three_left: [-0.62, 0.16, 0.78],
      three_right: [0.62, 0.16, 0.78],
      top: [0, 1.0, 0.12],
      bottom: [0, -1.0, 0.18]
    };
    const d = new THREE.Vector3(...(dirs[name] || dirs.three_left)).normalize();
    camera.position.copy(center).addScaledVector(d, dist * 1.15);
    controls.target.copy(center);
    controls.update();
  }

  function resize() {
    const w = host.clientWidth || 640;
    const h = host.clientHeight || 420;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize);
  resize();
  setView('three_left');

  const skeletonHelper = new THREE.SkeletonHelper(rig);
  skeletonHelper.visible = false;
  scene.add(skeletonHelper);

  const mixer = new THREE.AnimationMixer(rig);
  let activeAction = null;
  let paused = false;
  let autoRotate = false;
  let gaitMode = 'none';
  let gaitTime = 0;
  let gaitBlend = 0;
  let runBlend = 0;

  const armFrames = captureArmFrames(rig, name => boneMap.get(norm(name)));
  const legFrames = captureLegFrames(rig, name => boneMap.get(norm(name)));
  const bodyFrames = captureBodyFrames(rig, name => boneMap.get(norm(name)));
  const restPos = rig.position.clone();
  const hasGaitBones = ['thigh.L', 'thigh.R', 'shin.L', 'shin.R'].every(n => boneMap.has(norm(n)));

  function resetBindPose() {
    mixer.stopAllAction();
    activeAction = null;
    gaitMode = 'none';
    gaitBlend = 0;
    for (const [obj, p, q, s] of restState) {
      obj.position.copy(p);
      obj.quaternion.copy(q);
      obj.scale.copy(s);
    }
    rig.updateMatrixWorld(true);
  }

  function playClip(clipName) {
    resetBindPose();
    const clip = gltf.animations.find(c => c.name === clipName);
    if (clip) {
      activeAction = mixer.clipAction(clip).reset().play();
      paused = false;
      if ($('pauseBtn')) $('pauseBtn').textContent = '暂停';
    }
  }

  const clipBar = $('clipButtons');
  if (clipBar) {
    clipBar.innerHTML = '';
    for (const clip of gltf.animations) {
      const btn = document.createElement('button');
      btn.textContent = clip.name;
      btn.onclick = () => playClip(clip.name);
      clipBar.appendChild(btn);
    }
    if (hasGaitBones) {
      for (const [modeName, label] of [['walk', '演示走路'], ['run', '演示跑步']]) {
        const btn = document.createElement('button');
        btn.textContent = label;
        btn.onclick = () => {
          mixer.stopAllAction();
          activeAction = null;
          gaitMode = modeName;
          paused = false;
        };
        clipBar.appendChild(btn);
      }
    }
  }

  const idleClip = gltf.animations.find(c => /idle/i.test(c.name)) || gltf.animations[0];
  if (idleClip) playClip(idleClip.name);

  const physics = createPhysicsAdapter(rig, spec);
  if ($('physicsToggle')) {
    $('physicsToggle').disabled = physics.activeCount === 0;
    $('physicsToggle').onclick = () => {
      physics.enabled = !physics.enabled;
      physics.reset();
      $('physicsToggle').textContent = physics.enabled ? '关闭动态物理' : '开启动态物理';
    };
  }
  if ($('physicsKick')) {
    $('physicsKick').disabled = physics.activeCount === 0;
    $('physicsKick').onclick = () => physics.kick();
  }

  let expr = null;
  try {
    expr = createExpressionDriver(rig, {
      driver: spec.expressions?.driver ?? 'auto',
      default: spec.expressions?.default ?? 'Normal',
      autoBlink: spec.expressions?.autoBlink !== false,
      targetMesh: spec.expressions?.targetMesh,
      palette: spec.palette ?? {}
    });
  } catch (err) {
    expr = null;
    console.warn('Expression driver fallback:', err);
  }

  if ($('expressionButtons') && expr) {
    for (const [id, cn] of Object.entries(EXPRESSION_NAMES)) {
      const btn = document.createElement('button');
      btn.textContent = `${cn} · ${id}`;
      btn.onclick = () => expr.set(id);
      $('expressionButtons').appendChild(btn);
    }
    const blinkBtn = document.createElement('button');
    blinkBtn.textContent = '眨眼一次';
    blinkBtn.onclick = () => { expr.set('Normal'); expr.blink(); };
    $('expressionButtons').appendChild(blinkBtn);
  }

  if ($('layerToggles') && expr && expr.driver === 'uv-atlas') {
    for (const [id, cn] of Object.entries(LAYER_NAMES)) {
      const label = document.createElement('label');
      label.style.margin = '0 8px';
      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.onchange = () => expr.toggle(id, cb.checked);
      label.append(cb, ' ', cn);
      $('layerToggles').appendChild(label);
    }
  }

  document.querySelectorAll('[data-view]').forEach(btn => {
    btn.onclick = () => setView(btn.dataset.view);
  });
  if ($('bindBtn')) $('bindBtn').onclick = resetBindPose;
  if ($('pauseBtn')) {
    $('pauseBtn').onclick = () => {
      paused = !paused;
      $('pauseBtn').textContent = paused ? '播放' : '暂停';
    };
  }
  if ($('rotateBtn')) {
    $('rotateBtn').onclick = () => {
      autoRotate = !autoRotate;
      controls.autoRotate = autoRotate;
      $('rotateBtn').textContent = autoRotate ? '停止旋转' : '自动旋转';
    };
  }
  if ($('bonesBtn')) {
    $('bonesBtn').onclick = () => {
      skeletonHelper.visible = !skeletonHelper.visible;
      $('bonesBtn').textContent = skeletonHelper.visible ? '隐藏骨骼' : '显示骨骼';
    };
  }

  if ($('downloadGlb') && offline?.payload?.rigged) {
    $('downloadGlb').hidden = false;
    $('downloadGlb').onclick = () => {
      const blob = new Blob([base64ToBuffer(offline.payload.rigged)], { type: 'model/gltf-binary' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${spec.id || 'character'}-rigged.glb`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    };
  }

  if ($('status')) {
    $('status').textContent = `${Math.round(triangles).toLocaleString()} 三角面 · ${meshCount} 网格 · ${bones.length} 骨骼 · 动态链 ${physics.activeCount} · 表情驱动 ${expr?.driver ?? 'none'} · 来源 ${loadedFrom}`;
  }

  window.characterDebug = () => ({
    spec,
    triangles: Math.round(triangles),
    meshCount,
    bones: bones.length,
    animations: gltf.animations.map(a => a.name),
    physics: physics.metrics,
    expression: expr?.state ?? null
  });

  let last = performance.now();
  function frame(now) {
    requestAnimationFrame(frame);
    const dt = Math.min(0.05, Math.max(0, (now - last) / 1000));
    last = now;
    if (!paused) {
      mixer.update(dt);
      if (gaitMode !== 'none') {
        gaitBlend = Math.min(1, gaitBlend + dt * 7.5);
        const targetRun = gaitMode === 'run' ? 1 : 0;
        runBlend += (targetRun - runBlend) * Math.min(1, dt * 6.5);
        gaitTime += dt;
        const phase = gaitTime * (9.2 + 2.4 * runBlend);
        applyLocomotionPose(
          rig,
          { armFrames, legFrames, bodyFrames, restPos },
          { phase, runBlend, speedBlend: gaitBlend, time: gaitTime }
        );
      }
      physics.update(dt);
      expr?.update(dt);
    }
    controls.update();
    renderer.render(scene, camera);
  }
  requestAnimationFrame(frame);
}

main().catch(err => {
  console.error(err);
  const el = $('status');
  if (el) el.textContent = '加载失败：' + (err?.message || String(err));
});
