import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { copyDirSync } from './fs-copy.mjs';

export function installMenuActions(project) {
  const character = path.join(project, 'character');
  copyDirSync(fileURLToPath(new URL('../assets/menu-actions/', import.meta.url)),
    path.join(character, 'menu-actions'));

  function patch(file, edits) {
    const target = path.join(character, file);
    let source = fs.readFileSync(target, 'utf8').replaceAll('\r\n','\n');
    for (const [before, after] of edits) {
      const found = typeof before === 'string' ? source.includes(before) : before.test(source);
      if (!found) throw new Error(`Menu action integration point changed in ${file}: ${String(before).slice(0, 80)}`);
      source = source.replace(before, after);
    }
    fs.writeFileSync(target, source);
  }

  patch('rig-export.mjs', [
    ["import {Quaternion,Vector3,Matrix4} from 'three';", `import {Matrix4} from 'three';
import {menuActionTracks} from './menu-actions/menu-actions.mjs';
import {createClipWriter} from './menu-actions/write-clip.mjs';`],
    ['SCALAR:1,VEC4:4,MAT4:16', 'SCALAR:1,VEC3:3,VEC4:4,MAT4:16'],
    [/^function clip\(name,specs\).*$/m, 'const clip=createClipWriter(add,name=>bones[id(name)].node);'],
    ['j.nodes[0].name=', 'j.animations.push(...menuActionTracks(r.hipY-r.kneeY).map(tracks=>clip(...tracks)));\nj.nodes[0].name='],
    ["duration:a.name==='Idle'?4:2", 'duration:j.accessors[a.samplers[0].input].max[0]'],
  ]);
  patch('rig.html', [
    ['<button id="bind">', '<button data-clip="Read_Menu">看菜单</button><button data-clip="Sit_Down">坐下</button><button data-clip="Sit_Read_Menu">坐下看菜单</button><button data-clip="Dine_Read_Menu">餐桌边看菜单</button><button id="bind">'],
  ]);
  patch('rig-viewer.mjs', [
    ["import {setupExpressionUI}", "import {attachMenuPreview,menuClips} from './menu-actions/menu-preview.mjs';\nimport {setupExpressionUI}"],
    ['let accessoryDynamics;', 'let accessoryDynamics,menuPreview;'],
    ['const checks=[];\n for(const clip of gltf.animations)', 'const checks=[];\n for(const clip of gltf.animations.filter(clip=>!menuClips.has(clip.name)))'],
    ['expression=setupExpressionUI(rig,palette);', `function playIdle(){
  mixer.stopAllAction();
  action=mixer.clipAction(gltf.animations.find(clip=>clip.name==='Idle')).reset().play();
 }
 menuPreview=attachMenuPreview({
  scene,rig,mixer,clips:gltf.animations,getAction:()=>action,onIdle:playIdle,
  onAction:next=>{
   action=next;paused=false;hairDemo=false;rig.rotation.set(0,0,0);
   document.getElementById('pause').textContent='暂停';
   document.getElementById('turnDemo').textContent='开启转头演示';
  },
 });
 for(const id of ['runDemo','turnDemo']){
  document.getElementById(id).addEventListener('click',()=>{
   if(menuPreview.active())playIdle();
  },{capture:true});
 }
 expression=setupExpressionUI(rig,palette);`],
    ['if(drop?.active)drop.update(dt);else motion?.update(dt);hair.update(dt);', 'if(drop?.active)drop.update(dt);else if(!menuPreview?.active())motion?.update(dt);hair.update(dt);'],
    ['followCamera?.();controls.update();', 'menuPreview?.update();followCamera?.();controls.update();'],
    ['report,paused,loops});','report,paused,loops,action,props:menuPreview?.props});'],
  ]);
}
