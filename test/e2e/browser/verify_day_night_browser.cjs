"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),web=path.join(root,"jeuxRPG/multiplayer/web"),out=path.join(root,".data/day-night-preview");
(async()=>{
 const fixtures=JSON.parse(fs.readFileSync(process.argv[2]||".data/day-night-fixtures.json","utf8"));fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:960}}),errors=[];page.on("pageerror",e=>errors.push(e.message));
  await page.route("**/*",route=>{const u=new URL(route.request().url());if(u.origin!=="http://day.test")return route.abort();if(u.pathname.startsWith("/api/"))return route.fulfill({contentType:"application/json",body:u.pathname==="/api/classes"?"[]":"{}"});const f=path.join(web,u.pathname==="/"?"index.html":path.basename(u.pathname));return fs.existsSync(f)?route.fulfill({path:f,contentType:f.endsWith(".js")?"text/javascript":f.endsWith(".css")?"text/css":"text/html"}):route.abort();});
  await page.goto("http://day.test/");await page.waitForFunction(()=>typeof renderGame==="function"&&!!globalThis.RPGTutorialGuide);
  const render=async a=>{await page.evaluate(a=>{refresh=async()=>{};scheduleRefresh=()=>{};session={id:"day-night",me:a.players[0].id,state:"running",revision:1,tutorial:a,events:[]};token="test";gameMode="solo";busy=false;for(const id of ["characters","registration","lobby"])$(id).hidden=true;$("battle").hidden=false;$("tutorial-panel").hidden=false;RPGAudio.set("enabled",false);renderGame(a);RPGTutorialGuide.dismiss();},a);await page.waitForFunction(()=>document.querySelector(".rpg-canvas3d")?.scene3D.stats.frames>2);await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));};
  const brightness=()=>page.evaluate(()=>{const c=document.querySelector(".rpg-canvas3d"),gl=c.scene3D.gl,p=new Uint8Array(c.width*c.height*4);cancelAnimationFrame(c.scene3D.frame);c.scene3D.last=-100;c.scene3D.draw(performance.now());gl.readPixels(0,0,c.width,c.height,gl.RGBA,gl.UNSIGNED_BYTE,p);if(gl.getError())throw Error("WebGL error while measuring daylight");let n=0;for(let i=0;i<p.length;i+=4)n+=p[i]+p[i+1]+p[i+2];return n/(p.length/4)/3;});
  const target=fixtures.day.mobs[0].combat_id,means={};
  await render(fixtures.day);assert(await page.locator("#world-time").isVisible());assert((await page.locator("#world-time").textContent()).includes("Jour"));means.day=await brightness();
  await page.evaluate(id=>selectEntity(id),target);assert.equal(await page.evaluate(()=>focusedEnemy),target);await page.screenshot({path:path.join(out,"day.png")});
  await render(fixtures.night);means.night=await brightness();assert((await page.locator("#world-time").textContent()).includes("Nuit"));
  assert.equal(await page.locator(`[data-mob="${target}"]`).count(),0);assert.equal(await page.locator(`.scene3d-label[data-entity="${target}"]`).count(),0);
  assert(await page.evaluate(id=>focusedEnemy!==id&&focusedMob!==id&&combatTarget!==id,target));assert.equal(await page.evaluate(id=>selectEntity(id),target),false);
  assert(means.day>means.night*1.4,JSON.stringify(means));await page.screenshot({path:path.join(out,"night.png")});
  await render(fixtures.near);await page.evaluate(id=>selectEntity(id),target);assert.equal(await page.evaluate(()=>focusedEnemy),target);await page.screenshot({path:path.join(out,"near.png")});
  for(const key of ["dawn","dusk","cave"]){await render(fixtures[key]);await page.screenshot({path:path.join(out,key+".png")});}
  await page.evaluate(a=>{renderRpgScene3D=()=>false;session.tutorial=a;renderGame(a);},fixtures.night);assert.equal(await page.locator("svg.battle-map").getAttribute("data-phase"),"night");assert(await page.locator("svg.battle-map .vision-memory").count());
  assert.deepEqual(errors,[]);const files=["day","night","near","dawn","dusk","cave"];fs.writeFileSync(path.join(out,"index.html"),'<!doctype html><meta charset="utf-8"><title>Jour et nuit</title><style>body{background:#14282e;color:#f2e7c9;font:18px system-ui}img{max-width:100%}</style>'+files.map(k=>`<h2>${k}</h2><img src="${k}.png">`).join(""));
  fs.writeFileSync(path.join(out,"report.json"),JSON.stringify({passed:true,means,checks:["night framebuffer darker","hidden mob absent","lost target cleared","unknown target refused","near target selectable","SVG fallback"],errors},null,2));console.log(JSON.stringify({passed:true,means,output:out}));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
