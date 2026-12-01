"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{chromium}=require("../../../.ui-test/node_modules/playwright");
(async()=>{
 const config=JSON.parse(fs.readFileSync(0,"utf8")),out=path.resolve(".data/municipal-integration");fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({headless:true,executablePath:process.env.RPG_BROWSER_EXECUTABLE});
 try{
  const evidence=[];
  for(const fixture of config.cases){
   const context=await browser.newContext({viewport:{width:1440,height:960}}),errors=[];
   await context.route("**/*",r=>new URL(r.request().url()).origin===config.url?r.continue():r.abort());
   await context.addInitScript(token=>sessionStorage.setItem("rpg-token",token),fixture.token);
   const page=await context.newPage();page.on("pageerror",e=>errors.push(e.message));
   await page.goto(config.url);await page.waitForFunction(()=>typeof session!=="undefined"&&session?.tutorial&&!busy);
   await page.evaluate(()=>{RPGTutorialGuide.dismiss();RPGAudio.set("enabled",false);});
   const life=await page.evaluate(()=>session.tutorial.living_world);
   assert.deepEqual(life.towns,[]);assert.deepEqual(life.events,[]);
   if(fixture.kind==="street"){
    assert.equal(life.administration,null);assert.equal(life.warehouse,null);
    assert.equal(await page.locator('#npc-actions button').filter({hasText:/Consulter les registres|Consulter les réserves/}).count(),0);
   }else{
    const name=fixture.kind==="administration"?"Consulter les registres":"Consulter les réserves";
    await page.getByRole("button",{name,exact:true}).click();assert(await page.locator("#municipal-view").isVisible());
    const text=await page.locator("#municipal-view").innerText();
    if(fixture.kind==="administration"){assert(text.includes("Gardes"));assert(!text.includes("Vivres"));assert.equal(life.warehouse,null);}
    else{assert(text.includes("Vivres"));assert(!text.includes("Gardes"));assert.equal(life.administration,null);}
    await page.screenshot({path:path.join(out,fixture.kind+"-1440.png"),animations:"disabled"});
    await page.keyboard.press("Escape");assert(await page.locator("#municipal-view").isHidden());
   }
   await page.evaluate(()=>showView("map",{toggle:false}));assert.equal(await page.locator("#rpg-journal #municipal-view, #world-life-view").count(),0);
   assert.deepEqual(errors,[]);evidence.push({kind:fixture.kind,passed:true,errors});await context.close();
  }
  fs.writeFileSync(path.join(out,"checks.json"),JSON.stringify({passed:true,cases:evidence,realHTTP:true,build:false},null,2)+"\n");console.log(JSON.stringify({passed:true,cases:evidence.length,build:false}));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
