"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm"),{test}=require("node:test"),{JSDOM}=require("../../../.ui-test/node_modules/jsdom");
function setup(){
 const {window}=new JSDOM('<p id="gold-balance"></p><section id="market-panel"><h4 id="market-title"></h4><div id="market-details"></div></section>'),document=window.document,calls=[],signatures=new Map();
 const me={id:"p",gold:2005,inventory:{fur:3},market:[{id:"fur",name:"Fourrure",buy:100,sell:40},{id:"crystal",name:"Cristal",buy:2000,sell:900}],market_max_quantity:50},adventure={merchant:{id:"shop",name:"Lina"},players:[me]};
 const context=vm.createContext({document,$:id=>document.getElementById(id),busy:false,session:{id:"market",me:"p",tutorial:adventure},sectionChanged:(key,value)=>{const text=JSON.stringify(value);if(signatures.get(key)===text)return false;signatures.set(key,text);return true;}});
 vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/app_world.js","utf8"),context);context.tutorialCommand=(...args)=>calls.push(args);
 const render=()=>context.renderMarket(adventure,me),change=(id,value,type="input")=>{const input=document.getElementById(id);if(typeof value==="boolean")input.checked=value;else input.value=value;input.dispatchEvent(new window.Event(type));};
 render();return {document,context,me,adventure,calls,render,change};
}
test("merchant shows totals and sends quantity plus the quoted unit price",()=>{
 const {document,change,calls}=setup();change("market-quantity","3");
 const row=document.querySelector('[data-market-item="fur"]');assert.match(row.querySelector(".market-total").textContent,/6 argent/);
 row.querySelector('[data-market-action="sell"]').click();assert.deepEqual(JSON.parse(JSON.stringify(calls)),[["sell",{npc:"shop",item:"fur",quantity:3,unit_price:40}]]);
 assert.match(document.getElementById("gold-balance").textContent,/1 or.*5 bronze/);
});
test("search, owned filter, quantity and focus survive changing balances",()=>{
 const {document,me,render,change}=setup();change("market-search","four");const search=document.getElementById("market-search");search.focus();change("market-quantity","3");search.focus();
 me.gold=19;render();assert.equal(document.activeElement,search);assert.equal(document.getElementById("market-quantity").value,"3");assert.equal(document.querySelectorAll('[data-market-item]').length,1);assert.match(document.getElementById("gold-balance").textContent,/19 bronze/);
 assert(document.querySelector('[data-market-action="buy"]').disabled);change("market-owned",true,"change");me.inventory.fur=0;render();assert.equal(document.querySelectorAll('[data-market-item]').length,0);
});
test("invalid quantities, insufficient stock and unsafe commerce disable actions",()=>{
 const {document,change,adventure,render}=setup();
 for(const value of ["0","1.5","51",""]){change("market-quantity",value);assert([...document.querySelectorAll('[data-market-action]')].every(b=>b.disabled));}
 change("market-quantity","4");assert(document.querySelector('[data-market-item="fur"] [data-market-action="sell"]').disabled);
 adventure.merchant.locked_reason="Ennemis à proximité";render();assert([...document.querySelectorAll('[data-market-action]')].every(b=>b.disabled));assert.match(document.getElementById("market-status").textContent,/Ennemis/);
});
test("bank payment first requests a single purchase permission then binds it to confirmation",()=>{
 const {document,adventure,change,calls,render}=setup();adventure.bank={funds:1000,large_purchase_bronze:200};change("market-quantity","3");
 const row=document.querySelector('[data-market-item="fur"]'),offer=row.querySelector(".bank-purchase");
 assert.match(offer.textContent,/Je vous autorise à prélever 15 argent sur mon compte pour cet achat/);
 assert.equal(calls.length,0);offer.click();
 assert.deepEqual(JSON.parse(JSON.stringify(calls[0])),["bank",{npc:"shop",operation:"authorize",item:"buy:fur",quantity:3,branch:"",unit_price:100}]);
 adventure.bank_permission={token:"once",npc:"shop",item:"buy:fur",quantity:3,unit_price:100};render();
 const accepted=document.querySelector('[data-market-item="fur"] .bank-purchase');
 assert.match(accepted.textContent,/Je conclus cet achat · 15 argent/);
 assert.equal(calls.length,1);accepted.click();
 assert.deepEqual(JSON.parse(JSON.stringify(calls[1])),["buy",{npc:"shop",item:"fur",quantity:3,unit_price:100,bank_permission:"once"}]);
});
