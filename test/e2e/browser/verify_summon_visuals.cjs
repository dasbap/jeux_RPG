"use strict";
// Exercise a real invocation in the existing Pyodide runtime, then render its
// public snapshot with current WebGL sources. No asset preparation or build.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{pathToFileURL}=require("node:url");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),output=path.join(root,".data/summon-visuals"),runtime=path.join(root,"desktop/assets/vendor/pyodide");
(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const {loadPyodide}=await import(pathToFileURL(path.join(runtime,"pyodide.mjs")).href);
 const py=await loadPyodide({indexURL:runtime+path.sep});
 py.unpackArchive(new Uint8Array(fs.readFileSync(path.join(root,"desktop/assets/solo-engine.zip"))),"zip",{extractDir:"/engine"});
 py.FS.writeFile("/engine/jeuxRPG/multiplayer/tactics.py",fs.readFileSync(path.join(root,"jeuxRPG/multiplayer/tactics.py")));
 const adventure=JSON.parse(py.runPython(`
import sys,json
sys.path.insert(0,'/engine')
from jeuxRPG.multiplayer import tutorial,tactics
from jeuxRPG.multiplayer.service import GameError
party=tutorial.new_party([{'id':'p0','name':'Invocateur','class_name':'Necromancien'}])
tutorial.migrate(party,0)
draws=iter([0,1,.5])
tutorial.spawn(party,0,lambda:next(draws),[],origin='explore')
party['battle']['players']['p0']['position']=[9,5]
party['mobs'][0]['position']=[9,4]
tutorial.execute(party,'p0','skill',{'skill_name':'Low Skull','target':'p0'},0,GameError,lambda:.5)
tactics.complete_casts(party,6,lambda:.5)
key=next(iter(party['battle']['summons']))
assert party['battle']['summons'][key]['class_name']=='Squelette'
party['battle']['summons'][key].pop('class_name')
restored=json.loads(json.dumps(party))
view=tutorial.view(restored,'p0',6)
assert view['battle']['summons'][key]['class_name']=='Squelette'
json.dumps(view)
`));
 adventure.sprites=JSON.parse(fs.readFileSync(path.join(root,"projects/authored/content.json"),"utf8")).content.sprites;
 fs.writeFileSync(path.join(output,"state.json"),JSON.stringify(adventure));
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1100,height:800}}),errors=[],requests=[];
  page.on("pageerror",error=>errors.push(error.message));
  await page.route("**/*",route=>{requests.push(route.request().url());return route.abort();});
  await page.setContent('<style>body{margin:0;background:#17282d}#world-map{height:800px}.rpg-scene3d{width:100%;height:100%;position:relative}.rpg-canvas3d{width:100%;height:100%;display:block}.scene3d-labels{position:absolute;inset:0;pointer-events:none}.scene3d-label{position:absolute;font:14px system-ui;background:#18372dc9;color:#fff1d0;border-radius:5px;padding:3px 7px;white-space:nowrap}.scene3d-help{display:none}</style><div id="world-map"></div>');
  for(const name of ["sprites.js","models_3d_data.js","models_3d.js","scene_3d.js"])await page.addScriptTag({content:fs.readFileSync(path.join(root,"jeuxRPG/multiplayer/web",name),"utf8")});
  const look=await page.evaluate(adventure=>{
   const me=adventure.players.find(p=>p.id==="p0"),key=Object.keys(adventure.battle.summons)[0],p=adventure.battle.summons[key].position;
   window.fieldCamera={x:(9+p[0])/2,y:(5+p[1])/2,span:7,follow:false};
   RPGModels3D.animate=a=>{a.animation={clip:"Idle",time:.25};};
   if(!renderRpgScene3D(adventure,me))throw Error("WebGL unavailable");
   window.summonScene=document.querySelector("canvas").scene3D;
   return summonScene.items.find(a=>a.id===key).look;
  },adventure);
  assert.equal(look.id,"corps_skeleton");assert.equal(look.target,"class:Squelette");
  await page.waitForFunction(()=>summonScene.stats.frames>2);
  await page.screenshot({path:path.join(output,"necromancer-skeleton.png")});
  assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
  const report={passed:true,pyodide:true,restored:true,look,errors,networkRequests:requests.length,build:false};
  fs.writeFileSync(path.join(output,"verification.json"),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
