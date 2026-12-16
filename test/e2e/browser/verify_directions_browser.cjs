"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),web=path.join(root,"jeuxRPG/multiplayer/web");
(async()=>{
 const fixtures=JSON.parse(fs.readFileSync(path.join(root,".data/directions.json"),"utf8"));
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{for(const [width,height] of [[1440,900],[844,390]]){
  const page=await browser.newPage({viewport:{width,height}}),errors=[];page.on("pageerror",error=>errors.push(error.message));
  await page.route("**/*",async route=>{const url=new URL(route.request().url());if(url.origin!=="http://directions.test")return route.abort();if(url.pathname==="/api/commands"){await new Promise(resolve=>setTimeout(resolve,500));return route.abort();}if(url.pathname.startsWith("/api/"))return route.fulfill({contentType:"application/json",body:url.pathname==="/api/classes"?"[]":"{}"});const file=path.join(web,url.pathname==="/"?"index.html":path.basename(url.pathname));return fs.existsSync(file)?route.fulfill({path:file,contentType:file.endsWith(".js")?"text/javascript":file.endsWith(".css")?"text/css":"text/html"}):route.abort();});
  await page.goto("http://directions.test/");await page.waitForFunction(()=>typeof renderGame==="function"&&!!globalThis.RPGTutorialGuide);
  const render=a=>page.evaluate(a=>{refresh=async()=>{};scheduleRefresh=()=>{};tutorialCommand=(action,params)=>{globalThis.testDirection={action,params};};session={id:"directions",me:a.players[0].id,state:"running",revision:1,tutorial:a,events:[]};token="test";gameMode="solo";busy=false;for(const id of ["characters","registration","lobby"])$(id).hidden=true;$("battle").hidden=false;$("tutorial-panel").hidden=false;RPGAudio.set("enabled",false);renderGame(a);RPGTutorialGuide.dismiss();},a);
  for(const [npc,fixture] of Object.entries(fixtures)){
   await render(fixture.open);
   if(npc===Object.keys(fixtures)[0]){
    await page.evaluate(npc=>{session.tutorial.narrative.conversation=null;renderGame(session.tutorial);globalThis.pendingResponses=[];globalThis.rpgRealtime={connected:true,request:()=>new Promise(resolve=>pendingResponses.push(resolve))};window.pendingMove=command("move",{session_id:session.id,revision:session.revision,destination:[0,0]});window.pendingNpcTalk=command("talk",{session_id:session.id,revision:session.revision,npc});},npc);
    await page.waitForFunction(()=>document.querySelector("#story-dialog")?.open);
    assert((await page.locator("#story-speaker").textContent()).length>0);
    assert.equal(await page.evaluate(()=>busy),true);
    await page.evaluate(()=>{const response=()=>new Response(JSON.stringify({session:{id:"directions",revision:2,state:"running",acknowledged:true,events:[]}}),{status:200,headers:{"Content-Type":"application/json"}});for(const resolve of pendingResponses)resolve(response());});await page.evaluate(()=>Promise.all([window.pendingMove,window.pendingNpcTalk]));
    await page.waitForFunction(()=>busy===false);
    await render(fixture.open);
   }
   await page.locator(`#story-topics button[data-story-key="${fixture.topic}"]`).click();
   assert.deepEqual(await page.evaluate(()=>testDirection),{action:"story",params:{npc,choice:"topic:"+fixture.topic}});
   await render(fixture.answer);assert.equal(await page.locator("#story-response").textContent(),fixture.answer.narrative.conversation.text);
   const dialog=await page.locator("#story-dialog").boundingBox();assert(dialog.x>=0&&dialog.x+dialog.width<=width+1&&dialog.height<=height);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.screenshot({path:path.join(root,`.data/directions-${npc}-${width}.png`)});
  }
  assert.deepEqual(errors,[]);await page.close();
 }console.log(JSON.stringify({passed:true,checks:["Mira south gate and ten maps","Oriel island directions","Elyne ravine stairs","topic actions","readable scrollable dialogue","desktop/mobile"]}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
