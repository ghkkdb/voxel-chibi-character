import { Euler, Quaternion } from 'three';

export function createClipWriter(add, boneNode) {
  return function clip(name, tracks, duration = name === 'Idle' ? 4 : 2) {
   const frames = Math.ceil(duration * 24);
   const times = Array.from({length: frames + 1}, (_, i) => duration * i / frames);
   const input = add(times, 'SCALAR');
   const animation = {name, samplers: [], channels: []};
   for (const [boneName, axis, pose] of tracks) {
    const translation = axis === 'translation';
    const values = times.flatMap(time => {
     if (translation) return pose(time);
     const angles = axis === 'xyz'
      ? pose(time)
      : ['x', 'y', 'z'].map(component => component === axis ? pose(time) : 0);
     return new Quaternion().setFromEuler(new Euler(...angles.map(angle => angle * Math.PI / 180))).toArray();
    });
    animation.channels.push({
     sampler: animation.samplers.length,
     target: {node: boneNode(boneName), path: translation ? 'translation' : 'rotation'},
    });
    animation.samplers.push({input, output: add(values, translation ? 'VEC3' : 'VEC4'), interpolation: 'LINEAR'});
   }
   return animation;
  };
}
