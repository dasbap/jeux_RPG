"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm"),{test}=require("node:test");
function setup(){const c=vm.createContext({atob:s=>Buffer.from(s,"base64").toString("binary")});for(const f of ["models_3d_data.js","models_3d.js","sprites.js","scene_3d.js"])vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/"+f,"utf8"),c);return c;}

test("a goblin torch uses the animated free hand while the sword keeps its own grip",()=>{
 const c=setup(),sprites=JSON.parse(fs.readFileSync("projects/authored/content.json","utf8")).content.sprites,mob={combat_id:"goblin",mob_id:"garde_gobelin",position:[2,3],name:"Garde",stats:{hp:{current:20,max:20}}};
 const adventure={sprites,players:[],mobs:[mob],battle:{players:{},summons:{},companions:{},map:{sites:[]},light_sources:[{carrier:"goblin"}]}};
 const actor=c.RPGScene3D.actors(adventure,{id:"hero"})[0];assert.equal(actor.look.weapon,"arme_sword");
 for(const clip of ["Idle","Walk","Attack"]){actor.animation={clip,time:.2};const p=c.RPGModels3D.torchPosition(actor);assert(p.every(Number.isFinite));assert(p[0]>actor.position[0],"The left-hand torch must stay opposite the right-hand sword");}
 adventure.battle.light_sources=[];assert.equal(c.RPGScene3D.actors(adventure,{id:"hero"})[0].look.weapon,"arme_sword_shield");
});
test("helmets and hoods cover the scalp and nape rather than exposing skin from behind",()=>{
 const c=setup();
 for(const [body,color] of [["chevalier_original",9],["garde_original",9],["corps_archer",3],["corps_pretre",3],["corps_necromancer",3],["corps_liche",3]]){
  const model=c.RPGModels3D.resolve({id:body,weapon:""}),v=model.vertices,indices=model.indices;
  const hex=c.RPGModelData.palettes[body][color],expected=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255);
  for(const x of [-.12,0,.12])for(const height of [1.18,1.32,1.46,1.59]){
   const y=height-.1612;let hit=null;
   for(let i=0;i<indices.length;i+=3){
    const ids=[indices[i],indices[i+1],indices[i+2]],p=ids.map(n=>Array.from(v.slice(n*9,n*9+3)));
    const [a,b,d]=p,den=(b[1]-d[1])*(a[0]-d[0])+(d[0]-b[0])*(a[1]-d[1]);
    if(Math.abs(den)<1e-9)continue;
    const u=((b[1]-d[1])*(x-d[0])+(d[0]-b[0])*(y-d[1]))/den;
    const w=((d[1]-a[1])*(x-d[0])+(a[0]-d[0])*(y-d[1]))/den,t=1-u-w;
    if(Math.min(u,w,t)<-1e-6)continue;
    const z=u*a[2]+w*b[2]+t*d[2];
    if(hit===null||z<hit.z)hit={z,color:Array.from(v.slice(ids[0]*9+6,ids[0]*9+9))};
   }
   assert(hit,body+" missing scalp geometry");
   assert(hit.color.every((n,i)=>Math.abs(n-expected[i])<.005),body+" uncovered head at "+[x,height]);
  }
 }
});
test("the playable catalogue resolves to the actual Blender assets and clips",()=>{
 const c=setup(),api=c.RPGModels3D,catalogue=JSON.parse(fs.readFileSync("projects/authored/content.json","utf8")).content.sprites;
 for(const [key,id] of Object.entries(catalogue.bindings)){
  const entity=c.RPGModelData.entities[key],weapon=catalogue.equipment[key]||"",color=catalogue.colors[key]||catalogue.assets[id].palette[3];
  assert(entity,key);assert.equal(entity.body,id,key+" body");assert.equal(entity.weapon,weapon,key+" weapon");assert.equal(entity.color,color,key+" tint");
  const found=api.resolve({id,weapon,color,target:key});assert.equal(found?.key,entity.model,key+" must not silently use a fallback");
  if(!id.startsWith("objet_"))for(const clip of ["Idle","Walk","Attack","Hit","Death"])assert(found.clips[clip],key+" "+clip);
 }
});
test("a necromancer skeleton summon resolves its own 2D sprite and animated 3D body",()=>{
 const c=setup(),sprites=JSON.parse(fs.readFileSync("projects/authored/content.json","utf8")).content.sprites;
 const me={id:"master",class_name:"Necromancien",name:"Invocateur",hp:15,max_hp:15};
 const summon={class_name:"Squelette",owner:me.id,name:"Squelette",position:[3,4],hp:15,max_hp:15};
 const companion={class_name:"Knight",owner:me.id,name:"Allié",position:[5,4],hp:30,max_hp:30};
 const adventure={sprites,players:[me],mobs:[],battle:{map:{sites:[]},players:{master:{position:[4,4]}},summons:{skeleton:summon},companions:{ally:companion},corpses:[]}};
 const actors=c.RPGScene3D.actors(adventure,me),actor=actors.find(a=>a.id==="skeleton");
 assert.equal(actor.look.id,"corps_skeleton");assert.equal(actor.look.target,"class:Squelette");assert.equal(actor.look.weapon,"arme_sword");
 const image=c.entitySprite(adventure,["mob:undefined","class:"+summon.class_name],(_tag,attrs)=>attrs,summon.position);
 assert.equal(image["data-sprite"],actor.look.id);assert.equal(image["data-weapon"],actor.look.weapon);
 assert.equal(actors.find(a=>a.id==="ally").look.id,"chevalier_original");
 const model=c.RPGModels3D.resolve(actor.look);assert(model);assert.notEqual(model.key,c.RPGModels3D.resolve({id:"chevalier_original",weapon:""}).key);
 for(const clip of ["Idle","Walk","Attack","Hit","Death"]){const mesh=new c.RPGScene3D.Mesh();assert(c.RPGModels3D.draw(mesh,{...actor,animation:{clip,time:.25}},0));assert(mesh.data.length>1000);assert(mesh.data.every(Number.isFinite));}
});
test("Blender animation deforms real geometry and honors world position, yaw and equipment",()=>{
 const c=setup(),api=c.RPGModels3D,look={id:"chevalier_original",weapon:"arme_sword_shield",target:"class:Knight",color:"#718ea1"};
 const draw=(clip,t,yaw=0,weapon=look.weapon)=>{const m=new c.RPGScene3D.Mesh();assert(api.draw(m,{look:{...look,weapon},position:[4,5],yaw,animation:{clip,time:t}},t));assert(m.data.every(Number.isFinite));return m.data;};
 const idle=draw("Idle",0),walk=draw("Walk",.25),attack=draw("Attack",.3),death=draw("Death",1);
 assert(idle.length>1000);assert.notDeepEqual(walk,idle);assert.notDeepEqual(attack,idle);assert.notDeepEqual(death,idle);
 const back=draw("Idle",0,Math.PI);for(let i=0;i<idle.length;i+=6){assert(Math.abs(back[i]-(8-idle[i]))<1e-5);assert(Math.abs(back[i+2]-(10-idle[i+2]))<1e-5);}
 assert.notDeepEqual(draw("Idle",0,0,"arme_bow"),idle);
 assert.notDeepEqual(draw("Attack",.1,0,"arme_staff"),draw("Attack",.35,0,"arme_staff"));
});
test("idle and walk loop, death stays down, and rebuilt actors keep animation state",()=>{
 const c=setup(),api=c.RPGModels3D,a={look:{id:"corps_archer",weapon:"arme_bow",target:"class:Archer"},position:[0,0],hp:30,unit:{}};
 api.animate(a,1);assert.equal(a.animation.clip,"Idle");a.moving=true;api.animate(a,2);assert.equal(a.animation.clip,"Walk");a.swing=.5;api.animate(a,2.1);assert.equal(a.animation.clip,"Attack");
 const rebuilt={...a};api.animate(rebuilt,2.2);assert(rebuilt.animation.time>a.animation.time);
 rebuilt.hp=0;api.animate(rebuilt,3);assert.equal(rebuilt.animation.clip,"Death");api.animate(rebuilt,20);
 const mesh=new c.RPGScene3D.Mesh();api.draw(mesh,rebuilt,20);assert(mesh.data.every(Number.isFinite));
 for(const clip of ["Idle","Walk"]){const model=api.resolve(a.look),duration=model.clips[clip].duration;const x=api.pose(model,clip,0),y=api.pose(model,clip,duration);assert.deepEqual(Array.from(x),Array.from(y));}
});

test("a corpse first seen dead starts in its final pose, including after visibility removes its actor",()=>{
 const c=setup(),api=c.RPGModels3D;
 for(const id of ["corps_rat","corps_beetle","corps_wolf","chevalier_original"]){
  const look={id,weapon:""},duration=api.resolve(look).clips.Death.duration;
  const before={id:"corpse",look,position:[2,3],hp:0,corpse:true};api.animate(before,2);
  assert.equal(before.animation.clip,"Death");assert(before.animation.time>=duration,id+" first sighting must already be lying down");
  const returned={id:before.id,look,position:[2,3],hp:0,corpse:true};api.animate(returned,20);
  assert(returned.animation.time>=duration,id+" must not replay death when its actor is reconstructed");
  const originalMesh=new c.RPGScene3D.Mesh(),returnedMesh=new c.RPGScene3D.Mesh();api.draw(originalMesh,before,2);api.draw(returnedMesh,returned,20);
  assert.deepEqual(returnedMesh.data,originalMesh.data,id+" corpse pose must remain unchanged");
 }
});

test("a witnessed death still animates and a revived entity can die again",()=>{
 const c=setup(),api=c.RPGModels3D,actor={look:{id:"corps_rat",weapon:""},position:[2,3],hp:12};
 api.animate(actor,1);actor.hp=0;api.animate(actor,2);assert.equal(actor.animation.clip,"Death");assert.equal(actor.animation.time,0);
 api.animate(actor,2.2);assert(actor.animation.time>0);api.animate(actor,10);assert(actor.animation.time>=api.resolve(actor.look).clips.Death.duration);
 actor.hp=12;api.animate(actor,11);assert.equal(actor.animation.clip,"Idle");actor.hp=0;api.animate(actor,12);assert.equal(actor.animation.clip,"Death");assert.equal(actor.animation.time,0);
});
test("retravailed scenery is rendered from the exported environment assets",()=>{
 const c=setup();for(const kind of ["tree","cypress","rock","flowers","house","tower","sign","bridge"]){const m=new c.RPGScene3D.Mesh();assert(c.RPGModels3D.scenery(m,kind,2,3,{scale:.8,yaw:.4}));assert(m.data.length>100);assert(m.data.every(Number.isFinite));}
});
test("a fallen creature and its loot corpse render once with its own Blender death clip",()=>{
 const c=setup(),sprites=JSON.parse(fs.readFileSync("projects/authored/content.json","utf8")).content.sprites;
 const binding=Object.keys(sprites.bindings).find(k=>k.startsWith("mob:")&&sprites.bindings[k]==="corps_rat");
 const mob={combat_id:"fallen",mob_id:binding.slice(4),name:"Rat",position:[2,3],stats:{hp:{current:0,max:12}}};
 const actors=c.RPGScene3D.actors({sprites,players:[],mobs:[mob],battle:{players:{},summons:{},companions:{},map:{sites:[]},corpses:[{id:"fallen",position:[2,3],name:"Rat"}]}},{id:"hero"});
 assert.equal(actors.length,1);assert.equal(actors[0].look.id,"corps_rat");assert(actors[0].corpse);
 c.RPGModels3D.animate(actors[0],1);assert.equal(actors[0].animation.clip,"Death");
 const mesh=new c.RPGScene3D.Mesh();assert(c.RPGModels3D.draw(mesh,actors[0],1));assert(mesh.data.every(Number.isFinite));
});
test("all replacement weapons mount their authored grip inside the animated palm",()=>{
 const c=setup(),api=c.RPGModels3D,body=api.resolve({id:"corps_archer",weapon:""});
 const socket=body.sockets["hand.R"].position,hand=body.joints.findIndex(([n])=>body.nodes[n].name==="hand.R"),palm=[socket[0],socket[1]-.1612,socket[2]];
 for(let axis=0;axis<3;axis++){const values=[];for(let i=0;i<body.bones.length;i++)if(body.bones[i]===hand)values.push(body.vertices[i*9+axis]);assert(palm[axis]>Math.min(...values)&&palm[axis]<Math.max(...values),"The grip must be inside the actual hand geometry");}
 for(const kind of ["bow","sword","dagger","staff","wand","skull_staff","spear","axe","hammer","pick"]){
  const weapon=api.resolve({id:"arme_"+kind,weapon:""}),mount=api.attachment(body,weapon);
  assert(mount,kind);assert.equal(body.nodes[body.joints[mount.bone][0]].name,"hand.R");
  const grip=Array.from(weapon.grip,(v,i)=>v+mount.offset[i]);assert.deepEqual(grip,Array.from(body.sockets["hand.R"].position));
  for(const clip of ["Idle","Walk","Attack","Hit","Death"]){
   const matrices=api.pose(body,clip,.3),k=mount.bone*16,p=[grip[0],grip[1]>.62?grip[1]-.1612:grip[1]*.74,grip[2]];
   const world=[0,1,2].map(i=>matrices[k+i]*p[0]+matrices[k+4+i]*p[1]+matrices[k+8+i]*p[2]+matrices[k+12+i]);
   assert(world.every(Number.isFinite),kind+" "+clip);
  }
 }
});
test("the bow remains upright during idle, walking and firing, including a replacement bow",()=>{
 const c=setup(),api=c.RPGModels3D,bow=api.resolve({id:"corps_archer",weapon:"arme_bow",target:"class:Archer"}),base=api.resolve({id:"corps_mage",weapon:""}),weapon=api.resolve({id:"arme_bow",weapon:""});
 const hand=bow.joints.findIndex(([n])=>bow.nodes[n].name==="hand.R");
 for(const clip of ["Idle","Walk","Attack","Hit"]){
  const matrix=api.pose(bow,clip,.3),k=hand*16;assert(Math.abs(matrix[k+4])<.01&&Math.abs(matrix[k+6])<.01&&matrix[k+5]>.99,clip);
  const mounted=api.attachment(base,weapon,api.pose(base,clip,.3),clip),m=mounted.matrices,o=mounted.bone*16;assert(Math.abs(m[o+4])<.01&&Math.abs(m[o+6])<.01&&m[o+5]>.99,"replacement "+clip);
 }
});
test("the shield rear grip reaches the left palm and its supports join the shield",()=>{
 const c=setup(),model=c.RPGModels3D.resolve({id:"chevalier_original",weapon:"arme_sword_shield",target:"class:Knight"}),hand=model.joints.findIndex(([n])=>model.nodes[n].name==="hand.L");
 const color=c.RPGModelData.palettes.arme_sword_shield[6],rgb=[1,3,5].map(i=>parseInt(color.slice(i,i+2),16)/255),points=[];
 for(let i=0;i<model.bones.length;i++)if(model.bones[i]===hand&&rgb.every((v,k)=>Math.abs(model.vertices[i*9+6+k]-v)<.006))points.push(Array.from(model.vertices.slice(i*9,i*9+3)));
 assert(points.length>12,"A rear handle must be actual shield geometry weighted to the left hand");
 const palm=model.sockets["hand.L"].position;assert(Math.min(...points.map(p=>p[2]))<=palm[2]&&Math.max(...points.map(p=>p[2]))>.15);
 assert(Math.min(...points.map(p=>p[1]))<palm[1]-.1612&&Math.max(...points.map(p=>p[1]))>palm[1]-.1612);
});
test("every armed entity has a forward-clearing shaft and usable animation clips",()=>{
 const c=setup(),api=c.RPGModels3D,catalogue=JSON.parse(fs.readFileSync("projects/authored/content.json","utf8")).content.sprites;
 let checked=0;
 for(const [target,weapon] of Object.entries(catalogue.equipment)){
  const id=catalogue.bindings[target];if(!weapon||!id)continue;
  const model=api.resolve({id,weapon,target,color:catalogue.colors[target]});
  assert.equal(model.key,c.RPGModelData.entities[target].model,target+" must use its equipped model");
  const hand=model.joints.findIndex(([n])=>model.nodes[n].name==="hand.R");assert(hand>=0,target+" hand");
  if(weapon!=="arme_bow"){
   let tip=null;const points=[];for(let i=0;i<model.bones.length;i++)if(model.bones[i]===hand){const p=Array.from(model.vertices.slice(i*9,i*9+3));points.push(p);if(!tip||p[1]>tip[1])tip=p;}
   const palm=model.sockets["hand.R"].position;
   assert(tip[2]>palm[2]+.12,target+" weapon must project in front of the forearm");
   assert(points.some(p=>p[1]>palm[1]-.1612+.18&&p[0]<palm[0]-.04&&p[2]>palm[2]+.1),target+" shaft must angle outwards, allowing asymmetric axe heads");
  }
  for(const clip of ["Idle","Walk","Attack","Hit","Death"])for(const fraction of [0,.25,.5,.75,1]){
   const mesh=new c.RPGScene3D.Mesh();assert(api.draw(mesh,{look:{id,weapon,target,color:catalogue.colors[target]},position:[0,0],animation:{clip,time:model.clips[clip].duration*fraction}},0));assert(mesh.data.every(Number.isFinite),target+" "+clip);
  }
  checked++;
 }
 assert(checked>=46,"All armed catalogue bindings must be checked");
});
test("dead creatures lie horizontally on the ground instead of rearing towards the sky",()=>{
 const c=setup(),api=c.RPGModels3D;
 for(const [id,maxHeight] of [["corps_beetle",.65],["corps_rat",.7],["corps_wolf",.85],["chevalier_original",1.0]]){
  const mesh=new c.RPGScene3D.Mesh();api.draw(mesh,{look:{id,weapon:""},position:[2,3],hp:0,animation:{clip:"Death",time:10}},10);
  const ys=mesh.data.filter((_,i)=>i%6===1),height=Math.max(...ys)-Math.min(...ys);
  assert(Math.abs(Math.min(...ys))<.005,id+" must rest on the ground");assert(height<maxHeight,id+" must be lying down, height="+height);
  const model=api.resolve({id,weapon:""}),root=model.joints.findIndex(([n])=>model.nodes[n].name==="root"),matrix=api.pose(model,"Death",10),k=root*16;
  if(id==="chevalier_original")assert(matrix[k+9]>.9,"The face must point up while the body lies on its back");
  else assert(matrix[k+5]<-.6,id+" must lie belly up");
 }
});
test("the armored firefly has its own silhouette instead of duplicating the meadow beetle",()=>{
 const c=setup(),api=c.RPGModels3D;
 const sprites=JSON.parse(fs.readFileSync("projects/authored/content.json","utf8")).content.sprites;
 const look=target=>({id:sprites.bindings[target],weapon:sprites.equipment[target]||"",target,color:sprites.colors[target]});
 const a=api.resolve(look("mob:scarabee_des_pres")),b=api.resolve(look("mob:luciole_cuirassee"));
 assert.notEqual(a.key,b.key,"The two enemies need visibly distinct Blender geometry");
 assert.equal(a.nodes.filter(n=>n.name.startsWith("leg")).length,6);assert.equal(b.nodes.filter(n=>n.name.startsWith("leg")).length,6);
});
test("a legacy saved rat corpse recovers its species from an unambiguous catalogue name",()=>{
 const c=setup(),sprites=JSON.parse(fs.readFileSync("projects/authored/content.json","utf8")).content.sprites;
 const adventure={sprites,players:[],mobs:[],world:{bestiary:[{id:"rat_des_champs",name:"Rat des champs"}]},battle:{players:{},summons:{},companions:{},map:{sites:[]},corpses:[{id:"field-mob-0",position:[2,3],name:"Rat des champs 1"}]}};
 const actors=c.RPGScene3D.actors(adventure,{id:"hero"});assert.equal(actors[0].look.id,"corps_rat");
 adventure.world.bestiary.push({id:"another_rat",name:"Rat des champs"});assert.equal(c.RPGScene3D.actors(adventure,{id:"hero"})[0].look.id,"objet_cargo","An ambiguous old name must not be assigned an arbitrary species");
});
