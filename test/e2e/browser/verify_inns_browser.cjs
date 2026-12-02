"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
(async()=>{
 const config=JSON.parse(fs.readFileSync(0,"utf8")),browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}}),errors=[];
  page.on("pageerror",error=>errors.push(error.message));
  await page.route("**/*",route=>new URL(route.request().url()).origin===config.url?route.continue():route.abort());
  await page.addInitScript(token=>sessionStorage.setItem("rpg-token",token),config.token);
  await page.goto(config.url);try{await page.waitForFunction(()=>Boolean(session?.tutorial?.inns?.nearby?.length));}catch(error){console.error(await page.evaluate(()=>({message:$("message")?.textContent,connection:$("connection")?.textContent,session:session&&{id:session.id,map:session.tutorial?.field_map,inns:session.tutorial?.inns},errors:typeof renderGame})),errors);await page.screenshot({path:path.resolve(".data/inn-failure.png")});throw error;}
  await page.evaluate(()=>{toggleGameMenu(false);RPGTutorialGuide.dismiss();RPGAudio.set("enabled",false);});
  const panel=page.locator("#inn-services");await panel.waitFor({state:"visible"});
  assert((await panel.textContent()).includes("15 bronze pour 7 jours"));
  assert((await page.locator("#inn-payment option:checked").textContent()).includes("1 or → rendu 1 argent"));
  assert((await page.locator("#inn-cost").textContent()).includes("99 argent"));
  assert.equal(await page.locator(".legend-inn").count(),1);
  assert(await page.locator('[data-inn-action="rest"]').isDisabled());
  await page.locator('[data-inn-action="rent"]').click();
  await page.waitForFunction(()=>session?.tutorial?.players.find(p=>p.id===session.me)?.gold===20);
  await page.waitForFunction(()=>document.querySelector('[data-inn-action="rest"]')?.disabled===false);
  assert((await panel.textContent()).includes("7 jour(s)"));
  assert((await page.locator("#inn-payment option:checked").textContent()).includes("1 argent → rendu 5 bronze"));
  assert((await page.locator("#inn-cost").textContent()).includes("15 bronze"));
  assert(await page.locator('[data-inn-action="bind"]').isDisabled());
  await page.locator('[data-inn-action="rest"]').click();
  await page.waitForFunction(() => session?.tutorial?.players.find(p => p.id === session.me)?.fatigue?.activity === "inn");
  assert(await page.locator("#inn-leave-hud").isVisible());
  assert(!(await panel.isVisible()));
  await page.reload();
  await page.waitForFunction(() => session?.tutorial?.players.find(p => p.id === session.me)?.fatigue?.activity === "inn");
  assert(await page.locator("#inn-leave-hud").isVisible());
  assert(!(await panel.isVisible()));
  await page.locator("#inn-leave-hud").click();
  await page.waitForFunction(() => session?.tutorial?.players.find(p => p.id === session.me)?.fatigue?.activity === "idle");
  await page.waitForFunction(() => Boolean(session?.tutorial?.inns?.nearby?.[0]?.active_respawn));
  assert.equal(await page.evaluate(()=>session.tutorial.players.find(p=>p.id===session.me).gold),20);
  assert(!(await page.locator("#inn-leave-hud").isVisible()));
  for(const [width,height] of [[1440,900],[844,390]]){
   await page.setViewportSize({width,height});await page.evaluate(()=>toggleGameMenu(false));
   assert(await panel.isVisible());assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.screenshot({path:path.resolve(`.data/inn-${width}.png`),animations:"disabled"});
  }
  assert.deepEqual(errors,[]);console.log(JSON.stringify({passed:true,checks:["real API purchase","gold and silver change shown before rent","rest","respawn binding","reload persistence","desktop/mobile"]}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
