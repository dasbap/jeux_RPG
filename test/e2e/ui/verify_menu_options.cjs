"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const {test} = require("node:test");
const {JSDOM} = require("../../../.ui-test/node_modules/jsdom");
const root = "jeuxRPG/multiplayer/web/";

function setup() {
  const dom = new JSDOM(fs.readFileSync(root + "index.html", "utf8"), {url:"http://localhost/"});
  const {window} = dom, document = window.document;
  const storage = new Map(), errors = [];
  const context = vm.createContext({document, window, console, localStorage:window.localStorage,
    $:id=>document.getElementById(id), session:{id:"test"}, busy:false,
    rpgLocalStorage:{getItem:key=>storage.get(key)??null,setItem:(key,value)=>storage.set(key,value)},
    sectionChanged:()=>true, message:(text,error)=>{if(error)errors.push(text);}});
  for(const name of ["app_skills.js","app_world.js","journal_ui.js"]){
    vm.runInContext(fs.readFileSync(root+name,"utf8"),context);
  }
  return {dom,window,document,context,storage,errors,close:()=>window.close()};
}

const skill = (name,type) => ({name,type});
const archer = {class_name:"Archer",skills:[
  ...Array.from({length:6},(_,i)=>skill(`Tir ${i+1}`,"DAMAGE")),
  skill("Soin","HEAL"),skill("Ralentir","DEBUFF")
]};

test("favorite options keep focus, share the HUD preference and never execute a skill",()=>{
  const s=setup();try{
    const {context:c,document:d,window:w,storage}=s;
    const view={id:"test",open:true,view:"options",adventure:{},actor:archer};
    const journal=c.createRpgJournal({document:d});
    let changes=0;
    c.renderFavoriteSkillOptions(archer,()=>changes++);
    journal.sync(view);
    const select=d.getElementById("favorite-skill-offense");
    assert.equal(select.options.length,6);
    assert.equal(select.value,"Tir 1");
    assert.equal(d.getElementById("favorite-skill-buff").value,"Soin");
    assert.equal(d.getElementById("favorite-skill-debuff").value,"Ralentir");
    select.focus();const original=select.options[0];
    c.renderFavoriteSkillOptions({...archer,skills:archer.skills.map(v=>({...v,cooldown:3}))},()=>changes++);
    journal.sync(view);
    assert.equal(d.activeElement,select);
    assert.equal(select.options[0],original);
    select.value="Tir 6";select.dispatchEvent(new w.Event("change"));
    assert.equal(changes,1);
    assert.equal(storage.get("rpg-skill-favorite:Archer:offense"),"Tir 6");
    const hud=c.skillHudChoices(archer,"offense");
    assert.equal(hud.length,5);
    assert.equal(c.favoriteSkill(archer,"offense",hud).name,"Tir 6");
    c.renderFavoriteSkillOptions({class_name:"Mage",skills:[skill("Flamme","DAMAGE")]},()=>changes++);
    assert.equal(select.value,"Flamme");
    assert(d.getElementById("favorite-skill-buff").disabled);
    c.renderFavoriteSkillOptions(archer,()=>changes++);
    assert.equal(select.value,"Tir 6");
    c.renderFavoriteSkillOptions({...archer,skills:archer.skills.filter(v=>v.name!=="Tir 6")},()=>changes++);
    assert.equal(select.value,"Tir 1");
    assert.equal(storage.get("rpg-skill-favorite:Archer:offense"),"Tir 6");
    assert.equal(changes,1);
    for(const id of ["choose-character-options","logout-options"])assert(d.getElementById(id).closest("#options-view"));
  }finally{s.close();}
});

test("fullscreen option follows the browser state and reports rejection",async()=>{
  const s=setup();try{
    const {context:c,document:d,window:w}=s;
    let active=null, reject=false;
    Object.defineProperty(d,"fullscreenElement",{configurable:true,get:()=>active});
    Object.defineProperty(d,"fullscreenEnabled",{configurable:true,value:true});
    d.documentElement.requestFullscreen=async()=>{
      if(reject)throw new Error("refus");
      active=d.documentElement;d.dispatchEvent(new w.Event("fullscreenchange"));
    };
    d.exitFullscreen=async()=>{active=null;d.dispatchEvent(new w.Event("fullscreenchange"));};
    c.mountFullscreenOption();c.mountFullscreenOption();
    const button=d.getElementById("options-fullscreen");
    assert.equal(d.querySelectorAll("#options-fullscreen").length,1);
    assert.equal(button.getAttribute("aria-pressed"),"false");
    await button.onclick();assert.equal(active,d.documentElement);
    assert.equal(button.getAttribute("aria-pressed"),"true");
    await button.onclick();assert.equal(active,null);
    assert.equal(button.getAttribute("aria-pressed"),"false");
    await button.onclick();await d.exitFullscreen();
    assert.equal(button.getAttribute("aria-pressed"),"false");
    reject=true;await button.onclick();assert.equal(active,null);
    assert.equal(button.disabled,false);assert.equal(s.errors.length,1);
  }finally{s.close();}
});

test("fullscreen is visibly unavailable where the API is missing",()=>{
  const s=setup();try{
    s.context.mountFullscreenOption();
    const button=s.document.getElementById("options-fullscreen");
    assert(button.disabled);assert.match(button.title,/indisponible/);
  }finally{s.close();}
});

test("inventory list and detail show ownership and weight but never a merchant quote",()=>{
  const s=setup();try{
    const {context:c,document:d}=s;
    const me={name:"Aline",class_name:"Archer",gear:[],stored_gear:[],inventory:{wood:2},
      bag:{used_slots:1,capacity:40,weight_grams:3400,soft_load_grams:21800,stop_load_grams:32700,speed_factor:1,
        stacks:[{id:"wood",name:"Bois",quantity:2,category:"material",stack_limit:2}],
        items:[{id:"wood",quantity:2,category:"material",weight_grams:1700}]},
      market:[{id:"wood",name:"Bois",sell:99,buy:100}]};
    const adventure={material_names:{wood:"Bois"}};
    c.renderInventory(adventure,me);
    const journal=c.createRpgJournal({document:d});journal.sync({id:"test",open:true,view:"inventory",adventure,actor:me});
    const item=d.querySelector('[data-material="wood"]');assert(item);
    item.click();
    const detail=d.getElementById("journal-inventory-detail");
    assert.match(detail.textContent,/Quantité portée : 2/);
    assert.match(detail.textContent,/Poids unitaire/);
    assert.doesNotMatch(item.textContent,/revente|bronze/i);
    assert.doesNotMatch(detail.textContent,/revente|bronze/i);
    assert.match(d.getElementById("bag-status").textContent,/1 \/ 40 emplacements/);
    assert.match(d.getElementById("bag-status").textContent,/Charge :/);
  }finally{s.close();}
});
