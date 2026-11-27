"use strict";
// Original, quiet chiptune score and effects: no downloads or external services.
globalThis.RPGSoundscape={theme(adventure){
 const map=adventure?.battle?.map||{},place=adventure?.world?.places?.find(p=>p.id===adventure.world.current)||{};
 const text=`${map.name||place.name||adventure?.location||""} ${map.biome||place.biome||""}`.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
 if(/\bport\b|quais|embarcadere/.test(text))return "port";
 if(/ocean|archipel|ile du phare/.test(text))return "ocean";
 if(/beach|plage|dunes|littoral/.test(text))return "coast";
 if(/\blake\b|\blac\b/.test(text))return "lake";
 if(map.biome!=="cave"&&/\briver\b|riviere|estuaire|rives de/.test(text))return "river";
 if(/village|quartier|caserne|armurerie|remparts|maison/.test(text))return "village";
 if(/sanctuaire|bosquet/.test(text))return "sanctuary";
 if(/marais|swamp|marsh/.test(text))return "marsh";
 if(/mountain|montagne|contrefort|cimes|\bcol\b/.test(text))return "mountain";
 if(/cave|grotte|crypte|ruines|carriere|ravin/.test(text))return "cave";
 if(/prairie|verger|meadow|plains/.test(text))return "meadow";
 return "forest";
}};
globalThis.createRpgAudio=({storage,document:doc=globalThis.document,contextFactory=()=>new (globalThis.AudioContext||globalThis.webkitAudioContext)(),random=Math.random,setTimer=setInterval,clearTimer=clearInterval}={})=>{
 const defaults={enabled:true,master:.75,music:.65,sfx:.65,ui:.45},settings={...defaults};
 try{const saved=JSON.parse(storage?.getItem("rpg-audio-v1")||"null");for(const name of ["master","music","sfx","ui"])if(Number.isFinite(saved?.[name]))settings[name]=Math.max(0,Math.min(1,saved[name]));if(typeof saved?.enabled==="boolean")settings.enabled=saved.enabled;}catch{}
 let context=null,buses=null,duck=null,timer=null,unlocked=false,destroyed=false,active=false,mode="forest",pendingMode="forest",nextBeat=0,beat=0,lastStep=-Infinity,lastUi=-Infinity,sceneKey="",sequence=0,lastPosition=null,dialogue=false,root=null,variation=0,pendingVariation=0,lastCombat=-Infinity,intense=false;
 const voices=new Set();let played=0,effects=0,discardCues=false;
 function gains(){if(!buses)return;for(const name of ["master","music","sfx","ui"])buses[name].gain.setTargetAtTime(name==="master"&&!settings.enabled?0:settings[name]**2,context.currentTime,.025);duck.gain.setTargetAtTime(dialogue?.38:1,context.currentTime,.12);}
 function set(name,value){if(!(name in defaults))return;settings[name]=name==="enabled"?Boolean(value):Number.isFinite(Number(value))?Math.max(0,Math.min(1,Number(value))):defaults[name];try{storage?.setItem("rpg-audio-v1",JSON.stringify(settings));}catch{}gains();if(!settings.enabled)pause();else if(unlocked)resume();}
 function note(bus,frequency,duration=.18,type="sine",level=.12,at=context?.currentTime||0,endFrequency=frequency){
  if(!context||!unlocked||!settings.enabled||context.state!=="running"||doc?.hidden||voices.size>=24)return false;
  const oscillator=context.createOscillator(),gain=context.createGain();oscillator.type=type;
  oscillator.frequency.setValueAtTime(frequency,at);oscillator.frequency.exponentialRampToValueAtTime(Math.max(20,endFrequency),at+duration);
  gain.gain.setValueAtTime(0,at);gain.gain.linearRampToValueAtTime(level,at+.008);if(bus==="music")gain.gain.linearRampToValueAtTime(level*.6,at+duration*.72);gain.gain.exponentialRampToValueAtTime(.0001,at+duration);gain.gain.setValueAtTime(0,at+duration+.01);
  oscillator.connect(gain);gain.connect(buses[bus]);voices.add(oscillator);played++;
  oscillator.onended=()=>{voices.delete(oscillator);oscillator.disconnect();gain.disconnect();};oscillator.start(at);oscillator.stop(at+duration+.02);return true;
 }
 function effect(kind){
  if(!context)return false;const now=context.currentTime,jitter=1+(random()-.5)*.08;
  const sounds={strike:[180,.12,"triangle",.23,65],arrow:[1050,.12,"triangle",.12,240],cast:[330,.3,"sine",.13,660],magic:[660,.25,"sine",.17,220],heal:[523,.3,"sine",.13,784],buff:[392,.22,"sine",.12,587],debuff:[190,.25,"triangle",.13,90],summon:[220,.35,"triangle",.13,440],hit:[110,.1,"triangle",.22,40],loot:[784,.16,"sine",.12,1046],craft:[440,.18,"triangle",.15,220],step:[90,.055,"triangle",.07,40],ui:[880,.045,"sine",.08,740]};
  const sound=sounds[kind]||sounds.magic,bus=kind==="ui"?"ui":"sfx";
  const pulse=sound[2]==="sine",success=note(bus,sound[0]*jitter,sound[1],pulse?"square":sound[2],sound[3]*(pulse?.5:1),now,sound[4]*jitter);if(success)effects++;return success;
 }
 const scores={
  port:{notes:[67,71,74,76,74,71,69,67],beat:.7},
  coast:{notes:[72,76,79,81,79,76,74,76],beat:.76},
  ocean:{notes:[62,69,74,76,74,69,67,69],beat:.9},
  lake:{notes:[65,69,72,76,72,69,67,69],beat:.82},
  river:{notes:[67,69,71,74,76,74,71,69],beat:.66},
  meadow:{notes:[72,76,79,76,74,79,76,72],beat:.64},
  forest:{notes:[64,67,71,74,71,67,69,67],beat:.7},
  village:{notes:[67,71,74,79,76,74,71,69],beat:.58},
  cave:{notes:[62,69,65,72,69,65,64,69],beat:.82},
  marsh:{notes:[62,65,69,72,70,69,65,64],beat:.78},
  mountain:{notes:[69,73,76,81,78,76,73,71],beat:.72},
  sanctuary:{notes:[72,79,76,83,79,76,74,79],beat:.8},
 };
 function schedule(){
  if(!active||!context||context.state!=="running"||doc?.hidden||!settings.enabled)return;
  const now=context.currentTime;if(nextBeat<now){nextBeat=now+.04;beat=0;}
  while(nextBeat<now+.2){
   if(beat%8===0){mode=pendingMode;variation=pendingVariation;}
   const score=scores[mode],midi=score.notes[(Math.floor(beat/2)+variation)%8],hz=440*2**((midi-69)/12);
   if(beat%2===0)note("music",hz,.38,"square",.09,nextBeat);
   if(beat%4===0)note("music",hz/4,1.3,"triangle",.18,nextBeat);
   if(intense&&beat%2===1)note("music",hz/2,.11,"triangle",.065,nextBeat);
   nextBeat+=score.beat;beat++;
  }
 }
 function pause(){discardCues=true;if(timer!==null){clearTimer(timer);timer=null;}for(const voice of [...voices])try{voice.stop();}catch{}voices.clear();if(context?.state==="running")context.suspend().catch(()=>{});}
 function resume(){if(destroyed||!unlocked||!settings.enabled||doc?.hidden)return;context?.resume().then(()=>{if(active&&timer===null){nextBeat=context.currentTime+.04;timer=setTimer(schedule,100);schedule();}}).catch(()=>{});}
 async function unlock(){
  if(destroyed||!settings.enabled)return false;
  try{
   if(!context){context=contextFactory();const compressor=context.createDynamicsCompressor();compressor.threshold.value=-8;compressor.knee.value=6;compressor.ratio.value=8;compressor.attack.value=.003;compressor.release.value=.2;
    buses={};for(const name of ["master","music","sfx","ui"])buses[name]=context.createGain();duck=context.createGain();
    if(context.createBiquadFilter){const soft=context.createBiquadFilter();soft.type="lowpass";soft.frequency.value=2200;soft.Q.value=.4;buses.music.connect(soft);soft.connect(duck);}else buses.music.connect(duck);
    duck.connect(buses.master);buses.sfx.connect(buses.master);buses.ui.connect(buses.master);buses.master.connect(compressor);compressor.connect(context.destination);gains();
   }
   await context.resume();unlocked=true;resume();if(root)root.querySelector("[data-audio-status]").textContent="Audio prêt";return true;
  }catch{if(root)root.querySelector("[data-audio-status]").textContent="Audio indisponible sur ce client";return false;}
 }
 function sync(adventure,id,scope="online"){
  const me=adventure?.players?.find(p=>p.id===id);active=Boolean(me);
  if(!me){sceneKey="";lastPosition=null;pause();return;}
  dialogue=Boolean(adventure.narrative?.conversation);gains();
  const battle=adventure.battle;
  pendingMode=RPGSoundscape.theme(adventure);
  const zone=String(adventure.field_map||battle?.map?.id||adventure.position||"");pendingVariation=[...zone].reduce((sum,c)=>sum+c.charCodeAt(0),0)%4;
  const key=`${scope}:${id}:${adventure.field_map||battle?.map?.id||adventure.position}:${adventure.encounter_number||0}`,cues=battle?.visual_events||[],position=battle?.players?.[id]?.position;
  if(key!==sceneKey||discardCues){sequence=Math.max(key===sceneKey?sequence:0,...cues.map(e=>e.id));sceneKey=key;discardCues=false;lastPosition=position?[...position]:null;lastCombat=-Infinity;}
  else{
   for(const cue of cues){if(cue.id<=sequence)continue;sequence=cue.id;if(!unlocked||!settings.enabled||doc?.hidden||!Number.isFinite(cue.at)||!Number.isFinite(battle.visual_now)||battle.visual_now-cue.at>3)continue;
    if(cue.actor===id||cue.target===id)lastCombat=context.currentTime;
    const kind=cue.kind==="cast"?"cast":cue.kind==="strike"?(cue.range>2?"arrow":"strike"):({HEAL:"heal",RESURRECT:"heal",BUFF:"buff",DEBUFF:"debuff",INVOCATION:"summon",DAMAGE:"magic"}[cue.type]||"magic");effect(kind);
   }
   if(position&&lastPosition&&Math.hypot(position[0]-lastPosition[0],position[1]-lastPosition[1])>.15&&context&&context.currentTime-lastStep>.3){effect("step");lastStep=context.currentTime;lastPosition=[...position];}
  }
  intense=Boolean(context&&context.currentTime-lastCombat<7);if(unlocked&&settings.enabled&&timer===null)resume();
 }
 function confirmed(action){if(["harvest","craft","upgrade"].includes(action))effect(action==="harvest"?"loot":"craft");}
 function mount(parent){if(!doc||!parent||root)return;root=doc.createElement("fieldset");root.id="audio-settings";const legend=doc.createElement("legend");legend.textContent="Son et musique";root.append(legend);
  for(const [name,label] of [["enabled","Activer l’audio"],["master","Volume général"],["music","Musique"],["sfx","Effets sonores"],["ui","Interface"]]){const wrapper=doc.createElement("label"),input=doc.createElement("input");input.type=name==="enabled"?"checkbox":"range";input.id="audio-"+name;wrapper.htmlFor=input.id;wrapper.append(label,input);if(name==="enabled")input.checked=settings.enabled;else{input.min=0;input.max=100;input.step=1;input.value=settings[name]*100;}input.addEventListener("input",()=>{set(name,name==="enabled"?input.checked:Number(input.value)/100);if(name==="enabled"&&input.checked)unlock();});root.append(wrapper);}
  const status=doc.createElement("p");status.dataset.audioStatus="";status.setAttribute("role","status");status.textContent="L’audio démarre après votre première interaction.";root.append(status);parent.append(root);
 }
 const gesture=()=>{if(!unlocked)unlock();};
 const click=event=>{if(event.target?.closest?.("button")&&context&&context.currentTime-lastUi>.07){effect("ui");lastUi=context.currentTime;}};
 const visibility=()=>{if(doc?.hidden)pause();else resume();};
 doc?.addEventListener("pointerdown",gesture);doc?.addEventListener("keydown",gesture);doc?.addEventListener("click",click);doc?.addEventListener("visibilitychange",visibility);
 return {unlock,sync,confirmed,set,effect,mount,inspect:()=>({settings:{...settings},state:context?.state||"locked",mode,pendingMode,intense,voices:voices.size,played,effects,gains:buses?Object.fromEntries(Object.entries(buses).map(([k,v])=>[k,v.gain.value])):null}),destroy(){destroyed=true;pause();context?.close().catch(()=>{});for(const [event,callback] of [["pointerdown",gesture],["keydown",gesture],["click",click],["visibilitychange",visibility]])doc?.removeEventListener(event,callback);}};
};
