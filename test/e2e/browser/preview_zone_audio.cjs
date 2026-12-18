"use strict";
// Render the production synth through OfflineAudioContext, independent of an audio device.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),output=path.resolve(process.argv[2]||path.join(root,".data/audio-preview"));
(async()=>{
 fs.mkdirSync(output,{recursive:true});const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage();await page.route("**/*",route=>route.abort());await page.setContent("<title>Aperçus audio</title>");await page.addScriptTag({content:fs.readFileSync(path.join(root,"jeuxRPG/multiplayer/web/audio.js"),"utf8")});
  const themes=[["meadow","Prairie et verger","forest"],["forest","Forêt et lisière","forest"],["village","Village","village"],["cave","Grotte","cave"],["marsh","Marais","forest"],["mountain","Montagne","mountain"],["sanctuary","Sanctuaire","forest"],["port","Brume · port des Marées","village"],["coast","Plage et dunes","beach"],["ocean","Océan et archipel","ocean"],["lake","Lac paisible","lake"],["river","Rivière et estuaire","river"],["effects","Effets sonores","forest"]],reports=[];
  for(const [theme,name,biome] of themes){
   const result=await page.evaluate(async({theme,name,biome})=>{
    const score=RPGChiptuneScores.scores[theme],rate=22050,loopSeconds=score?score.beats.length*60/score.bpm:12;
    const musicLength=score?loopSeconds*2:12,duration=musicLength+.12,offline=new OfflineAudioContext(1,Math.ceil(rate*duration),rate);let clock=0,scheduler=()=>{};
    const context={get currentTime(){return clock;},state:"running",destination:offline.destination,resume:async()=>{},suspend:async()=>{},close:async()=>{}};
    for(const method of ["createOscillator","createGain","createDynamicsCompressor","createBiquadFilter","createPeriodicWave","createBuffer","createBufferSource"])context[method]=offline[method].bind(offline);
    context.sampleRate=rate;
    const audio=createRpgAudio({contextFactory:()=>context,random:()=>.5,setTimer:callback=>{scheduler=callback;return 1;},clearTimer:()=>{}});
    if(theme!=="effects")audio.sync({players:[{id:"preview",hp:20,max_hp:20}],battle:{map:{id:"preview",name,biome},players:{},visual_events:[]}},"preview");
    await audio.unlock();
    for(let tick=1;tick<(musicLength-.25)*10;tick++){clock=tick/10;if(theme==="effects"){if(tick%10===0)audio.effect(["strike","arrow","cast","magic","heal","buff","debuff","summon","loot","craft","step"][tick/10-1]);}else scheduler();}
    const rendered=await offline.startRendering(),samples=rendered.getChannelData(0),raw=new Uint8Array(samples.length*2),view=new DataView(raw.buffer);let peak=0,squares=0;
    for(let i=0;i<samples.length;i++){const v=samples[i];peak=Math.max(peak,Math.abs(v));squares+=v*v;view.setInt16(i*2,Math.round(Math.max(-1,Math.min(1,v))*32767),true);}
    let binary="";for(let i=0;i<raw.length;i+=8192)binary+=String.fromCharCode(...raw.subarray(i,i+8192));audio.destroy();
    const energies=[];let silent=0,maxSilence=0;
    for(let start=0;start<samples.length;start+=Math.floor(rate/4)){
     let power=0;const end=Math.min(samples.length,start+Math.floor(rate/4));
     for(let i=start;i<end;i++)power+=samples[i]*samples[i];
     const rms=Math.sqrt(power/(end-start));energies.push(rms);
     if(rms<.00001){silent+=(end-start)/rate;maxSilence=Math.max(maxSilence,silent);}else silent=0;
    }
    const boundary=Math.round((loopSeconds+.04)*rate),loopJump=score?Math.abs(samples[boundary]-samples[boundary-1]):0;
    return {pcm:btoa(binary),rate,duration,loopSeconds,peak,rms:Math.sqrt(squares/samples.length),maxSilence,loopJump,firstPassRms:Math.sqrt(energies.slice(0,Math.floor(loopSeconds*4)).reduce((s,v)=>s+v*v,0)/Math.floor(loopSeconds*4)),secondPassRms:Math.sqrt(energies.slice(Math.ceil(loopSeconds*4),Math.floor(loopSeconds*8)).reduce((s,v)=>s+v*v,0)/(Math.floor(loopSeconds*8)-Math.ceil(loopSeconds*4)))};
   },{theme,name,biome});
   assert(result.peak>.0001&&result.peak<.99,theme+" must be non-silent and not clipped");
   if(theme!=="effects"){assert(result.maxSilence<.25,theme+" loses its sustained accompaniment");assert(result.loopJump<.02,theme+" clicks at the loop boundary");assert(result.secondPassRms>result.firstPassRms*.8,theme+" loses voices after the first loop");}
   const pcm=Buffer.from(result.pcm,"base64"),header=Buffer.alloc(44);header.write("RIFF",0);header.writeUInt32LE(pcm.length+36,4);header.write("WAVEfmt ",8);header.writeUInt32LE(16,16);header.writeUInt16LE(1,20);header.writeUInt16LE(1,22);header.writeUInt32LE(result.rate,24);header.writeUInt32LE(result.rate*2,28);header.writeUInt16LE(2,32);header.writeUInt16LE(16,34);header.write("data",36);header.writeUInt32LE(pcm.length,40);fs.writeFileSync(path.join(output,theme+".wav"),Buffer.concat([header,pcm]));
   reports.push({theme,name,seconds:result.duration,loopSeconds:result.loopSeconds,peak:result.peak,rms:result.rms,maxSilence:result.maxSilence,loopJump:result.loopJump,firstPassRms:result.firstPassRms,secondPassRms:result.secondPassRms});
  }
  fs.writeFileSync(path.join(output,"report.json"),JSON.stringify(reports,null,2)+"\n");
  fs.writeFileSync(path.join(output,"index.html"),'<!doctype html><html lang="fr"><meta charset="utf-8"><title>Musique 8 bits du jeu</title><style>body{background:#172b30;color:#f3e8cc;font:17px system-ui;max-width:700px;margin:40px auto;padding:16px}article{padding:12px;border-bottom:1px solid #8c9578}audio{width:100%}</style><h1>Ambiances paisibles · 8 bits</h1><p>Deux passages complets des nouvelles partitions, produits par le synthétiseur du jeu. Les thèmes changent à la fin d’une phrase.</p>'+reports.map(row=>`<article><h2>${row.name}</h2><p>Boucle : ${row.loopSeconds.toFixed(1)} s</p><audio controls preload="none" src="${row.theme}.wav"></audio></article>`).join("")+"</html>");
  console.log(JSON.stringify({passed:true,previews:reports.length,output,maxPeak:Math.max(...reports.map(r=>r.peak))}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
