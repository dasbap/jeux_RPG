"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const {createHash}=require("node:crypto");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),out=path.join(root,".data/corpse-visibility");
(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1000,height:700}}),errors=[],requests=[];
  page.on("pageerror",error=>errors.push(error.message));await page.route("**/*",route=>{requests.push(route.request().url());return route.abort();});
  await page.setContent('<style>body{margin:0;background:#15282d}#world-map{height:700px}.rpg-scene3d{height:100%;position:relative}.rpg-canvas3d{width:100%;height:100%;display:block}.scene3d-labels{position:absolute;inset:0;pointer-events:none}.scene3d-label{position:absolute;background:#18372dcc;color:#fff1d0;border:0;border-radius:5px;padding:4px;white-space:nowrap}.scene3d-help{display:none}</style><div id="world-map"></div>');
  await page.evaluate(()=>{requestAnimationFrame=()=>0;});
  for(const file of ["sprites.js","models_3d_data.js","models_3d.js","scene_3d.js"])await page.addScriptTag({content:fs.readFileSync(path.join(root,"jeuxRPG/multiplayer/web",file),"utf8")});
  const sprites=JSON.parse(fs.readFileSync(path.join(root,"projects/authored/content.json"),"utf8")).content.sprites;
  const initial=await page.evaluate(sprites=>{
   window.fieldCamera={x:5,y:5,span:12,follow:false};
   window.me={id:"hero",name:"Chevalier",class_name:"Knight",hp:25,max_hp:25,attack_range:1.5};
   const cells=Array.from({length:144},(_,i)=>[i%12,Math.floor(i/12)]),binding=Object.keys(sprites.bindings).find(key=>key.startsWith("mob:")&&sprites.bindings[key]==="corps_rat");
   window.rat={combat_id:"fallen-rat",mob_id:binding.slice(4),name:"Rat",position:[6,5],stats:{hp:{current:12,max:12}}};
   window.corpse={id:rat.combat_id,mob_id:rat.mob_id,name:rat.name,position:rat.position};
   window.adventure={sprites,encounter_number:1,field_map:"corpse-audit",players:[me],mobs:[rat],battle:{map:{id:"corpse-audit",width:12,height:12,biome:"forest",sites:[],cover:[],water:[],bridges:[],exits:[],decorations:[]},players:{hero:{position:[4,5]}},summons:{},companions:{},corpses:[],explored:cells,visible_cells:cells,environment:{enabled:true,daylight:1},continuous_agents:true,visual_now:0,visual_events:[]}};
   if(!renderRpgScene3D(adventure,me))throw Error("WebGL unavailable");
   window.scene=document.querySelector("canvas").scene3D;window.clock=performance.now()+100;
   window.frame=step=>{clock+=step;scene.draw(clock);};
   window.bodyState=()=>{const a=scene.items.find(a=>a.id===corpse.id),mesh=new RPGScene3D.Mesh();RPGModels3D.draw(mesh,a,clock/1000);return {clip:a.animation.clip,time:a.animation.time,duration:RPGModels3D.resolve(a.look).clips.Death.duration,geometry:mesh.data};};
   frame(100);return scene.items.find(a=>a.id===corpse.id).animation.clip;
  },sprites);
  assert.equal(initial,"Idle");
  const dying=await page.evaluate(()=>{rat.stats.hp.current=0;adventure.battle.corpses=[corpse];scene.update(adventure,me);frame(100);return bodyState();});
  assert.equal(dying.clip,"Death");assert.equal(dying.time,0,"A witnessed death starts its fall normally");
  const geometryHash=state=>{assert(state.geometry.length>0&&state.geometry.every(Number.isFinite),"The corpse geometry must remain finite");return createHash("sha256").update(JSON.stringify(state.geometry)).digest("hex");};
  const settled=await page.evaluate(()=>{frame(2000);return bodyState();});assert(settled.time>=settled.duration);const restingHash=geometryHash(settled);
  await page.screenshot({path:path.join(out,"before-leaving-view.png")});
  const hidden=await page.evaluate(()=>{adventure.mobs=[];adventure.battle.corpses=[];adventure.battle.visible_cells=[[4,5]];scene.update(adventure,me);frame(100);return {cached:scene.previous.has(corpse.id),present:scene.items.some(a=>a.id===corpse.id),label:!!scene.labels.querySelector('[data-entity="fallen-rat"]')};});
  assert.deepEqual(hidden,{cached:false,present:false,label:false});
  const returned=await page.evaluate(()=>{adventure.battle.corpses=[corpse];adventure.battle.visible_cells=adventure.battle.explored;scene.update(adventure,me);frame(100);return bodyState();});
  assert.equal(returned.clip,"Death");assert(returned.time>=returned.duration-1e-9,"Re-entering sight must not replay the fall");assert.equal(geometryHash(returned),restingHash,"The same corpse keeps its resting pose");
  await page.screenshot({path:path.join(out,"after-returning-to-view.png")});
  const recreated=await page.evaluate(()=>{scene.dispose();if(!renderRpgScene3D(adventure,me))throw Error("WebGL unavailable");scene=document.querySelector("canvas").scene3D;frame(100);return bodyState();});
  assert(recreated.time>=recreated.duration-1e-9,"Reloading a scene with an existing body must keep it lying down");assert.equal(geometryHash(recreated),restingHash);
  assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
  console.log(JSON.stringify({passed:true,checks:["witnessed death still animates","hidden corpse actor is removed","reappearing corpse stays down","recreated scene keeps resting bodies"],output:out}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
