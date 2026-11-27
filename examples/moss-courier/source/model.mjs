import {irisPalette} from './expressions.mjs';
import * as THREE from 'three';
import {CHARACTER_BASELINE} from './character-baseline.mjs';
export const palette = {
  skin: '#edb995', hair: '#294b47', hairLight: '#365a54', hairShade: '#1e3734',
  coat: '#eba728', coatLight: '#f4bb44', coatShade: '#cc821a', zip: '#fcd16c', lining: '#744d29',
  collar: '#20423f', shorts: '#273f3d', shortsEdge: '#35514e', glove: '#224340',
  boot: '#234642', bootEdge: '#345c56', sole: '#ead8ae', clip: '#fff0c3',
  eyeWhite: '#fff5de', eyeHighlight: '#fffaf0', iris: '#d29226', dark: '#39271f'
};
const irisTones=irisPalette(palette.iris);
Object.assign(palette,{irisUpper:irisTones.U,irisLower:irisTones.L});
export function createCharacter(){
 const vox=new Map(),s=.085;
const headParts = new Set(['Head', 'Hair', 'Fringe', 'Face', 'Clips']);
function motionGroup(part) {
  if (headParts.has(part)) return 'head';
  return part;
}
function put(x,y,z,c,p) {
  if (headParts.has(p) || p.startsWith('Bob_')) y -= 1;
  vox.set(`${motionGroup(p)}|${x},${y},${z}`, {x,y,z,c,p});
}
function box(x0,x1,y0,y1,z0,z1,c,p){
  for(let x=x0;x<=x1;x++) for(let y=y0;y<=y1;y++) for(let z=z0;z<=z1;z++) put(x,y,z,c,p);
}

// Chamfered head and uninterrupted cap with a chin-length stepped bob.
for(let x=-8;x<=8;x++) for(let y=29;y<=43;y++) for(let z=-6;z<=6;z++){
  if(Math.abs(x)+Math.abs(z)<=12) put(x,y,z,'skin','Head');
}
box(-2,2,26,28,-2,2,'skin','Neck');
for(let x=-10;x<=10;x++) for(let z=-8;z<=7;z++){
  if(Math.abs(x)+Math.abs(z)>15) continue;
  const crown = 46-Math.floor(Math.abs(x)/4)-Math.floor(Math.max(0,Math.abs(z)-3)/3);
  const back = z<=-5, side = Math.abs(x)>=8;
  if(back || side) {
    const edge = back ? 29+Math.floor(Math.abs(x)/6) : 30+(z>0?0:1);
    for(let y=edge;y<36;y++) {
      const nearEnd = y<34;
      if(nearEnd && (Math.abs(x)===10 || z===-8)) continue;
      const section = nearEnd ? (x<0?'Bob_R':'Bob_L') : 'Hair';
      const tone = z<=-7 && Math.abs(x)<=4 ? 'hairShade' : 'hair';
      put(x,y,z,tone,section);
    }
  }
  for(let y=36;y<=crown;y++) {
    if(back || side || y>=41) put(x,y,z,y>=44?'hairLight':'hair','Hair');
  }
}
// A broad diagonal fringe with step groups. Leave the eye area unobstructed.
for(let x=-8;x<=5;x++){
  const lower=36+Math.max(0,Math.floor((x+7)/3));
  for(let y=lower;y<=43;y++) for(let z=7;z<=(x<=1?8:7);z++){
    const highlight=x>=-6&&x<=0&&y>=41;
    put(x,y,z,highlight?'hairLight':'hair','Fringe');
  }
}
for(let x=6;x<=8;x++) for(let y=38;y<=41;y++) {
  if(Math.abs(x-7)+Math.abs(y-40)<=1) put(x,y,8,'clip','Clips');
  put(x,y,7,'hair','Hair');
}
 for(const sign of [-1,1]){
  box(sign<0?-6:3,sign<0?-3:6,33,36,6,6,'eyeWhite','Face');
  // Keep the original iris in the middle; use only a small shift above/below it.
  for(let y=33;y<=35;y++)box(sign<0?-5:3,sign<0?-3:5,y,y,6,6,y===35?'irisUpper':y===33?'irisLower':'iris','Face');
  box(sign<0?-5:3,sign<0?-3:5,36,36,6,6,'dark','Face');
  put(sign*4,35,6,'eyeHighlight','Face');
  box(sign<0?-8:7,sign<0?-7:8,31,32,6,6,'skin','Head');
 }
// Cropped raincoat, contrast collar, zipper and separate flap pockets.
for(let y=18;y<=26;y++){
  const width=y>=25?4:5;
  for(let x=-width;x<=width;x++) for(let z=-3;z<=3;z++){
    const color=y===18||z===-3?'coatShade':y>=24?'coatLight':'coat';
    put(x,y,z,color,'Bodice');
  }
}
for(let y=25;y<=28;y++) for(let x=-3;x<=3;x++) for(let z=-4;z<=4;z++){
  if(Math.abs(x)===3||Math.abs(z)===4) put(x,y,z,'collar','Collar');
}
box(0,0,18,28,4,4,'zip','Zipper');
for(const sign of [-1,1]){
  const [left,right]=sign<0?[-4,-2]:[2,4];
  box(left,right,19,22,3,4,'coatShade','Pocket_'+(sign<0?'R':'L'));
  box(left,right,20,22,5,5,'coat','Pocket_'+(sign<0?'R':'L'));
  box(left,right,22,22,5,5,'coatLight','Pocket_'+(sign<0?'R':'L'));
}
box(-4,4,15,17,-2,2,'shorts','Shorts');
for(const [left,right,side] of [[-4,-1,'R'],[1,4,'L']]){
  box(left,right,13,14,-2,2,'shorts','ShortLeg_'+side);
  box(left,right,12,12,-2,2,'shortsEdge','ShortLeg_'+side);
}
 // Greedy mesh only exposed faces; merge coplanar cells by region and color.
 const planes=new Map();
 for(const v of vox.values())for(let axis=0;axis<3;axis++)for(const sign of [-1,1]){
  const xyz=[v.x,v.y,v.z],nb=[...xyz];nb[axis]+=sign;if(vox.has(`${motionGroup(v.p)}|${nb.join(',')}`))continue;
  const u=(axis+1)%3,w=(axis+2)%3,key=[v.p,v.c,axis,sign,xyz[axis]+sign*.5,v.p.startsWith('Bob_')?Math.floor(v.y/2):0].join('|');
  if(!planes.has(key))planes.set(key,new Set());planes.get(key).add(`${xyz[u]},${xyz[w]}`);
 }
 const parts=new Map();
 for(const [key,cells] of planes){const [part,color,aa,ss,pp]=key.split('|'),axis=+aa,sign=+ss,plane=+pp,u=(axis+1)%3,w=(axis+2)%3;
  if(!parts.has(part))parts.set(part,{position:[],normal:[],color:[],index:[]});const data=parts.get(part),rgb=new THREE.Color(palette[color]);
  while(cells.size){const [a,b]=cells.values().next().value.split(',').map(Number);let width=1,height=1;
   while(cells.has(`${a+width},${b}`))width++;
   outer:while(true){for(let i=0;i<width;i++)if(!cells.has(`${a+i},${b+height}`))break outer;height++;}
   for(let i=0;i<width;i++)for(let j=0;j<height;j++)cells.delete(`${a+i},${b+j}`);
   const corners=[[a-.5,b-.5],[a+width-.5,b-.5],[a+width-.5,b+height-.5],[a-.5,b+height-.5]],base=data.position.length/3;
   for(const [xx,yy]of corners){const p=[0,0,0],n=[0,0,0];p[axis]=plane;p[u]=xx;p[w]=yy;p[1]+=.5;n[axis]=sign;data.position.push(...p.map(v=>v*s));data.normal.push(...n);data.color.push(rgb.r,rgb.g,rgb.b);}
   data.index.push(...(sign>0?[0,1,2,0,2,3]:[0,2,1,0,3,2]).map(i=>i+base));
  }
 }
 const root=new THREE.Group();root.name='moss-courier_Voxel_Static';const material=new THREE.MeshStandardMaterial({vertexColors:true,roughness:1,metalness:0});
 for(const [name,d]of parts){const g=new THREE.BufferGeometry();for(const attr of ['position','normal','color'])g.setAttribute(attr,new THREE.Float32BufferAttribute(d[attr],3));g.setIndex(d.index);g.computeBoundingBox();const mesh=new THREE.Mesh(g,material);mesh.name=name;root.add(mesh);}
 // Retain the scaffold's humanoid dimensions and straight square limb sections.
 const {detailScale:k,shoulderY,shoulderX,elbowX,wristX,tipX,hipY,kneeY,ankleY,legX,thickness}=CHARACTER_BASELINE;
 function prism(name,x0,x1,y0,y1,z0,z1,color,axis=0,cuts=[]){
  // Every longitudinal ring is retained so later elbow/knee weights can vary.
  const low=[x0,y0,z0],high=[x1,y1,z1],u=(axis+1)%3,v=(axis+2)%3;
  const rings=[low[axis],...cuts.filter(t=>t>low[axis]&&t<high[axis]),high[axis]].sort((a,b)=>a-b),pos=[],idx=[];
  for(const t of rings)for(const [a,b]of [[0,0],[1,0],[1,1],[0,1]]){const p=[0,0,0];p[axis]=t;p[u]=a?high[u]:low[u];p[v]=b?high[v]:low[v];pos.push(...p);}
  idx.push(0,2,1,0,3,2);const end=(rings.length-1)*4;idx.push(end,end+1,end+2,end,end+2,end+3);
  for(let r=0;r<rings.length-1;r++)for(let c=0;c<4;c++){const a=r*4+c,b=r*4+(c+1)%4;idx.push(a,b,b+4,a,b+4,a+4);}
  let g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setIndex(idx);
  // Explicit hard face normals survive GLB export (flatShading is not glTF data).
  g=g.toNonIndexed();g.computeVertexNormals();g.setIndex(Array.from({length:g.attributes.position.count},(_,i)=>i));
  const rgb=new THREE.Color(palette[color]),colors=[];for(let i=0;i<g.attributes.position.count;i++)colors.push(rgb.r,rgb.g,rgb.b);g.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));g.computeBoundingBox();
  const mesh=new THREE.Mesh(g,material);mesh.name=name;root.add(mesh);
 }
 function wideSleeve(side,sign){
  const xs=[shoulderX-CHARACTER_BASELINE.sleeveRootOverlap,.40,.44,.56,elbowX-.04,elbowX,elbowX+.04,wristX-.03,wristX,1.075,1.11];
  const positions=[],indices=[],colors=[];
  function ring(x,inside){const t=(x-xs[0])/(xs.at(-1)-xs[0]),d=.17+.045*t,lower=.17+.045*t,wall=inside?.035:0;return [[-lower+wall,-d+wall],[.17-wall,-d+wall],[.17-wall,d-wall],[-lower+wall,d-wall]].map(([y,z])=>[sign*x,shoulderY+y,z]);}
  function quad(a,b,c,d,color){const start=positions.length/3,pts=sign>0?[a,b,c,d]:[d,c,b,a],rgb=new THREE.Color(palette[color]);for(const p of pts){positions.push(...p);colors.push(rgb.r,rgb.g,rgb.b);}indices.push(start,start+1,start+2,start,start+2,start+3);}
  for(let k=0;k<xs.length-1;k++){const a=ring(xs[k],false),b=ring(xs[k+1],false),ai=ring(xs[k],true),bi=ring(xs[k+1],true),color=xs[k]>=.95?'coatShade':xs[k]<.56?'coatLight':'coat';for(let c=0;c<4;c++){const n=(c+1)%4;quad(a[c],a[n],b[n],b[c],color);quad(ai[n],ai[c],bi[c],bi[n],'lining');}}
  for(const [x,flip]of [[xs[0],true],[xs.at(-1),false]]){const a=ring(x,false),b=ring(x,true);for(let c=0;c<4;c++){const n=(c+1)%4;if(flip)quad(a[n],a[c],b[c],b[n],'coatLight');else quad(a[c],a[n],b[n],b[c],'coatLight');}}
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));g.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));g.setIndex(indices);g.computeVertexNormals();g.computeBoundingBox();const mesh=new THREE.Mesh(g,material);mesh.name='Sleeve_'+side;root.add(mesh);
 }
 for(const sign of [-1,1]){
  const side=sign>0?'L':'R',span=(a,b)=>sign>0?[a,b]:[-b,-a],h=thickness/2;
  prism('Arm_'+side,...span(shoulderX,tipX-.025),shoulderY-h,shoulderY+h,-h,h,'glove',0,
    [shoulderX+.1,elbowX-.04,elbowX,elbowX+.04,wristX].map(x=>sign*x));
  wideSleeve(side,sign);
  prism('GloveCuff_'+side,...span(1.105,1.165),shoulderY-h-.014,shoulderY+h+.014,-h-.014,h+.014,'bootEdge');
  const cx=sign*legX;
  prism('Leg_'+side,cx-h,cx+h,ankleY,hipY,-h,h,'skin',1,[kneeY-.04,kneeY,kneeY+.04]);
  prism('Sock_'+side,cx-.135*k,cx+.135*k,.10*k,.35*k,-.136*k,.146*k,'boot');
  prism('Shoe_'+side,cx-.157*k,cx+.157*k,.062*k,.19*k,-.146*k,.245*k,'boot');
  prism('Sole_'+side,cx-.162*k,cx+.162*k,0,.062*k,-.154*k,.251*k,'sole');
  prism('BootCuff_'+side,cx-.154*k,cx+.154*k,.30*k,.37*k,-.153*k,.156*k,'bootEdge');
}
 material.flatShading=true;
 root.userData={reference:'design/reference.png',styleBaseline:CHARACTER_BASELINE.id,style:'stepped voxel chibi',pose:'T-pose authored geometry',static:true,wings:false,voxelSize:s,voxelCount:vox.size,headRefinement:{headOffsetY:-s,neckWidth:5*s,neckJointY:2.26,headJointY:2.465-s},limbReference:{source:CHARACTER_BASELINE.id,detailScale:k,shoulderX,shoulderY,elbowX,wristX,tipX,hipY,kneeY,ankleY,legX,thickness},triangles:root.children.reduce((n,m)=>n+m.geometry.index.count/3,0)};
 return root;
}
