import {irisPalette} from './expressions.mjs';
import * as THREE from 'three';
import {CHARACTER_BASELINE} from './character-baseline.mjs';
export const palette = {
  skin: '#e9b192', cheek: '#e3a189', brow: '#453131', dark: '#34272a',
  eyeWhite: '#fff1df', eyeHighlight: '#fffcf7', iris: '#714832',
  hair: '#252329', hairLight: '#37333a', hairShade: '#1c1a20', hairPart: '#977062',
  coat: '#e3b5bc', coatLight: '#ebc7cb', coatShade: '#cf9ca9', cuff: '#d9a9b3',
  lining: '#b78693', lace: '#f1dfd9', knit: '#f6e7d4', cream: '#efdfc9',
  pearl: '#faeadc', plush: '#e4cdb3', tassel: '#c5a58a',
  pants: '#d4a9ad', pantsLight: '#e4bec0', pantsShade: '#c6979f',
  boot: '#bbb3a7', bootLight: '#e1d5c3', sole: '#aca095',
};
const irisTones=irisPalette(palette.iris);
Object.assign(palette,{irisUpper:irisTones.U,irisLower:irisTones.L});
export function createCharacter(){
 const vox=new Map(),s=.085;
const headParts = new Set(['Head','Hair','Fringe','Face']);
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
  const base=back?31+Math.floor(Math.abs(x)/5):34+(z>0?1:0);
  for(let y=base;y<=crown;y++){
    if(back||side||y>=42){
      const tone=z< -6||y<35?'hairShade':y>=43&&x<=2?'hairLight':'hair';
      put(x,y,z,tone,'Hair');
    }
  }
}
for(let x=-8;x<=8;x++){
  const part=Math.abs(x);
  const hairline=part<=1?43:part<=3?41:part<=5?39:36;
  for(let y=hairline;y<=44;y++) for(let z=6;z<=7;z++){
    if(part===0&&y<44&&z===7) continue;
    const color=z===7&&part>=2&&part<=6&&y>=42?'hairLight':'hair';
    put(x,y,z,color,'Fringe');
  }
}
put(0,42,7,'hairPart','Fringe');

// The visible dark lock at the right collar is carried around from a low nape tie.
box(-5,-3,30,33,-7,-5,'hairShade','Hair');
const napeLock=[
  [31,-5,-6],[30,-6,-5],[29,-7,-4],[28,-7,-3],[28,-7,-2],[27,-7,-1],
  [27,-7,0],[27,-7,1],[26,-6,2],[26,-5,3],[25,-4,4],[25,-3,5],
  [24,-3,5],[24,-2,6],[23,-2,6],
];
for(const [y,x,z] of napeLock){
  box(x-1,x+1,y,y+1,z-1,z+1,'hair','Bob_R');
  put(x-1,y+1,z,'hairLight','Bob_R');
}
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

// Hip-length pink fleece coat. The hem is segmented to clear seated hips.
for(let y=12;y<=26;y++){
  const width=y>=25?4:y>=20?5:6;
  for(let x=-width;x<=width;x++) for(let z=-4;z<=4;z++){
    if(Math.abs(x)===width&&Math.abs(z)===4) continue;
    if(y<=15&&Math.abs(x)<2&&z>=2) continue;
    const part=y>=17?'Bodice':x>=0?'CoatHem_L':'CoatHem_R';
    let color=y===12||Math.abs(x)===width?'coatShade':'coat';
    if(y>=21&&(x===-4||z===3)) color='coatLight';
    put(x,y,z,color,part);
  }
}
// Ribbed cream neckline and two rounded collar lobes with a pale scalloped edge.
for(const z of [-2,2]) box(-2,2,26,27,z,z,'knit','Collar');
for(const [lo,hi,sign] of [[-6,-1,-1],[1,6,1]]){
  for(let x=lo;x<=hi;x++){
    const u=Math.abs(x);
    const rim=u<=2?25:u<=4?24:u===5?25:26;
    for(let y=rim+1;y<=28-Math.floor(u/5);y++){
      const z=y>=27?3:5;
      box(x,x,y,y,z-1,z,'coatLight','Collar');
    }
    put(x,rim,u>=5?4:5,'lace','Collar');
    if(u%2===0) put(x,rim,u>=5?5:6,'lace','Collar');
    if(u>1)box(x,x,26,27,-4,-3,'coatLight','Collar');
  }
  box(sign<0?-5:2,sign<0?-2:5,25,25,-4,-4,'lace','Collar');
}
box(0,0,16,24,5,5,'coatLight','Zipper');
for(const y of [15,18,21,24]) put(0,y,6,'pearl',y===15?'CoatHem_L':'Zipper');

// Cream fleece patch pockets taper to a tiny stitched ribbon at the bottom.
for(const [lo,hi,side] of [[-6,-3,'R'],[3,6,'L']]){
  for(let y=14;y<=19;y++){
    const left=lo+(y===14?1:0),right=hi-(y===14?1:0);
    box(left,right,y,y,4,5,y===19?'lace':'cream','CoatPocket_'+side);
  }
  box(lo+1,hi-1,13,14,6,6,'tassel','CoatPocket_'+side);
  put(lo+1,14,7,'plush','CoatPocket_'+side);
  put(hi-1,14,7,'plush','CoatPocket_'+side);
  put(lo+1,17,6,'plush','CoatPocket_'+side);
}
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
 const root=new THREE.Group();root.name='RoseCoat_Voxel_Static';const material=new THREE.MeshStandardMaterial({vertexColors:true,roughness:1,metalness:0});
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
  function ring(x,inside){const t=(x-xs[0])/(xs.at(-1)-xs[0]),d=.179+.053*Math.sin(Math.PI*t),lower=.174+.058*Math.sin(Math.PI*t),wall=inside?.035:0;return [[-lower+wall,-d+wall],[.17-wall,-d+wall],[.17-wall,d-wall],[-lower+wall,d-wall]].map(([y,z])=>[sign*x,shoulderY+y,z]);}
  function quad(a,b,c,d,color){const start=positions.length/3,pts=sign>0?[a,b,c,d]:[d,c,b,a],rgb=new THREE.Color(palette[color]);for(const p of pts){positions.push(...p);colors.push(rgb.r,rgb.g,rgb.b);}indices.push(start,start+1,start+2,start,start+2,start+3);}
  for(let k=0;k<xs.length-1;k++){const a=ring(xs[k],false),b=ring(xs[k+1],false),ai=ring(xs[k],true),bi=ring(xs[k+1],true),color=xs[k]>=1.075?'cuff':xs[k]<.54?'coatLight':'coat';for(let c=0;c<4;c++){const n=(c+1)%4;quad(a[c],a[n],b[n],b[c],color);quad(ai[n],ai[c],bi[c],bi[n],'lining');}}
  for(const [x,flip]of [[xs[0],true],[xs.at(-1),false]]){const a=ring(x,false),b=ring(x,true);for(let c=0;c<4;c++){const n=(c+1)%4;if(flip)quad(a[n],a[c],b[c],b[n],'coatLight');else quad(a[c],a[n],b[n],b[c],'coatLight');}}
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));g.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));g.setIndex(indices);g.computeVertexNormals();g.computeBoundingBox();const mesh=new THREE.Mesh(g,material);mesh.name='Sleeve_'+side;root.add(mesh);
 }
for(const sign of [-1,1]){
  const side=sign>0?'L':'R',span=(a,b)=>sign>0?[a,b]:[-b,-a],h=thickness/2;
  prism('Arm_'+side,...span(shoulderX,tipX-.036),shoulderY-h,shoulderY+h,-h,h,'skin',0,
    [shoulderX+.1,elbowX-.04,elbowX,elbowX+.04,wristX].map(x=>sign*x));
  wideSleeve(side,sign);
  prism('GloveCuff_'+side,...span(1.14,1.225),shoulderY-h-.033,shoulderY-.034,-h-.034,-h+.028,'skin');
  const cx=sign*legX;
  prism('Leg_'+side,cx-.151,cx+.151,ankleY,hipY,-.146,.146,'pants',1,[.28,kneeY-.07,kneeY,kneeY+.07,1.0]);
  prism('Sock_'+side,cx-.154,cx+.154,.19,.29,-.149,.152,'pantsLight',1);
  prism('Shoe_'+side,cx-.151*k,cx+.151*k,.052*k,.177*k,-.146*k,.235*k,'boot');
  prism('Sole_'+side,cx-.159*k,cx+.159*k,0,.055*k,-.151*k,.242*k,'sole');
  prism('ShoeBand_'+side,cx-.110*k,cx+.110*k,.112*k,.178*k,.195*k,.241*k,'bootLight');
  prism('ShoeBuckle_'+side,cx-.065*k,cx+.065*k,.173*k,.188*k,.102*k,.185*k,'knit');
}
 material.flatShading=true;
 root.userData={reference:'User-supplied photo, see character-spec.json',styleBaseline:CHARACTER_BASELINE.id,style:'stepped voxel chibi',pose:'T-pose authored geometry',static:true,wings:false,voxelSize:s,voxelCount:vox.size,headRefinement:{headOffsetY:-s,neckWidth:5*s,neckJointY:2.26,headJointY:2.465-s},limbReference:{source:CHARACTER_BASELINE.id,detailScale:k,shoulderX,shoulderY,elbowX,wristX,tipX,hipY,kneeY,ankleY,legX,thickness},triangles:root.children.reduce((n,m)=>n+m.geometry.index.count/3,0)};
 return root;
}
