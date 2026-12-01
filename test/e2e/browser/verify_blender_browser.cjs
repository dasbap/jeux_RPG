"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),crypto=require("node:crypto");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),output=path.join(root,".data/blender-runtime");
(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:960}}),errors=[],requests=[];
  page.on("pageerror",e=>errors.push(e.message));await page.route("**/*",r=>{requests.push(r.request().url());return r.abort()});
  await page.setContent('<style>body{margin:0;background:#17282d;color:#fff1d0;font:18px system-ui}header{height:65px;padding:12px 28px;box-sizing:border-box}#world-map{height:895px;position:relative}.rpg-scene3d{width:100%;height:100%;position:relative}.rpg-canvas3d{width:100%;height:100%;display:block}.scene3d-labels{position:absolute;inset:0;pointer-events:none}.scene3d-label{position:absolute;font:14px system-ui;border:0;border-radius:5px;background:#18372dc9;color:#fff1d0;padding:3px 7px;white-space:nowrap}.scene3d-help{display:none}</style><header>Graphismes Blender intégrés au WebGL du jeu · <strong id="clip">Idle</strong></header><div id="world-map"></div>');
  for(const f of ["sprites.js","models_3d_data.js","models_3d.js","scene_3d.js"])await page.addScriptTag({content:fs.readFileSync(path.join(root,"jeuxRPG/multiplayer/web",f),"utf8")});
  const sprites=JSON.parse(fs.readFileSync(path.join(root,"projects/authored/content.json"),"utf8")).content.sprites;
  await page.evaluate(sprites=>{
   window.fieldCamera={x:7,y:5,span:16,follow:false};
   const keys=["Knight","Mage","Archer","Priest","Necromancien"].map(name=>"class:"+name);
   const players=keys.map((key,i)=>({id:"class"+i,name:key.slice(6),class_name:key.slice(6),hp:30,max_hp:30,attack_range:3})),me=players[0];
   const species=["corps_rat","corps_beetle","corps_wolf","gobelin_original"],mobs=species.map((body,i)=>{const key=Object.keys(sprites.bindings).find(k=>k.startsWith("mob:")&&sprites.bindings[k]===body);if(!key)throw Error("Missing species "+body);return{combat_id:"mob"+i,mob_id:key.slice(4),name:sprites.assets[body].name,position:[4+i*2,6],next_move:0,stats:{hp:{current:30,max:30}}}});
   mobs.push({combat_id:"firefly",mob_id:"luciole_cuirassee",name:"Luciole cuirassée",position:[12,6],next_move:0,stats:{hp:{current:30,max:30}}});
   const map={id:"blender-showcase",width:16,height:12,cover:[],paths:Array.from({length:16},(_,x)=>[x,4]),water:[],bridges:[],sites:[],exits:[],decorations:[]};
   map.water=Array.from({length:9},(_,z)=>[13,z+1]);map.bridges=[[13,4]];
   for(const x of [1,3,5,10,12,14])map.decorations.push({kind:"tree",position:[x,1]});
   for(const x of [1,14])map.decorations.push({kind:"rock",position:[x,6]},{kind:"flowers",position:[x,3]});
   for(let x=2;x<14;x+=2)map.decorations.push({kind:"flowers",position:[x,8]});
   const adventure={encounter_number:1,players,sprites,mobs,battle:{map,visual_now:0,visual_events:[],players:Object.fromEntries(players.map((p,i)=>[p.id,{position:[2.4+i*1.4,3],route:[]}])),summons:{},companions:{},corpses:[]}};
   if(!renderRpgScene3D(adventure,me))throw Error("WebGL unavailable");
   window.scene=document.querySelector("canvas").scene3D;
   window.skinActors=scene.items.filter(a=>a.look.target?.startsWith("class:"));
   window.sampleClip="Idle";window.sampleTime=.25;
   RPGModels3D.animate=(a,_now)=>{a.animation={clip:sampleClip,time:sampleTime};};
   window.showClip=(clip,time)=>{sampleClip=clip;sampleTime=time;document.getElementById("clip").textContent=clip;};
  },sprites);
  await page.waitForFunction(()=>scene.stats.frames>2);
  const stats=await page.evaluate(()=>({...scene.stats,looks:scene.items.map(a=>a.look),expectedAssets:Object.keys(RPGModelData.aliases).length}));assert.equal(stats.blenderAssets,stats.expectedAssets);assert.equal(stats.blenderModels,stats.looks.length);assert(stats.blenderModels>=9);
  const hashes={};for(const [clip,time] of [["Idle",.25],["Walk",.25],["Attack",.32],["Hit",.23],["Death",1]]){
   await page.evaluate(([clip,time])=>showClip(clip,time),[clip,time]);await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
   const screenshot=await page.screenshot({path:path.join(output,clip.toLowerCase()+".png")});hashes[clip]=crypto.createHash("sha256").update(screenshot).digest("hex");
  }
  assert.equal(new Set(Object.values(hashes)).size,5);
  await page.evaluate(()=>showClip("Walk",.25));
  const timing=await page.evaluate(()=>new Promise(resolve=>{const times=[];let last=performance.now();function step(now){times.push(now-last);last=now;if(times.length<90)requestAnimationFrame(step);else{const sorted=times.slice(10).sort((a,b)=>a-b);resolve({medianMs:sorted[Math.floor(sorted.length*.5)],p95Ms:sorted[Math.floor(sorted.length*.95)],vertices:scene.stats.vertices});}}requestAnimationFrame(step)}));
  await page.evaluate(()=>{const archer=scene.items.find(a=>a.look.target==="class:Archer");scene.items=[archer];scene.camera.span=5;scene.camera.x=archer.position[0];scene.camera.z=archer.position[1]-.25;showClip("Idle",.25);});
  for(const [name,yaw] of [["front",0],["side",Math.PI/2],["back",Math.PI],["diagonal",Math.PI/4]]){
   await page.evaluate(yaw=>{scene.items[0].yaw=yaw;scene.items[0].targetYaw=yaw;},yaw);await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
   await page.screenshot({path:path.join(output,"bow-"+name+".png")});
  }
  for(const weapon of ["arme_sword","arme_staff","arme_bow"]){
   await page.evaluate(weapon=>{scene.items[0].look.weapon=weapon;scene.items[0].yaw=scene.items[0].targetYaw=Math.PI/4;showClip("Attack",.3);},weapon);await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
   await page.screenshot({path:path.join(output,weapon+"-grip.png")});
  }
  for(const target of ["Knight","Archer","Priest","Necromancien","Mage"]){
   await page.evaluate(target=>{
    const actor=skinActors.find(a=>a.look.target==="class:"+target);
    scene.items=[actor];scene.camera.span=4;scene.camera.x=actor.position[0];scene.camera.z=actor.position[1]-.25;
    showClip("Idle",.25);
   },target);
   for(const [name,yaw] of [["front",0],["side",Math.PI/2],["back",Math.PI],["diagonal",Math.PI/4]]){
    await page.evaluate(yaw=>{scene.items[0].yaw=scene.items[0].targetYaw=yaw;},yaw);
    await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
    await page.screenshot({path:path.join(output,"skin-"+target.toLowerCase()+"-"+name+".png")});
   }
  }
  assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
  fs.writeFileSync(path.join(output,"verification.json"),JSON.stringify({passed:true,stats,timing,hashes,errors,networkRequests:requests},null,2));
  console.log(JSON.stringify({passed:true,assets:stats.blenderAssets,renderedModels:stats.blenderModels,clips:Object.keys(hashes),timing,networkRequests:requests.length}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
