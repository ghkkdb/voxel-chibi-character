import {irisPalette} from './expressions.mjs';
import * as THREE from 'three';
import {CHARACTER_BASELINE} from './character-baseline.mjs';
export const palette = {
  skin: '#edbb9b', cheek: '#e4a68c', brow: '#433136', dark: '#32262d',
  eyeWhite: '#fff4e8', eyeHighlight: '#fffef9', iris: '#794c37',
  hair: '#242731', hairLight: '#3b3d48', hairShade: '#191e29', hairPart: '#b49380',
  dress: '#dbe9e7', fold: '#c4d8da', edge: '#b1cbd0', lace: '#f7f5e9',
  laceShade: '#ddded7', ribbon: '#ecf1eb', ribbonShade: '#c4d7d9',
  petal: '#6595b6', bloom: '#8cafcd', leaf: '#7caeab', stitch: '#bdd9d9',
  shoe: '#e5e9df', shoeTrim: '#afcbd0', sole: '#a4b6b4'
};
const irisTones=irisPalette(palette.iris);
Object.assign(palette,{irisUpper:irisTones.U,irisLower:irisTones.L});
export function createCharacter(){
 const vox=new Map(),s=.085;
const headParts = new Set(['Head','Hair','Fringe','Face','Clips']);
const motionGroup = name => headParts.has(name) ? 'head' : name;
function put(x,y,z,c,p){
  if(headParts.has(p) || p==='Bob_R') y -= 1;
  vox.set(`${motionGroup(p)}|${x},${y},${z}`,{x,y,z,c,p});
}
function box(x0,x1,y0,y1,z0,z1,c,p){
  for(let x=x0;x<=x1;x++) for(let y=y0;y<=y1;y++) for(let z=z0;z<=z1;z++) put(x,y,z,c,p);
}

// Rounded silhouette with a small chin and dark hair parted at the forehead.
for(let x=-8;x<=8;x++) for(let y=29;y<=43;y++) for(let z=-6;z<=6;z++){
  const limit=y===29?10:y===30?11:12;
  if(Math.abs(x)+Math.abs(z)<=limit) put(x,y,z,'skin','Head');
}
for(const sign of [-1,1]){
  const [a,b]=sign<0?[-9,-7]:[7,9];
  box(a,b,32,35,-1,2,'skin','Head');
  put(sign*9,33,2,'cheek','Head');
}
box(-2,2,26,28,-2,2,'skin','Neck');
for(let x=-9;x<=9;x++) for(let z=-8;z<=7;z++){
  if(Math.abs(x)+Math.abs(z)>14) continue;
  const crown=46-Math.floor(Math.abs(x)/4)-Math.floor(Math.max(0,Math.abs(z)-4)/3);
  const back=z<=-5, side=Math.abs(x)>=7 && z<=3;
  const base=back?31+Math.floor(Math.abs(x)/5):35+(z>0?1:0);
  for(let y=base;y<=crown;y++){
    if(back||side||y>=42){
      const tone=z< -6||y<35?'hairShade':y>=43&&x<=2?'hairLight':'hair';
      put(x,y,z,tone,'Hair');
    }
  }
}
for(let x=-8;x<=8;x++){
  const part=Math.abs(x);
  const hairline=part<=1?43:part<=3?41:part<=5?39:part<=7?37:34;
  for(let y=hairline;y<=44;y++) for(let z=6;z<=7;z++){
    if(part===0&&y<44&&z===7) continue;
    const color=z===7&&part>=2&&part<=6&&y>=42?'hairLight':'hair';
    put(x,y,z,color,'Fringe');
  }
}
put(0,42,7,'hairPart','Fringe');

// A low side tie, the large pale bow and one long stepped lock over the right shoulder.
box(-8,-4,30,35,-4,-1,'hairShade','Hair');
const pony = [
  [32,-7,-2,1],[30,-8,-1,1],[28,-9,0,1],[27,-9,1,2],
  [26,-10,2,2],[25,-10,3,2],[24,-10,4,2],[23,-10,4,2],
  [22,-10,5,2],[21,-10,5,2],[20,-10,5,2],[19,-10,5,2],
  [18,-10,5,2],[17,-10,5,2],[16,-10,5,1],
];
for(const [y,x,z,wide] of pony){
  box(x-wide,x+wide,y,y+1,z-1,z+1,'hair','Bob_R');
  box(x-wide,x-wide,y,y+1,z,z+1,'hairShade','Bob_R');
  put(x+1,y,z+1,'hairLight','Bob_R');
}
// The sidebow loops flare out from a small knot, with two staggered cloth tails.
box(-9,-7,29,33,2,4,'ribbonShade','Clips');
for(let y=30;y<=36;y++){
  const spread=y===30||y===36?2:3;
  box(-9-spread,-9,y,y,1,3,y>=34?'ribbon':'lace','Clips');
  if(y>31&&y<36)put(-11,y,4,'ribbonShade','Clips');
}
for(let y=27;y<=34;y++){
  const inner=y<29?-6:-7;
  box(inner-2,inner,y,y,3,4,y===27?'ribbonShade':'lace','Clips');
}
box(-9,-8,31,33,4,5,'ribbon','Clips');
for(const sign of [-1,1]){
  const [lo,hi]=sign<0?[-6,-3]:[3,6];
  const [irisLo,irisHi]=sign<0?[-5,-3]:[3,5];
  box(lo,hi,33,35,6,6,'eyeWhite','Face');
  for(let y=33;y<=35;y++)box(irisLo,irisHi,y,y,6,6,y===35?'irisUpper':y===33?'irisLower':'iris','Face');
  box(irisLo,irisHi,36,36,6,6,'dark','Face');
  put(sign*4,35,6,'eyeHighlight','Face');
  box(irisLo,irisHi,38,38,6,6,'brow','Head');
  box(sign<0?-7:6,sign<0?-6:7,31,31,6,6,'cheek','Head');
}
box(-1,1,31,32,6,6,'skin','Head');
put(0,31,7,'cheek','Head');

// Shoulders and an upper chest above the scalloped neckline.
for(let y=22;y<=27;y++){
  const width=y===27?3:5;
  box(-width,width,y,y,-2,2,'skin','Bodice');
}
const motifs = [
  [-4,15],[3,15],[-1,16],[5,17],[-4,18],[1,19],[-5,21],[4,21],
  [-2,22],[2,23],[-4,24],[4,24],[-3,13],[2,13],
];
const flowerMap = new Map();
motifs.forEach(([x,y],i) => {
  flowerMap.set(`${x},${y}`,'petal');
  flowerMap.set(`${x+1},${y}`,i%2?'bloom':'leaf');
  if(i%3===0)flowerMap.set(`${x},${y+1}`,'bloom');
});
// Reuse the seating weights for the lower panels of the loose, floral romper.
for(let y=12;y<=25;y++){
  const width=y<=16?6:5;
  for(let x=-width;x<=width;x++)for(let z=-3;z<=4;z++){
    if(Math.abs(x)===width&&Math.abs(z)>=3)continue;
    const top=z>0?23+Math.floor(Math.abs(x)/3):24;
    if(y>top)continue;
    if(y<=14&&Math.abs(x)<=1)continue;
    const part=y>=17?'Bodice':x>=0?'CoatHem_L':'CoatHem_R';
    const plain=y===12?'edge':Math.abs(x)===width||z===-3?'fold':'dress';
    const flower=z===4?flowerMap.get(`${x},${y}`):z===-3?flowerMap.get(`${-x},${y}`):undefined;
    put(x,y,z,flower??plain,part);
  }
}
for(let x=-5;x<=5;x++){
  const neckline=23+Math.floor(Math.abs(x)/3);
  put(x,neckline,4,'lace','Collar');
  put(x,neckline+1,3,'lace','Collar');
  if(x%2===0)put(x,neckline-1,5,'laceShade','Collar');
  if(Math.abs(x)<5)put(x,24,-3,'lace','Collar');
}
// Narrow tied straps. These belong to the garment; the arms remain bare.
for(const sign of [-1,1]){
  const x=5*sign;
  box(x,x,24,26,-3,3,'stitch','Collar');
  box(x,x,26,26,-2,2,'lace','Collar');
  box(x-1,x+1,27,27,0,2,'ribbon','Collar');
  box(x,x,24,25,4,4,'ribbonShade','Collar');
}
box(0,0,16,22,5,5,'stitch','Zipper');
for(const y of [18,20,22])put(0,y,6,'lace','Zipper');
 // Greedy mesh only exposed faces; merge coplanar cells by region and color.
 const planes=new Map();
 for(const v of vox.values())for(let axis=0;axis<3;axis++)for(const sign of [-1,1]){
  const xyz=[v.x,v.y,v.z],nb=[...xyz];nb[axis]+=sign;if(vox.has(`${motionGroup(v.p)}|${nb.join(',')}`))continue;
  const u=(axis+1)%3,w=(axis+2)%3,key=[v.p,v.c,axis,sign,xyz[axis]+sign*.5,/^(Bob_|CoatHem_|CoatPocket_)/.test(v.p)?Math.floor(v.y/2):0].join('|');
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
 const root=new THREE.Group();root.name='BlueRibbon_Voxel_Static';const material=new THREE.MeshStandardMaterial({vertexColors:true,roughness:1,metalness:0});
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
for(const sign of [-1,1]){
  const side=sign>0?'L':'R',span=(a,b)=>sign>0?[a,b]:[-b,-a],h=thickness/2;
  prism('Arm_'+side,...span(shoulderX-.062,tipX-.036),shoulderY-h,shoulderY+h,-h,h,'skin',0,
    [shoulderX+.1,elbowX-.04,elbowX,elbowX+.04,wristX].map(x=>sign*x));
  prism('GloveCuff_'+side,...span(1.14,1.225),shoulderY-h-.033,shoulderY-.034,-h-.034,-h+.028,'skin');
  const cx=sign*legX;
  prism('Leg_'+side,cx-.136,cx+.136,ankleY,hipY,-.132,.132,'skin',1,[.28,kneeY-.07,kneeY,kneeY+.07,1.0]);
  prism('Shoe_'+side,cx-.151*k,cx+.151*k,.052*k,.177*k,-.146*k,.235*k,'shoe');
  prism('Sole_'+side,cx-.159*k,cx+.159*k,0,.055*k,-.151*k,.242*k,'sole');
  prism('ShoeBand_'+side,cx-.110*k,cx+.110*k,.112*k,.178*k,.195*k,.241*k,'shoeTrim');
  prism('ShoeBuckle_'+side,cx-.065*k,cx+.065*k,.173*k,.188*k,.102*k,.185*k,'lace');
}
 material.flatShading=true;
 root.userData={reference:'User-supplied photo, see character-spec.json',styleBaseline:CHARACTER_BASELINE.id,style:'stepped voxel chibi',pose:'T-pose authored geometry',static:true,hasSleeves:false,wings:false,voxelSize:s,voxelCount:vox.size,headRefinement:{headOffsetY:-s,neckWidth:5*s,neckJointY:2.26,headJointY:2.465-s},limbReference:{source:CHARACTER_BASELINE.id,detailScale:k,shoulderX,shoulderY,elbowX,wristX,tipX,hipY,kneeY,ankleY,legX,thickness},triangles:root.children.reduce((n,m)=>n+m.geometry.index.count/3,0)};
 return root;
}
