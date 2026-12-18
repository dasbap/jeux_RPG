"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),web=path.join(root,"jeuxRPG/multiplayer/web"),out=path.join(root,".data/brume-quests-preview");
(async()=>{
 const fixtures=JSON.parse(fs.readFileSync(process.argv[2]||".data/brume-quests-fixtures.json","utf8"));fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:960}}),errors=[];page.on("pageerror",e=>errors.push(e.message));
  await page.route("**/*",route=>{const u=new URL(route.request().url());if(u.origin!=="http://brume.test")return route.abort();if(u.pathname.startsWith("/api/"))return route.fulfill({contentType:"application/json",body:u.pathname==="/api/classes"?"[]":"{}"});const f=path.join(web,u.pathname==="/"?"index.html":path.basename(u.pathname));return fs.existsSync(f)?route.fulfill({path:f,contentType:f.endsWith(".js")?"text/javascript":f.endsWith(".css")?"text/css":"text/html"}):route.abort();});
  await page.goto("http://brume.test/");await page.waitForFunction(()=>typeof renderGame==="function"&&!!globalThis.RPGTutorialGuide);
  const render=async a=>page.evaluate(a=>{refresh=async()=>{};scheduleRefresh=()=>{};tutorialCommand=async(action,params)=>{window.testBrumeCommand={action,params};};session={id:"brume",me:a.players[0].id,state:"running",revision:1,tutorial:a,events:[]};token="test";gameMode="solo";busy=false;for(const id of ["characters","registration","lobby"])$(id).hidden=true;$("battle").hidden=false;$("tutorial-panel").hidden=false;RPGAudio.set("enabled",false);renderGame(a);RPGTutorialGuide.dismiss();},a);
  for(const [name,id] of [["oriel","brume_reperes_marees"],["elyne","brume_slimes_delta"]]){
   await render(fixtures[name]);const button=page.locator(`#story-quests [data-quest="${id}"] button`);await button.click();assert.deepEqual(await page.evaluate(()=>window.testBrumeCommand),{action:"story",params:{npc:name,choice:"accept:"+id}});await page.screenshot({path:path.join(out,name+".png")});
  }
  await render(fixtures.inspection);assert(await page.locator('#story-topics button').count());await page.waitForFunction(()=>document.querySelector(".rpg-canvas3d")?.scene3D.stats.frames>2);await page.screenshot({path:path.join(out,"inspection.png")});
  await render(fixtures.completed);await page.evaluate(()=>{$("story-dialog").close();showView("quests",{toggle:false});});
  assert.equal(await page.locator('#quest-list [data-quest^="brume_"]').count(),8);assert.equal(await page.locator('#quest-list .quest-completed[data-quest^="brume_"]').count(),8);
  await page.screenshot({path:path.join(out,"journal.png")});assert.deepEqual(errors,[]);
  console.log(JSON.stringify({passed:true,quests:8,checks:["Oriel and Elyne accept buttons","inspectable clue rendered","eight completed journal entries"],output:out}));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
