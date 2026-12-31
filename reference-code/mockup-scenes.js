import * as T from 'three';
import {mergeGeometries} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {EffectComposer} from 'three/examples/jsm/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/examples/jsm/postprocessing/RenderPass.js';
import {GTAOPass} from 'three/examples/jsm/postprocessing/GTAOPass.js';
import {UnrealBloomPass} from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import {OutputPass} from 'three/examples/jsm/postprocessing/OutputPass.js';
const q=new URLSearchParams(location.search), S=+q.get('s')||1, W=+q.get('w')||1920, H=+q.get('h')||1080;
let seed=7; const R=()=>{seed|=0;seed=seed+0x6D2B79F5|0;let t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
const rr=(a,b)=>a+(b-a)*R(), pick=a=>a[R()*a.length|0], PI=Math.PI;
const THERM=S===3, RUIN=S===4,FP=S===5, BOMB=S===2;
// ---------- noise + textures
const nz=(()=>{const g=new Float32Array(65536).map(()=>R());const s=t=>t*t*(3-2*t);
 const n=(x,y,p)=>{const xi=Math.floor(x),yi=Math.floor(y),fx=s(x-xi),fy=s(y-yi);const h=(a,b)=>g[((((b%p)+p)%p)*256+(((a%p)+p)%p))&65535];
 return (h(xi,yi)*(1-fx)+h(xi+1,yi)*fx)*(1-fy)+(h(xi,yi+1)*(1-fx)+h(xi+1,yi+1)*fx)*fy};
 return(u,v,p,o=5)=>{let a=.5,r=0,t=0;for(let i=0;i<o;i++){r+=a*n(u*p,v*p,p);t+=a;a*=.5;p*=2}return r/t}})();
function tex(size,fn,srgb=true){const c=document.createElement('canvas');c.width=c.height=size;const x=c.getContext('2d'),d=x.createImageData(size,size);
 for(let j=0;j<size;j++)for(let i=0;i<size;i++){const v=fn(i/size,j/size),k=(j*size+i)*4;if(v.length){d.data[k]=v[0];d.data[k+1]=v[1];d.data[k+2]=v[2];d.data[k+3]=v[3]??255}else{d.data[k]=d.data[k+1]=d.data[k+2]=v*255;d.data[k+3]=255}}
 x.putImageData(d,0,0);const t=new T.CanvasTexture(c);t.wrapS=t.wrapT=T.RepeatWrapping;t.anisotropy=8;if(srgb)t.colorSpace=T.SRGBColorSpace;return t}
const brickT=tex(512,(u,v)=>{const r=Math.floor(v*24),x=u*10+(r%2)*.5,fx=x%1,fy=(v*24)%1;const m=fx<.05||fy<.13;const id=((Math.floor(x)%10)*37+r*91)%17/17;return m?.62:.72+.2*id+.14*(nz(u,v,16)-.5)-.18*Math.max(0,nz(u,v,4)-.55)*2});
const concT=tex(512,(u,v)=>.8+.3*(nz(u,v,8)-.5)-.22*Math.max(0,nz(u+.3,v,3)-.52)*2);
const asphT=tex(1024,(u,v)=>{const n=nz(u,v,6,6),c=Math.abs(nz(u+.5,v,5,5)-.5);return .72+.35*(n-.5)+.12*(R()-.5)-(c<.006?.32:0)});
const paveT=tex(512,(u,v)=>{const j=(u*4%1)<.02||(v*4%1)<.02;return j?.45:.78+.3*(nz(u,v,10)-.5)-(Math.abs(nz(u,v,6)-.5)<.006?.25:0)});
const roughT=tex(1024,(u,v)=>{const n=nz(u+.2,v+.7,5,5);return n>.57?.1:n>.52?.1+(.57-n)*14:.82},false);
// ---------- materials
const std=(o)=>new T.MeshStandardMaterial({vertexColors:true,roughness:.85,...o});
const M={plain:std({}),brick:std({map:brickT,bumpMap:brickT,bumpScale:1.5}),conc:std({map:concT}),asph:std({map:asphT,roughnessMap:roughT,roughness:1}),pave:std({map:paveT,roughness:.75}),
 metal:std({roughness:.42,metalness:.45}),glass:std({roughness:.12,metalness:.5}),cloth:std({roughness:.95}),skin:std({roughness:.7}),hot:std({roughness:.5}),
 lit:new T.MeshBasicMaterial({vertexColors:true}),paint:std({roughness:.7,map:asphT,polygonOffset:true,polygonOffsetFactor:-2})};
const HEAT={plain:.16,brick:.24,conc:.2,asph:.13,pave:.21,metal:.1,glass:.05,cloth:.8,skin:1.25,hot:1,lit:.55,paint:.2};
if(THERM)for(const k in M){const h=HEAT[k];M[k]=new T.MeshStandardMaterial({color:new T.Color(h*.75,h*.75,h*.75),emissive:new T.Color(1,1,1),emissiveIntensity:h>.5?h*.8:h*.12,roughness:1,map:M[k].map||null})}
const bins={},scene=new T.Scene();const _c=new T.Color();
function add(mat,g,col,m){g=g.index?g.toNonIndexed():g;if(m)g.applyMatrix4(m);_c.set(col);const n=g.attributes.position.count,a=new Float32Array(n*3);for(let i=0;i<n;i++){a[i*3]=_c.r;a[i*3+1]=_c.g;a[i*3+2]=_c.b}g.setAttribute('color',new T.BufferAttribute(a,3));for(const k in g.attributes)if(!['position','normal','uv','color'].includes(k))g.deleteAttribute(k);(bins[mat]??=[]).push(g)}
function flush(){for(const k in bins){const m=new T.Mesh(mergeGeometries(bins[k]),M[k]);m.castShadow=k!=='asph'&&k!=='paint'&&k!=='lit';m.receiveShadow=true;scene.add(m);delete bins[k]}}
const mtx=(x,y,z,ry=0,rx=0,rz=0,p)=>{const m=new T.Matrix4().compose(new T.Vector3(x,y,z),new T.Quaternion().setFromEuler(new T.Euler(rx,ry,rz,'YXZ')),new T.Vector3(1,1,1));return p?p.clone().multiply(m):m};
function box(mat,w,h,d,col,m,us=.25){const g=new T.BoxGeometry(w,h,d),u=g.attributes.uv,n=g.attributes.normal,o=R();for(let i=0;i<u.count;i++){const nx=Math.abs(n.getX(i)),ny=Math.abs(n.getY(i));const a=nx>.5?d:w,b=ny>.5?d:h;u.setXY(i,u.getX(i)*a*us+o,u.getY(i)*b*us)}add(mat,g,col,m)}
const cyl=(mat,r1,r2,h,col,m,s=10)=>add(mat,new T.CylinderGeometry(r1,r2,h,s),col,m);
const cap=(mat,r,l,col,m)=>add(mat,new T.CapsuleGeometry(r,l,3,7),col,m);
const vary=(c,a=.08)=>{const k=new T.Color(c),h={};k.getHSL(h);return k.setHSL(h.h+rr(-.01,.01),h.s,Math.max(0,h.l+rr(-a,a)*.5))};
// ---------- signs
function sign(text,w,h,bg,fg,m,lit){const c=document.createElement('canvas');c.width=512;c.height=Math.round(512*h/w);const x=c.getContext('2d');x.fillStyle=bg;x.fillRect(0,0,512,c.height);x.fillStyle=fg;let fs=c.height*.68;x.font=`800 ${fs}px "Arial Narrow",Arial`;while(x.measureText(text).width>470){fs*=.94;x.font=`800 ${fs}px "Arial Narrow",Arial`}x.textAlign='center';x.textBaseline='middle';x.fillText(text,256,c.height*.54);x.globalAlpha=.25;x.fillStyle='#1a1510';for(let i=0;i<60;i++)x.fillRect(R()*512,R()*c.height,R()*30,R()*5);
 const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;const mat=THERM?M.plain:new T.MeshStandardMaterial({map:t,roughness:.6,emissive:lit?0xffffff:0,emissiveMap:lit?t:null,emissiveIntensity:lit?1.1:0});const e=new T.Mesh(new T.BoxGeometry(w,h,.12),mat);e.applyMatrix4(m);e.castShadow=true;scene.add(e)}
// ---------- buildings
const night=S===1||S===5;
const names=[['MERCER DRUG','#254d3e','#f0e4c0'],['LANTERN DINER','#8d2720','#ffe9b8'],['HARLAN HARDWARE','#c79a2b','#20180c'],['WASH & DRY','#2c5a80','#f2f2ea'],['STATE ST. PAWN','#3a2c4c','#f5d765'],['OLD MILL TAP','#22312a','#e9b757'],['FIFTH BANK','#d8d2c0','#26313c'],['CORNER MARKET','#a8431f','#fff0d0']];let ni=0;
function building(x,z,w,d,fl,o={}){const fh=3.5,h=fl*fh+.6,mat=o.mat||'brick',col=o.col||pick(['#8a4a36','#7a3f30','#a0705a','#94836c','#6d4a3e','#b0a084']),trim=o.trim||pick(['#cfc3a6','#b9b2a2','#5a5148','#8b7f6a']);
 const g=mtx(x,.15,z);
 box(mat,w,h,d,col,mtx(0,h/2,0,0,0,0,g));
 // roof
 const p=.9;box('conc',w-.5,.12,d-.5,o.roof||pick(['#4a4742','#57524b','#3b3a3a','#6a6459']),mtx(0,h+.02,0,0,0,0,g),.12);
 for(const[a,b,c,e]of[[w+.1,.32,0,d/2-.13],[w+.1,.32,0,-d/2+.13],[.32,d+.1,w/2-.13,0],[.32,d+.1,-w/2+.13,0]]){box(mat,a,p,b,col,mtx(c,h+p/2,e,0,0,0,g));box('conc',a+.18,.16,b+.18,trim,mtx(c,h+p,e,0,0,0,g))}
 // roof clutter
 const nr=1+(w*d/40|0);for(let i=0;i<nr;i++){const rx=rr(-w/2+1.6,w/2-1.6),rz=rr(-d/2+1.6,d/2-1.6),k=R();
  if(k<.5){box('metal',1.7,1.1,1.3,'#8d9290',mtx(rx,h+.7,rz,rr(-.1,.1),0,0,g));cyl('plain',.45,.45,.1,'#22262a',mtx(rx,h+1.28,rz,0,0,0,g),14)}
  else if(k<.75){cyl('metal',.16,.16,1.1,'#7d7a72',mtx(rx,h+.6,rz,0,0,0,g));cyl('metal',.3,.3,.22,'#6b6862',mtx(rx,h+1.2,rz,0,0,0,g))}
  else{box('conc',2.2,2.1,2.2,'#7a6f60',mtx(rx,h+1.05,rz,0,0,0,g));box('conc',2.5,.15,2.5,'#3f3b36',mtx(rx,h+2.15,rz,0,0,0,g))}}
 for(let i=0;i<w*d/14;i++)box('plain',rr(.2,.9),.03,rr(.2,.8),pick(['#2e2c2a','#6e675b','#59534a']),mtx(rr(-w/2+.8,w/2-.8),h+.1,rr(-d/2+.8,d/2-.8),R()*6,0,0,g));
 // facades
 const sides=[[0,d/2,w,0],[0,-d/2,w,PI],[w/2,0,d,PI/2],[-w/2,0,d,-PI/2]];
 sides.forEach(([sx,sz,L,ry],si)=>{const f=mtx(sx,0,sz,ry,0,0,g);const shop=(o.shop||[]).includes(si);
  const n=Math.max(1,Math.round(L/2.7)),bw=L/n;
  box('conc',L+.12,.22,.22,trim,mtx(0,fh+.25,.06,0,0,0,f));box('conc',L+.3,.4,.4,trim,mtx(0,h-.15,.1,0,0,0,f));
  for(let i=0;i<n*2;i++)box('conc',.18,.28,.26,trim,mtx(-L/2+(i+.5)*L/n/2,h-.48,.12,0,0,0,f));
  for(let fi=shop?1:0;fi<fl;fi++)for(let i=0;i<n;i++){const wx=-L/2+(i+.5)*bw,wy=fi*fh+2.15,ww=1.25,wh=1.85,r=R();
   box('conc',ww+.4,.2,.26,trim,mtx(wx,wy-wh/2-.1,.1,0,0,0,f));box('conc',ww+.3,.24,.18,trim,mtx(wx,wy+wh/2+.1,.07,0,0,0,f));
   if(r<.13){for(let k=0;k<4;k++)box('plain',ww+.15,.36,.06,vary('#8f7146'),mtx(wx,wy-.68+k*.45,.06,0,0,rr(-.06,.06),f))}
   else{const on=night&&r>.9;box(on?'lit':'glass',ww,wh,.05,on?'#d08a3a':pick(['#1b252c','#222f36','#2d3a40','#141b20']),mtx(wx,wy,.02,0,0,0,f));
    box('plain',ww,.07,.1,'#d6cfbd',mtx(wx,wy,.05,0,0,0,f));for(const e of[-1,1])box('plain',.08,wh,.1,'#d6cfbd',mtx(wx+e*ww/2,wy,.05,0,0,0,f));
    if(R()<.25)box('metal',.8,.5,.6,'#b5b3aa',mtx(wx,wy-wh/2+.28,.3,0,0,0,f))}}
  if(shop){const nm=names[ni++%names.length];const sn=Math.max(1,Math.round(L/5)),sw=L/sn;
   for(let i=0;i<sn;i++){const wx=-L/2+(i+.5)*sw;box('plain',sw-.5,2.75,.1,'#2a241e',mtx(wx,1.45,.03,0,0,0,f));
    const on=night&&R()<.35;box(on?'lit':'glass',sw*.62,1.9,.08,on?'#e0a050':'#1a262b',mtx(wx-sw*.12,1.6,.08,0,0,0,f));box(on?'lit':'glass',.95,2.1,.08,on?'#b97a35':'#10181c',mtx(wx+sw*.32,1.2,.08,0,0,0,f));
    if(R()<.4)for(let k=0;k<3;k++)box('plain',sw*.66,.3,.06,vary('#93754a'),mtx(wx-sw*.12,1+k*.55,.16,0,0,rr(-.12,.12),f));
    const ac=nm[1],ns=Math.round(sw*.8/.45);for(let k=0;k<ns;k++)box(THERM?'plain':'cloth',.45,.06,1.3,THERM?'#333':k%2?ac:'#d9cfb6',mtx(wx-ns*.225+.225+k*.45,2.72,.62,0,.42,0,f))}
   sign(nm[0],Math.min(L*.62,6.5),.85,nm[1],nm[2],mtx(0,3.35,.2,0,0,0,f),night&&R()<.7)}
  if(!shop&&fl>2&&R()<.6||o.fe===si){const ex=o.fex||0;for(let fi=1;fi<fl;fi++){const y=fi*fh+.9;box('metal',3.4,.08,1.1,'#33302d',mtx(ex,y,.6,0,0,0,f));for(let k=0;k<8;k++)box('metal',.04,.9,.04,'#33302d',mtx(ex-1.65+k*.47,y+.45,1.12,0,0,0,f));box('metal',3.4,.05,.05,'#33302d',mtx(ex,y+.9,1.12,0,0,0,f));if(fi<fl-1)box('metal',.6,.07,4.6,'#3b3733',mtx(ex,y+fh/2,.6,PI/2,.86,0,f))}}
 });}
function chunks(x,z,rx,rz,n,hgt,cols,sc=1){for(let i=0;i<n;i++){const a=R()*6.28,k=Math.sqrt(R()),px=x+Math.cos(a)*k*rx,pz=z+Math.sin(a)*k*rz,y=hgt*Math.pow(1-k,1.2)*rr(.5,1);const s=Math.pow(R(),2.5)*1.5+.18;box(R()<.5?'brick':'conc',s*rr(.6,1.6)*sc,s*rr(.3,.8)*sc,s*rr(.6,1.2)*sc,vary(pick(cols),.12),mtx(px,y+.1,pz,R()*6,rr(-.6,.6),rr(-.6,.6)))}}
function ruin(x,z,w,d,fl,col,o={}){const fh=3.5,cols=[col,col,'#9b9184','#7c756b','#5d564e'];
 const wall=(sx,sz,L,ry,bias)=>{const n=Math.round(L/.9),bw=L/n;let hh=rr(2,fl*fh)*bias;for(let i=0;i<n;i++){hh+=rr(-2,2);hh=Math.max(.6,Math.min(fl*fh*bias+.3,hh));const nn=Math.ceil(hh/.7);for(let k=0;k<nn;k++){const y=(k+.5)*.7;const fi=y%fh;if(i%3===1&&fi>1.2&&fi<3)continue;box('brick',bw+.02,.71,.4,vary(col,.05),mtx(x+sx,.15,z+sz,ry).multiply(mtx(-L/2+(i+.5)*bw,y,0)))}}};
 wall(0,-d/2,w,0,1);wall(-w/2,0,d,PI/2,.95);wall(0,d/2,w,0,.38);wall(w/2,0,d,PI/2,.34);
 for(let f=1;f<fl;f++){const sw=w*rr(.3,.5),sd=d*rr(.35,.6);box('conc',sw,.25,sd,'#8a8175',mtx(x-w/2+sw/2,f*fh,z-d/2+sd/2,0,rr(0,.06),rr(-.08,0)));for(let i=0;i<7;i++)cyl('metal',.025,.025,rr(.6,1.8),'#6a3c22',mtx(x-w/2+sw+.4,f*fh,z-d/2+R()*sd,0,0,PI/2+rr(-.5,.5)),4);
  box('cloth',1.7,.5,.8,'#5b3e3a',mtx(x-w/2+1.4,f*fh+.4,z-d/2+1.2));box('plain',.9,.9,.5,'#a98f68',mtx(x-w/2+sw-1.4,f*fh+.6,z-d/2+.7))}
 chunks(x+w*.1,z+d*.1,w*.62,d*.62,480,2.6,cols);chunks(x+w*.5,z+d*.5,w*.5,d*.5,160,.5,cols,.7);
 for(let i=0;i<9;i++)box('plain',.22,.22,rr(3,6),'#3a2a1e',mtx(x+rr(-w/2,w/2),rr(.8,2.4),z+rr(-d/2,d/2),R()*6,rr(-.6,.6)))}
// ---------- vehicles
function car(x,z,ry,col,o={}){const g=mtx(x,.0,z,ry,0,o.roll||0);const mat='metal',burnt=o.burnt;if(burnt)col='#2b2320';const L=4.5,w=1.85;
 const sh=new T.Shape();[[-2.25,.35],[-2.25,.88],[-2.1,.98],[-1.35,1.02],[-.85,1.5],[.55,1.52],[1.15,1.02],[2.1,.9],[2.25,.72],[2.25,.35]].forEach((p,i)=>i?sh.lineTo(...p):sh.moveTo(...p));
 const e=new T.ExtrudeGeometry(sh,{depth:w-.16,bevelSize:.08,bevelThickness:.08,bevelSegments:2});e.translate(0,0,-(w-.16)/2);add(mat,e,col,g);
 const gl=burnt?'#0c0a09':'#131b20';box('glass',.06,.52,w-.35,gl,mtx(.9,1.27,0,0,0,.88,g));box('glass',.06,.5,w-.35,gl,mtx(-1.14,1.27,0,0,0,-.8,g));for(const s of[-1,1]){box('glass',.72,.34,.04,gl,mtx(.28,1.26,s*w/2,0,0,0,g));box('glass',.72,.34,.04,gl,mtx(-.5,1.26,s*w/2,0,0,0,g))}
 for(const a of[-1.4,1.42])for(const s of[-1,1]){cyl('plain',.34,.34,.24,'#17171a',mtx(a,.34,s*.86,0,PI/2,0,g),14);cyl('metal',.19,.19,.26,'#8b8d8f',mtx(a,.34,s*.86,0,PI/2,0,g),10)}
 box('plain',.06,.12,1.5,'#26282a',mtx(2.3,.5,0,0,0,0,g));for(const s of[-1,1]){box(o.on?'lit':'glass',.06,.14,.34,o.on?'#fff2cf':'#c9c9c0',mtx(2.29,.75,s*.68,0,0,0,g));box(o.on?'lit':'plain',.06,.14,.34,o.on?'#c01810':'#5a1512',mtx(-2.32,.78,s*.68,0,0,0,g))}
 if(o.police){box(mat,2,.03,w+.02,'#e6e6e0',mtx(-.15,1.55,0,0,0,0,g));box('lit',.25,.14,.5,'#ff2a1a',mtx(-.1,1.64,.35,0,0,0,g));box('lit',.25,.14,.5,'#2a5cff',mtx(-.1,1.64,-.35,0,0,0,g))}
 if(o.taxi)box('lit',.3,.2,.7,'#d9a020',mtx(-.1,1.64,0,0,0,0,g))}
function hmv(x,z,ry){const g=mtx(x,0,z,ry),c='#6d6a4a',k='#5a583d';box('metal',4.7,.75,2.1,c,mtx(0,1.05,0,0,0,0,g));box('metal',2.5,.75,2,c,mtx(-.45,1.75,0,0,0,0,g));box('metal',2.6,.1,2.1,k,mtx(-.45,2.16,0,0,0,0,g));box('glass',.06,.5,1.7,'#10171a',mtx(.83,1.78,0,0,0,.18,g));for(const s of[-1,1])for(const a of[-1,.15])box('glass',.75,.4,.05,'#10171a',mtx(a,1.8,s*1.01,0,0,0,g));
 for(const a of[-1.5,1.55])for(const s of[-1,1]){cyl('plain',.5,.5,.36,'#141416',mtx(a,.5,s*1,0,PI/2,0,g),16);cyl('metal',.25,.25,.38,k,mtx(a,.5,s*1,0,PI/2,0,g))}
 box('plain',.1,.4,1.7,'#2b2b20',mtx(2.4,.85,0,0,0,0,g));for(const s of[-1,1])box('lit',.06,.2,.28,'#fff4d6',mtx(2.42,1.18,s*.72,0,0,0,g));box('hot',1.5,.05,1.5,'#4c4a34',mtx(1.45,1.45,0,0,0,0,g));
 cyl('metal',.62,.62,.35,k,mtx(-.4,2.35,0,0,0,0,g),14);for(const s of[-1,1])box('metal',.9,.6,.07,c,mtx(-.05,2.75,s*.5,s*.25,0,0,g));cyl('metal',.045,.045,1.7,'#1d1d1d',mtx(.75,2.75,0,0,0,PI/2,g),6);box('metal',.7,.2,.2,'#222',mtx(-.1,2.75,0,0,0,0,g));
 cap('cloth',.24,.45,'#6a6447',mtx(-.6,2.75,0,0,0,0,g));add('cloth',new T.SphereGeometry(.2,10,8),'#5a573e',mtx(-.55,3.33,0,0,0,0,g));for(let i=0;i<4;i++)cap('cloth',.2,.5,pick(['#7a7352','#5f5b3e']),mtx(-1.9,1.75,-.7+i*.45,0,0,PI/2,g));cyl('metal',.012,.02,2.6,'#111',mtx(-2.1,2.8,.9,0,0,.12,g),4)}
// ---------- people. forward = +x
function limb(mat,r,a,b,col,g){const A=new T.Vector3(...a),B=new T.Vector3(...b),D=B.clone().sub(A),l=D.length();const m=new T.Matrix4().compose(A.add(B).multiplyScalar(.5),new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),D.normalize()),new T.Vector3(1,1,1));cap(mat,r,Math.max(.01,l-r),col,g.clone().multiply(m))}
function soldier(x,z,ry,o={}){const y=o.y??(Math.abs(x)>5.6&&Math.abs(z)>5.6?.15:0),g=mtx(x,y,z,ry);const u='#77724f',v='#4d4b36',k=o.kneel?-.42:0;
 if(o.kneel){limb('cloth',.1,[0,.52,.13],[.42,.5,.14],u,g);limb('cloth',.085,[.42,.5,.14],[.4,.1,.14],u,g);limb('cloth',.1,[0,.52,-.12],[.05,.12,-.14],u,g);limb('cloth',.085,[.05,.12,-.14],[-.42,.1,-.14],u,g)}
 else{limb('cloth',.1,[0,.95,.12],[.18,.52,.15],u,g);limb('cloth',.085,[.18,.52,.15],[.16,.1,.17],u,g);limb('cloth',.1,[0,.95,-.12],[-.12,.52,-.17],u,g);limb('cloth',.085,[-.12,.52,-.17],[-.26,.1,-.18],u,g);box('plain',.3,.12,.13,'#3b3123',mtx(.2,.06,.17,0,0,0,g));box('plain',.3,.12,.13,'#3b3123',mtx(-.2,.06,-.18,0,0,0,g))}
 cap('cloth',.19,.36,u,mtx(.04,1.22+k,0,0,0,-.12,g));box('cloth',.36,.46,.44,v,mtx(.05,1.27+k,0,0,0,-.12,g));for(const s of[-.14,0,.14])box('cloth',.1,.17,.12,'#625f45',mtx(.25,1.14+k,s,0,0,0,g));box('cloth',.24,.46,.36,'#5d5a40',mtx(-.24,1.28+k,0,0,0,-.1,g));
 add('skin',new T.SphereGeometry(.115,9,7),'#a77a5c',mtx(.13,1.62+k,0,0,0,0,g));add('cloth',new T.SphereGeometry(.165,12,8,0,6.3,0,1.75),'#66634a',mtx(.1,1.66+k,0,0,0,-.08,g));box('plain',.09,.07,.12,'#1a1a1a',mtx(.27,1.72+k,0,0,0,0,g));
 const gy=1.43+k;if(!o.radio){limb('cloth',.075,[.02,1.45+k,-.24],[.3,1.25+k,-.2],u,g);limb('cloth',.065,[.3,1.25+k,-.2],[.4,gy-.04,-.05],u,g);limb('cloth',.075,[.02,1.45+k,.24],[.38,1.28+k,.22],u,g);limb('cloth',.065,[.38,1.28+k,.22],[.68,gy-.03,.03],u,g);
  box('metal',.55,.1,.055,'#1c1d1e',mtx(.45,gy,0,0,0,0,g));box('metal',.42,.035,.035,'#111',mtx(.9,gy+.01,0,0,0,0,g));box('metal',.08,.2,.05,'#161616',mtx(.5,gy-.13,0,0,0,.2,g));box('metal',.14,.07,.05,'#111',mtx(.42,gy+.09,0,0,0,0,g));box('metal',.26,.09,.05,'#222',mtx(.1,gy-.02,0,0,0,0,g))}
 else{limb('cloth',.075,[.02,1.45+k,-.24],[.2,1.2+k,-.36],u,g);limb('cloth',.065,[.2,1.2+k,-.36],[.16,1.56+k,-.2],u,g);box('plain',.08,.22,.07,'#111',mtx(.16,1.6+k,-.18,0,0,0,g));limb('cloth',.075,[.02,1.45+k,.24],[.4,1.4+k,.3],u,g);limb('cloth',.065,[.4,1.4+k,.3],[.78,1.52+k,.26],u,g);cyl('metal',.012,.018,1.3,'#111',mtx(-.3,2+k,.1,0,0,.1,g),4)}
 return new T.Vector3(1.18,gy,0).applyMatrix4(g)}
const ZC=['#5d6b74','#74685a','#6e3f3a','#8b8574','#3d4650','#8a7a4e','#54604c','#a39c90','#4c3a4a','#705040'];
function zombie(x,z,ry,o={}){const y=o.y??(Math.abs(x)>5.6&&Math.abs(z)>5.6?.15:0),s=rr(.92,1.08),g=mtx(x,y,z,ry).multiply(new T.Matrix4().makeScale(s,s,s));const c=vary(pick(ZC),.12),p=vary(pick(['#2f3640','#3b332c','#4a4a48','#26292f']),.1),sk=vary('#8f9a7c',.12);
 if(o.dead){const m=mtx(0,.16,0,0,0,PI/2,g);cap('cloth',.17,.4,c,m);limb('cloth',.08,[.35,.12,.1],[1,.1,rr(.1,.5)],p,g);limb('cloth',.08,[.35,.12,-.1],[1.1,.1,rr(-.4,0)],p,g);add('skin',new T.SphereGeometry(.13,8,6),sk,mtx(-.55,.14,0,0,0,0,g));limb('skin',.05,[-.25,.12,.2],[-.6,.06,.6],sk,g);limb('skin',.05,[-.2,.12,-.2],[.2,.06,-.6],sk,g);return}
 const l=FP?rr(.3,.62):rr(.15,.5),st=rr(-.35,.35),hx=l*.55;limb('cloth',.085,[0,.92,.1],[st*.7+.08,.5,.12],p,g);limb('cloth',.07,[st*.7+.08,.5,.12],[st,.08,.13],p,g);limb('cloth',.085,[0,.92,-.1],[-st*.5+.08,.5,-.12],p,g);limb('cloth',.07,[-st*.5+.08,.5,-.12],[-st-.1,.08,-.13],p,g);
 limb('cloth',.165,[0,.98,0],[hx*.85,1.36,0],c,g);const hz=rr(-.1,.1);add('skin',new T.SphereGeometry(.125,9,7),sk,mtx(hx+.12,1.6-l*.15,hz,0,0,0,g));if(R()<(FP?.9:.7))add('cloth',new T.SphereGeometry(.137,9,6,0,6.3,0,1.35),vary(pick(['#1d1814','#4a3626','#6a5a40','#777']),.1),mtx(hx+.09,1.62-l*.15,hz,0,0,.25,g));
 if(FP){const f=(X,Y,Z)=>mtx(hx+.12+X,1.6-l*.15+Y,hz+Z,0,0,0,g);limb('skin',.06,[hx*.85,1.38,0],[hx+.1,1.52-l*.15,hz],sk,g);for(const e of[-1,1]){add('plain',new T.SphereGeometry(.024,6,5),'#1d1512',f(.102,.02,e*.045));add('plain',new T.BoxGeometry(.24,.09,.11),'#1b1613',mtx(e>0?st+.05:-st-.05,.05,e*.13,0,0,0,g))}add('plain',new T.BoxGeometry(.05,.05,.075),'#2a0c0a',f(.098,-.065,0));box('skin',.05,.03,.03,sk,f(.125,-.015,0));box('cloth',.3,.12,.33,p,mtx(.02,.95,0,0,0,0,g));box('cloth',.05,.28,.18,'#3a1512',mtx(hx*.6+.16,1.2,rr(-.08,.08),0,0,-l*.6,g))}
 for(const e of[-1,1]){const re=R()<(FP?.88:.7),ex=re?hx+.35:hx+.1,ey=re?rr(1.2,1.4):1.05;limb('cloth',.062,[hx*.85,1.36,e*.2],[ex,ey,e*.27],c,g);limb('skin',.048,[ex,ey,e*.27],[re?ex+.32:ex+.05,re?ey+rr(-.05,.25):.78,e*rr(.12,.3)],sk,g);if(FP&&re)for(let k=-1;k<2;k++)limb('skin',.013,[ex+.3,ey+.1,e*.21+k*.035],[ex+.46,ey+.07+rr(-.05,.05),e*.21+k*.055],sk,g)}}
// ---------- props
const jersey=(x,z,ry)=>{const g=mtx(x,0,z,ry),sh=new T.Shape();[[-.32,0],[-.28,.18],[-.1,.38],[-.08,.88],[.08,.88],[.1,.38],[.28,.18],[.32,0]].forEach((p,i)=>i?sh.lineTo(...p):sh.moveTo(...p));const e=new T.ExtrudeGeometry(sh,{depth:2.4,bevelEnabled:false});e.translate(0,0,-1.2);add('conc',e,vary('#a9a294'),g);box('plain',.21,.14,2.4,'#b4752a',mtx(0,.7,0,0,0,0,g))};
function bags(x,z,ry,n,rows=4,curve=0){for(let r=0;r<rows;r++)for(let i=0;i<n-(r%2?1:0);i++){const t=(i-(n-(r%2?1:0)-1)/2)*.52,a=t*curve,g=mtx(x,0,z,ry);const px=curve?Math.sin(a)/curve:t,pz=curve?(1-Math.cos(a))/curve:0;const c=new T.CapsuleGeometry(.15,.28,3,8);c.rotateZ(PI/2);c.scale(1,.72,1.15);add(THERM?'conc':'cloth',c,vary('#a08f66',.12),mtx(px+rr(-.03,.03),.12+r*.2,pz+rr(-.03,.03),-a+rr(-.08,.08),0,0,g))}}
const lamps=[];function lamp(x,z,ry,on){const g=mtx(x,.15,z,ry);cyl('metal',.07,.11,6.4,'#3d4240',mtx(0,3.2,0,0,0,0,g),8);box('metal',2.1,.09,.09,'#3d4240',mtx(1,6.35,0,0,0,.08,g));box('metal',.7,.13,.3,'#3d4240',mtx(2.1,6.4,0,0,0,0,g));box(on?'lit':'plain',.5,.05,.22,on?'#ffd9a0':'#777',mtx(2.1,6.31,0,0,0,0,g));if(on)lamps.push(new T.Vector3(2.1,6,0).applyMatrix4(g))}
function traffic(x,z,ry){const g=mtx(x,.15,z,ry);cyl('metal',.09,.13,5.8,'#4b4a3c',mtx(0,2.9,0,0,0,0,g),8);box('metal',5.2,.11,.11,'#4b4a3c',mtx(2.5,5.6,0,0,0,.03,g));for(const a of[2.6,4.7]){box('plain',.34,1.05,.3,'#c08a1e',mtx(a,5.15,0,0,0,0,g));for(let i=0;i<3;i++)add(i==0&&night?'lit':'plain',new T.SphereGeometry(.11,8,6),i==0?(night?'#ff3a1e':'#4a1812'):i==1?'#4a3a10':'#10381e',mtx(a,5.48-i*.32,.15,0,0,0,g))}}
function tree(x,z,s=1,bare){const g=mtx(x,.15,z,R()*6);cyl('plain',.1*s,.2*s,2.6*s,'#4a3a2c',mtx(0,1.3*s,0,0,0,0,g),7);for(let i=0;i<(bare?9:5);i++){const a=i*1.26;limb('plain',.045*s,[0,(1.5+i*.12)*s,0],[Math.cos(a)*1.2*s,(2.6+R()*1.2)*s,Math.sin(a)*1.2*s],'#4a3a2c',g)}if(!bare)for(let i=0;i<150;i++){const a=R()*6.28,b=Math.acos(rr(-.6,1)),r=rr(1,1.8)*s;const e=new T.IcosahedronGeometry(rr(.22,.42)*s,0);add(THERM?'plain':'cloth',e,THERM?'#222':vary(pick(['#6b6a34','#7d6a2e','#565c30','#8a5a28']),.12),mtx(Math.sin(b)*Math.cos(a)*r,3.4*s+Math.cos(b)*r*.8,Math.sin(b)*Math.sin(a)*r,R()*6,R()*6,0,g))}}
function wire(x0,z0,x1,z1){const L=Math.hypot(x1-x0,z1-z0),n=L*3|0,pts=[];for(let i=0;i<=n*10;i++){const t=i/10/n,a=i/10*6.28;pts.push(new T.Vector3(x0+(x1-x0)*t+Math.cos(a)*.1,.42+Math.sin(a)*.38,z0+(z1-z0)*t+Math.cos(a)*.38))}add('metal',new T.TubeGeometry(new T.CatmullRomCurve3(pts),n*10,.016,3),'#9a9c9c')}
function litter(n,x,z,r){for(let i=0;i<n;i++){const px=x+rr(-r,r),pz=z+rr(-r,r);const y=Math.abs(px)>5.6&&Math.abs(pz)>5.6?.17:.03;const k=R();if(k<.6)box('plain',rr(.12,.4),.015,rr(.1,.3),pick(['#c9c2b0','#a89f8c','#8a7455','#6d6a62']),mtx(px,y,pz,R()*6));else if(k<.8)cap('plain',.22,.2,pick(['#17181a','#22262a']),mtx(px,y+.15,pz,R()*6,0,1.3));else box('plain',.45,.35,.4,vary('#97794f'),mtx(px,y+.17,pz,R()*6))}}
function crate(x,z,ry,w=1.1,h=.7,c='#5d5c3c',y=0){const g=mtx(x,y,z,ry);box('plain',w,h,.7,c,mtx(0,h/2,0,0,0,0,g));box('plain',w+.06,.08,.76,'#46452e',mtx(0,h*.8,0,0,0,0,g));box('plain',.4,.12,.72,'#d8cfa0',mtx(0,h*.4,0,0,0,0,g))}
// ---------- decals
const blob=(()=>{const c=document.createElement('canvas');c.width=c.height=256;const x=c.getContext('2d'),d=x.createImageData(256,256);for(let j=0;j<256;j++)for(let i=0;i<256;i++){const u=i/128-1,v=j/128-1,r=Math.hypot(u,v)+.7*(nz(i/256,j/256,5)-.5);d.data[(j*256+i)*4+3]=255*Math.max(0,Math.min(1,(.8-r)*3));d.data[(j*256+i)*4]=d.data[(j*256+i)*4+1]=d.data[(j*256+i)*4+2]=255}x.putImageData(d,0,0);return new T.CanvasTexture(c)})();
let dy=.012;function decal(x,z,sx,sz,col,op,y=0){const m=new T.Mesh(new T.PlaneGeometry(sx,sz),new T.MeshStandardMaterial({map:null,alphaMap:null,color:THERM?'#444':col,transparent:true,opacity:op,roughness:.6,depthWrite:false}));m.material.map=blob;m.rotation.set(-PI/2,0,R()*6);m.position.set(x,y+(dy+=.0006),z);m.receiveShadow=true;scene.add(m)}
// ---------- puffs
const puffs=[0,1,2,3].map(k=>{const c=document.createElement('canvas');c.width=c.height=256;const x=c.getContext('2d'),d=x.createImageData(256,256);for(let j=0;j<256;j++)for(let i=0;i<256;i++){const u=i/128-1,v=j/128-1,n=nz(i/256*.99+k*.37,j/256+k*.21,5,6),n2=nz(i/256+k*.3+.02,j/256+.04+k*.2,5,6),r=Math.hypot(u,v);let a=Math.max(0,Math.min(1,(1.0-r-(1-n)*.55)*2.6));const L=Math.max(.15,Math.min(1,.62-v*.38+(n-n2)*3.2+(n-.5)*.7));const o=(j*256+i)*4;d.data[o]=d.data[o+1]=d.data[o+2]=255*L;d.data[o+3]=255*a}x.putImageData(d,0,0);const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;return t});
function puff(x,y,z,s,col,op=1,addv,mul=1){const c=new T.Color(col).multiplyScalar(mul);const m=new T.Sprite(new T.SpriteMaterial({map:pick(puffs),color:c,opacity:op,transparent:true,depthWrite:false,blending:addv?T.AdditiveBlending:T.NormalBlending,rotation:addv?R()*6:rr(-.6,.6)}));m.position.set(x,y,z);m.scale.set(s,s,1);scene.add(m);return m}
function smokeCol(x,z,h,r0,r1,col,op,n,wind=[.35,-.1],y0=0){for(let i=0;i<n;i++){const t=i/n,k=r0+(r1-r0)*t;puff(x+wind[0]*h*t*t+rr(-k,k)*.45,y0+h*t,z+wind[1]*h*t*t+rr(-k,k)*.45,k*rr(1.5,2.3),vary(col,.1),op*(1-t*.55))}}
function fire(x,y,z,s,n=14){for(let i=0;i<n;i++){const t=R();puff(x+rr(-s,s)*.5*(1-t*.6),y+t*s*1.7,z+rr(-s,s)*.5*(1-t*.6),s*rr(.5,1)*(1.1-t*.6),t<.35?'#ffc65a':t<.7?'#ff7a1c':'#c8330a',.75,true,1.5)}}
function streak(a,b,col,r,mul=3){const D=b.clone().sub(a),l=D.length();const m=new T.Mesh(new T.CylinderGeometry(r,r*.3,l,5),new T.MeshBasicMaterial({color:new T.Color(col).multiplyScalar(mul),transparent:true,opacity:.9}));m.position.copy(a).add(b).multiplyScalar(.5);m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),D.normalize());scene.add(m)}
function boom(x,z,s,age){ // age 0 fresh .. 1 old
 const V=new T.Vector3();
 for(let i=0;i<46;i++){const a=R()*6.28,r=s*rr(.4,1.5);puff(x+Math.cos(a)*r,rr(.2,1)*s*.25,z+Math.sin(a)*r,s*rr(.6,1.1),pick(['#8a7a66','#a08c72','#6e6256']),.55)}
 for(let i=0;i<70;i++){const t=R(),a=R()*6.28,rad=s*(.35+.5*Math.sin(t*2.6))*Math.sqrt(R());puff(x+Math.cos(a)*rad,s*(.2+t*(1.3+age*1.7)),z+Math.sin(a)*rad,s*rr(.55,1.05),pick(['#1c1815','#2c2520','#3d342d','#4a3f36']),.85)}
 const nf=70*(1-age*.62)|0;for(let i=0;i<nf;i++){const t=Math.pow(R(),1.2),a=R()*6.28,rad=s*(.62-t*.2)*Math.sqrt(R());const heat=(1-t)*(1-age*.7);puff(x+Math.cos(a)*rad+.6,s*(.12+t*(1.15+age*1.2)),z+Math.sin(a)*rad+.6,s*rr(.35,.75),heat>.6?'#ffd27a':heat>.3?'#ff9a38':'#f0701c',.75,heat>.12,heat>.6?1.7:1.2)}
 for(let i=0;i<34;i++){const a=R()*6.28,e=rr(.35,1.4),l=s*rr(1,2.6);V.set(Math.cos(a)*Math.cos(e),Math.sin(e),Math.sin(a)*Math.cos(e));const p=V.clone().multiplyScalar(l).add(new T.Vector3(x,.5,z));if(age<.6&&i<20)streak(p.clone().addScaledVector(V,-s*.35),p,'#ffa040',.05,2.2);const k=rr(.12,.5);box('conc',k,k*.6,k*.8,pick(['#3a332d','#6b5f52','#7a4a38']),mtx(p.x,p.y,p.z,R()*6,R()*6,R()*6))}
 const L=new T.PointLight('#ff8a3a',(1-age*.75)*s*s*34,s*5.5,1.6);L.position.set(x+1.5,s*.9,z+1.5);scene.add(L);decal(x,z,s*3.4,s*3.4,'#14110e',.85)}
// ================= WORLD
const P=48,N=THERM?3:2;
box('asph',P*7,.1,P*7,THERM?'#888':'#5a5a5c',mtx(0,-.05,0),1/14);
function paintLines(cx,cz){for(let i=-20;i<=20;i++){const t=i*2.4;if(Math.abs(t)<8.2)continue;for(const[a,b,ry]of[[cx+t,cz,0],[cx,cz+t,PI/2]])for(const e of[-.13,.13])box('paint',2.4,.02,.1,'#c09a38',mtx(a+(ry?e:0),.005,b+(ry?0:e),ry))}
 for(const s of[-1,1])for(let i=0;i<9;i++){const t=-4.6+i*1.15;box('paint',2.4,.02,.55,'#c9c6ba',mtx(cx+s*7.4,.006,cz+t));box('paint',.55,.02,2.4,'#c9c6ba',mtx(cx+t,.006,cz+s*7.4))}}
for(let i=-N;i<N;i++)for(let j=-N;j<N;j++){box('pave',P-11,.16,P-11,THERM?'#999':'#8d877c',mtx(P*(i+.5),.08,P*(j+.5)),.25);box('conc',P-10.7,.14,P-10.7,'#a39c8e',mtx(P*(i+.5),.07,P*(j+.5)))}
for(let i=-N+1;i<N;i++)for(let j=-N+1;j<N;j++)paintLines(i*P,j*P);
const E=9; // building line
function blockGeneric(bx,bz){const x0=bx*P-P/2,z0=bz*P-P/2,a=x0+E+.2,b=x0+P-E-.2;let x=a;while(x<b-5){let w=Math.min(rr(8,13),b-x);if(b-x-w<5)w=b-x;const d=rr(11,13);building(x+w/2,z0+E+d/2,w,d,1+(R()*3.6|0)+1,{shop:[1]});const d2=rr(11,13);building(x+w/2,z0+P-E-d2/2,w,d2,1+(R()*3.2|0)+1,{shop:[0]});x+=w+(R()<.25?1.4:0)}}
// central four blocks
const ctr={ // NW (far): -,-
 nw(){building(-15.2,-15.2,12.4,12.4,4,{col:'#8d4b36',shop:[0,2],trim:'#d2c5a5'});
  if(RUIN)ruin(-28,-15.5,12,12,3,'#94826a');else building(-28,-15,12.5,12,3,{col:'#94866e',shop:[0],mat:'conc'});
  building(-15,-28.3,12,13,3,{col:'#6b5144',shop:[2]});building(-31,-31,16,14,2);building(-39.5,-15,9,12,2,{shop:[0]})},
 ne(){if(RUIN)ruin(15.3,-15.3,12.6,12.6,3,'#8f5a45');else building(15.3,-15.3,12.6,12.6,3,{col:'#a58d70',shop:[0,3],trim:'#5d4a3a'});
  building(28.2,-15.2,12,12,2,{col:'#7c4634',shop:[0]});building(15,-28.5,12,13,4,{shop:[3]});building(32,-32,18,14,3)},
 sw(){building(-15.3,15.3,12.6,12.6,2,{col:'#7a8078',shop:[1,2],mat:'conc',trim:'#c9c2ae'});
  if(RUIN)ruin(-15.3,28.5,12.6,12,2,'#7c4534');else building(-15.2,28.4,12.4,12.6,3,{col:'#864634',shop:[2],trim:'#b9ae96'});
  building(-29,16,12,13,3,{shop:[1]});building(-30,31,14,14,2)}};
ctr.nw();ctr.ne();ctr.sw();
for(let i=-N;i<N;i++)for(let j=-N;j<N;j++){const bx=i+.5+.5,bz=j+.5+.5;if(i>=-1&&i<1&&j>=-1&&j<1)continue;const X=P*(i+.5),Z=P*(j+.5);if(!THERM&&(i>0||j>0))continue;blockGeneric(X/P,Z/P)}
// near block: checkpoint lot
{box('asph',28,.06,28,'#4d4c4c',mtx(24,.17,24),1/14);for(let i=0;i<9;i++)box('paint',.12,.02,5,'#b9b6a8',mtx(12+i*2.9,.21,33));for(let i=0;i<6;i++)tree(rr(12,38),40,rr(.9,1.2),RUIN);tree(9,36,1.1,RUIN);tree(36,9,1.1,RUIN)}
for(const[x,z,r]of(FP?[]:S===4||S===3?[[-6.4,-6.4,-.8],[6.4,6.4,2.35]]:[[-6.4,-6.4,-.8]]))traffic(x,z,x<0?-PI/2*0:PI);
const lpos=[[-6.3,-16,0],[6.3,-24,PI],[-6.3,18,0],[16,-6.3,-PI/2],[-20,6.3,PI/2],[27,6.3,PI/2],[6.3,20,PI],[-34,-6.3,-PI/2]];lpos.forEach(([x,z,r],i)=>lamp(x,z,r,night&&i!==1&&i!==5));
for(const[x,z]of[[-7.6,-22],[7.8,-12],[-24,-7.7],[24,-7.7],[-12,7.7]])tree(x,z,.85,RUIN||BOMB);
litter(150,0,0,24);
// ================= SCENES
const hemi=new T.HemisphereLight(),sun=new T.DirectionalLight();sun.castShadow=true;sun.shadow.mapSize.set(4096,4096);sun.shadow.bias=-.0004;sun.shadow.normalBias=.04;const sc=THERM?90:48;Object.assign(sun.shadow.camera,{left:-sc,right:sc,top:sc,bottom:-sc,near:1,far:260});scene.add(hemi,sun,sun.target);
let cam,tgt=new T.Vector3(),dist=70,el=.86,az=PI/4,fov=22,expo=1,bloom=[.35,.6,.9];
const face=(x,z,tx,tz)=>Math.atan2(-(tz-z),tx-x);
function shoot(x,z,tx,tz,o={}){const p=soldier(x,z,face(x,z,tx,tz),o);if(o.fire){puff(p.x,p.y,p.z,.55,'#ffd884',1,true,2);puff(p.x,p.y,p.z,1.1,'#ff8a30',.35,true,.8);const e=new T.Vector3(tx,1.1,tz);const d=e.clone().sub(p);streak(p.clone().addScaledVector(d,.18),p.clone().addScaledVector(d,rr(.5,.8)),'#ffb85a',.022,4);const l=new T.PointLight('#ffb560',9,8,1.6);l.position.copy(p);l.position.y+=.25;scene.add(l)}return p}
function horde(n,fn,tx,tz){const pts=[];let g=0;while(pts.length<n&&g++<n*40){const[x,z]=fn();if(pts.some(p=>(p[0]-x)**2+(p[1]-z)**2<.42))continue;pts.push([x,z]);zombie(x,z,face(x,z,tx,tz)+rr(-.45,.45))}return pts}
if(S===1){
 hemi.color.set('#5b7ba8');hemi.groundColor.set('#2a2622');hemi.intensity=.62;sun.color.set('#8fb0e6');sun.intensity=.95;sun.position.set(-38,60,30);scene.background=new T.Color('#05070c');
 lamps.forEach(p=>{const l=new T.SpotLight('#ffb668',330,17,1.05,.8,1.6);l.position.copy(p);l.target.position.set(p.x,0,p.z);scene.add(l,l.target)});
 // defensive line in intersection facing -x,-z
 bags(-1.2,2.2,-.05,11,4);bags(3.1,-1.6,PI/2+.05,9,4);jersey(-5.2,3.4,1.35);jersey(4.4,-5.6,.15);
 hmv(4.9,4.6,PI*.75);
 shoot(-3,3.1,-9,-9,{kneel:1,fire:1});shoot(-1,3.2,-4,-13,{fire:1});shoot(1.2,3,-6,-6,{});shoot(4.2,-.2,1,-14,{fire:1});shoot(4.3,-2.6,2,-15,{kneel:1,fire:1});soldier(2.6,4.6,PI*.72,{radio:1});
 soldier(8.9,7.8,PI*.6,{});crate(7.2,8.2,.3,1.1,.7,'#5d5c3c',.15);crate(7.3,8.2,.5,1.1,.6,'#66643f',.85);crate(8.5,9.6,1.2,1.1,.7,'#5d5c3c',.15);
 car(-6.8+2.4,-14,1.4,'#7c8a90');car(2.8,-17.5,-1.2,'#a8873a',{taxi:1});car(-15,2.6,.25,'#6b2b26');car(-19.5,-2.2,2.9,'#38506a');car(-9.8,-3.4,.9,'#8b8d88',{burnt:1});car(2.6,-26,1.6,'#7b7466');car(3.4,12,-1.45,'#e6e6e0',{police:1});
 fire(-9.9,.9,-3.4,1.5,22);smokeCol(-9.9,-3.4,9,.7,2.4,'#24201e',.55,26,[-.3,-.35],1.6);const f=new T.PointLight('#ff7a28',170,17,1.7);f.position.set(-9.2,2,-2.6);scene.add(f);
 horde(120,()=>{const t=Math.pow(R(),.75);return R()<.55?[rr(-4.8,4.6),-5-t*23]:[-6-t*19,rr(-4.6,4.6)]},0,2);
 horde(16,()=>[rr(-5,2),rr(-6,-1)],0,3);
 for(let i=0;i<22;i++)zombie(rr(-8,2.4),rr(-8,1),R()*6,{dead:1});for(let i=0;i<14;i++)decal(rr(-8,2),rr(-8,1),rr(.8,2),rr(.8,2),'#2a0b08',.8);
 // red target smoke down the street
 for(let i=0;i<34;i++){const t=i/34;puff(-1-t*2.2+rr(-.5,.5)*t,.3+t*6.5,-20-t*1.5+rr(-.5,.5)*t,.6+t*2.8,vary('#d23324',.12),.62*(1-t*.6),false,1.25)}const fl=new T.PointLight('#ff2a1a',150,16,1.7);fl.position.set(-1,1.2,-20);scene.add(fl);puff(-1,.4,-20,1.4,'#ff5a3a',1,true,2.5);
 for(const s of[-.7,.7]){const h=new T.SpotLight('#ffeac0',210,36,.34,.8,1.15);h.position.set(2.2+s*.7,2.5,1.9+s*-.7);h.target.position.set(-9+s*3,0,-9-s*3);scene.add(h,h.target)}
 for(let i=0;i<16;i++)puff(rr(-24,2),.7,rr(-26,2),rr(5,9),'#5a6a80',.1);
 {const k=new T.SpotLight('#a9c4ff',900,60,.32,.9,1.3);k.position.set(20,24,22);k.target.position.set(1,0,2);scene.add(k,k.target)}tgt.set(-1.9,0,-2.1);dist=62;expo=1.35;bloom=[.35,.6,.92]}
if(S===2){
 hemi.color.set('#a9b6cc');hemi.groundColor.set('#5a4a3a');hemi.intensity=1.7;sun.color.set('#ffd2a0');sun.intensity=3.3;sun.position.set(26,44,40);scene.background=new T.Color('#77706a');
 car(-4,-16,1.4,'#7c8a90',{burnt:1});car(3,-9,-1.2,'#a8873a',{taxi:1,roll:.5});car(-15,2.6,.25,'#6b2b26');car(-3.2,9,1.7,'#8b8d88');car(17,-3,2.9,'#38506a');car(3.2,-24,1.6,'#7b7466');
 bags(0,13.2,0,13,4);jersey(-4.9,12.9,1.5);jersey(4.9,13.6,1.6);hmv(3.6,18.4,PI*.55);
 soldier(-2.4,14.2,PI/2,{kneel:1});soldier(-.6,14.3,PI/2+.2,{kneel:1});soldier(1.4,14.4,PI*.55,{radio:1});soldier(-4,15,PI*.45,{kneel:1});soldier(9.6,14,PI*.7,{});soldier(10.8,15,PI*.6,{kneel:1});
 [[-.6,-35,4.6,0],[-.2,-23.5,4.8,.12],[.4,-12.5,4.6,.4],[-.3,-2.5,3.9,.8]].forEach(a=>boom(...a));
 horde(60,()=>[rr(-5,5),rr(1,10.5)],0,14);horde(40,()=>[rr(-22,-7),rr(-4.6,4.6)],0,12);horde(20,()=>[rr(8,20),rr(-4.6,4.6)],0,12);for(let i=0;i<24;i++)zombie(rr(-6,6),rr(-2,6),R()*6,{dead:1});
 chunks(0,-4,7,14,150,.2,['#6b5f52','#7a4a38','#8a8175'],.7);
 // jet
 const j=mtx(1.5,18.5,-9,PI/2-.04,0,.02).multiply(mtx(0,0,0,0,-.2,0)),c='#aab2b6',d='#8f989d';
 {const L=new T.LatheGeometry([[0,-6],[.5,-5.8],[.8,-3],[.85,1],[.7,3.4],[.35,5.4],[0,6.3]].map(p=>new T.Vector2(...p)),14);L.rotateZ(-PI/2);add('metal',L,c,j);add('glass',new T.SphereGeometry(.62,12,8).scale(1.9,.8,.75),'#1a2328',mtx(3.1,.55,0,0,0,0,j));
 const wing=(pts,y,t=.16)=>{for(const s of[-1,1]){const sh=new T.Shape();pts.forEach((p,i)=>i?sh.lineTo(p[0],p[1]*s):sh.moveTo(p[0],p[1]*s));const e=new T.ExtrudeGeometry(sh,{depth:t,bevelEnabled:false});e.rotateX(PI/2);add('metal',e,d,mtx(0,y,0,0,0,0,j))}};wing([[1.8,.6],[-1.2,6.4],[-2.6,6.4],[-2.4,.6]],.1);wing([[-4,.4],[-5.4,2.7],[-6.2,2.7],[-5.9,.4]],.15);
 for(const s of[-1,1]){const sh=new T.Shape();[[-3.4,0],[-5.3,2.5],[-6.2,2.5],[-5.8,0]].forEach((p,i)=>i?sh.lineTo(...p):sh.moveTo(...p));const e=new T.ExtrudeGeometry(sh,{depth:.12,bevelEnabled:false});add('metal',e,d,mtx(0,.5,s*.75,0,s*.25,0,j));cyl('metal',.5,.58,4.4,'#50575d',mtx(-3.5,.0,s*.62,0,0,PI/2,j),12);const p=new T.Vector3(-6,0,s*.62).applyMatrix4(j);puff(p.x,p.y,p.z,1.5,'#ffb060',.9,true,2);for(const k of[2.2,3.7])cap('metal',.2,1.6,'#3c4238',mtx(-.6,-.45,s*k,0,0,PI/2,j))}}
 tgt.set(-3.4,2,-5.4);dist=112;el=.8;az=PI/4-.1;expo=1.12;bloom=[.35,.7,1]}
if(S===3){
 hemi.color.set('#fff');hemi.groundColor.set('#fff');hemi.intensity=1.1;sun.intensity=1.1;sun.position.set(40,60,-30);scene.background=new T.Color(0);
 car(-4,-16,1.4,'#7c8a90');car(3,-9,-1.2,'#a8873a');car(-15,2.6,.25,'#6b2b26');car(-19,-2.2,2.9,'#38506a');car(-9.8,-3.4,.9,'#8b8d88');car(17,3,2.9,'#38506a');car(30,-2.6,.1,'#38506a');car(3,30,1.6,'#38506a');car(-3,-40,1.5,'#777');car(-30,3,0,'#777');
 bags(14,13.5,0,12);bags(10.5,17,PI/2,10);hmv(17,18,PI*.7);hmv(24,15,PI*.95);
 [[12.5,15],[14.5,15],[16.5,14.7],[11.8,17.5],[11.9,19.5],[20,15.5],[18.5,21],[21.5,20]].forEach(([x,z])=>soldier(x,z,rr(1.8,3.2),{kneel:R()<.5}));
 horde(330,()=>{const k=R();return k<.45?[rr(-5,5),rr(-44,8)]:k<.8?[rr(-42,4),rr(-5,5)]:[rr(-3,12),rr(3,14)]},14,16);horde(50,()=>[rr(6,40),rr(-5,4)],14,16);
 // 105 hit: hot bloom
 for(const[x,z,s]of[[-3,-20,5],[-21,1,2],[-24,-1.5,2],[-18,.8,2]]){for(let i=0;i<40;i++){const a=R()*6.28,r=Math.sqrt(R())*s;puff(x+Math.cos(a)*r,rr(.2,1)*s*.6,z+Math.sin(a)*r,s*rr(.4,.9),'#ffffff',.55,true,1)}for(let i=0;i<26;i++){const a=R()*6.28,r=s*rr(1,1.9);puff(x+Math.cos(a)*r,s*.4,z+Math.sin(a)*r,s*rr(.5,.9),'#9a9a9a',.35)}for(let i=0;i<30;i++){const a=R()*6.28,r=s*rr(1.2,2.6);add('hot',new T.SphereGeometry(rr(.08,.22),5,4),'#fff',mtx(x+Math.cos(a)*r,rr(.2,2),z+Math.sin(a)*r))}}
 tgt.set(1,0,0);dist=158;el=1.02;az=PI/4+.62;fov=20;expo=1;bloom=[.35,.5,.8]}
if(S===4){
 hemi.color.set('#c6d2dc');hemi.groundColor.set('#8a7a68');hemi.intensity=1.8;sun.color.set('#ffdcae');sun.intensity=4.2;sun.position.set(48,34,26);scene.background=new T.Color('#b9b8b2');scene.fog=new T.Fog('#c3c1ba',78,150);
 for(const[x,z,s]of[[0,-3,9],[1,-15,10],[-1,-27,9],[-12,1,7]]){decal(x,z,s*1.3,s*1.3,'#1d1a17',.9);decal(x,z,s*.6,s*.6,'#0d0b0a',.95);for(let i=0;i<60;i++){const a=i/60*6.28+rr(-.1,.1),r=s*.3*rr(.85,1.2),k=rr(.25,.8);box('conc',k,k*.6,k,vary('#5c5750',.1),mtx(x+Math.cos(a)*r,rr(0,.3),z+Math.sin(a)*r,R()*6,rr(-.5,.5),rr(-.5,.5)))}}
 chunks(0,-8,9,20,260,.15,['#8f5a45','#9b9184','#7c756b'],.6);
 car(-4,-9,1.4,'#7c8a90',{burnt:1});car(3.6,-9,-.6,'#a8873a',{burnt:1,roll:1.4});car(-15,2.6,.25,'#6b2b26',{burnt:1});car(3.4,9,-1.45,'#e6e6e0',{police:1});
 hmv(-2.9,14,PI*.5);hmv(-2.9,21,PI*.5);
 soldier(1.6,5.2,PI*.6,{});soldier(-2,4,PI*.45,{});soldier(3.4,3,PI*.85,{kneel:1});soldier(-6.6,6.8,PI*.7,{});soldier(6.9,1.6,PI*.4,{});
 // survivors
 for(const[x,z]of[[8.6,8.6],[9.5,9.1],[8.9,10],[10.3,8.4]]){const g=mtx(x,.15,z,rr(2,4)),c=pick(['#a8452f','#3f6c8c','#c4a044','#6a7a52']);limb('cloth',.08,[0,.9,.1],[0,.1,.12],'#3a3f4a',g);limb('cloth',.08,[0,.9,-.1],[0,.1,-.12],'#3a3f4a',g);cap('cloth',.19,.35,c,mtx(0,1.2,0,0,0,0,g));add('skin',new T.SphereGeometry(.13,9,7),'#b58868',mtx(.03,1.62,0,0,0,0,g));add('cloth',new T.SphereGeometry(.142,9,6,0,6.3,0,1.4),pick(['#2a1d14','#6b4a2c','#888']),mtx(0,1.64,0,0,0,.2,g));for(const e of[-1,1])limb('cloth',.06,[0,1.4,e*.2],[.1,.9,e*.26],c,g)}
 for(let i=0;i<40;i++)zombie(rr(-14,10),rr(-26,4),R()*6,{dead:1});
 // tent + supplies
 {const g=mtx(17,.2,17,0),sh=new T.Shape();[[-3,0],[-3,1.9],[0,3.2],[3,1.9],[3,0]].forEach((p,i)=>i?sh.lineTo(...p):sh.moveTo(...p));const e=new T.ExtrudeGeometry(sh,{depth:7,bevelEnabled:false});e.translate(0,0,-3.5);add('cloth',e,'#77744f',g);for(const s of[-1,1]){box('plain',1.4,.02,.45,'#efeadc',mtx(s*1.5,2.6,0,0,0,-s*.41,g));box('plain',1.4,.03,1.4,'#efeadc',mtx(s*1.5,2.58,0,0,0,-s*.41,g));box('plain',1,.05,.3,'#b3261c',mtx(s*1.5,2.62,0,0,0,-s*.41,g));box('plain',.3,.05,1,'#b3261c',mtx(s*1.5,2.62,0,0,0,-s*.41,g))}}
 for(let i=0;i<5;i++)crate(11+i*.4,13+i*1.1,rr(-.2,.2),1.1,.7,'#5d5c3c',.2);
 smokeCol(14,-14,17,1.3,4.5,'#5a5450',.42,34,[-.35,-.2],2);smokeCol(-27,-14,15,1.3,4,'#6b6560',.4,26,[-.35,-.2],3);smokeCol(-4,-9,6,.5,1.6,'#4a4540',.4,14,[-.35,-.2],1.3);fire(14.5,2.2,-13,.9,9);fire(-4,1,-9,.6,7);
 for(let i=0;i<18;i++)puff(rr(-30,8),1,rr(-32,8),rr(8,14),'#e6dccb',.05);
 tgt.set(-.8,1,-1.2);dist=88;el=.8;az=PI/4-.03;expo=1.12;bloom=[.2,.6,1]}
if(FP){
 const c=document.createElement('canvas');c.width=8;c.height=512;const x=c.getContext('2d'),gr=x.createLinearGradient(0,0,0,512);[[0,'#1b2438'],[.3,'#3a3f58'],[.47,'#a4604a'],[.55,'#e08a4c'],[1,'#c0764a']].forEach(a=>gr.addColorStop(...a));x.fillStyle=gr;x.fillRect(0,0,8,512);const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;scene.background=t;scene.backgroundIntensity=.75;scene.fog=new T.FogExp2('#8a5642',.0155);
 hemi.color.set('#8fa0c8');hemi.groundColor.set('#4a3a32');hemi.intensity=1.5;sun.color.set('#ffab6a');sun.intensity=2.6;sun.position.set(-26,30,-50);
 const k=new T.DirectionalLight('#b8c6ee',1.1);k.position.set(12,14,30);scene.add(k);
 cam=new T.PerspectiveCamera(62,W/H,.05,400);cam.position.set(.8,1.78,8.7);cam.lookAt(-.9,2.0,-20);cam.updateMatrixWorld();
 lamps.forEach(p=>{const l=new T.PointLight('#ffb668',40,14,1.6);l.position.copy(p);scene.add(l)});
 for(const[a,b,ry,n]of[[-1.3,4.3,.02,13],[4.4,4.0,-.12,7]])bags(a,b,ry,n,5);
 shoot(-1.9,5.1,-2.6,-14,{fire:1});shoot(-3.7,5.0,-4.2,-12,{fire:1});shoot(-2.9,6.3,-3,-12,{radio:1});shoot(4.3,5.0,3,-14,{fire:1});
 car(-4.2,-6.5,1.15,'#7c3a30');car(3.7,-11,-1.35,'#a8873a',{taxi:1});car(-3.6,-19,1.7,'#5d6f7c',{burnt:1});car(3,-27,1.4,'#8b8d88');
 fire(-3.6,1,-19,1.8,24);smokeCol(-3.6,-19,13,.9,3.2,'#2a2422',.6,34,[.25,-.1],1.8);{const l=new T.PointLight('#ff7a28',90,18,1.7);l.position.set(-3,3.2,-17.5);scene.add(l)}
 [[.2,-1.2],[-1.6,-2.6],[1.9,-3.2],[-.4,-4.6],[-3.1,-1.6],[3.2,-1.4]].forEach(([a,b])=>zombie(a,b,face(a,b,.7,7)+rr(-.2,.2)));
 horde(95,()=>[rr(-5,5),-6-Math.pow(R(),.8)*30],.7,7);horde(10,()=>[rr(-9,-6.5),rr(-22,-7)],0,7);
 for(let i=0;i<9;i++)zombie(rr(-4,4),rr(-4,2.5),R()*6,{dead:1});for(let i=0;i<8;i++)decal(rr(-4,4),rr(-4,2.5),rr(.8,1.8),rr(.8,1.8),'#2a0b08',.8);
 boom(1,-44,6.5,.15);boom(-1,-58,7,.45);
 for(let i=0;i<9;i++){const e=new T.Vector3(rr(-4,4),0,rr(-46,-34)),d=new T.Vector3(-15,36,-14).normalize();streak(e.clone().addScaledVector(d,rr(3,30)),e.clone().addScaledVector(d,rr(0,3)),'#ff7a3a',.05,3)}
 // rifle, camera space
 const C=cam.matrixWorld.clone().multiply(mtx(.16,-.2,-.4,.05,.02,0)),q=(a,b,c,ry,rx,rz)=>mtx(a,b,c,ry,rx,rz,C),K='#4a4d4f',D='#343739',Tn='#8d7f5c';
 const B=(w,h,d,col,...p)=>box('metal',w,h,d,col,q(...p),1);const Cy=(r1,r2,h,col,x,y,z,s=14)=>cyl('metal',r1,r2,h,col,q(x,y,z,0,PI/2),s);
 B(.044,.06,.22,K,0,0,0);B(.04,.045,.2,D,0,-.045,.01);B(.05,.052,.3,Tn,0,.004,-.27);for(let i=0;i<13;i++)B(.022,.01,.012,D,0,.036,-.4+i*.036);for(const e of[-1,1])for(let i=0;i<7;i++)B(.054,.012,.026,D,0,.004,-.39+i*.042);
 Cy(.011,.011,.2,D,0,.006,-.5);Cy(.016,.016,.055,D,0,.006,-.61);B(.01,.05,.014,D,0,.045,-.41);
 for(let i=0;i<4;i++)B(.026,.05,.062,'#3a3c3d',0,-.09-i*.044,-.045-i*i*.0035,0,.1+i*.06);
 B(.034,.1,.045,D,0,-.105,.085,0,-.35);Cy(.018,.018,.16,D,0,-.005,.17);B(.04,.12,.13,Tn,0,-.03,.28);
 B(.036,.018,.075,D,0,.045,-.03);{const g=new T.TorusGeometry(.024,.0035,8,28);add('metal',g,D,q(0,.083,-.045));const g2=new T.TorusGeometry(.024,.0035,8,28);add('metal',g2,D,q(0,.083,.0));for(let i=0;i<14;i++){const a=i/14*6.28;B(.012,.003,.045,'#303233',Math.cos(a)*.0245,.083+Math.sin(a)*.0245,-.022,0,0,a+PI/2)}add('lit',new T.SphereGeometry(.0017,8,6),'#ff2a18',q(0,.083,-.045))}
 B(.03,.03,.07,D,.035,.004,-.36);Cy(.011,.013,.06,'#444',.04,.004,-.42);
 const G='#6a5f45',hand=(x,y,z,s)=>{const lb=(r,a,b,c)=>limb('cloth',r,a,b,c,C);if(s){lb(.03,[x,y,z],[x-.015,y+.005,z+.07],G);for(let i=0;i<4;i++){lb(.0105,[x-.025,y+.012,z-.03+i*.024],[x+.034,y+.01,z-.034+i*.024],G);lb(.0095,[x+.034,y+.01,z-.034+i*.024],[x+.036,y+.045,z-.034+i*.024],G)}lb(.012,[x-.03,y+.01,z+.04],[x-.034,y+.055,z-.005],G);lb(.036,[x-.02,y,z+.08],[x-.2,y-.16,z+.42],'#77724f')}
  else{lb(.03,[x,y,z],[x+.01,y-.02,z+.06],G);for(let i=0;i<3;i++){lb(.0105,[x+.02,y+.02-i*.023,z],[x+.016,y+.018-i*.023,z-.045],G);lb(.0095,[x+.016,y+.018-i*.023,z-.045],[x-.024,y+.018-i*.023,z-.04],G)}lb(.0095,[x+.026,y+.045,z],[x+.027,y+.043,z-.065],G);lb(.036,[x+.015,y-.03,z+.07],[x+.12,y-.17,z+.36],'#77724f')}};hand(0,-.048,-.27,1);hand(.0,-.095,.095,0);
 const mz=new T.Vector3(0,.006,-.68).applyMatrix4(C);puff(mz.x,mz.y,mz.z,.13,'#ffe0a0',1,true,2.2);puff(mz.x,mz.y,mz.z,.26,'#ff9a40',.6,true,1);{const kl=new T.PointLight('#dfe6ff',.5,1.6,1.5);kl.position.set(-.25,.35,.1).applyMatrix4(C);scene.add(kl);const l=new T.PointLight('#ffb560',1.6,7,1.7);l.position.copy(mz);l.position.y+=.08;scene.add(l)}
 const d=new T.Vector3(.2,1.35,-1.2).sub(mz);streak(mz.clone().addScaledVector(d,.35),mz.clone().addScaledVector(d,.85),'#ffc870',.008,4);
 for(let i=0;i<3;i++){const e=new T.CylinderGeometry(.0045,.0045,.03,8);add('metal',e,'#d8a640',q(.09+i*.05,.05+i*.022-i*i*.012,.0+i*.01,i,1+i,0))}
 M.asph.roughnessMap=null;M.asph.roughness=.7;for(const k of['metal','plain'])M[k].roughness=.55;bloom=[.3,.6,.95];expo=1.3}
flush();
if(!FP){cam=new T.PerspectiveCamera(fov,W/H,5,600);cam.position.set(tgt.x+dist*Math.cos(el)*Math.cos(az),tgt.y+dist*Math.sin(el),tgt.z+dist*Math.cos(el)*Math.sin(az));cam.lookAt(tgt)}
const r=new T.WebGLRenderer({antialias:false,preserveDrawingBuffer:true});r.setSize(W,H);r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;r.toneMapping=T.ACESFilmicToneMapping;r.toneMappingExposure=expo;document.body.appendChild(r.domElement);
const rt=new T.WebGLRenderTarget(W,H,{type:T.HalfFloatType,samples:4});const co=new EffectComposer(r,rt);co.addPass(new RenderPass(scene,cam));
if(!THERM&&!FP){const ao=new GTAOPass(scene,cam,W,H);ao.updateGtaoMaterial({radius:1.1,distanceExponent:1,thickness:1,scale:1.25,samples:12});const ov=ao.overrideVisibility.bind(ao);ao.overrideVisibility=function(){ov();scene.traverse(o=>{if(o.isSprite||o.material?.transparent){if(!this._visibilityCache.has(o))this._visibilityCache.set(o,o.visible);o.visible=false}})};co.addPass(ao)}
co.addPass(new UnrealBloomPass(new T.Vector2(W,H),...bloom));co.addPass(new OutputPass());
co.render();window.done=true;
