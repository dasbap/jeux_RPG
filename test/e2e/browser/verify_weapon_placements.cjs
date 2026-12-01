"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),output=path.join(root,".data/weapon-audit");
(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1800,height:1050}}),errors=[],requests=[],captures=[];
  page.on("pageerror",e=>errors.push(e.message));await page.route("**/*",r=>{requests.push(r.request().url());return r.abort();});
  await page.setContent('<style>body{margin:0;background:#17282d;color:#fff1d0;font:18px system-ui}header{height:45px;padding:8px 20px}#world-map{height:997px}.rpg-scene3d{width:100%;height:100%;position:relative}.rpg-canvas3d{width:100%;height:100%;display:block}.scene3d-labels{position:absolute;inset:0;pointer-events:none}.scene3d-label{position:absolute;font:13px system-ui;background:#18372dcc;color:#fff1d0;border-radius:4px;padding:3px 5px;white-space:nowrap}.scene3d-help{display:none}</style><header id="title">Raccords des armes</header><div id="world-map"></div>');
  for(const f of ["sprites.js","models_3d_data.js","models_3d.js","scene_3d.js"])await page.addScriptTag({content:fs.readFileSync(path.join(root,"jeuxRPG/multiplayer/web",f),"utf8")});
  const sprites=JSON.parse(fs.readFileSync(path.join(root,"projects/authored/content.json"),"utf8")).content.sprites;
  const entries=Object.entries(sprites.equipment).filter(([key,weapon])=>weapon&&sprites.bindings[key]);
  await page.evaluate(sprites=>{
   window.fieldCamera={x:7,y:3,span:17.5,follow:false};
   const me={id:"hero",class_name:"Knight",name:"Chevalier",hp:25,max_hp:25};
   const map={id:"weapon-audit",width:18,height:12,cover:[],blocked:[],paths:[],water:[],bridges:[],sites:[],exits:[],decorations:[]};
   if(!renderRpgScene3D({sprites,players:[me],mobs:[],battle:{map,players:{hero:{position:[7,4]}},summons:{},companions:{},corpses:[],visual_events:[]}},me))throw Error("WebGL unavailable");
   window.weaponScene=document.querySelector("canvas").scene3D;
   window.auditClip="Idle";window.auditTime=.25;
   RPGModels3D.animate=actor=>{actor.animation={clip:auditClip,time:auditTime};};
  },sprites);
  for(let offset=0;offset<entries.length;offset+=12){
   const group=entries.slice(offset,offset+12),batch=1+offset/12;
   await page.evaluate(({group,sprites})=>{
    weaponScene.items=group.map(([target,weapon],i)=>({id:target,name:target,look:{id:sprites.bindings[target],target,weapon,color:sprites.colors[target]||sprites.assets[sprites.bindings[target]].palette[3]},position:[1+(i%6)*2.4,1.6+Math.floor(i/6)*3.2],unit:{},hp:25,max_hp:25,yaw:0,targetYaw:0,phase:0}));
    for(const a of weaponScene.items)Object.assign(a,{from:[...a.position],sampleAt:0,interpolation:1});
   },{group,sprites});
   for(const [angle,yaw] of [["front",0],["side",Math.PI/2]])for(const clip of ["Idle","Walk","Attack","Hit","Death"]){
    await page.evaluate(({clip,yaw,batch})=>{auditClip=clip;auditTime=clip==="Death"?1:.3;for(const a of weaponScene.items)a.yaw=a.targetYaw=yaw;document.getElementById("title").textContent=`Armes · lot ${batch} · ${clip}`;},{clip,yaw,batch});
    await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
    const name=`batch-${batch}-${angle}-${clip.toLowerCase()}.png`;await page.screenshot({path:path.join(output,name)});captures.push(name);
   }
  }
  await page.evaluate(sprites=>{
   weaponScene.camera.x=7;weaponScene.camera.z=3.75;weaponScene.camera.span=4;
   const target="class:Knight";weaponScene.items=[{id:target,name:"Chevalier",look:{id:sprites.bindings[target],target,weapon:sprites.equipment[target]},position:[7,4],unit:{},hp:25,max_hp:25,yaw:0,targetYaw:0,phase:0}];
   for(const a of weaponScene.items)Object.assign(a,{from:[...a.position],sampleAt:0,interpolation:1});
  },sprites);
  for(const [angle,yaw] of [["front",0],["side",Math.PI/2],["diagonal",Math.PI/4]])for(const clip of ["Idle","Walk","Attack"]){
   await page.evaluate(({yaw,clip})=>{auditClip=clip;auditTime=.3;weaponScene.items[0].yaw=weaponScene.items[0].targetYaw=yaw;document.getElementById("title").textContent="Chevalier · "+clip;},{yaw,clip});
   await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
   const name=`knight-${angle}-${clip.toLowerCase()}.png`;await page.screenshot({path:path.join(output,name)});captures.push(name);
  }
  assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
  const report={passed:true,entities:entries.map(([target,weapon])=>({target,weapon,body:sprites.bindings[target]})),clips:["Idle","Walk","Attack","Hit","Death"],captures,errors};
  fs.writeFileSync(path.join(output,"report.json"),JSON.stringify(report,null,2));
  fs.writeFileSync(path.join(output,"index.html"),'<!doctype html><meta charset="utf-8"><title>Audit des armes</title><style>body{background:#17282d;color:#fff1d0;font:18px system-ui}img{width:100%;max-width:1800px}figure{margin:20px}</style><h1>Armes · toutes les entités équipées</h1>'+captures.map(name=>`<figure><figcaption>${name}</figcaption><img loading="lazy" src="${name}"></figure>`).join(""));
  console.log(JSON.stringify({passed:true,armedEntities:entries.length,captures:captures.length,errors,output}));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
