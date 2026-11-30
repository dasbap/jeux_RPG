"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),web=path.join(root,"jeuxRPG/multiplayer/web"),out=path.join(root,".data/torches");
(async()=>{
 const fixtures=JSON.parse(fs.readFileSync(path.join(out,"fixtures.json"),"utf8"));
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  for(const [width,height] of [[1440,900],[844,390]]){
   const page=await browser.newPage({viewport:{width,height}}),errors=[];page.on("pageerror",error=>errors.push(error.message));
   await page.route("**/*",route=>{const url=new URL(route.request().url());if(url.origin!=="http://torch.test")return route.abort();if(url.pathname.startsWith("/api/"))return route.fulfill({contentType:"application/json",body:url.pathname==="/api/classes"?"[]":"{}"});const file=path.join(web,url.pathname==="/"?"index.html":path.basename(url.pathname));return fs.existsSync(file)?route.fulfill({path:file,contentType:file.endsWith(".js")?"text/javascript":file.endsWith(".css")?"text/css":"text/html"}):route.abort();});
   await page.goto("http://torch.test/");await page.waitForFunction(()=>typeof renderGame==="function"&&!!globalThis.RPGTutorialGuide);
   const render=async adventure=>{
    await page.evaluate(a=>{refresh=async()=>{};scheduleRefresh=()=>{};session={id:"torches",me:a.players[0].id,state:"running",revision:1,tutorial:a,events:[]};token="test";gameMode="solo";busy=false;for(const id of ["characters","registration","lobby"])$(id).hidden=true;$("battle").hidden=false;$("tutorial-panel").hidden=false;fieldCamera={map:a.battle.map.id,x:11,y:9,span:innerWidth<1000?32:22,follow:false};RPGAudio.set("enabled",false);renderGame(a);RPGTutorialGuide.dismiss();},adventure);
    await page.waitForFunction(()=>document.querySelector(".rpg-canvas3d")?.scene3D.stats.frames>2);await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
   };
   const brightness=()=>page.evaluate(()=>{const canvas=document.querySelector(".rpg-canvas3d"),scene=canvas.scene3D,gl=scene.gl;scene.last=-100;scene.draw(performance.now());const [x,y]=scene.project([12,10]),pixels=new Uint8Array(9*9*4);gl.readPixels(Math.floor(x*canvas.width)-4,Math.floor((1-y)*canvas.height)-4,9,9,gl.RGBA,gl.UNSIGNED_BYTE,pixels);if(gl.getError())throw Error("WebGL light error");let total=0;for(let i=0;i<pixels.length;i+=4)total+=pixels[i]+pixels[i+1]+pixels[i+2];return total/81/3;});
   await render(fixtures.dark);assert.equal(await page.evaluate(()=>document.querySelector("canvas.rpg-canvas3d").scene3D.stats.torches),0);const dark=await brightness();
   assert.equal(await page.locator('.scene3d-label[data-entity="'+fixtures.lit.mobs[0].combat_id+'"]').count(),0);
   await render(fixtures.lit);assert.equal(await page.evaluate(()=>document.querySelector("canvas.rpg-canvas3d").scene3D.stats.torches),1);const lit=await brightness();assert(lit>dark*1.4,`Torch must visibly illuminate the ground (${dark} -> ${lit})`);
   await page.locator('.scene3d-label[data-entity="'+fixtures.lit.mobs[0].combat_id+'"]').click();assert.equal(await page.evaluate(()=>focusedEnemy),fixtures.lit.mobs[0].combat_id);
   await page.screenshot({path:path.join(out,`lit-${width}.png`)});
   await render(fixtures.dark);assert(!(await page.evaluate(()=>focusedEnemy)),"Extinguishing the light clears the hidden target");
   await render(fixtures.goblin);assert.equal(await page.evaluate(()=>document.querySelector("canvas.rpg-canvas3d").scene3D.stats.torches),2);assert.equal(await page.evaluate(()=>document.querySelector("canvas.rpg-canvas3d").scene3D.items.find(a=>a.enemy).look.weapon),"arme_sword");
   await page.screenshot({path:path.join(out,`goblin-${width}.png`)});
   await render(fixtures.morning);assert.equal(await page.evaluate(()=>document.querySelector("canvas.rpg-canvas3d").scene3D.stats.torches),0);await page.screenshot({path:path.join(out,`day-${width}.png`)});
   await render(fixtures.obstacle);assert(await page.evaluate(()=>document.querySelector("canvas.rpg-canvas3d").scene3D.visibleNow.has("7,9")));assert.equal(await page.locator('.scene3d-enemy').count(),0);await page.screenshot({path:path.join(out,`first-obstacle-${width}.png`)});
   await page.evaluate(a=>{renderRpgScene3D=()=>false;session.tutorial=a;renderGame(a);},fixtures.lit);assert(await page.locator('svg.battle-map .torch-flame').count());
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));assert.deepEqual(errors,[]);await page.close();
  }
  console.log(JSON.stringify({passed:true,checks:["night lighting brightens the ground","lit enemies become selectable","unlit enemies lose selection","goblin torch in its free hand","daytime flames off","SVG flames","desktop and landscape mobile"],output:out}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
