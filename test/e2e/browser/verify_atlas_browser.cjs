"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),web=path.join(root,"jeuxRPG/multiplayer/web"),out=path.join(root,".data/atlas-verification");
(async()=>{
 fs.mkdirSync(out,{recursive:true});const fixture=JSON.parse(fs.readFileSync(process.argv[2]||".data/quest-ui.json","utf8")).locked;
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{for(const [width,height] of [[1440,900],[2560,1080],[844,390],[390,844]]){
  const page=await browser.newPage({viewport:{width,height},reducedMotion:"reduce"}),errors=[];page.on("pageerror",e=>errors.push(e.message));
  await page.route("**/*",route=>{const u=new URL(route.request().url());if(u.origin!=="http://atlas.test")return route.abort();if(u.pathname.startsWith("/api/"))return route.fulfill({contentType:"application/json",body:u.pathname==="/api/classes"?"[]":"{}"});const f=path.join(web,u.pathname==="/"?"index.html":path.basename(u.pathname));return fs.existsSync(f)?route.fulfill({path:f,contentType:f.endsWith(".js")?"text/javascript":f.endsWith(".css")?"text/css":"text/html"}):route.abort();});
  await page.goto("http://atlas.test/");await page.waitForFunction(()=>typeof renderGame==="function"&&!!globalThis.RPGTutorialGuide);
  await page.evaluate(a=>{refresh=async()=>{};scheduleRefresh=()=>{};session={id:"atlas",me:a.players[0].id,state:"running",revision:1,tutorial:a,events:[]};token="test";gameMode="solo";busy=false;for(const id of ["characters","registration","lobby"])$(id).hidden=true;$("battle").hidden=false;$("tutorial-panel").hidden=false;RPGAudio.set("enabled",false);renderGame(a);RPGTutorialGuide.dismiss();},fixture);
  await page.waitForFunction(()=>document.querySelector(".rpg-canvas3d")?.scene3D.stats.frames>2);
  await page.evaluate(()=>renderHudNavigation(session.tutorial));assert(await page.locator("#hud-minimap .mini-viewport").count());
  await page.evaluate(()=>showView("map",{toggle:false}));await page.locator('#region-map [data-atlas-navigation]').waitFor();
  await page.locator('.journal-map-levels button').nth(1).click();assert((await page.evaluate(()=>activeWorldMap)).startsWith("detail:"));
  await page.locator('#region-map [data-atlas-current]').click();assert.equal(await page.evaluate(()=>mapPlace),fixture.world.current);
  await page.locator('.journal-map-levels button').nth(0).click();assert.equal(await page.evaluate(()=>activeWorldMap),"general");
  assert.equal(await page.locator('#region-map svg[data-map]:visible').count(),1);
  await page.locator('#region-map svg[data-map]:visible').scrollIntoViewIfNeeded();
  await page.screenshot({path:path.join(out,`world-${width}x${height}.png`)});
  const selected=page.locator('#region-map [data-destination]').last();await selected.focus();await page.keyboard.press("Enter");
  assert.equal(await page.evaluate(()=>session.tutorial.field_map),fixture.field_map,"Inspecting a zone never travels");
  await page.locator('#region-map [data-atlas-current]').click();
  const search=page.locator('[data-journal-mirror=point] input');await search.fill('introuvable');
  assert.equal(await page.locator('#region-map [data-atlas-point]').count(),0);
  await page.evaluate(()=>{session.tutorial.world.atlasAuditTick=1;renderGame(session.tutorial);});
  assert(await search.evaluate(el=>el===document.activeElement),'A refresh preserves search focus');await search.fill('');
  const filter=page.locator('[data-journal-mirror=kind] select');await filter.selectOption('pnj');
  assert(await page.locator('#region-map [data-atlas-point][data-map-kind="pnj"]').count());
  await page.locator('#region-map [data-atlas-point]').first().click();
  assert(await page.locator('#region-map [data-atlas-selection] button').count());
  assert.equal(await page.locator('#region-map svg[data-map]:visible').count(),1);
  assert.equal(await page.locator('#region-map [data-point][data-map-kind="pnj"] circle').first().evaluate(el=>getComputedStyle(el).fill),'rgb(125, 201, 255)');
  await filter.selectOption('');
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"No horizontal page overflow");
  await page.locator('#region-map svg[data-map]:visible').scrollIntoViewIfNeeded();
  await page.screenshot({path:path.join(out,`atlas-${width}x${height}.png`)});
  await page.locator('#region-map > svg[data-map]:not([hidden])').press("Home");await page.locator('#region-map svg[data-map]:visible').scrollIntoViewIfNeeded();
  await page.screenshot({path:path.join(out,`atlas-full-${width}x${height}.png`)});assert.deepEqual(errors,[]);await page.close();
 }
 console.log(JSON.stringify({passed:true,checks:["native 3D minimap footprint","world/detail/current-zone controls","keyboard inspection without movement","PNJ colours and directory search","desktop, ultrawide, mobile landscape and portrait layouts"],output:out}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
