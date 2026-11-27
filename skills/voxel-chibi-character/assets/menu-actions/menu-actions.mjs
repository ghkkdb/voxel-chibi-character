// Shared tracks for the scaffold's humanoid T-pose, in model units and degrees.
export function menuActionTracks(hipToKnee) {
  const ease = value => {
   const t = Math.max(0, Math.min(1, value));
   return t * t * (3 - 2 * t);
  };
  const sides = [['L', 1], ['R', -1]];
  const readDuration = 4.5;
  const sitDuration = 1.5;
  const liftMenu = time => ease(time / .85) * ease((readDuration - time) / .8);
  const scanMenu = time => 12 * liftMenu(time) * Math.sin((time - .7) * 2.4);
  const bendToSit = time => 88 * ease(time / 1.25);
  if (!Number.isFinite(hipToKnee) || hipToKnee <= 0) {
   throw new Error('Menu actions need a positive hip-to-knee distance from the bind pose');
  }

  const readTracks = [
    ['head', 'xyz', t => [24 * liftMenu(t), scanMenu(t), -2 * liftMenu(t)]],
    ...sides.flatMap(([side, sign]) => [
     ['upper_arm.' + side, 'xyz', t => [-29 * liftMenu(t), -sign * 17 * liftMenu(t), -sign * (45 + 9 * liftMenu(t))]],
     ['forearm.' + side, 'xyz', t => [0, -sign * 47 * liftMenu(t), -sign * 22 * liftMenu(t)]],
     ['hand.' + side, 'x', t => -8 * liftMenu(t)],
    ]),
  ];
  const sitTracks = [
    // Translate the pelvis along the inverse of the thigh's knee arc to keep both feet planted.
    ['root', 'translation', t => {
     const radians = bendToSit(t) * Math.PI / 180;
     return [0, hipToKnee * (Math.cos(radians) - 1), -hipToKnee * Math.sin(radians)];
    }],
    ['spine', 'xyz', t => [11 * ease(t / .85) - 7 * ease((t - .7) / .55), 0, 0]],
    ['head', 'xyz', t => [6 * ease(t / .65) - 7 * ease((t - .7) / .55), 0, 0]],
    ...sides.flatMap(([side, sign]) => [
     ['thigh.' + side, 'x', t => -bendToSit(t)],
     ['shin.' + side, 'x', bendToSit],
     ['upper_arm.' + side, 'xyz', t => [-32 * ease(t / 1.25), 0, -sign * (45 + 26 * ease(t / 1.25))]],
     ['forearm.' + side, 'xyz', t => [0, -sign * 12 * ease(t / 1.25), 0]],
    ]),
  ];

  // Hold the sitting lower body while blending the shared upper-body tracks into reading.
  function seatedReadingTracks(upperBody, blend = elapsed => ease(elapsed / .65) * ease((readDuration - elapsed) / .65)) {
   const tracks = sitTracks.map(([boneName, axis, sitPose]) => {
    const reading = upperBody.find(([name]) => name === boneName);
    if (!reading) return [boneName, axis, sitPose];
    const [, , readPose] = reading;
    return [boneName, axis, time => {
     const seated = sitPose(time);
     const elapsed = time - sitDuration;
     const weight = blend(elapsed);
     const readingPose = readPose(elapsed);
     return seated.map((angle, i) => angle + (readingPose[i] - angle) * weight);
    }];
   });
   for (const [boneName, axis, pose] of upperBody) {
    if (!sitTracks.some(([name]) => name === boneName)) {
     tracks.push([boneName, axis, time => pose(time - sitDuration)]);
    }
   }
   return tracks;
  }

  // Lift the cuffs before reaching over the edge. The wrists then settle onto
  // the surface and retrace the lifted path when putting the menu down.
  function diningPose(time, resting, lifted, reaching, supported) {
   const phase = Math.max(0, Math.min(time, readDuration - time));
   const frames = [[0, resting], [.32, lifted], [.71, reaching], [1.02, supported]];
   if (phase >= frames.at(-1)[0]) return supported;
   const i = frames.findIndex(([at]) => at > phase);
   const [from, a] = frames[i - 1], [to, b] = frames[i];
   const weight = ease((phase - from) / (to - from));
   return a.map((angle, j) => angle + (b[j] - angle) * weight);
  }
  const diningReadTracks = [
   ['spine', 'xyz', t => diningPose(t, [4,0,0], [9,0,0], [19,0,0], [19,0,0])],
   ['head', 'xyz', t => diningPose(t, [-1,0,0], [3,0,0], [12,0,0], [13,.82 * scanMenu(t),-2])],
   ...sides.flatMap(([side, sign]) => [
    ['upper_arm.' + side, 'xyz', t => diningPose(t,
      [-32,0,-sign*71], [-39,-sign*2,-sign*52], [-77,-sign*35,-sign*42], [-65,-sign*38,-sign*51])],
    ['forearm.' + side, 'xyz', t => diningPose(t,
      [0,-sign*12,0], [0,-sign*90,sign*17], [0,-sign*45,-sign*21], [0,-sign*45,-sign*3])],
    ['hand.' + side, 'xyz', t => diningPose(t,
      [0,0,0], [0,0,-sign*12], [7,sign*10,-sign*23], [7,sign*36,-sign*42])],
   ]),
  ];
  return [
   ['Read_Menu', readTracks, readDuration],
   ['Sit_Down', sitTracks, sitDuration],
   ['Sit_Read_Menu', seatedReadingTracks(readTracks), sitDuration + readDuration],
   ['Dine_Read_Menu', seatedReadingTracks(diningReadTracks, elapsed => elapsed >= 0 ? 1 : 0), sitDuration + readDuration],
  ];
}
