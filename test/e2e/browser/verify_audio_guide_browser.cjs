"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),web=path.join(root,"jeuxRPG/multiplayer/web"),out=path.join(root,".data/audio-guide");
(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const fixtures=JSON.parse(fs.readFileSync(process.argv[2]||path.join(root,".data/audit-builder-ui.json"),"utf8"));
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:960}}),errors=[];page.on("pageerror",e=>errors.push(e.message));
  // A virtual sink makes Chromium render PCM even on a test host without speakers.
  await page.addInitScript(()=>{const Native=window.AudioContext;window.AudioContext=class extends Native{constructor(options={}){super({...options,sinkId:{type:"none"}});window.testAudioContext=this;window.testAnalyser=this.createAnalyser();}createDynamicsCompressor(){const node=super.createDynamicsCompressor();node.connect(window.testAnalyser);return node;}};});
  await page.route("**/*",route=>{
   const url=new URL(route.request().url());if(url.origin!=="http://game.test")return route.abort();
   if(url.pathname.startsWith("/api/"))return route.fulfill({contentType:"application/json",body:url.pathname==="/api/classes"?"[]":"{}"});
   const file=path.join(web,url.pathname==="/"?"index.html":path.basename(url.pathname));
   if(!fs.existsSync(file))return route.abort();return route.fulfill({path:file,contentType:file.endsWith(".js")?"text/javascript":file.endsWith(".css")?"text/css":"text/html"});
  });
  await page.goto("http://game.test/");await page.waitForFunction(()=>typeof renderGame==="function"&&!!window.RPGTutorialGuide);
  await page.evaluate(adventure=>{
   refresh=async()=>{};scheduleRefresh=()=>{};const me=adventure.players[0];me.class_name="BardeFutur";classes.BardeFutur="Barde du soleil";
   me.energies=[{type:"Ferveur",max:42,current:42}];me.skills=[{name:"Chant solaire",description:"Un soin musical.",type:"HEAL",cost:9,energy:"Ferveur",cast_seconds:.6,range:5,available:true,targets:[me.id]}];
   session={id:"audio-guide",me:me.id,state:"running",revision:1,tutorial:adventure,events:[]};token="test";gameMode="solo";busy=false;document.getElementById("battle").hidden=false;document.getElementById("tutorial-panel").hidden=false;renderGame(adventure);
  },fixtures.locked);
  assert.equal(await page.locator("#audio-settings input").count(),5);
  assert((await page.locator("#adaptive-guide h3").innerText()).includes("Barde du soleil"));
  await page.locator("[data-guide-next]").click();await page.waitForFunction(()=>RPGAudio.inspect().state==="running");
  await page.waitForTimeout(180);
  const audio=await page.evaluate(()=>RPGAudio.inspect());assert(audio.played>0&&audio.voices>0,"The client must schedule sound through its real Web Audio graph");
  await page.evaluate(()=>{for(const action of ["target","strike"])RPGTutorialGuide.record(action);RPGTutorialGuide.record("view",{view:"stats"});});
  await page.locator("[data-guide-next]").click();assert((await page.locator("#adaptive-guide p").innerText()).includes("Chant solaire"));
  await page.screenshot({path:path.join(out,"adaptive-class.png")});
  await page.evaluate(()=>showView("options",{toggle:false}));await page.locator("#audio-music").fill("0");
  assert.equal(await page.evaluate(()=>RPGAudio.inspect().settings.music),0);
  await page.locator("#audio-enabled").uncheck();assert.equal(await page.evaluate(()=>RPGAudio.inspect().state),"suspended");
  await page.screenshot({path:path.join(out,"audio-options.png")});assert.deepEqual(errors,[]);
  const profiles=JSON.parse(fs.readFileSync(process.argv[3]||path.join(root,".data/onboarding-profiles.json"),"utf8"));
  for(const profile of profiles)await page.evaluate(profile=>{
   RPGTutorialGuide.update(profile.adventure,profile.adventure.players[0].id,"profile-test");const state=RPGTutorialGuide.state(),actor=profile.adventure.players[0];
   if(actor.skills.some(skill=>!state.steps.some(step=>step.id==="skill:"+skill.name)))throw Error("A skill is missing from guide for "+profile.class);
   if(actor.energies.length&&!state.steps.some(step=>step.id==="resources"&&actor.energies.every(energy=>step.text.includes(energy.type))))throw Error("Resource lesson mismatch for "+profile.class);
  },profile);
  await page.evaluate(()=>RPGAudio.destroy());
  console.log(JSON.stringify({passed:true,classes:profiles.map(p=>p.class),futureClass:"BardeFutur",scheduledVoices:audio.voices,errors,output:out}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
