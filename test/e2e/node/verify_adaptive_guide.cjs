"use strict";
const {test}=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
function setup(){const values=new Map(),c=vm.createContext({});vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/tutorial_guide.js","utf8"),c);return {api:c.RPGGuide,create:()=>c.createRpgGuide({storage:{getItem:k=>values.get(k),setItem:(k,v)=>values.set(k,v)}})};}
const hero=(extra={})=>({id:"hero",class_name:"ClasseFuture",skills:[],energies:[],...extra});
test("a future class is taught from its actual skills, resources and range",()=>{
 const {api}=setup(),steps=api.steps(hero({attack_range:7,energies:[{type:"Ferveur",max:42}],skills:[{name:"Chant solaire",type:"HEAL",cost:9,energy:"Ferveur",cast_seconds:1.2,range:5},{name:"Appel",type:"INVOCATION",cost:3,energy:"Ferveur"}]}));
 assert(steps.some(s=>s.text.includes("7")));assert(steps.some(s=>s.text.includes("Ferveur")));assert(steps.some(s=>s.text.includes("Chant solaire")&&s.text.includes("9")&&s.text.includes("allié")));assert(steps.some(s=>s.text.includes("Appel")&&s.text.includes("soi")));assert(!steps.some(s=>/Mana|Chevalier/.test(s.text)));
});
test("a class without skills has no impossible skill or energy objective",()=>{const {api}=setup(),steps=api.steps(hero());assert(!steps.some(s=>s.id.startsWith("skill:")||s.id==="resources"));});
test("newly unlocked skills are added while previous progress survives",()=>{
 const {create}=setup(),guide=create(),me=hero();guide.update({players:[me]},"hero","solo");guide.record("strike");me.skills.push({name:"Orage",type:"DAMAGE",cost:2,energy:"Flux"});guide.update({players:[me]},"hero","solo");assert(guide.state().completed.includes("attack"));assert(guide.state().steps.some(s=>s.id==="skill:Orage"));
});
test("progress is isolated by character and mode, persists, and can be reopened",()=>{
 const {create}=setup(),guide=create(),me=hero(),a={players:[me]};guide.update(a,"hero","solo");guide.record("harvest");guide.dismiss();const restored=create();restored.update(a,"hero","solo");assert(restored.state().dismissed);assert(restored.state().completed.includes("loot"));restored.reopen();assert(!restored.state().dismissed);restored.update(a,"hero","online");assert(!restored.state().completed.includes("loot"));restored.update({players:[hero({id:"other"})]},"other","solo");assert(!restored.state().completed.includes("loot"));
});
test("only own resolved skill cues count and replayed snapshots never advance new skills",()=>{
 const {create}=setup(),guide=create(),me=hero({skills:[{name:"Orage",type:"DAMAGE"}]}),a={players:[me],encounter_number:1,battle:{map:{id:"field"},players:{hero:{position:[1,1]}},visual_events:[{id:1,actor:"hero",name:"Orage",kind:"skill"}]}};
 guide.update(a,"hero","solo");assert(!guide.state().completed.includes("skill:Orage"));a.battle.visual_events.push({id:2,actor:"ally",name:"Orage",kind:"skill"});guide.update(a,"hero","solo");assert(!guide.state().completed.includes("skill:Orage"));a.battle.visual_events.push({id:3,actor:"hero",name:"Orage",kind:"cast"});guide.update(a,"hero","solo");assert(!guide.state().completed.includes("skill:Orage"));a.battle.visual_events.push({id:4,actor:"hero",name:"Orage",kind:"skill"});guide.update(a,"hero","solo");assert(guide.state().completed.includes("skill:Orage"));
});
