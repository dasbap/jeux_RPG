"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{chromium}=require("../../../.ui-test/node_modules/playwright");
(async()=>{
 const config=JSON.parse(fs.readFileSync(0,"utf8")),browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}}),errors=[];page.on("pageerror",error=>errors.push(error.message));
  await page.route("**/*",route=>new URL(route.request().url()).origin===config.url?route.continue():route.abort());
  await page.addInitScript(token=>sessionStorage.setItem("rpg-token",token),config.token);
  await page.goto(config.url);await page.waitForFunction(()=>session?.tutorial?.merchant?.id==="marchand_brume");
  await page.evaluate(()=>{toggleGameMenu(false);RPGTutorialGuide.dismiss();RPGAudio.set("enabled",false);});
  await page.getByRole("button",{name:"Commercer",exact:true}).click();await page.locator("#market-panel").waitFor({state:"visible"});
  assert.equal(await page.locator('[data-market-item]').count(),config.materials);
  assert.equal(await page.evaluate(()=>session.tutorial.players.find(p=>p.id===session.me).gold),1990);
  await page.locator("#market-search").fill("peau");await page.locator("#market-quantity").fill("3");
  const skin=page.locator('[data-market-item="peau"]');assert((await skin.locator(".market-total").textContent()).includes("12 bronze"));
  await skin.locator('[data-market-action="sell"]').click();await page.waitForFunction(()=>session.tutorial.players.find(p=>p.id===session.me).gold===2002);
  assert((await page.locator("#gold-balance").textContent()).includes("1 or · 2 bronze"));
  assert.equal(await page.locator("#market-search").inputValue(),"peau");assert.equal(await page.locator("#market-quantity").inputValue(),"3");
  await page.locator("#market-quantity").fill("1");await skin.locator('[data-market-action="buy"]').click();await page.waitForFunction(()=>session.tutorial.players.find(p=>p.id===session.me).gold===1994);
  assert((await page.locator("#gold-balance").textContent()).includes("99 argent · 14 bronze"));
  await page.locator("#market-owned").check();assert.equal(await page.locator('[data-market-item]').count(),1);
  for(const [width,height] of [[1440,900],[844,390]]){
   await page.setViewportSize({width,height});await page.evaluate(()=>{$("market-panel").scrollIntoView({block:"start"});});
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.screenshot({path:path.resolve(`.data/economy-market-${width}.png`),animations:"disabled"});
   await skin.locator('[data-market-action="sell"]').scrollIntoViewIfNeeded();
   const bounds=await skin.locator('[data-market-action="sell"]').boundingBox();assert(bounds.y>=0&&bounds.y+bounds.height<=height);
   await page.screenshot({path:path.resolve(`.data/economy-market-actions-${width}.png`),animations:"disabled"});
  }
  await page.evaluate(()=>showView("quest",{toggle:false}));const reward=page.locator(`#quest-list [data-quest="${config.quest}"] .quest-reward`);
  await reward.waitFor();assert((await reward.textContent()).includes(await page.evaluate(value=>moneyText(value),config.reward)));
  await reward.scrollIntoViewIfNeeded();
  await page.screenshot({path:path.resolve(".data/economy-quest.png"),animations:"disabled"});
  await page.reload();await page.waitForFunction(()=>session?.tutorial?.merchant?.id==="marchand_brume");assert.equal(await page.evaluate(()=>session.tutorial.players.find(p=>p.id===session.me).gold),1994);
  assert.deepEqual(errors,[]);console.log(JSON.stringify({passed:true,checks:["new merchant visible","177 materials","quantity and total","sale crosses gold boundary","purchase crosses silver boundary","filters preserved","quest money shown","no retroactive reward","reload","desktop/mobile"]}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
