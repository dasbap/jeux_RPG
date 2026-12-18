"use strict";
// Audition the actual Web Audio effects without a sound device or game build.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),crypto=require("node:crypto");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),output=path.join(root,".data/entity-audio");
(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage(),errors=[];page.on("pageerror",e=>errors.push(e.message));
  await page.route("**/*",r=>r.abort());await page.setContent("<title>Effets sonores</title>");
  await page.addScriptTag({content:fs.readFileSync(path.join(root,"jeuxRPG/multiplayer/web/audio.js"),"utf8")});
  const cases=[["strike","Coup d’épée"],["sword_ready","Préparation d’une frappe"],["bow_draw","Arc tendu"],["arrow","Tir de flèche"],["cast","Incantation magique"],["magic","Sort magique"],["horn","Cor d’appel des gobelins"]];
  for(const [family,label] of [["stone","Golem"],["wolf","Loup"],["boar","Sanglier"],["rat","Rat"],["bone","Squelette"],["insect","Insecte"],["wing","Créature ailée"],["reptile","Reptile"],["slime","Slime"],["plant","Créature végétale"]]){
   for(const [kind,text] of [["move","déplacement"],["hit","dégâts"],["call","appel"]])cases.push([family+"_"+kind,label+" · "+text]);
  }
  cases.push(["wolf_bite","Morsure du loup"],["hit","Impact neutre"],["step","Pas humanoïdes"],["heal","Soin"],["buff","Renforcement"],["debuff","Affaiblissement"],["summon","Invocation"],["loot","Butin"],["craft","Forge"],["ui","Interface"]);
  const reports=[];
  for(const [kind,label] of cases){
   const result=await page.evaluate(async kind=>{
    const rate=22050,offline=new OfflineAudioContext(1,rate*4,rate);
    const context={currentTime:0,state:"running",sampleRate:rate,destination:offline.destination,resume:async()=>{},suspend:async()=>{},close:async()=>{}};
    for(const method of ["createOscillator","createGain","createDynamicsCompressor","createBiquadFilter","createPeriodicWave","createBuffer","createBufferSource"])context[method]=offline[method].bind(offline);
    const audio=createRpgAudio({contextFactory:()=>context,random:()=>.5,document:null});
    await audio.unlock();if(!audio.effect(kind,{delay:.05}))throw Error("Effect not scheduled: "+kind);
    const buffer=await offline.startRendering(),samples=buffer.getChannelData(0),raw=new Uint8Array(samples.length*2),view=new DataView(raw.buffer);let peak=0,power=0;
    for(let i=0;i<samples.length;i++){peak=Math.max(peak,Math.abs(samples[i]));power+=samples[i]**2;view.setInt16(i*2,Math.round(Math.max(-1,Math.min(1,samples[i]))*32767),true);}
    let binary="";for(let i=0;i<raw.length;i+=8192)binary+=String.fromCharCode(...raw.subarray(i,i+8192));audio.destroy();
    return {pcm:btoa(binary),peak,rms:Math.sqrt(power/samples.length),rate,sample:audio.inspect().recentEffects.at(-1)?.sample};
   },kind);
   assert(result.peak>.0001&&result.peak<.95,kind+" must be audible and not clipped");
   assert.equal(result.sample,kind,kind+" must use its recomposed recording");
   const pcm=Buffer.from(result.pcm,"base64"),header=Buffer.alloc(44);
   header.write("RIFF");header.writeUInt32LE(pcm.length+36,4);header.write("WAVEfmt ",8);header.writeUInt32LE(16,16);header.writeUInt16LE(1,20);header.writeUInt16LE(1,22);header.writeUInt32LE(result.rate,24);header.writeUInt32LE(result.rate*2,28);header.writeUInt16LE(2,32);header.writeUInt16LE(16,34);header.write("data",36);header.writeUInt32LE(pcm.length,40);
   fs.writeFileSync(path.join(output,kind+".wav"),Buffer.concat([header,pcm]));
   reports.push({kind,label,sample:result.sample,peak:result.peak,rms:result.rms,hash:crypto.createHash("sha256").update(pcm).digest("hex")});
  }
  assert.notEqual(reports.find(r=>r.kind==="stone_hit").hash,reports.find(r=>r.kind==="wolf_hit").hash);
  assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(output,"report.json"),JSON.stringify({passed:true,reports,errors},null,2));
  fs.writeFileSync(path.join(output,"index.html"),'<!doctype html><html lang="fr"><meta charset="utf-8"><title>Effets du jeu</title><style>body{background:#172b30;color:#f3e8cc;font:17px system-ui;max-width:760px;margin:40px auto;padding:16px}article{padding:12px;border-bottom:1px solid #8c9578}audio{width:100%}</style><h1>Armes, magie et créatures</h1><p>Recompositions de prises CC0 et de textures originales, jouées par le client. Chaque créature garde sa signature.</p>'+reports.map(r=>`<article><h2>${r.label}</h2><audio controls preload="none" src="${r.kind}.wav"></audio></article>`).join("")+"</html>");
  console.log(JSON.stringify({passed:true,effects:reports.length,maxPeak:Math.max(...reports.map(r=>r.peak)),errors,output}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
