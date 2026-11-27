import { LoopOnce } from 'three';
import { createActionProps } from './action-props.mjs';

export const seatedMenuClips = new Set(['Sit_Down', 'Sit_Read_Menu', 'Dine_Read_Menu']);
const seated = seatedMenuClips;
export const menuClips = new Set(['Read_Menu', ...seated]);

export function attachMenuPreview({scene, rig, mixer, clips, getAction, onAction, onIdle}) {
  const collection = new Map(clips.map(clip => [clip.name, clip]));
  const sitDuration = collection.get('Sit_Down').duration;
  const props = createActionProps(scene, rig, rig.getObjectByName('root').parent.userData.limbReference);
  const sitButton = document.querySelector('[data-clip="Sit_Down"]');
  let finished, tableStandAction;
  mixer.addEventListener('finished', ({action, direction}) => {
    if (action.getClip().name === 'Read_Menu' || (action.getClip().name === 'Sit_Down' && direction < 0)) {
      finished = action;
    }
  });

  for (const button of document.querySelectorAll('[data-clip]')) {
    const name = button.dataset.clip;
    if (!menuClips.has(name)) continue;
    button.onclick = () => {
      const previous = getAction();
      const wasSitting = seated.has(previous?.getClip().name) && previous.timeScale > 0;
      const reverse = name === 'Sit_Down' && wasSitting && previous.time > 0;
      const fromSeat = name !== 'Sit_Down' && seated.has(name) && wasSitting && previous.time >= sitDuration;
      const start = reverse ? Math.min(previous.time, sitDuration) : fromSeat ? sitDuration : 0;
      mixer.stopAllAction();
      const action = mixer.clipAction(collection.get(name)).reset().setLoop(LoopOnce, 1);
      action.clampWhenFinished = true;
      action.time = start;
      action.setEffectiveTimeScale(reverse ? -1 : 1).play();
      tableStandAction = reverse && previous.getClip().name === 'Dine_Read_Menu' ? action : undefined;
      onAction(action);
    };
  }

  return {
    active() {
      const action = getAction();
      return action?.isScheduled() && menuClips.has(action.getClip().name);
    },
    update() {
      const action = getAction();
      if (finished && finished === action) onIdle();
      finished = undefined;
      const active = this.active() ? action : undefined;
      const name = active?.getClip().name;
      sitButton.textContent = seated.has(name) && active.timeScale > 0 ? '起身' : '坐下';
      props.update(name, active?.time, active?.getClip().duration, sitDuration, !!active && active === tableStandAction);
    },
    props,
  };
}
