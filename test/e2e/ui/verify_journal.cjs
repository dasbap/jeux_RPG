"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm"),{test}=require("node:test");
const {JSDOM}=require("../../../.ui-test/node_modules/jsdom");

function setup(){
 const {window}=new JSDOM(fs.readFileSync("jeuxRPG/multiplayer/web/index.html","utf8"),{url:"http://localhost/"}),document=window.document;
 const calls=[];let journal;
 const context=vm.createContext({document,window,console,Event:window.Event,requestAnimationFrame:callback=>callback()});
 vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/journal_ui.js","utf8"),context);
 const view={id:"session-a",open:false,view:"inventory",adventure:{},actor:{name:"Aline",class_name:"Archer"}};
 journal=context.createRpgJournal({document,onNavigate:id=>{calls.push(id);view.view=id;journal.sync(view);},onClose:()=>{view.open=false;journal.sync(view);},icon:()=>document.createElement("span")});
 const sync=()=>journal.sync(view);
 return {window,document,view,journal,calls,sync};
}

test("the real view and its native filters are mounted into the journal, without duplicate IDs",()=>{
 const {document,view,sync}=setup(),original=document.getElementById("inventory-view"),search=document.getElementById("inventory-search");
 view.open=true;sync();
 assert(!document.getElementById("rpg-journal").hidden);
 assert.equal(original.closest("#rpg-journal")?.id,"rpg-journal");
 assert.equal(search.closest("#journal-context")?.id,"journal-context");
 assert.equal(document.querySelectorAll(".journal-bookmark").length,11);
 assert(document.querySelector('[data-journal-view="biography"]'));
 assert.equal(document.querySelectorAll('.journal-bookmark[aria-current="page"]').length,1);
 const ids=[...document.querySelectorAll("[id]")].map(node=>node.id);assert.equal(ids.length,new Set(ids).size);
});

test("state refresh preserves search identity, focus, value and selection",()=>{
 const {document,view,sync}=setup();view.open=true;sync();const input=document.getElementById("inventory-search");input.value="bois";input.focus();input.setSelectionRange(1,3);
 sync();sync();assert.equal(document.getElementById("inventory-search"),input);assert.equal(document.activeElement,input);assert.equal(input.value,"bois");assert.equal(input.selectionStart,1);
});

test("context filters dispatch the original select change event",()=>{
 const {document,view,sync,window}=setup();view.open=true;sync();const select=document.getElementById("inventory-kind");let changes=0;select.addEventListener("change",()=>changes++);
 document.querySelector('[data-journal-filter="resources"]').click();assert.equal(select.value,"resources");assert.equal(changes,1);
 select.value="gear";select.dispatchEvent(new window.Event("change"));sync();assert.equal(document.querySelector('[data-journal-filter="gear"]').getAttribute("aria-pressed"),"true");
});

test("back returns to the previous section and close restores original DOM locations",()=>{
 const {document,view,sync,journal,calls}=setup(),root=document.getElementById("inventory-view"),parent=root.parentNode;
 view.open=true;sync();document.querySelector('[data-journal-view="equipment"]').click();assert.equal(calls.at(-1),"equipment");
 journal.back();assert.equal(calls.at(-1),"inventory");assert(!document.getElementById("rpg-journal").hidden);
 journal.close();assert(document.getElementById("rpg-journal").hidden);assert.equal(root.parentNode,parent);assert.equal(document.getElementById("inventory-search").closest("#inventory-view"),root);
});

test("Escape closes the journal and the session change drops stale navigation history",()=>{
 const {document,window,view,sync,journal,calls}=setup();view.open=true;sync();document.querySelector('[data-journal-view="equipment"]').click();
 document.dispatchEvent(new window.KeyboardEvent("keydown",{key:"Escape",bubbles:true}));assert(document.getElementById("rpg-journal").hidden);
 view.open=true;view.id="session-b";view.view="stats";sync();journal.back();assert(document.getElementById("rpg-journal").hidden);assert.equal(calls.at(-1),"equipment");
});

test("guide and options retain distinct responsibilities",()=>{
 const {document,view,sync}=setup();view.open=true;view.view="guide";sync();
 assert.equal(document.getElementById("guide-view").closest("#rpg-journal")?.id,"rpg-journal");
 assert.match(document.getElementById("guide-view").textContent,/Commandes|Touches/);
 assert(document.getElementById("logout-options").closest("#options-view"));
});

test("trading belongs to a merchant dialog and never moves into the inventory journal",()=>{
 const {document,view,sync}=setup(),market=document.getElementById("market-panel");
 assert.equal(market.closest("dialog")?.id,"trade-view");
 view.open=true;sync();
 assert(!document.getElementById("inventory-view").contains(market));
 assert(!document.getElementById("rpg-journal").contains(market));
 assert.equal(document.getElementById("journal-commerce"),null);
});

test("selected quest notes refresh when its live card is replaced after progress",()=>{
 const {document,view,sync}=setup(),list=document.createElement("div");list.id="quest-list";
 list.innerHTML='<article class="quest-card" data-quest="patrol"><h4>Patrouille</h4><p>Je dois revenir voir Mira : 1/4.</p></article>';
 document.getElementById("quest-view").append(list);view.view="quest";view.open=true;sync();list.firstElementChild.click();
 assert(document.getElementById("journal-quest-detail").textContent.includes("1/4"));
 list.innerHTML='<article class="quest-card" data-quest="patrol"><h4>Patrouille</h4><p>Je peux faire mon rapport : 4/4.</p></article>';
 sync();const detail=document.getElementById("journal-quest-detail");assert(detail.textContent.includes("4/4"));assert(!detail.textContent.includes("1/4"));
 assert.equal(list.firstElementChild.getAttribute("aria-current"),"true");
});

test("map select mirrors preserve native handlers without assigning the read-only select type",()=>{
 const {document,window,view,sync}=setup(),region=document.getElementById("region-view"),nav=document.createElement("nav");
 nav.dataset.atlasNavigation="true";
 nav.innerHTML='<div class="atlas-levels"><button data-atlas-world>Monde</button><button data-atlas-detail>Détail</button></div><label class="atlas-zone-picker">Zone<select data-atlas-zone><option value="rosee">Rosée</option><option value="brume">Brume</option></select></label><label><input data-atlas-search></label><label><select data-atlas-filter><option value="">Tous</option><option value="pnj">PNJ</option></select></label>';
 document.getElementById("region-map").append(nav);let changeValue="";nav.querySelector("[data-atlas-zone]").onchange=event=>{changeValue=event.target.value;};
 view.view="map";view.open=true;assert.doesNotThrow(sync);
 const mirror=document.querySelector('[data-journal-mirror="zone"] select');assert(mirror);mirror.value="brume";mirror.dispatchEvent(new window.Event("change"));assert.equal(changeValue,"brume");
 assert.equal(document.getElementById("region-camera"),null,"The obsolete map toolbar must be removed from the client markup");assert(region.contains(nav));
 const fresh=nav.cloneNode(true);nav.replaceWith(fresh);let selections=0;fresh.querySelector("[data-atlas-detail]").onclick=()=>selections++;sync();
 document.querySelector('.journal-map-levels [data-selector="[data-atlas-detail]"]').click();assert.equal(selections,1,"The context controls must resolve the current map navigation");
});

test("journal palette defines scoped warm surfaces and readable contrast", () => {
  const css = fs.readFileSync("jeuxRPG/multiplayer/web/journal.css", "utf8");
  const palette = Object.fromEntries([...css.matchAll(/--journal-([a-z]+):\s*(#[0-9a-f]{6});/g)].map(match => [match[1], match[2]]));
  const luminance = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  for (const [fg, bg] of [["ink", "paper"], ["ink", "panel"], ["ink", "raised"], ["muted", "panel"], ["light", "leather"], ["light", "hover"]]) {
    const a = luminance(palette[fg]);
    const b = luminance(palette[bg]);
    assert((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) >= 4.5, fg + "/" + bg);
  }
  assert.match(css, /#rpg-journal #character-details > p/);
  assert.match(css, /#rpg-journal #social-content \.social-row/);
  assert.match(css, /#rpg-journal #options-view > button/);
});


test("biography shows only major personal chapters and refreshes their continuity",()=>{
 const {document,view,sync}=setup();
 view.adventure={location:"Rosée",quest_journal:[
  {id:"main",name:"Chapitre principal",quest_type:"main",status:"completed",dialogue:{complete:"Rosée est protégée."}},
  {id:"class",name:"Voie de classe",quest_type:"class",status:"active",description:"Apprendre la maîtrise.",progress:1,count:3},
  {id:"story",name:"Histoire ancienne",quest_type:"story",status:"ready",description:"Retourner aux archives."},
  {id:"side",name:"Mission secondaire",quest_type:"side",kind:"story",status:"active"},
  {id:"tutorial",name:"Entraînement initial",quest_type:"tutorial",kind:"kill",status:"active"}
 ],npc_notebook:{
  people:[{name:"Mira",role:"Capitaine",place:"Rosée",trust:{label:"Cette personne se souvient de mon aide."},completed_quests:[]}],
  adventurers:[{name:"Rusk",location:"Brume"}],
  bards:[{name:"Luth",location:"Rosée"}],
  news:[{id:"report",message:"La route du nord est rouverte.",source:"adventurer",confidence:"rumour"}]
 },living_world:{local_news:[{id:"raid",message:"Un raid a été repoussé."}]}};
 view.open=true;sync();document.querySelector('[data-journal-view="biography"]').click();
 const past=document.getElementById("biography-past"),present=document.getElementById("biography-present");
 assert.match(past.textContent,/Rosée est protégée/);
 assert.match(present.textContent,/Rosée.*Voie de classe.*1 \/ 3.*Histoire ancienne/);
 assert.doesNotMatch(past.textContent+present.textContent,/Mission secondaire|Entraînement initial/);
 assert.match(present.textContent,/Carnet personnel des rencontres.*Mira/);
 assert.match(present.textContent,/Rusk.*Brume/);
 assert.match(present.textContent,/Luth.*Rosée/);
 assert.match(present.textContent,/La route du nord est rouverte/);
 assert.match(present.textContent,/Aventurier/);
 assert.match(present.textContent,/Rumeur/);
 assert.match(present.textContent,/Un raid a été repoussé/);
 view.adventure.living_world.local_news[0].message="La route du sud est dégagée.";
 sync();assert.match(present.textContent,/La route du sud est dégagée/);assert.doesNotMatch(present.textContent,/Un raid a été repoussé/);
 view.adventure.quest_journal[1].status="completed";sync();
 assert.match(past.textContent,/Voie de classe/);assert.doesNotMatch(present.textContent,/Voie de classe/);
});
