"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),output=path.resolve(root,process.argv[3]||".data/brume-coast-preview"),web=path.join(root,"jeuxRPG/multiplayer/web");
(async()=>{
 fs.mkdirSync(output,{recursive:true});const fixtures=JSON.parse(fs.readFileSync(process.argv[2]||".data/brume-coast-fixtures.json","utf8"));
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:960}}),errors=[];page.on("pageerror",e=>errors.push(e.message));await page.route("**/*",r=>r.abort());
  await page.setContent('<meta charset="utf-8"><style>body{margin:0;background:#14282e;color:#f2e7c9;font:18px system-ui}header{height:54px;padding:14px 24px;box-sizing:border-box}#world-map{height:906px;position:relative}.rpg-scene3d,.rpg-canvas3d{width:100%;height:100%;display:block}.scene3d-labels{position:absolute;inset:0;pointer-events:none}.scene3d-label{position:absolute;color:#f2e7c9;background:#173731cc;border:0;border-radius:5px;padding:3px 6px;white-space:nowrap}.scene3d-help{display:none}</style><header id="name"></header><div id="world-map"></div>');
  for(const file of ["sprites.js","models_3d_data.js","models_3d.js","scene_3d.js"])await page.addScriptTag({content:fs.readFileSync(path.join(web,file),"utf8")});
  const entries=[];
  for(const [key,adventure] of Object.entries(fixtures)){
   await page.evaluate(({key,a})=>{
    const map=a.battle.map,me=a.players[0],positions={brume:[31,15],brume_ocean:[76,16],brume_ile_phare:[27,20]};const center=positions[key]||[map.width/2,map.height/2];
    window.fieldCamera={follow:false,x:center[0],y:center[1],span:36};document.getElementById("name").textContent=`${map.name} · ${map.width} × ${map.height} · ${map.biome}`;
    if(!renderRpgScene3D(a,me))throw Error("WebGL unavailable");
   },{key,a:adventure});
   await page.waitForFunction(()=>document.querySelector("canvas").scene3D.stats.frames>2);await page.screenshot({path:path.join(output,key+".png")});
   const stats=await page.evaluate(()=>document.querySelector("canvas").scene3D.stats);assert(stats.vertices>0);entries.push({id:key,name:adventure.battle.map.name,vertices:stats.vertices});
  }
  assert.deepEqual(errors,[]);fs.writeFileSync(path.join(output,"report.json"),JSON.stringify(entries,null,2));fs.writeFileSync(path.join(output,"index.html"),'<!doctype html><html lang="fr"><meta charset="utf-8"><title>Chemin de Brume et littoral</title><style>body{background:#14282e;color:#f2e7c9;font:18px system-ui;margin:24px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:20px}img{width:100%}article{background:#263d42;padding:12px;border-radius:12px}</style><h1>Rosée → Brume : chemin, ravin et littoral</h1><main>'+entries.map(e=>`<article><h2>${e.name}</h2><a href="${e.id}.png"><img src="${e.id}.png" alt="${e.name}"></a></article>`).join("")+"</main></html>");
  console.log(JSON.stringify({passed:true,maps:entries.length,errors,output}));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
