"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),output=path.join(root,".data/bridge-groups");
(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1024,height:800}}),errors=[],requests=[],reports=[];
  page.on("pageerror",error=>errors.push(error.message));
  await page.route("**/*",route=>{requests.push(route.request().url());return route.abort();});
  await page.setContent('<style>body{margin:0;background:#17282d}#world-map{height:800px}.rpg-scene3d{width:100%;height:100%;position:relative}.rpg-canvas3d{width:100%;height:100%;display:block}.scene3d-labels{position:absolute;inset:0;pointer-events:none}.scene3d-label{position:absolute;font:14px system-ui;background:#18372dc9;color:#fff1d0;border-radius:5px;padding:3px 7px;white-space:nowrap}.scene3d-help{display:none}</style><div id="world-map"></div>');
  for(const name of ["sprites.js","models_3d_data.js","models_3d.js","scene_3d.js"])await page.addScriptTag({content:fs.readFileSync(path.join(root,"jeuxRPG/multiplayer/web",name),"utf8")});
  const sprites=JSON.parse(fs.readFileSync(path.join(root,"projects/authored/content.json"),"utf8")).content.sprites;
  for(const mode of ["wide","rotated","irregular","single"]){
   await page.evaluate(({mode,sprites})=>{
    document.querySelector("canvas")?.scene3D?.dispose();
    const rotated=mode==="rotated",width=mode==="single"?1:3,length=mode==="single"?1:5;
    const bridges=Array.from({length:width*length},(_,i)=>{
     const x=6+i%width,z=4+Math.floor(i/width);
     return rotated?[z+2,x-2]:[x,z];
    }).filter(p=>mode!=="irregular"||p[0]!==8||p[1]!==6);
    const water=Array.from({length:18*14},(_,i)=>[i%18,Math.floor(i/18)]).filter(([x,z])=>rotated?x>=7&&x<=9:z>=5&&z<=7);
    const map={id:"bridge-"+mode,name:"Pont continu",width:18,height:14,biome:"river",cover:[],blocked:[],paths:[],water,bridges,bridge_rotations:bridges.map(position=>({position,rotation:rotated?90:0})),decorations:[],sites:[],exits:[]};
    const me={id:"knight",name:"Chevalier",class_name:"Knight",hp:149,max_hp:149,attack_range:1};
    const position=mode==="single"?[6,4]:[7,6];
    window.fieldCamera={x:position[0],y:position[1],span:10,follow:false};
    const adventure={encounter_number:1,players:[me],sprites,mobs:[],battle:{map,visual_now:0,visual_events:[],players:{knight:{position,route:[]}},summons:{},companions:{},corpses:[]}};
    if(!renderRpgScene3D(adventure,me))throw Error("WebGL unavailable");
    window.bridgeScene=document.querySelector("canvas").scene3D;
   },{mode,sprites});
   await page.waitForFunction(()=>bridgeScene.stats.frames>2);
   reports.push({mode,stats:await page.evaluate(()=>({...bridgeScene.stats}))});
   await page.screenshot({path:path.join(output,mode+".png")});
  }
  assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
  fs.writeFileSync(path.join(output,"verification.json"),JSON.stringify({passed:true,reports,errors,requests},null,2));
  console.log(JSON.stringify({passed:true,modes:reports.map(r=>r.mode),errors,networkRequests:requests.length}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
