import * as T from 'three';

const AXIS_X = new T.Vector3(1, 0, 0);

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const lerp = (a, b, t) => a + (b - a) * t;
const smoothMin = (a, b, k) => {
  const h = Math.max(k - Math.abs(a - b), 0) / k;
  return Math.min(a, b) - h * h * k * 0.25;
};

function makeOrthoBasis(dir, refHint) {
  const y = dir.clone().normalize();
  const ref = refHint.clone();
  const len = ref.length();
  if (len < 1e-6 || Math.abs(y.dot(ref.clone().divideScalar(len))) > 0.985) {
    ref.set(0, Math.abs(y.y) < 0.9 ? 1 : 0, Math.abs(y.y) < 0.9 ? 0 : 1);
  }
  const z = ref.addScaledVector(y, -y.dot(ref)).normalize();
  const x = new T.Vector3().crossVectors(y, z).normalize();
  return new T.Matrix4().makeBasis(x, y, z);
}

function poseSegment(inverse, f, targetDir, thumbHint) {
  const targetBasis = makeOrthoBasis(targetDir, thumbHint);
  const deltaQ = new T.Quaternion().setFromRotationMatrix(targetBasis.multiply(f.bindBasisInv));
  const desired = deltaQ.clone().multiply(f.rotation);
  const parent = inverse.clone().multiply(f.joint.parent.getWorldQuaternion(new T.Quaternion()));
  f.joint.quaternion.copy(parent.invert().multiply(desired));
  f.joint.updateWorldMatrix(false, true);
  return deltaQ;
}

// Calibrate from the actual bind pose, including A-pose arms and mirrored local axes.
export function captureArmFrames(rig, bone) {
  rig.updateMatrixWorld(true);
  const inverse = rig.getWorldQuaternion(new T.Quaternion()).invert();
  const frames = [];
  const fwdRef = new T.Vector3(0, 0, 1);
  for (const side of ['L', 'R']) {
    for (const [name, child] of [['upper_arm', 'forearm'], ['forearm', 'hand']]) {
      const joint = bone(name + '.' + side);
      const tip = bone(child + '.' + side);
      if (!joint || !tip) continue;
      const direction = tip.getWorldPosition(new T.Vector3())
        .sub(joint.getWorldPosition(new T.Vector3()))
        .normalize()
        .applyQuaternion(inverse);
      frames.push({
        joint,
        side,
        name,
        direction,
        rotation: inverse.clone().multiply(joint.getWorldQuaternion(new T.Quaternion())),
        bindBasisInv: makeOrthoBasis(direction, fwdRef).transpose()
      });
    }
  }
  return frames;
}

export function applyArmRelax(rig, frames, time = 0, sides = ['L', 'R']) {
  if (!frames || frames.length === 0) return;
  const inverse = rig.getWorldQuaternion(new T.Quaternion()).invert();
  const targetDir = new T.Vector3();
  const thumbHint = new T.Vector3();
  for (const passName of ['upper_arm', 'forearm']) {
    for (const f of frames) {
      if (f.name !== passName || !sides.includes(f.side)) continue;
      const sign = f.side === 'L' ? 1 : -1;
      const sway = 0.025 * Math.sin(time * 2.4 + (sign > 0 ? 0 : 1.2));
      if (passName === 'upper_arm') {
        targetDir.set(sign * 0.28, -0.96, 0.05 + sway).normalize();
        thumbHint.set(0, 0.05, 1);
      } else {
        targetDir.set(sign * 0.20, -0.96, 0.20 + sway).normalize();
        thumbHint.set(0, 0.20, 0.98);
      }
      poseSegment(inverse, f, targetDir, thumbHint);
    }
  }
}

export function computeStrideOmega(legLen, actorScale, groundSpeed, runBlend = 0) {
  const rb = clamp(runBlend ?? 0, 0, 1);
  const halfStride = lerp(0.42, 0.46, rb) * Math.max(0.05, legLen || 0.2044);
  const stanceFrac = lerp(0.56, 0.40, rb);
  const vModel = Math.max(0, Number(groundSpeed) || 0) / Math.max(1e-4, actorScale || 1);
  return (Math.PI * stanceFrac / halfStride) * vModel;
}

export function applyArmSwing(rig, frames, phase, kind, opts = {}) {
  const foreDelta = { L: new T.Quaternion(), R: new T.Quaternion() };
  if (!frames || frames.length === 0) return foreDelta;
  const inverse = rig.getWorldQuaternion(new T.Quaternion()).invert();
  const runBlend = clamp(opts.runBlend ?? (kind === 'walk' ? 0 : 1), 0, 1);
  const speedBlend = clamp(opts.speedBlend ?? 1, 0, 1);
  const airBlend = clamp(opts.airBlend ?? 0, 0, 1);
  const baseSignal = opts.strideSignal !== undefined ? opts.strideSignal : -Math.cos(phase);
  const lagSignal = -Math.cos(phase - 0.25);

  const swingDir = new T.Vector3();
  const relaxDir = new T.Vector3();
  const swingThumb = new T.Vector3();
  const relaxThumb = new T.Vector3();
  const targetDir = new T.Vector3();
  const thumbHint = new T.Vector3();

  // Apply upper_arm before forearm so forearm parent space tracks updated shoulder/elbow transforms.
  for (const passName of ['upper_arm', 'forearm']) {
    for (const f of frames) {
      if (f.name !== passName) continue;
      const sign = f.side === 'L' ? 1 : -1;
      const fwd = sign * baseSignal;
      const fwdLag = sign * lagSignal;
      const upperPitch = lerp(0.38, 0.54, runBlend) * fwd - lerp(0.0, 0.04, runBlend);

      if (passName === 'upper_arm') {
        const outX = lerp(0.24, fwd >= 0 ? 0.26 : 0.28, runBlend) + 0.32 * airBlend;
        const airPitch = upperPitch + 0.22 * airBlend;
        swingDir.set(sign * outX, -Math.cos(airPitch), Math.sin(airPitch)).normalize();
        swingThumb.set(0, Math.sin(airPitch), Math.cos(airPitch));
        relaxDir.set(sign * (0.28 + 0.32 * airBlend), -0.96, 0.05 + 0.22 * airBlend).normalize();
        relaxThumb.set(0, 0.05, 1);
      } else {
        const bendWalk = 0.12 + 0.14 * Math.max(0, fwdLag);
        const bendRun = 0.34 + 0.34 * Math.max(0, fwdLag);
        const bend = lerp(bendWalk, bendRun, runBlend);
        const forePitch = upperPitch + bend + 0.30 * airBlend;
        const outX = lerp(0.18 - 0.02 * Math.max(0, fwd), fwd >= 0 ? 0.16 : 0.22, runBlend) + 0.28 * airBlend;
        swingDir.set(sign * outX, -Math.cos(forePitch), Math.sin(forePitch)).normalize();
        swingThumb.set(0, Math.sin(forePitch), Math.cos(forePitch));
        relaxDir.set(sign * (0.20 + 0.28 * airBlend), -0.96, 0.20 + 0.28 * airBlend).normalize();
        relaxThumb.set(0, 0.20, 0.98);
      }
      const w = clamp(speedBlend + airBlend * (1 - speedBlend), 0, 1);
      targetDir.lerpVectors(relaxDir, swingDir, w).normalize();
      thumbHint.lerpVectors(relaxThumb, swingThumb, w).normalize();
      const dq = poseSegment(inverse, f, targetDir, thumbHint);
      if (passName === 'forearm') {
        foreDelta[f.side] = dq;
      }
    }
  }
  return foreDelta;
}

// Preserve each leg bone's bind world rotation and measure true rig-local leg geometry for grounded IK.
export function captureLegFrames(rig, bone) {
  rig.updateMatrixWorld(true);
  const inverse = rig.getWorldQuaternion(new T.Quaternion()).invert();
  const rigInvMat = rig.matrixWorld.clone().invert();
  const rigWorldPos = rig.getWorldPosition(new T.Vector3());
  let boxMinLocalY = 0;
  const box = new T.Box3().setFromObject(rig);
  if (!box.isEmpty() && Number.isFinite(box.min.y)) {
    boxMinLocalY = new T.Vector3(rigWorldPos.x, box.min.y, rigWorldPos.z).applyMatrix4(rigInvMat).y;
  }

  const frames = [];
  const perSide = {};
  for (const side of ['L', 'R']) {
    const sign = side === 'L' ? 1 : -1;
    const thigh = bone('thigh.' + side);
    const shin = bone('shin.' + side);
    const foot = bone('foot.' + side);
    for (const [name, joint] of [['thigh', thigh], ['shin', shin]]) {
      if (!joint) continue;
      frames.push({
        joint,
        side,
        sign,
        name,
        bindRigQuat: inverse.clone().multiply(joint.getWorldQuaternion(new T.Quaternion()))
      });
    }
    if (thigh && shin) {
      const hipBind = thigh.getWorldPosition(new T.Vector3()).applyMatrix4(rigInvMat);
      const kneeBind = shin.getWorldPosition(new T.Vector3()).applyMatrix4(rigInvMat);
      const L1 = hipBind.distanceTo(kneeBind);
      const ankleBind = foot
        ? foot.getWorldPosition(new T.Vector3()).applyMatrix4(rigInvMat)
        : new T.Vector3(kneeBind.x, kneeBind.y - L1, kneeBind.z);
      const L2 = kneeBind.distanceTo(ankleBind);
      const legLen = L1 + L2;
      const soleOffsetY = Math.max(0.01 * legLen, ankleBind.y - boxMinLocalY);
      const bindThighAngle = -Math.atan2(kneeBind.z - hipBind.z, Math.max(1e-5, hipBind.y - kneeBind.y));
      const bindShinAngle = -Math.atan2(ankleBind.z - kneeBind.z, Math.max(1e-5, kneeBind.y - ankleBind.y));
      perSide[side] = {
        L1,
        L2,
        legLen,
        soleOffsetY,
        hipBindY: hipBind.y,
        hipBindZ: hipBind.z,
        ankleBindZ: ankleBind.z,
        bindThighAngle,
        bindShinAngle
      };
    }
  }

  const sideVals = Object.values(perSide);
  const avg = key => (sideVals.length ? sideVals.reduce((s, o) => s + o[key], 0) / sideVals.length : 0);
  frames.meta = {
    L1: sideVals.length ? avg('L1') : 0.1022,
    L2: sideVals.length ? avg('L2') : 0.1022,
    legLen: sideVals.length ? avg('legLen') : 0.2044,
    soleOffsetY: sideVals.length ? avg('soleOffsetY') : 0.0624,
    hipBindY: sideVals.length ? avg('hipBindY') : 0.2666,
    hipBindZ: sideVals.length ? avg('hipBindZ') : -0.017,
    ankleBindZ: sideVals.length ? avg('ankleBindZ') : -0.018,
    perSide
  };
  return frames;
}

const smooth01 = t => {
  const c = clamp(t, 0, 1);
  return c * c * (3 - 2 * c);
};

export function computeFootTarget(cycleU, meta, rb, sb, ab) {
  const u = ((cycleU % 1) + 1) % 1;
  const legLen = meta.legLen;
  const soleY = meta.soleOffsetY;
  const baseZ = meta.ankleBindZ;
  const halfStride = lerp(0.42, 0.46, rb) * legLen * sb;
  const stanceFrac = lerp(0.56, 0.40, rb);
  const swingFrac = Math.max(1e-4, 1 - stanceFrac);
  const toeLen = 0.22 * legLen;
  const heelLen = 0.14 * legLen;
  const heelPitch = lerp(0.14, 0.12, rb) * sb;
  const toeMax = lerp(0.24, 0.30, rb) * sb;
  const yHeel = soleY + heelLen * Math.sin(heelPitch);
  const yToe = soleY + toeLen * Math.sin(toeMax);

  let z, y, pitch, inStance = false, s = 0;
  if (u < stanceFrac) {
    s = u / stanceFrac;
    z = baseZ + lerp(halfStride, -halfStride, s);
    inStance = ab < 0.35;
    if (s < 0.14) {
      pitch = lerp(-heelPitch, 0, smooth01(s / 0.14));
      y = soleY + heelLen * Math.sin(Math.max(0, -pitch));
    } else if (s <= 0.72) {
      pitch = 0;
      y = soleY;
    } else {
      pitch = lerp(0, toeMax, smooth01((s - 0.72) / 0.28));
      y = soleY + toeLen * Math.sin(pitch);
    }
  } else {
    const w = (u - stanceFrac) / swingFrac;
    const m = (-2 * swingFrac) / stanceFrac;
    const zNorm = -1 + 6 * w * w - 4 * w * w * w + m * w * (w - 1) * (2 * w - 1);
    z = baseZ + halfStride * zNorm;
    const stepLift = lerp(0.085, 0.105, rb) * legLen * sb;
    y = lerp(yToe, yHeel, smooth01(w)) + stepLift * Math.pow(Math.sin(Math.PI * w), 1.35);
    if (w < 0.55) {
      pitch = lerp(toeMax, 0, smooth01(w / 0.55));
    } else {
      pitch = lerp(0, -heelPitch, smooth01((w - 0.55) / 0.45));
    }
  }

  if (ab > 0.01) {
    y += 0.26 * legLen * ab;
    z += -0.08 * legLen * ab;
    pitch = lerp(pitch, 0.28, ab);
  }
  return { z, y, pitch, inStance, s };
}

export function solveLegIK(hipZ, hipY, footZ, footY, L1, L2) {
  const legLen = L1 + L2;
  const dz = footZ - hipZ;
  const dy = Math.max(0.01 * legLen, hipY - footY);
  const d = clamp(Math.hypot(dz, dy), Math.abs(L1 - L2) + 0.01 * legLen, legLen * 0.996);
  const cosKnee = clamp((L1 * L1 + L2 * L2 - d * d) / Math.max(1e-8, 2 * L1 * L2), -1, 1);
  const kneeBend = Math.PI - Math.acos(cosKnee);
  const cosAlpha = clamp((L1 * L1 + d * d - L2 * L2) / Math.max(1e-8, 2 * L1 * d), -1, 1);
  const alpha = Math.acos(cosAlpha);
  const chordAngle = -Math.atan2(dz, dy);
  const thighAngle = chordAngle - alpha;
  const shinAngle = thighAngle + kneeBend;
  return { thighAngle, shinAngle, kneeBend };
}

export function applyLegSwing(rig, frames, phase, kind, opts = {}) {
  const shinAngles = { L: 0, R: 0 };
  if (!frames || frames.length === 0) return shinAngles;
  const meta = frames.meta;
  if (!meta) return shinAngles;

  const inverse = rig.getWorldQuaternion(new T.Quaternion()).invert();
  const rigInvMat = rig.matrixWorld.clone().invert();
  const rb = clamp(opts.runBlend ?? (kind === 'walk' ? 0 : 1), 0, 1);
  const sb = clamp(opts.speedBlend ?? 1, 0, 1);
  const ab = clamp(opts.airBlend ?? 0, 0, 1);

  const uL = ((phase / (Math.PI * 2)) % 1 + 1) % 1;
  const uR = (uL + 0.5) % 1;
  const targets = opts.targets || {
    L: computeFootTarget(uL, meta, rb, sb, ab),
    R: computeFootTarget(uR, meta, rb, sb, ab)
  };

  const byKey = {};
  for (const f of frames) byKey[f.name + '.' + f.side] = f;
  const rootDy = Number(opts.rootDy) || 0;

  for (const side of ['L', 'R']) {
    const tf = byKey['thigh.' + side];
    const sf = byKey['shin.' + side];
    if (!tf || !sf) continue;
    const sm = meta.perSide[side] || {
      L1: meta.L1,
      L2: meta.L2,
      hipBindY: meta.hipBindY,
      hipBindZ: meta.hipBindZ,
      bindThighAngle: 0,
      bindShinAngle: 0
    };
    const hipActual = tf.joint.getWorldPosition(new T.Vector3()).applyMatrix4(rigInvMat);
    const ik = solveLegIK(hipActual.z, hipActual.y, targets[side].z, targets[side].y - rootDy, sm.L1, sm.L2);
    const thighDelta = (ik.thighAngle - sm.bindThighAngle) * sb;
    const shinDelta = (ik.shinAngle - sm.bindShinAngle) * sb;
    shinAngles[side] = shinDelta;

    const qThigh = new T.Quaternion().setFromAxisAngle(AXIS_X, thighDelta).multiply(tf.bindRigQuat);
    const pThigh = inverse.clone().multiply(tf.joint.parent.getWorldQuaternion(new T.Quaternion()));
    tf.joint.quaternion.copy(pThigh.invert().multiply(qThigh));
    tf.joint.updateWorldMatrix(false, true);

    const qShin = new T.Quaternion().setFromAxisAngle(AXIS_X, shinDelta).multiply(sf.bindRigQuat);
    const pShin = inverse.clone().multiply(sf.joint.parent.getWorldQuaternion(new T.Quaternion()));
    sf.joint.quaternion.copy(pShin.invert().multiply(qShin));
    sf.joint.updateWorldMatrix(false, true);
  }
  return shinAngles;
}

export function captureBodyFrames(rig, bone) {
  rig.updateMatrixWorld(true);
  const inverse = rig.getWorldQuaternion(new T.Quaternion()).invert();
  const byName = {};
  const names = ['hips', 'spine', 'chest', 'head', 'shoulder.L', 'shoulder.R', 'foot.L', 'foot.R', 'hand.L', 'hand.R'];
  for (const name of names) {
    const joint = bone(name);
    if (!joint) continue;
    byName[name] = {
      joint,
      name,
      bindRigQuat: inverse.clone().multiply(joint.getWorldQuaternion(new T.Quaternion()))
    };
  }
  return {
    byName,
    restPos: rig.position.clone()
  };
}

function applyRigEuler(inverse, bf, rx, ry, rz) {
  if (!bf) return;
  const qDelta = new T.Quaternion().setFromEuler(new T.Euler(rx, ry, rz, 'YXZ'));
  const desiredRigQ = qDelta.multiply(bf.bindRigQuat);
  const parentRigQ = inverse.clone().multiply(bf.joint.parent.getWorldQuaternion(new T.Quaternion()));
  bf.joint.quaternion.copy(parentRigQ.invert().multiply(desiredRigQ));
  bf.joint.updateWorldMatrix(false, true);
}

export function applyLocomotionPose(rig, bundle, params = {}) {
  if (!bundle) return;
  const { armFrames, legFrames, bodyFrames, restPos } = bundle;
  const meta = legFrames?.meta;
  const phase = Number(params.phase) || 0;
  const rb = clamp(params.runBlend ?? 0, 0, 1);
  const sb = clamp(params.speedBlend ?? 1, 0, 1);
  const ab = clamp(params.airBlend ?? 0, 0, 1);
  const tb = clamp(params.turnBank ?? 0, -1, 1);

  const groundW = sb * (1 - ab);
  const uL = ((phase / (Math.PI * 2)) % 1 + 1) % 1;
  const uR = (uL + 0.5) % 1;

  let targetL = null;
  let targetR = null;
  let dy = 0;
  let dx = 0;
  const strideSignal = -Math.cos(phase);

  if (meta) {
    targetL = computeFootTarget(uL, meta, rb, sb, ab);
    targetR = computeFootTarget(uR, meta, rb, sb, ab);
    const legLen = meta.legLen;

    const walkHipOff = (-0.056 + 0.026 * Math.cos(2 * phase - 3.40)) * legLen;
    const runHipOff = (-0.084 + 0.024 * Math.cos(2 * phase - 3.60)) * legLen;

    let hipTargetY = meta.hipBindY + lerp(walkHipOff, runHipOff, rb) * groundW;
    if (sb > 0.05 && ab < 0.35) {
      for (const [side, tgt] of [['L', targetL], ['R', targetR]]) {
        if (!tgt.inStance) continue;
        const sm = meta.perSide[side] || meta;
        const maxReach = (sm.L1 + sm.L2) * 0.992;
        const dzFoot = tgt.z - sm.hipBindZ;
        const reachY = tgt.y + Math.sqrt(Math.max(1e-5, maxReach * maxReach - dzFoot * dzFoot));
        hipTargetY = smoothMin(hipTargetY, reachY, 0.015 * legLen);
      }
    }
    dy = (hipTargetY - meta.hipBindY) * groundW;
    dx = 0.024 * legLen * strideSignal * groundW;
  } else {
    const walkBounce = 0.016 * (1 + Math.cos(phase * 2));
    const runBounce = 0.036 * (1 - Math.cos(phase * 2 - 0.35));
    dy = lerp(walkBounce, runBounce, rb) * groundW;
    dx = 0.008 * strideSignal * groundW;
  }

  const rp = restPos || bodyFrames?.restPos;
  if (rp) {
    rig.position.set(rp.x + dx, rp.y + dy, rp.z);
  }
  rig.updateMatrixWorld(true);
  const inverse = rig.getWorldQuaternion(new T.Quaternion()).invert();
  const bm = bodyFrames?.byName || {};

  // Torso hierarchy with overlapping inertia (hips -> spine -> chest -> head -> shoulders)
  applyRigEuler(
    inverse,
    bm.hips,
    lerp(0.02, 0.06, rb) * sb + 0.05 * ab,
    lerp(0.055, 0.085, rb) * strideSignal * groundW,
    lerp(0.028, 0.038, rb) * strideSignal * groundW + tb * 0.07 * sb
  );
  applyRigEuler(
    inverse,
    bm.spine,
    lerp(0.03, 0.10, rb) * sb + 0.015 * Math.sin(phase * 2 - 0.35) * groundW,
    -lerp(0.03, 0.045, rb) * strideSignal * groundW,
    tb * 0.09 * sb
  );
  applyRigEuler(
    inverse,
    bm.chest,
    lerp(0.04, 0.13, rb) * sb + 0.015 * Math.sin(phase * 2 - 0.55) * groundW,
    -lerp(0.055, 0.090, rb) * strideSignal * groundW,
    tb * 0.06 * sb
  );
  applyRigEuler(
    inverse,
    bm.head,
    -lerp(0.01, 0.02, rb) * sb + 0.018 * Math.sin(phase * 2 - 0.70) * groundW - 0.06 * ab,
    0.015 * strideSignal * groundW,
    -lerp(0.015, 0.022, rb) * (-Math.cos(phase - 0.25)) * groundW - tb * 0.04 * sb
  );
  for (const sName of ['shoulder.L', 'shoulder.R']) {
    applyRigEuler(
      inverse,
      bm[sName],
      0.01 * rb * sb,
      -lerp(0.03, 0.05, rb) * strideSignal * groundW,
      0
    );
  }

  // Grounded 2-bone IK legs + flat-to-roll ankle alignment
  const kind = rb > 0.5 ? 'run' : 'walk';
  const targets = targetL && targetR ? { L: targetL, R: targetR } : undefined;
  const shinAngles = applyLegSwing(rig, legFrames, phase, kind, { runBlend: rb, speedBlend: sb, airBlend: ab, targets, rootDy: dy });
  for (const [side, s] of [['L', 1], ['R', -1]]) {
    const ff = bm['foot.' + side];
    if (!ff) continue;
    const anklePitch = targets
      ? targets[side].pitch
      : (((shinAngles[side] || 0) * 0.55 + 0.18 * Math.max(0, s * Math.sin(phase))) * sb * (1 - 0.65 * ab) + 0.25 * ab);
    applyRigEuler(inverse, ff, anklePitch, 0, 0);
  }

  // Supple arms + inertial wrist follow-through
  const foreDelta = applyArmSwing(rig, armFrames, phase, kind, { runBlend: rb, speedBlend: sb, airBlend: ab, strideSignal });
  for (const [side, s] of [['L', 1], ['R', -1]]) {
    const hf = bm['hand.' + side];
    if (!hf) continue;
    const wristLag = -s * lerp(0.06, 0.10, rb) * (-Math.cos(phase - 0.45)) * sb;
    const qLag = new T.Quaternion().setFromAxisAngle(AXIS_X, wristLag);
    const desiredRigQ = qLag.multiply(foreDelta[side].clone().multiply(hf.bindRigQuat));
    const parentRigQ = inverse.clone().multiply(hf.joint.parent.getWorldQuaternion(new T.Quaternion()));
    hf.joint.quaternion.copy(parentRigQ.invert().multiply(desiredRigQ));
    hf.joint.updateWorldMatrix(false, true);
  }
}

export function applyArmWave(rig, frames, time) {
  if (!frames || frames.length === 0) return;
  applyArmRelax(rig, frames, time, ['L']);
  const inverse = rig.getWorldQuaternion(new T.Quaternion()).invert();
  const w = Math.sin(time * 6.5);
  const lift = 0.42 + 0.06 * w;
  const targetDir = new T.Vector3();
  const thumbHint = new T.Vector3();
  for (const passName of ['upper_arm', 'forearm']) {
    for (const f of frames) {
      if (f.side !== 'R' || f.name !== passName) continue;
      if (passName === 'upper_arm') {
        targetDir.set(-Math.cos(lift), Math.sin(lift), 0.28).normalize();
        thumbHint.set(0, 0.25, 0.96);
      } else {
        targetDir.set(-0.54 + 0.22 * w, 0.80, 0.34).normalize();
        thumbHint.set(1, 0, 0);
      }
      poseSegment(inverse, f, targetDir, thumbHint);
    }
  }
}
