"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),web=path.join(root,"jeuxRPG/multiplayer/web"),out=path.join(root,".data/skin-checks");
(async()=>{
 fs.mkdirSync(out,{recursive:true});const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];page.on("pageerror",e=>errors.push(e.message));
  await page.route("**/*",route=>{const u=new URL(route.request().url());if(u.origin!=="http://skin.test")return route.abort();if(u.pathname.startsWith("/api/"))return route.fulfill({contentType:"application/json",body:u.pathname==="/api/classes"?"[]":"{}"});const f=path.join(web,u.pathname==="/"?"index.html":path.basename(u.pathname));return fs.existsSync(f)?route.fulfill({path:f,contentType:f.endsWith(".js")?"text/javascript":f.endsWith(".css")?"text/css":"text/html"}):route.abort();});
  await page.goto("http://skin.test/");await page.waitForFunction(()=>typeof renderGame==="function"&&!!globalThis.RPGTutorialGuide);
  const fixture=JSON.parse(fs.readFileSync(process.argv[2]||".data/brume-quests-fixtures.json","utf8")).offers;
  await page.evaluate(a=>{
   refresh=async()=>{};scheduleRefresh=()=>{};session={id:"skin",me:a.players[0].id,state:"running",revision:1,tutorial:a,events:[]};token="test";gameMode="solo";busy=false;a.narrative.conversation=null;a.mobs=[];
   const p=a.battle.players[session.me].position;a.battle.corpses=[0,1].map(i=>({id:"skin-body-"+i,mob_id:"scarabee_des_pres",name:"Scarabée des prés avec un nom très long "+i,position:[p[0]+.5,p[1]+i*.5],loot:{peau:1},harvested:[]}));
   for(const id of ["characters","registration","lobby"])$(id).hidden=true;$("battle").hidden=false;$("tutorial-panel").hidden=false;RPGAudio.set("enabled",false);renderGame(a);RPGTutorialGuide.dismiss();harvestSelectedCorpse=()=>{window.skinHarvestCalled=true;};
  },fixture);
  const buttons=page.locator('#corpse-actions [data-harvest]');assert.equal(await buttons.count(),2);
  for(const b of await buttons.all()){assert.equal(await b.textContent(),"✂");assert((await b.getAttribute("aria-label")).includes("Dépecer"));}
  const boxes=await buttons.evaluateAll(nodes=>nodes.map(n=>{const r=n.getBoundingClientRect();return{x:r.x,y:r.y,w:r.width,h:r.height};}));
  assert(boxes[0].y+boxes[0].h<=boxes[1].y||boxes[1].y+boxes[1].h<=boxes[0].y||boxes[0].x+boxes[0].w<=boxes[1].x||boxes[1].x+boxes[1].w<=boxes[0].x,"Harvest icons must not overlap");
  assert(!await page.evaluate(()=>RPGKeybindings.hint().includes("dépecer")));await buttons.first().click();assert(await page.evaluate(()=>window.skinHarvestCalled));await page.screenshot({path:path.join(out,"harvest-icons.png")});
  const samples=await page.evaluate(()=>{
   let count=0;
   for(const [target,e] of Object.entries(RPGModelData.entities)){
    const look={target,id:e.body,weapon:e.weapon,color:e.color},model=RPGModels3D.resolve(look);if(model?.key!==e.model)throw Error("Skin fallback: "+target);
    for(const clip of Object.keys(model.clips).length?Object.keys(model.clips):["Idle"])for(const yaw of [0,Math.PI/2,Math.PI,Math.PI*1.5]){
     const mesh=new RPGScene3D.Mesh();RPGModels3D.draw(mesh,{look,position:[0,0],yaw,animation:{clip,time:clip==="Death"?1:.25}},0);
     if(!mesh.data.length||!mesh.data.every(Number.isFinite)||mesh.data.some((v,i)=>i%6<3&&Math.abs(v)>8))throw Error("Invalid skin geometry: "+target+" "+clip);count++;
    }
   }return{entities:Object.keys(RPGModelData.entities).length,samples:count};
  });
  const gallery=await browser.newPage({viewport:{width:1440,height:1000}});gallery.on("pageerror",e=>errors.push(e.message));await gallery.route("**/*",r=>r.abort());
  await gallery.setContent('<style>body{margin:0;background:#14282e;color:#f2e7c9;font:18px system-ui}header{height:44px;padding:10px;box-sizing:border-box}#world-map{height:956px;position:relative}.rpg-scene3d,.rpg-canvas3d{width:100%;height:100%;display:block}.scene3d-labels{position:absolute;inset:0;pointer-events:none}.scene3d-label{position:absolute;border:0;border-radius:4px;color:#f2e7c9;background:#18372dcc;padding:2px 5px;white-space:nowrap}.scene3d-help{display:none}</style><header id="caption"></header><div id="world-map"></div>');
  for(const f of ["sprites.js","models_3d_data.js","models_3d.js","scene_3d.js"])await gallery.addScriptTag({content:fs.readFileSync(path.join(web,f),"utf8")});
  const sprites=JSON.parse(fs.readFileSync(path.join(root,"projects/authored/content.json"),"utf8")).content.sprites,files=["harvest-icons.png"];
  for(const group of ["class","mob","npc"]){
   await gallery.evaluate(({sprites,group})=>{
    const targets=Object.keys(sprites.bindings).filter(k=>group==="npc"?/^(npc|ambient):/.test(k):k.startsWith(group+":")),cols=group==="class"?5:7,rows=Math.ceil(targets.length/cols),width=cols*3+2,height=rows*3+2;
    const players=targets.map((k,i)=>({id:k,name:k.slice(k.indexOf(":")+1),class_name:k,hp:30,max_hp:30,attack_range:1})),bindings={...sprites.bindings},equipment={...sprites.equipment},colors={...sprites.colors};
    for(const target of targets){bindings["class:"+target]=bindings[target];equipment["class:"+target]=equipment[target]||"";if(colors[target])colors["class:"+target]=colors[target];}
    window.fieldCamera={x:width/2,y:height/2,span:Math.max(width,height)+2,follow:false};
    const a={encounter_number:1,players,mobs:[],sprites:{...sprites,bindings,equipment,colors},battle:{visual_now:0,visual_events:[],players:Object.fromEntries(targets.map((k,i)=>[k,{position:[2+(i%cols)*3,2+Math.floor(i/cols)*3],route:[]}])),map:{id:"skins-"+group,width,height,cover:[],paths:[],water:[],bridges:[],sites:[],exits:[],decorations:[]},corpses:[],companions:{},summons:{}}};
    if(!renderRpgScene3D(a,players[0]))throw Error("WebGL unavailable");window.skinScene=document.querySelector("canvas").scene3D;window.skinClip="Idle";RPGModels3D.animate=a=>{a.animation={clip:skinClip,time:skinClip==="Death"?1:.25};};
   },{sprites,group});
   await gallery.waitForFunction(()=>skinScene.stats.frames>2);
   for(const clip of group==="class"?["Idle","Walk","Attack","Hit","Death"]:["Idle"])for(const [direction,yaw] of [["front",0],["back",Math.PI]]){
    await gallery.evaluate(({clip,yaw,group,direction})=>{skinClip=clip;for(const a of skinScene.items)a.yaw=a.targetYaw=yaw;document.getElementById("caption").textContent=`${group} · ${clip} · ${direction}`;},{clip,yaw,group,direction});await gallery.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));const file=`${group}-${clip}-${direction}.png`;await gallery.screenshot({path:path.join(out,file)});files.push(file);
   }
  }
  assert.deepEqual(errors,[]);fs.writeFileSync(path.join(out,"index.html"),'<!doctype html><meta charset="utf-8"><title>Vérification des skins</title><style>body{background:#14282e;color:#f2e7c9;font:18px system-ui}img{max-width:100%}</style>'+files.map(f=>`<h2>${f}</h2><img loading="lazy" src="${f}">`).join(""));fs.writeFileSync(path.join(out,"report.json"),JSON.stringify({passed:true,...samples,images:files.length,errors},null,2));console.log(JSON.stringify({passed:true,...samples,images:files.length,output:out}));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
