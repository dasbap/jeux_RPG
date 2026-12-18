"use strict";
// Native WebGL adapter for the project's rigid, vertex-coloured Blender GLB pack.
(()=>{
 const data=globalThis.RPGModelData,decoded=new Map();
 if(!data||data.version!==1)throw Error("Pack Blender absent ou incompatible.");
 const identity=()=>[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
 function multiply(a,b){const out=new Array(16).fill(0);for(let c=0;c<4;c++)for(let r=0;r<4;r++)for(let k=0;k<4;k++)out[c*4+r]+=a[k*4+r]*b[c*4+k];return out;}
 function transform(t,q,s){const [x,y,z,w]=q,xx=x*x,yy=y*y,zz=z*z,xy=x*y,xz=x*z,yz=y*z,wx=w*x,wy=w*y,wz=w*z;return [(1-2*(yy+zz))*s[0],2*(xy+wz)*s[0],2*(xz-wy)*s[0],0,2*(xy-wz)*s[1],(1-2*(xx+zz))*s[1],2*(yz+wx)*s[1],0,2*(xz+wy)*s[2],2*(yz-wx)*s[2],(1-2*(xx+yy))*s[2],0,...t,1];}
 function quaternion(a,b,t){let dot=a.reduce((v,x,i)=>v+x*b[i],0),end=b;if(dot<0){dot=-dot;end=b.map(v=>-v);}let x=1-t,y=t;if(dot<.9995){const angle=Math.acos(Math.min(1,dot)),s=Math.sin(angle);x=Math.sin((1-t)*angle)/s;y=Math.sin(t*angle)/s;}const q=a.map((v,i)=>v*x+end[i]*y),len=Math.hypot(...q)||1;return q.map(v=>v/len);}
 function bytes(encoded){const raw=atob(encoded),out=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)out[i]=raw.charCodeAt(i);return out;}
 function get(key){
  if(!key)return null;if(decoded.has(key))return decoded.get(key);
  const source=data.models[key];if(!source)return null;
  const raw=bytes(source.vertices),view=new DataView(raw.buffer),count=raw.length/13,vertices=new Float32Array(count*9),bones=new Uint8Array(count);
  for(let i=0;i<count;i++){const o=i*13,p=i*9;for(let k=0;k<3;k++){vertices[p+k]=view.getInt16(o+k*2,true)/4096;vertices[p+3+k]=view.getInt8(o+6+k)/127;vertices[p+6+k]=view.getUint8(o+9+k)/255;}bones[i]=view.getUint8(o+12);}
  const indicesRaw=bytes(source.indices),indices=new Uint16Array(indicesRaw.buffer);
  const model={...source,key,vertices,bones,indices,cache:new Map()};decoded.set(key,model);return model;
 }
 function resolve(look){
  const e=data.entities[look.target];
  if(e&&e.body===look.id&&e.weapon===(look.weapon||"")&&(!look.color||look.color===e.color))return get(e.model);
  const choices=Object.values(data.entities),matches=e=>e.body===look.id&&e.weapon===(look.weapon||"");
  const matching=choices.find(e=>matches(e)&&(!look.color||look.color===e.color))||choices.find(matches);
  return get(matching?.model||data.aliases[look.id]);
 }
 function pose(model,clipName,time){
  const clip=model.clips[clipName]||model.clips.Idle;
  let t=clip?Math.max(0,time):0;
  if(clip&&clip.duration>0)t=["Idle","Walk"].includes(clipName)?t%clip.duration:Math.min(t,clip.duration);
  t=Math.round(t*24)/24;
  if(clip)t=Math.min(t,clip.duration);
  const key=clipName+":"+t;if(model.cache.has(key))return model.cache.get(key);
  const local=model.nodes.map(n=>({t:n.t,r:n.r,s:n.s}));
  for(const [node,prop,times,values,interpolation] of clip?.tracks||[]){let i=0;while(i<times.length-2&&times[i+1]<=t)i++;const end=Math.min(i+1,times.length-1),mix=interpolation==="STEP"?0:Math.max(0,Math.min(1,(t-times[i])/(times[end]-times[i]||1)));local[node][prop]=prop==="r"?quaternion(values[i],values[end],mix):values[i].map((v,k)=>v+(values[end][k]-v)*mix);}
  const globals=[];function world(i){if(globals[i])return globals[i];const n=local[i],m=transform(n.t,n.r,n.s),parent=model.nodes[i].parent;return globals[i]=parent<0?m:multiply(world(parent),m);}
  const out=new Float32Array(model.joints.length*16);for(let i=0;i<model.joints.length;i++){const [node,inverse]=model.joints[i];out.set(multiply(world(node),inverse),i*16);}
  model.cache.set(key,out);if(model.cache.size>96)model.cache.delete(model.cache.keys().next().value);return out;
 }
 function animate(actor,now){
  const previous=actor.animation,model=resolve(actor.look),dead=actor.hp!==undefined&&actor.hp<=0;
  let clip=actor.moving?"Walk":"Idle";
  if(previous?.clip==="Attack"&&now-previous.start<(model?.clips.Attack?.duration||.5))clip="Attack";
  if(previous?.clip==="Hit"&&now-previous.start<(model?.clips.Hit?.duration||.35))clip="Hit";
  if(actor.swing>0&&!previous?.swing)clip="Attack";
  if(previous&&actor.hp<previous.hp)clip="Hit";
  if(dead)clip="Death";
  // An actor already dead on arrival is a resting body, not a newly witnessed death.
  const initialTime=dead&&!(previous?.hp>0)?(model?.clips.Death?.duration||1):0;
  const start=previous?.clip===clip?previous.start:now-initialTime;
  actor.animation={clip,start,time:now-start,hp:actor.hp,swing:actor.swing>0};
 }
 function geometry(mesh,model,matrices,x,z,yaw=0,scale=1,y=0,tint=null,override=null,ground=false){
  const cos=Math.cos(yaw),sin=Math.sin(yaw),v=model.vertices,points=model.scratch||=new Float32Array(v.length/9*6),size=Array.isArray(scale)?scale:[scale,scale,scale];
  let minY=Infinity;
  for(let i=0;i<model.bones.length;i++){
   const o=i*9,b=override?.bone??model.bones[i],m=override?.matrices||matrices,k=b*16,p=i*6;
   const px=v[o]+(override?.offset?.[0]||0),rawY=v[o+1]+(override?.offset?.[1]||0),pz=v[o+2]+(override?.offset?.[2]||0),py=override?.compact?(rawY<=.62?rawY*.74:rawY-.1612):rawY;
   const ax=m[k]*px+m[k+4]*py+m[k+8]*pz+m[k+12],ay=m[k+1]*px+m[k+5]*py+m[k+9]*pz+m[k+13],az=m[k+2]*px+m[k+6]*py+m[k+10]*pz+m[k+14];
   points[p]=x+ax*size[0]*cos+az*size[2]*sin;points[p+1]=y+ay*size[1];points[p+2]=z-ax*size[0]*sin+az*size[2]*cos;
   minY=Math.min(minY,points[p+1]);
   const nx=m[k]*v[o+3]+m[k+4]*v[o+4]+m[k+8]*v[o+5],ny=m[k+1]*v[o+3]+m[k+5]*v[o+4]+m[k+9]*v[o+5],nz=m[k+2]*v[o+3]+m[k+6]*v[o+4]+m[k+10]*v[o+5];
   const normal=[nx/size[0],ny/size[1],nz/size[2]];
   const light=.76+.25*Math.max(0,(-.45*(normal[0]*cos+normal[2]*sin)+.8*normal[1]+.35*(-normal[0]*sin+normal[2]*cos))/(Math.hypot(...normal)||1));
   for(let c=0;c<3;c++)points[p+3+c]=v[o+6+c]*light;
   if(tint){for(const [from,to] of tint){if(from.every((value,c)=>Math.abs(v[o+6+c]-value)<.006)){for(let c=0;c<3;c++)points[p+3+c]=to[c]*light;break;}}}
  }
  const shift=ground&&Number.isFinite(minY)?-minY:0;
  for(const i of model.indices){const p=i*6;mesh.data.push(points[p],points[p+1]+shift,points[p+2],points[p+3],points[p+4],points[p+5]);}
  return shift;
 }
 const rgb=color=>[1,3,5].map(i=>parseInt(color.slice(i,i+2),16)/255);
 function attachment(body,weapon,matrices,clip="Idle"){
  const socket=body.sockets?.["hand.R"],bone=body.joints.findIndex(([n])=>body.nodes[n].name==="hand.R");
  if(!socket||!weapon.grip||bone<0)return null;
  const mount={bone,compact:body.compact,offset:socket.position.map((v,i)=>v-weapon.grip[i])};
  if(matrices&&weapon.keepUpright&&clip!=="Death"){
   const p=[...socket.position];if(body.compact)p[1]=p[1]<=.62?p[1]*.74:p[1]-.1612;
   const k=bone*16,moved=[0,1,2].map(i=>matrices[k+i]*p[0]+matrices[k+4+i]*p[1]+matrices[k+8+i]*p[2]+matrices[k+12+i]);
   mount.matrices=new Float32Array(matrices);const upright=identity();for(let i=0;i<3;i++)upright[12+i]=moved[i]-p[i];mount.matrices.set(upright,k);
  }
  return mount;
 }
 function draw(mesh,actor,now){
  const model=resolve(actor.look);if(!model)return false;
  const [x,z]=actor.display||actor.position,anim=actor.animation||{clip:actor.moving?"Walk":"Idle",time:now},matrices=pose(model,anim.clip,anim.time),base=data.aliases[actor.look.id]===model.key;
  let tint=null;
  if(actor.look.color&&model.bodyColors?.[0]&&actor.look.color.toLowerCase()!==model.bodyColors[0].toLowerCase()){const [baseColor,highlight]=model.bodyColors,color=rgb(actor.look.color);tint=[[rgb(baseColor),color]];if(highlight)tint.push([rgb(highlight),color.map(v=>v*.7+.3)]);}
  const floor=geometry(mesh,model,matrices,x,z,actor.yaw||0,1,0,tint,null,anim.clip==="Death");
  if(base&&actor.look.weapon){
   const weapon=get(data.aliases[actor.look.weapon]),mount=weapon&&attachment(model,weapon,matrices,anim.clip);
   if(mount)geometry(mesh,weapon,pose(weapon,"Idle",0),x,z,actor.yaw||0,1,floor,null,{matrices,...mount});
  }
  actor.blenderModel=model.key;return true;
 }
 function scenery(mesh,kind,x,z,{scale=1,yaw=0,y=0}={}){const model=get(data.aliases["env:"+kind]);if(!model)return false;geometry(mesh,model,pose(model,"Idle",0),x,z,yaw,scale,y);return true;}
 function torchPosition(actor){
  const model=resolve(actor.look),socket=model?.sockets?.["hand.L"],bone=model?.joints.findIndex(([n])=>model.nodes[n].name==="hand.L");
  if(!socket||bone<0)return null;
  const p=[...socket.position];if(model.compact)p[1]=p[1]<=.62?p[1]*.74:p[1]-.1612;
  const m=pose(model,actor.animation?.clip||"Idle",actor.animation?.time||0),k=bone*16,v=[0,1,2].map(i=>m[k+i]*p[0]+m[k+4+i]*p[1]+m[k+8+i]*p[2]+m[k+12+i]),[x,z]=actor.display||actor.position,c=Math.cos(actor.yaw||0),s=Math.sin(actor.yaw||0);
  return [x+v[0]*c+v[2]*s,v[1],z-v[0]*s+v[2]*c];
 }
 globalThis.RPGModels3D={resolve,pose,animate,attachment,torchPosition,draw,scenery,source:data.source_sha256,assetCount:Object.keys(data.aliases).length};
})();
