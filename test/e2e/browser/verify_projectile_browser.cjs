"use strict";
// Real WebGL effects with controlled authoritative cue fixtures; no game server or live data.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),output=path.join(root,".data/projectiles-realistes");
(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1100,height:760}}),errors=[],requests=[];
  page.on("pageerror",error=>errors.push(error.message));
  await page.route("**/*",route=>{requests.push(route.request().url());return route.abort();});
  await page.setContent('<style>body{margin:0;background:#14212b;color:#f4edcf;font:18px system-ui}header{padding:12px 22px}#world-map{height:640px;position:relative}.rpg-scene3d{width:100%;height:100%;position:relative}.rpg-canvas3d{width:100%;height:100%;display:block}.scene3d-labels{position:absolute;inset:0;pointer-events:none}.scene3d-label{position:absolute;font-size:13px;background:#14212baa;padding:2px 5px;white-space:nowrap}.scene3d-help{position:absolute;bottom:8px;left:15px;font-size:12px}p{margin:8px 0;font-size:14px}</style><header><strong id="title">Projectiles et effets ciblés</strong><p>Rouge : position initiale de la cible. Vert : sa position affichée. Déplacement pendant le vol.</p></header><div id="world-map"></div>');
  for(const file of ["sprites.js","models_3d_data.js","models_3d.js","scene_3d.js"])await page.addScriptTag({content:fs.readFileSync(path.join(root,"jeuxRPG/multiplayer/web",file),"utf8")});
  const sprites=JSON.parse(fs.readFileSync(path.join(root,"projects/authored/content.json"),"utf8")).content.sprites;
  await page.evaluate(sprites=>{
   window.fieldCamera={x:4,y:4,span:12,follow:false};
   const me={id:"hero",name:"Archer",class_name:"Archer",hp:30,max_hp:30,attack_range:6};
   const adventure={encounter_number:1,players:[me],sprites,mobs:[{combat_id:"enemy",mob_id:"goblin",name:"Cible mobile",position:[6,3],next_move:0,stats:{hp:{current:30,max:30}}}],battle:{map:{id:"projectile-fixture",width:10,height:9,cover:[],paths:[],sites:[],exits:[],decorations:[]},visual_now:0,visual_events:[],players:{hero:{position:[1,3],route:[]}},summons:{},companions:{},corpses:[]}};
   if(!renderRpgScene3D(adventure,me))throw new Error("WebGL initialization failed");
   const scene=document.querySelector("canvas").scene3D;window.fxScene=scene;
   window.fxBegin=(weapon,type="DAMAGE",kind="strike")=>{
    window.fxTime=0;
    scene.items[0].look.weapon=weapon;scene.items[0].unit.casting=kind==="cast"?{}:null;
    const target=scene.items[1];target.position=[6,3];target.from=[6,3];
    const cue={id:1,at:0,actor:"hero",target:"enemy",source:[1,3],destination:[6,3],kind,type,name:"Tir",range:6,amount:5,duration:1};
    scene.effects=new RPGScene3D.CombatEffects();scene.effects.ingest({...adventure,battle:{...adventure.battle,visual_events:[cue]}},scene.items,0);
    const draw=scene.effects.draw.bind(scene.effects);
    scene.effects.draw=(mesh,_now,items)=>{
     const before=mesh.data.length;draw(mesh,fxTime,items);window.fxVertices=mesh.data.length-before;
     mesh.ring(6,3,.35,[1,.25,.2],.03);mesh.ring(...target.display,.35,[.30,.95,.6],.03);
    };
    document.getElementById("title").textContent=`${type} · ${weapon} · cible mobile`;
    return scene.effects.events[0].flight;
   };
   window.fxSample=(time,target)=>{
    fxTime=time;
    if(target){scene.items[1].position=[...target];scene.items[1].from=[...target];}
   };
   window.fxState=()=>({position:scene.effects.events[0]?.projectile?.position,impact:scene.effects.events[0]?.projectile?.impact,target:scene.items[1].display,vertices:fxVertices});
  },sprites);
  await page.waitForFunction(()=>fxScene.stats.frames>2);
  async function sample(time,target){await page.evaluate(args=>fxSample(...args),[time,target]);await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));return page.evaluate(()=>fxState());}
  const report={projectiles:[],supports:[],errors,networkRequests:requests};
  for(const weapon of ["arme_bow","arme_staff"]){
   const flight=await page.evaluate(weapon=>fxBegin(weapon),weapon);
   await sample(0,[6,3]);
   let moved;
   for(let i=1;i<=4;i++)moved=await sample(flight*i/5,[6,3+i*.4]);
   assert(moved.position[1]>3&&moved.position[1]<moved.target[1]);assert(moved.vertices>0);
   await page.screenshot({path:path.join(output,`${weapon}-vol.png`)});
   const arrived=await sample(flight+.01,[6,5]);assert.deepEqual(arrived.impact,[6,5]);
   await page.screenshot({path:path.join(output,`${weapon}-impact.png`)});
   const fixed=await sample(flight+.08,[7,6]);assert.deepEqual(fixed.impact,[6,5]);
   report.projectiles.push({weapon,flightSeconds:flight,followsDisplayedTarget:true,impactAnchored:true});
  }
  for(const type of ["HEAL","RESURRECT","BUFF","DEBUFF","INVOCATION"]){
   await page.evaluate(type=>fxBegin("arme_staff",type,"skill"),type);
   await sample(.1,[6,3]);const result=await sample(.3,[6,5]);assert(result.vertices>0);
   await page.screenshot({path:path.join(output,`${type.toLowerCase()}.png`)});report.supports.push(type);
  }
  await page.evaluate(()=>fxBegin("arme_staff","DAMAGE","cast"));await sample(.2,[6,5]);
  assert((await page.evaluate(()=>fxState())).vertices>0);
  await page.evaluate(()=>{fxScene.items[0].unit.casting=null;});await sample(.3,[6,5]);assert.equal((await page.evaluate(()=>fxState())).vertices,0);
  assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
  fs.writeFileSync(path.join(output,"verification.json"),JSON.stringify(report,null,2));
  console.log("WebGL réel : suivi des cibles, impacts fixes, cinq effets de soutien et interruption d’incantation vérifiés, aucun accès réseau.");
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
