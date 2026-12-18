"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const {test}=require("node:test");
function setup({weapon="arme_bow",type="DAMAGE",kind="strike",destination=[4,0],target="enemy",source=[0,0],duration=0}={}){
 const context=vm.createContext({});vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/scene_3d.js","utf8"),context);
 const api=context.RPGScene3D,effects=new api.CombatEffects();
 const actors=[{id:"hero",look:{weapon},position:[...source],display:[...source],unit:{}},{id:target,position:[...destination],display:[...destination],unit:{}}];
 const cue={id:1,at:0,actor:"hero",target,source:[...source],destination:[...destination],kind,type,name:"Tir",range:6,duration};
 const adventure={encounter_number:1,battle:{map:{id:"audit"},visual_now:0,visual_events:[cue]}};
 effects.ingest(adventure,actors,0);
 return {api,effects,actors,cue,adventure,draw(now){const mesh=new api.Mesh();effects.draw(mesh,now,actors);assert(mesh.data.every(Number.isFinite));return mesh;}};
}
function recorder(){const calls=[];return {calls,...Object.fromEntries(["ball","box","cone","ring","quad","tri"].map(name=>[name,(...args)=>calls.push({name,args})]))};}
function impactCenter(effects,time,actors){const mesh=recorder();effects.draw(mesh,time,actors);const balls=mesh.calls.filter(call=>call.name==="ball");assert(balls.length);return [balls.reduce((sum,c)=>sum+c.args[0],0)/balls.length,balls.reduce((sum,c)=>sum+c.args[2],0)/balls.length];}

for(const weapon of ["arme_bow","arme_staff"]){
 test(`${weapon} steers towards the displayed moving target, then anchors its impact`,()=>{
  const s=setup({weapon});s.draw(.05);
  s.actors[1].position=[4,5];s.actors[1].display=[4,2];
  const flight=recorder();s.effects.draw(flight,.15,s.actors);
  const effect=s.effects.events[0];
  const head=weapon==="arme_bow"?flight.calls.find(call=>call.name==="tri")?.args[0]:flight.calls.find(call=>call.name==="ball")?.args.slice(0,3);
  assert(head&&head[2]>0&&head[2]<2,"flight must turn towards the displayed position without teleporting");
  const impact=impactCenter(s.effects,effect.flight+.01,s.actors);
  assert(Math.abs(impact[0]-4)<1e-8&&Math.abs(impact[1]-2)<1e-8);
  s.actors[1].display=[7,6];
  const anchored=impactCenter(s.effects,effect.flight+.06,s.actors);
  assert(Math.abs(anchored[0]-4)<1e-8&&Math.abs(anchored[1]-2)<1e-8,"impact must not chase the target after arrival");
 });
 test(`${weapon} keeps its launch point and the last known target when actors disappear`,()=>{
  const s=setup({weapon});s.draw(.05);s.actors[1].display=[4,1];s.draw(.10);
  s.actors[0].display=[20,20];s.actors.pop();
  const effect=s.effects.events[0],impact=impactCenter(s.effects,effect.flight+.01,s.actors);
  assert(Math.abs(impact[0]-4)<1e-8&&Math.abs(impact[1]-1)<1e-8);
  assert.deepEqual(Array.from(effect.source),[0,0]);assert.deepEqual(s.cue.destination,[4,0]);
 });
}

test("flight time depends on range with bounded durations",()=>{
 const near=setup({destination:[2,0]}).effects.events[0],far=setup({destination:[8,0]}).effects.events[0],huge=setup({destination:[10000,0]}).effects.events[0];
 assert(near.flight>0&&far.flight>near.flight&&huge.flight<1);
 assert(near.duration>near.flight&&huge.duration<1.5);
});

test("arrows align with their travel direction and have a visible shaft and tip",()=>{
 for(const destination of [[4,0],[0,4],[-4,0],[0,-4]]){
  const s=setup({destination}),mesh=recorder();s.effects.draw(mesh,.1,s.actors);
  const faces=mesh.calls.filter(call=>call.name==="quad"||call.name==="tri");assert(faces.length>=5,"a shaft and arrowhead must be visible");
  const points=faces.flatMap(face=>face.args.slice(0,-1));
  const span=axis=>Math.max(...points.map(p=>p[axis]))-Math.min(...points.map(p=>p[axis]));
  assert(destination[0]===0?span(2)>span(0)*2:span(0)>span(2)*2,"arrow must point along the trajectory");
 }
});

for(const type of ["HEAL","RESURRECT","BUFF","DEBUFF"]){
 test(`${type} follows the recipient's interpolated position`,()=>{
  const s=setup({type,kind:"skill"});s.actors[1].position=[9,9];s.actors[1].display=[5,2];
  const mesh=recorder();s.effects.draw(mesh,.2,s.actors);
  const ring=mesh.calls.find(call=>call.name==="ring");assert.deepEqual(Array.from(ring.args.slice(0,2)),[5,2]);
 });
}

test("summoning remains a ground effect while world-prefixed support targets are resolved",()=>{
 const ground=setup({type:"INVOCATION",kind:"skill"});ground.actors[1].display=[8,8];
 const mesh=recorder();ground.effects.draw(mesh,.2,ground.actors);assert.deepEqual(Array.from(mesh.calls[0].args.slice(0,2)),[4,0]);
 const support=setup({type:"HEAL",kind:"skill"});support.actors[1].id="world:enemy";support.actors[1].display=[5,2];
 const live=recorder();support.effects.draw(live,.2,support.actors);assert.deepEqual(Array.from(live.calls[0].args.slice(0,2)),[5,2]);
});

test("an ongoing long cast can arrive late but cancellation still removes its aura",()=>{
 const s=setup({kind:"cast",duration:6});s.effects=new s.api.CombatEffects();s.adventure.battle.visual_now=9;s.actors[0].unit.casting={};
 s.effects.ingest(s.adventure,s.actors,10);assert.equal(s.effects.events.length,1);
 const active=recorder();s.effects.draw(active,10,s.actors);assert(active.calls.length>0);
 s.actors[0].unit.casting=null;const stopped=recorder();s.effects.draw(stopped,10.1,s.actors);assert.equal(stopped.calls.length,0);
});

test("zero range, missing targets and uneven frames stay finite and expired effects disappear",()=>{
 for(const weapon of ["arme_bow","arme_staff"]){
  const s=setup({weapon,destination:[0,0]});s.actors.pop();
  for(const time of [0,.001,.05,.05,.15,.35])s.draw(time);
  s.draw(3);assert.equal(s.effects.events.length,0);
 }
});
