"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{chromium}=require("../../../.ui-test/node_modules/playwright");
(async()=>{
 const config=JSON.parse(fs.readFileSync(0,"utf8")),browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const context=await browser.newContext({viewport:{width:1440,height:900}}),page=await context.newPage(),errors=[],onlineWrites=[];let offline=false;
  page.on("pageerror",error=>errors.push(error.message));
  await context.route("**/*",async route=>{
   const request=route.request(),url=new URL(request.url());
   if(url.hostname==="cdn.jsdelivr.net"&&url.pathname.startsWith("/pyodide/v314.0.7/full/")){
    const name=path.basename(url.pathname),file=path.resolve("desktop/assets/vendor/pyodide",name);
    if(!fs.existsSync(file))return route.abort();
    return route.fulfill({path:file,contentType:name.endsWith(".mjs")?"application/javascript":name.endsWith(".wasm")?"application/wasm":"application/octet-stream",headers:{"Access-Control-Allow-Origin":"*"}});
   }
   if(url.origin!==config.url)return route.abort();
   if(offline&&url.pathname.startsWith("/api/")){if(request.method()!=="GET")onlineWrites.push(url.pathname);return route.abort();}
   return route.continue();
  });
  await page.addInitScript(token=>sessionStorage.setItem("rpg-token",token),config.token);
  await page.goto(config.url);await page.waitForFunction(()=>session?.tutorial&&gameMode==="online");
  await page.evaluate(()=>{RPGTutorialGuide.dismiss();RPGAudio.set("enabled",false);showView("options",{toggle:false});});
  const button=page.locator("#online-export");await button.waitFor({state:"visible"});assert.match(await page.locator("#online-save-character").textContent(),/Aurore/);
  for(const [width,height] of [[1440,900],[844,390]]){
   await page.setViewportSize({width,height});await button.scrollIntoViewIfNeeded();
   await page.waitForTimeout(250);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   const bounds=await button.boundingBox();assert(bounds&&bounds.y>=0&&bounds.y+bounds.height<=height);
   await page.screenshot({path:path.resolve(`.data/online-save-options-${width}.png`),animations:"disabled"});
  }
  const waiting=page.waitForEvent("download");await button.click();const downloaded=await waiting;await downloaded.saveAs(config.download);
  assert.equal(fs.readFileSync(config.download).subarray(0,16).toString(),"SQLite format 3\0");
  await page.waitForFunction(()=>!busy);offline=true;
  page.on("dialog",dialog=>dialog.accept());
  await page.locator("#solo-save-file").setInputFiles(config.download);
  await page.waitForFunction(()=>gameMode==="solo"&&!busy&&accountState?.characters?.length===1,{},{timeout:90000});
  assert.equal(await page.evaluate(()=>accountState.characters[0].name),"Aurore");
  await page.locator("#character-list button").click();await page.waitForFunction(()=>session?.tutorial&&!busy);
  const check=()=>page.evaluate(()=>({gold:session.tutorial.players.find(p=>p.id===session.me).gold,inventory:session.tutorial.players.find(p=>p.id===session.me).inventory,mode:gameMode}));
  assert.deepEqual(await check(),{gold:2345,inventory:{peau:7},mode:"solo"});
  await page.evaluate(()=>soloTransport.flush());await page.reload();
  await page.waitForFunction(()=>gameMode==="solo"&&session?.tutorial&&!busy,{},{timeout:90000});
  assert.deepEqual(await check(),{gold:2345,inventory:{peau:7},mode:"solo"});
  await page.evaluate(()=>showView("options",{toggle:false}));assert(await page.locator("#online-save-tools").isHidden());
  assert.deepEqual(onlineWrites,[]);assert.deepEqual(errors,[]);
  console.log(JSON.stringify({passed:true,runtime:"real Pyodide worker",checks:["authenticated download","desktop/mobile options","solo file import","wallet and inventory preserved","offline reload with online API blocked","no online writes after import"],build:false}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
