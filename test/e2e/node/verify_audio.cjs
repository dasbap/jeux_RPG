"use strict";
const {test}=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
function setup(){
 const saved=new Map(),listeners=new Map(),doc={hidden:false,addEventListener:(k,v)=>listeners.set(k,v),removeEventListener:k=>listeners.delete(k)},context={state:"suspended",currentTime:10,destination:{},nodes:[],resume:async()=>{context.state="running";},suspend:async()=>{context.state="suspended";},close:async()=>{context.state="closed";}};
 const param=()=>({value:1,events:[],setTargetAtTime(v){this.value=v;},setValueAtTime(v,at){this.value=v;this.events.push([v,at]);},cancelScheduledValues(){},linearRampToValueAtTime(){},exponentialRampToValueAtTime(){}});
 const node=()=>({connect(target){this.output=target;},disconnect(){},gain:param(),frequency:param(),playbackRate:param(),start(){},stop(){}});
 context.createGain=node;context.createOscillator=()=>{const n=node();context.nodes.push(n);return n;};context.createDynamicsCompressor=()=>({connect(){},threshold:{},knee:{},ratio:{},attack:{},release:{}});
 context.sampleRate=22050;context.createBuffer=(_channels,length)=>({getChannelData:()=>new Float32Array(length)});context.createBufferSource=()=>{const n=node();context.nodes.push(n);return n;};context.createBiquadFilter=()=>({...node(),Q:param()});
 let scheduler=()=>{};
 const c=vm.createContext({setInterval:()=>1,clearInterval:()=>{},atob:s=>Buffer.from(s,"base64").toString("binary")});vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/audio.js","utf8"),c);
 return {context,doc,listeners,api:c.createRpgAudio({storage:{getItem:k=>saved.get(k),setItem:(k,v)=>saved.set(k,v)},document:doc,contextFactory:()=>context,random:()=>.5,setTimer:callback=>{scheduler=callback;return 1;},clearTimer:()=>{scheduler=()=>{};}}),saved,soundscape:c.RPGSoundscape,scores:c.RPGChiptuneScores.scores,tick:()=>scheduler()};
}
test("audio waits for a gesture, uses squared bus volumes, persists mute and bounds voices",async()=>{
 const {api,context,saved}=setup();assert.equal(api.inspect().state,"locked");assert.equal(context.nodes.length,0);await api.unlock();api.set("music",.5);assert.equal(api.inspect().gains.music,.25);assert.equal(api.inspect().gains.master,.5625);
 for(let i=0;i<100;i++)api.effect("strike");assert(api.inspect().voices<=24);api.set("enabled",false);assert.equal(api.inspect().voices,0);assert.equal(api.inspect().gains.master,0);assert.equal(JSON.parse(saved.get("rpg-audio-v1")).enabled,false);const n=context.nodes.length;api.effect("heal");assert.equal(context.nodes.length,n);api.destroy();
});
test("combat cues deduplicate, old scenes and background events do not replay",async()=>{
 const {api,context,doc,listeners}=setup();await api.unlock();const a={players:[{id:"hero",hp:20,max_hp:20}],encounter_number:1,battle:{map:{id:"field"},visual_now:30,visual_events:[{id:1,at:30,kind:"strike"}],players:{hero:{position:[0,0]}}}},sync=()=>api.sync(a,"hero","solo");
 sync();const before=api.inspect().effects;a.battle.visual_events.push({id:2,at:30,kind:"strike"});sync();assert.equal(api.inspect().effects,before+1);sync();assert.equal(api.inspect().effects,before+1);
 doc.hidden=true;listeners.get("visibilitychange")();a.battle.visual_events.push({id:3,at:30,kind:"strike"});sync();assert.equal(api.inspect().effects,before+1);doc.hidden=false;await api.unlock();sync();assert.equal(api.inspect().effects,before+1);context.currentTime=11;api.destroy();
});
test("audio unavailability never prevents gameplay",async()=>{
 const c=vm.createContext({setInterval,clearInterval});vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/audio.js","utf8"),c);const api=c.createRpgAudio({contextFactory:()=>{throw Error("No audio device");}});assert.equal(await api.unlock(),false);assert.doesNotThrow(()=>api.sync({players:[{id:"p",hp:1,max_hp:1}]},"p"));api.destroy();
});
test("calm chiptune themes follow zone ambience, including future zones",()=>{
 const c=vm.createContext({setInterval,clearInterval});vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/audio.js","utf8"),c);
 for(const [name,biome,wanted] of [["Prairies des Lucioles","forest","meadow"],["Bois des Murmures","forest","forest"],["Rosée","village","village"],["Marais des Feux Follets","forest","marsh"],["Col des Guetteurs","mountain","mountain"],["Crypte inconnue","cave","cave"],["Sanctuaire des Racines","forest","sanctuary"],["Zone ajoutée demain","mountain","mountain"]])assert.equal(c.RPGSoundscape.theme({battle:{map:{name,biome}}}),wanted,name);
});
test("Brume port, sea, beach, lake and river have distinct calm soundscapes",()=>{
 const c=vm.createContext({setInterval,clearInterval});vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/audio.js","utf8"),c);
 for(const [name,biome,wanted] of [["Brume · port des Marées","village","port"],["Océan de Brume","ocean","ocean"],["Plage des Coquillages","beach","coast"],["Lac des Reflets","lake","lake"],["Rives de l’Aulne","river","river"],["Grotte de la Cascade","cave","cave"]])assert.equal(c.RPGSoundscape.theme({battle:{map:{name,biome}}}),wanted,name);
});
test("authored phrases loop without exhaustion and zone changes wait for a phrase boundary",async()=>{
 const {api,context,scores,tick}=setup();
 const adventure=biome=>({players:[{id:"hero"}],battle:{map:{id:biome,biome},players:{},visual_events:[]}});
 api.sync(adventure("forest"),"hero");await api.unlock();await Promise.resolve();
 const start=context.currentTime,phraseSeconds=scores.forest.phraseBeats*60/scores.forest.bpm;
 for(let i=1;i<=10;i++){context.currentTime=start+i/10;tick();}
 api.sync(adventure("ocean"),"hero");assert.equal(api.inspect().mode,"forest");
 for(let i=11;i<Math.floor((phraseSeconds-.5)*10);i++){context.currentTime=start+i/10;tick();}
 assert.equal(api.inspect().mode,"forest");
 for(let i=Math.floor((phraseSeconds-.5)*10);i<Math.ceil((phraseSeconds+1)*10);i++){context.currentTime=start+i/10;tick();}
 assert.equal(api.inspect().mode,"ocean");
 const before=api.inspect().played;
 for(let i=1;i<=800;i++){context.currentTime+=.1;tick();assert(api.inspect().voices<=24);}
 assert(api.inspect().played>before+150,"Music must keep playing over multiple complete loops");
 api.destroy();
});
test("changing map IDs does not rotate notes away from their authored harmony",async()=>{
 const {api,context,tick}=setup(),reference=setup(),adventure={players:[{id:"hero"}],battle:{map:{id:"forest-a",biome:"forest"},players:{},visual_events:[]}};
 reference.api.sync(adventure,"hero");await reference.api.unlock();await Promise.resolve();
 api.sync(adventure,"hero");await api.unlock();await Promise.resolve();
 adventure.battle.map.id="forest-b";api.sync(adventure,"hero");
 for(let i=0;i<600;i++){context.currentTime+=.1;reference.context.currentTime=context.currentTime;tick();reference.tick();}
 assert.equal(api.inspect().mode,"forest");
 assert.deepEqual(context.nodes.map(n=>n.frequency.events),reference.context.nodes.map(n=>n.frequency.events));
 api.destroy();reference.api.destroy();
});
test("consecutive musical notes share their oscillator and keep a nonzero envelope",async()=>{
 const {api,context,tick}=setup();
 api.sync({players:[{id:"hero"}],battle:{map:{biome:"forest"},players:{},visual_events:[]}},"hero");
 await api.unlock();await Promise.resolve();
 for(let i=0;i<40;i++){context.currentTime+=.1;tick();}
 const linked=context.nodes.filter(n=>n.frequency.events.length>1);
 assert(linked.length>=2,"The melody and bass must connect consecutive notes without restarting their oscillators");
 for(const n of linked)assert.equal(n.output.gain.events.filter(([v])=>v===0).length,1,"A legato phrase must not drop to zero between notes");
 api.set("enabled",false);assert.equal(api.inspect().voices,0);api.destroy();
});
test("species bindings determine reactions even if an entity has a misleading display name",()=>{
 const {soundscape:s,api}=setup(),sprites=JSON.parse(fs.readFileSync("projects/authored/content.json","utf8")).content.sprites;
 const bindings=Object.entries(sprites.bindings);
 for(const [body,family] of [["corps_golem","stone"],["corps_wolf","wolf"],["corps_boar","boar"],["corps_rat","rat"],["corps_skeleton","bone"],["corps_beetle","insect"]]){
  const target=bindings.find(([key,id])=>key.startsWith("mob:")&&id===body)?.[0];assert(target,body);
  const profile=s.profile({sprites},{mob_id:target.slice(4),class_name:"Wolf",name:"Loup"});
  assert.equal(profile.family,family);assert.equal(s.reaction(profile.family,"hit"),family+"_hit");
 }
 assert.equal(s.profile({sprites},{mob_id:"unknown",name:"Loup"}).family,"neutral");
 assert.equal(s.profile({sprites},{class_name:"Pirate"}).family,"neutral");
 assert.equal(s.action({kind:"strike",range:6,type:"DAMAGE"},{family:"neutral",weapon:"arme_staff"}),"magic");
 assert.equal(s.action({kind:"strike",range:1,type:"DAMAGE"},{family:"neutral",weapon:"arme_bow"}),"arrow");
 api.destroy();
});
test("weapons, impact species, footsteps and reinforcement calls follow confirmed state once",async()=>{
 const {api,context}=setup(),sprites=JSON.parse(fs.readFileSync("projects/authored/content.json","utf8")).content.sprites;
 const binding=body=>Object.entries(sprites.bindings).find(([k,v])=>k.startsWith("mob:")&&v===body)[0].slice(4);
 const mob=(id,body,x)=>({combat_id:id,mob_id:binding(body),position:[x,1],stats:{hp:{current:20,max:20}},calling_until:null});
 const a={sprites,players:[{id:"hero",class_name:"Archer",hp:20,gear:[{slot:"weapon",weapon_type:"bow"}]}],encounter_number:1,battle:{map:{id:"audio-species"},visual_now:1,visual_events:[],players:{hero:{position:[1,1]}}},mobs:[mob("rock","corps_golem",3),mob("wolf","corps_wolf",4),mob("goblin","gobelin_original",5)]};
 const sync=()=>api.sync(a,"hero","solo"),count=kind=>api.inspect().recentEffects.filter(e=>e.kind===kind).length;
 await api.unlock();sync();assert.equal(api.inspect().effects,0);
 a.mobs[0].stats.hp.current=17;a.battle.visual_events.push({id:1,at:1,actor:"hero",target:"rock",kind:"strike",type:"DAMAGE",range:6,amount:3,source:[1,1],destination:[3,1]});sync();
 assert.equal(count("arrow"),1);assert.equal(count("stone_hit"),1);assert.equal(count("wolf_hit"),0);sync();assert.equal(count("stone_hit"),1);
 a.mobs[1].position[0]=4.3;context.currentTime+=1;sync();assert.equal(count("wolf_move"),1);sync();assert.equal(count("wolf_move"),1);
 a.mobs[2].calling_until=4;sync();assert.equal(count("horn"),1);sync();assert.equal(count("horn"),1);
 a.mobs[1].calling_until=4;sync();assert.equal(count("wolf_call"),1);assert.equal(count("horn"),1);
 a.mobs[1].stats.hp.current=15;sync();assert.equal(count("wolf_hit"),1);
 a.mobs[0].stats.hp.current=0;a.battle.visual_events.push({id:2,at:1,actor:"hero",target:"rock",kind:"strike",type:"DAMAGE",range:6,amount:17,source:[1,1],destination:[3,1]});a.mobs.shift();context.currentTime+=1;sync();assert.equal(count("stone_hit"),2);
 const hits=count("wolf_hit");a.battle.visual_events.push({id:3,at:1,actor:"hero",target:"wolf",kind:"skill",type:"HEAL",amount:5});a.mobs[0].stats.hp.current+=5;sync();assert.equal(count("wolf_hit"),hits);assert.equal(count("heal"),1);
 api.destroy();
});
test("background and newly entered scenes do not replay animal motion, injury or calls",async()=>{
 const {api,context,doc,listeners}=setup(),a={players:[{id:"hero",hp:20}],battle:{map:{id:"one"},visual_now:1,visual_events:[],players:{hero:{position:[0,0]}}},mobs:[{combat_id:"wolf",class_name:"Wolf",position:[1,1],hp:20,calling_until:3}]};
 await api.unlock();api.sync(a,"hero");assert.equal(api.inspect().effects,0);
 doc.hidden=true;listeners.get("visibilitychange")();a.mobs[0].hp=10;a.mobs[0].position=[2,1];api.sync(a,"hero");assert.equal(api.inspect().effects,0);
 doc.hidden=false;await api.unlock();api.sync(a,"hero");assert.equal(api.inspect().effects,0);
 a.battle.map.id="two";a.mobs[0].position=[3,1];a.mobs[0].calling_until=5;context.currentTime+=1;api.sync(a,"hero");assert.equal(api.inspect().effects,0);api.destroy();
});
test("outdoor soundscapes periodically use the bird recording without adding it to indoor zones",async()=>{
 const {api,context}=setup(),a={players:[{id:"hero",hp:20}],battle:{map:{id:"forest",biome:"forest"},players:{hero:{position:[0,0]}},visual_events:[]}};
 await api.unlock();api.sync(a,"hero");assert.equal(api.inspect().effects,0);context.currentTime=30;api.sync(a,"hero");
 assert(api.inspect().recentEffects.some(event=>event.kind==="bird_ambient"&&event.sample==="bird_ambient"));
 const count=api.inspect().effects;a.battle.map={id:"crypt",biome:"cave"};context.currentTime=50;api.sync(a,"hero");
 assert.equal(api.inspect().effects,count);api.destroy();
});
test("all registered recomposed effects play real PCM recordings and retain their own source family",async()=>{
 const {api,context}=setup(),recipes=JSON.parse(fs.readFileSync("projects/audio/foley/recipes.json","utf8"));
 assert(Object.keys(recipes).length > 0);await api.unlock();
 for(const [kind,layers] of Object.entries(recipes)){
  context.currentTime+=5;assert(api.effect(kind));const event=api.inspect().recentEffects.at(-1);
  assert.equal(event.sample,kind,"An effect must not silently fall back to a generic beep or hit");
  if(!kind.startsWith("wolf_"))assert(layers.every(layer=>layer.source!=="wolf"),kind+" must not use a wolf voice");
 }
 api.destroy();
});
