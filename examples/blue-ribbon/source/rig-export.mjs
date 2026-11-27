import fs from 'node:fs';
import {menuActionTracks} from './menu-actions/menu-actions.mjs';
import {addAccessoryBones,accessoryWeights} from './accessories/accessory-kit.mjs';
import {Matrix4} from 'three';
import {createClipWriter} from './menu-actions/write-clip.mjs';
const b=fs.readFileSync(new URL('blue-ribbon.glb',import.meta.url)),jl=b.readUInt32LE(12),j=JSON.parse(b.subarray(20,20+jl));
let bin=Buffer.from(b.subarray(28+jl,28+jl+b.readUInt32LE(20+jl)));
const r=j.nodes[0].extras.limbReference;
function add(values,type,integer=false){const array=integer?new Uint16Array(values):new Float32Array(values),raw=Buffer.from(array.buffer),view=j.bufferViews.push({buffer:0,byteOffset:bin.length,byteLength:raw.length})-1;bin=Buffer.concat([bin,raw,Buffer.alloc((4-raw.length%4)%4)]);const n={SCALAR:1,VEC3:3,VEC4:4,MAT4:16}[type],acc={bufferView:view,componentType:integer?5123:5126,count:values.length/n,type};if(type==='SCALAR'){acc.min=[Math.min(...values)];acc.max=[Math.max(...values)];}return j.accessors.push(acc)-1;}
const bones=[];
function bone(name,parent,position){const index=bones.length;bones.push({name,parent,position,node:j.nodes.length});const parentPos=parent===null?[0,0,0]:bones[parent].position;j.nodes.push({name,translation:position.map((v,i)=>v-parentPos[i]),children:[]});if(parent===null)j.nodes[0].children.push(bones[index].node);else j.nodes[bones[parent].node].children.push(bones[index].node);return index;}
const refinement=j.nodes[0].extras.headRefinement;
const root=bone('root',null,[0,0,0]),hips=bone('hips',root,[0,r.hipY,0]),spine=bone('spine',hips,[0,1.65,0]),chest=bone('chest',spine,[0,r.shoulderY,0]),neck=bone('neck',chest,[0,refinement?.neckJointY??2.28,0]),head=bone('head',neck,[0,refinement?.headJointY??2.465,0]);
for(const sign of [1,-1]){const s=sign>0?'L':'R',shoulder=bone('shoulder.'+s,chest,[sign*.25,r.shoulderY,0]),arm=bone('upper_arm.'+s,shoulder,[sign*r.shoulderX,r.shoulderY,0]),forearm=bone('forearm.'+s,arm,[sign*r.elbowX,r.shoulderY,0]);bone('hand.'+s,forearm,[sign*r.wristX,r.shoulderY,0]);const thigh=bone('thigh.'+s,hips,[sign*r.legX,r.hipY,0]),shin=bone('shin.'+s,thigh,[sign*r.legX,r.kneeY,0]);bone('foot.'+s,shin,[sign*r.legX,r.ankleY,0]);}
addAccessoryBones(j.nodes[0].extras.accessoryRig,bone,bones);
const id=name=>{const i=bones.findIndex(b=>b.name===name);if(i<0)throw Error(name);return i;};
for(const anchor of Object.values(j.nodes[0].extras.accessories?.anchors??{}))id(anchor.bone);
const clamp=v=>Math.max(0,Math.min(1,v));
let vertices=0,maxWeightError=0;
for(const node of j.nodes){if(node.mesh===undefined)continue;node.skin=0;
 for(const p of j.meshes[node.mesh].primitives){const a=j.accessors[p.attributes.POSITION],v=j.bufferViews[a.bufferView],joints=[],weights=[];
  for(let k=0;k<a.count;k++){const off=(v.byteOffset??0)+(a.byteOffset??0)+k*12,x=bin.readFloatLE(off),y=bin.readFloatLE(off+4),z=bin.readFloatLE(off+8),name=node.name,s=name.endsWith('_L')?'L':'R';let w;
   if(node.extras?.accessory){const ta=p.attributes._PATH_T===undefined?null:j.accessors[p.attributes._PATH_T],tv=ta?j.bufferViews[ta.bufferView]:null;const t=ta?bin.readFloatLE((tv.byteOffset??0)+(ta.byteOffset??0)+k*4):0;w=accessoryWeights(node.extras.accessory.binding,t,id);}
else if(name.startsWith('Bob_')){
  const tip=clamp((2.72-y)/.71);
  w=[[head,1-tip],[id('bob_tip_'+s),tip]];
}
else if(['Head','Hair','Fringe','Face','Clips'].includes(name))w=[[head,1]];
   else if(name==='Neck')w=[[neck,1]];
else if(name.startsWith('CoatHem_')||name.startsWith('CoatPocket_')){
  const hem=clamp((1.40-y)/.39);
  const front=clamp((z+.04)/.42);
  w=[[hips,1-hem*front],[id('thigh.'+s),hem*front]];
}
else if(name==='Shorts')w=[[hips,1]];
else if(name.startsWith('ShortLeg_'))w=[[id('thigh.'+s),1]];
else if(name.startsWith('GloveCuff_'))w=[[id('hand.'+s),1]];
else if(name.startsWith('Arm_')||name.startsWith('Sleeve_')){
  const elbow=clamp((Math.abs(x)-(r.elbowX-.04))/.08);
  const wrist=clamp((Math.abs(x)-(r.wristX-.03))/.06);
  w=[[id('upper_arm.'+s),1-elbow],[id('forearm.'+s),elbow*(1-wrist)],[id('hand.'+s),elbow*wrist]];
}
   else if(name.startsWith('Leg_')){const t=clamp((y-(r.kneeY-.04))/.08);w=[[id('thigh.'+s),t],[id('shin.'+s),1-t]];}
   else if(name.startsWith('Sock_')||name.startsWith('BootCuff_'))w=[[id('shin.'+s),1]];
   else if(name.startsWith('Shoe_')||name.startsWith('ShoeBand_')||name.startsWith('ShoeBuckle_')||name.startsWith('ShoeStrap_')||name.startsWith('Sole_'))w=[[id('foot.'+s),1]];
   else if(name==='Bodice'){
  const weight=clamp((y-1.39)/.39);
  w=[[hips,1-weight],[chest,weight]];
}
else if(['Collar','Zipper'].includes(name))w=[[chest,1]];
   else throw new Error('Missing explicit binding for '+name);
   maxWeightError=Math.max(maxWeightError,Math.abs(w.reduce((n,v)=>n+v[1],0)-1));while(w.length<4)w.push([0,0]);joints.push(...w.map(v=>v[0]));weights.push(...w.map(v=>v[1]));vertices++;
  }p.attributes.JOINTS_0=add(joints,'VEC4',true);p.attributes.WEIGHTS_0=add(weights,'VEC4');
 }
}
j.skins=[{name:'BlueRibbon_Humanoid',skeleton:bones[root].node,joints:bones.map(b=>b.node),inverseBindMatrices:add(bones.flatMap(b=>new Matrix4().makeTranslation(...b.position.map(v=>-v)).toArray()),'MAT4')}];
const clip = createClipWriter(add, name => bones[id(name)].node);
j.animations=[clip('Idle',[['head','y',t=>1.5*Math.sin(Math.PI*t/2)],['upper_arm.L','z',t=>-45+.7*Math.sin(Math.PI*t/2+.8)],['upper_arm.R','z',t=>45-.55*Math.sin(Math.PI*t/2+2.2)]]),clip('Rig_Test',[['head','y',t=>12*Math.sin(Math.PI*t)],...['L','R'].flatMap((s,i)=>{const sign=i?-1:1;return [['upper_arm.'+s,'z',t=>-sign*25*Math.sin(Math.PI*t)],['forearm.'+s,'y',t=>-sign*35*Math.sin(Math.PI*t)**2],['thigh.'+s,'x',t=>sign*15*Math.sin(Math.PI*t)],['shin.'+s,'x',t=>20*Math.sin(Math.PI*t)**2],['hand.'+s,'y',t=>sign*8*Math.sin(Math.PI*t)],['foot.'+s,'x',t=>8*Math.sin(Math.PI*t)]];})])];

j.animations.push(...menuActionTracks(r.hipY - r.kneeY).map(tracks => clip(...tracks)));
j.nodes[0].name='BlueRibbon_TPose_Rigged';j.nodes[0].extras={...j.nodes[0].extras,static:false,rig:bones.length+' deform/control bones; T-pose bind; no IK solver',animations:j.animations.map(a=>a.name)};
j.buffers[0].byteLength=bin.length;const raw=Buffer.from(JSON.stringify(j)),json=Buffer.alloc(Math.ceil(raw.length/4)*4,32);raw.copy(json);const h=Buffer.alloc(12),jh=Buffer.alloc(8),bh=Buffer.alloc(8);h.writeUInt32LE(0x46546c67);h.writeUInt32LE(2,4);h.writeUInt32LE(28+json.length+bin.length,8);jh.writeUInt32LE(json.length);jh.writeUInt32LE(0x4e4f534a,4);bh.writeUInt32LE(bin.length);bh.writeUInt32LE(0x004e4942,4);
fs.writeFileSync(new URL('blue-ribbon-rigged.glb',import.meta.url),Buffer.concat([h,jh,json,bh,bin]));fs.writeFileSync(new URL('rig-info.json',import.meta.url),JSON.stringify({bones,vertices,maxWeightError,clips:j.animations.map(a=>({name:a.name,tracks:a.channels.length,duration:j.accessors[a.samplers[0].input].max[0]})),source:'blue-ribbon.glb; geometry and T-pose preserved'},null,2));console.log({bones:bones.length,vertices,maxWeightError});
