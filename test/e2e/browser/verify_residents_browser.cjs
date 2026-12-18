"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),web=path.join(root,"jeuxRPG/multiplayer/web");
(async()=>{
 const fixture=JSON.parse(fs.readFileSync(path.join(root,".data/torches/fixtures.json"),"utf8")).day;
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{for(const [width,height] of [[1440,900],[844,390]]){
  const page=await browser.newPage({viewport:{width,height}}),errors=[];page.on("pageerror",error=>errors.push(error.message));
  await page.route("**/*",route=>{const url=new URL(route.request().url());if(url.origin!=="http://residents.test")return route.abort();if(url.pathname.startsWith("/api/"))return route.fulfill({contentType:"application/json",body:url.pathname==="/api/classes"?"[]":"{}"});const file=path.join(web,url.pathname==="/"?"index.html":path.basename(url.pathname));return fs.existsSync(file)?route.fulfill({path:file,contentType:file.endsWith(".js")?"text/javascript":file.endsWith(".css")?"text/css":"text/html"}):route.abort();});
  await page.goto("http://residents.test/");await page.waitForFunction(()=>typeof renderGame==="function"&&!!globalThis.RPGTutorialGuide);
  const result=await page.evaluate(async a=>{
   refresh=async()=>{};scheduleRefresh=()=>{};session={id:"residents",me:a.players[0].id,state:"running",revision:1,tutorial:a,events:[]};token="test";gameMode="solo";busy=false;
   for(const id of ["characters","registration","lobby"])$(id).hidden=true;$("battle").hidden=false;$("tutorial-panel").hidden=false;
   fieldCamera={map:a.battle.map.id,x:6,y:9,span:22,follow:false};RPGAudio.set("enabled",false);
   const resident={id:"resident:test:0",kind:"resident",map:a.battle.map.id,name:"Habitante",activity:"rejoint son travail",position:[6,9]};
   a.living_world={towns:[],events:[],patrols:[],merchant:{name:"Caravane",stock:[]},nearby:[resident]};
   renderGame(a);RPGTutorialGuide.dismiss();
   const start=performance.now();let next=0,lastDraw=-1;const samples=[];
   while(performance.now()-start<3300){
    await new Promise(requestAnimationFrame);const now=performance.now(),elapsed=now-start;
    if(elapsed>=next){next=elapsed+100;resident.position=[6+Math.min(2400,elapsed)*.0008,9];a.battle.visual_now=100+elapsed*.003;renderGame(a);}
    const scene=document.querySelector("canvas.rpg-canvas3d").scene3D,actor=scene.items.find(item=>item.id==="world:resident:test:0");
    if(actor?.display&&scene.last!==lastDraw){lastDraw=scene.last;samples.push([elapsed,actor.display[0],actor.moving,actor.track?.delay]);}
   }
   return samples;
  },fixture);
  const active=result.filter(([at])=>at>650&&at<2200);assert(active.length>15);assert(active.every(s=>s[3]===250));
  let moving=0;for(let i=1;i<active.length;i++){const dt=active[i][0]-active[i-1][0],dx=active[i][1]-active[i-1][1];assert(dx>=-1e-6);assert(dx<=dt*.0012+.02);if(dx>0)moving++;}
  assert(moving>active.length*.75,JSON.stringify({width,moving,count:active.length,samples:active.slice(0,12),last:result.at(-1)}));assert(result.at(-1)[1]>7.8&&result.at(-1)[1]<=7.921);
  await page.screenshot({path:path.join(root,`.data/residents-${width}.png`)});assert.deepEqual(errors,[]);await page.close();
 }console.log(JSON.stringify({passed:true,checks:["resident uses continuous buffered animation","visible walking pace","irregular frame timing","stop without overshoot","desktop/mobile"]}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
