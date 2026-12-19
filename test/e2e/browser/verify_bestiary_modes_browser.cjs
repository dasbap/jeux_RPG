"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),web=path.join(root,"jeuxRPG/multiplayer/web"),out=path.join(root,".data/bestiary-modes");
(async()=>{
 fs.mkdirSync(out,{recursive:true});const fixture=JSON.parse(fs.readFileSync(path.join(root,".data/quest-ui.json"),"utf8")).locked;
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{for(const [width,height] of [[1440,900],[844,390]]){
  const page=await browser.newPage({viewport:{width,height}}),errors=[];page.on("pageerror",error=>errors.push(error.message));
  await page.route("**/*",route=>{const url=new URL(route.request().url());if(url.origin!=="http://bestiary.test")return route.abort();if(url.pathname.startsWith("/api/"))return route.fulfill({contentType:"application/json",body:url.pathname==="/api/classes"?"[]":"{}"});const file=path.join(web,url.pathname==="/"?"index.html":path.basename(url.pathname));return fs.existsSync(file)?route.fulfill({path:file,contentType:file.endsWith(".js")?"text/javascript":file.endsWith(".css")?"text/css":"text/html"}):route.abort();});
  const open=async()=>{await page.goto("http://bestiary.test/");await page.waitForFunction(()=>typeof renderGame==="function"&&!!globalThis.RPGTutorialGuide);await page.evaluate(a=>{refresh=async()=>{};scheduleRefresh=()=>{};session={id:"bestiary",me:a.players[0].id,state:"running",revision:1,tutorial:a,events:[]};token="test";gameMode="solo";busy=false;for(const id of ["characters","registration","lobby"])$(id).hidden=true;$("battle").hidden=false;$("tutorial-panel").hidden=false;RPGAudio.set("enabled",false);renderGame(a);RPGTutorialGuide.dismiss();showView("bestiary",{toggle:false});},fixture);};
  await open();await page.locator('[data-bestiary-mode="3d"]').click();await page.waitForFunction(()=>document.querySelector(".bestiary-model3d")?.preview3D.stats.frames>2);
  assert.equal(await page.locator('.bestiary-model3d').evaluate(canvas=>canvas.preview3D.stats.model),await page.evaluate(()=>{const a=session.tutorial,mob=a.world.bestiary.find(m=>m.id===bestiarySelection.id),s=a.sprites,key=`mob:${mob.id}`;return RPGModels3D.resolve({id:s.bindings[key],target:key,weapon:s.equipment[key]||"",color:s.colors[key]}).key;}));
  await page.screenshot({path:path.join(out,`3d-${width}.png`)});
  await page.locator('[data-bestiary-mode="2d"]').click();assert.equal(await page.locator('.bestiary-model3d').count(),0);assert(await page.locator('.bestiary-large-portrait svg').count());
  await page.locator('[data-bestiary-mode="3d"]').click();await open();assert.equal(await page.locator('[data-bestiary-mode="3d"]').getAttribute("aria-pressed"),"true");await page.waitForFunction(()=>document.querySelector(".bestiary-model3d")?.preview3D.stats.frames>2);
  const entries=page.locator('.bestiary-entry');if(await entries.count()>1){await entries.nth(1).click();await page.waitForFunction(()=>document.querySelector(".bestiary-model3d")?.preview3D.stats.frames>2);}
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));assert.deepEqual(errors,[]);await page.close();
 }
 console.log(JSON.stringify({passed:true,checks:["animated native WebGL preview","correct model binding","2D/3D switching","preference survives reload","creature selection","desktop/mobile"],output:out}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
