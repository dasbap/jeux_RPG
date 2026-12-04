"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm"),{test}=require("node:test"),{JSDOM}=require("../../../.ui-test/node_modules/jsdom");
function setup(){
 const {window}=new JSDOM(fs.readFileSync("jeuxRPG/multiplayer/web/index.html","utf8")),document=window.document,calls=[],downloads=[],messages=[];
 const context=vm.createContext({document,Uint8Array,Blob,atob:window.atob.bind(window),setTimeout,clearTimeout,$:id=>document.getElementById(id),busy:false,gameMode:"online",token:"online-token",accountState:{selected:"hero",characters:[{id:"hero",name:"Aurore"}]},restoreSolo:false,rpgLocalStorage:{getItem:()=>"online"},message:(...args)=>messages.push(args),rpgSaveFiles:{exportSave:async bytes=>{downloads.push(Array.from(bytes));return true;}},api:async(...args)=>{calls.push(args);return {filename:"online.sqlite3",data:Buffer.from("SQLite format 3\0").toString("base64")};}});
 vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/app_modes.js","utf8"),context);
 return {context,document,calls,downloads,messages};
}
const settle=()=>new Promise(resolve=>setImmediate(resolve));
test("local save import is only available in solo save tools",()=>{
 const {document}=setup();
 assert.equal(document.querySelector("#registration #solo-import-start"),null);
 assert(document.querySelector("#solo-save-tools #solo-import"));
 assert.match(document.querySelector("#solo-save-tools p").textContent,/ne peuvent pas être transférées vers un compte en ligne/i);
});
test("online export downloads the selected character using a read-only request",async()=>{
 const {context,document,calls,downloads,messages}=setup();context.updateSaveTools();
 const button=document.getElementById("online-export");assert(button&&!button.disabled);assert.equal(document.getElementById("online-save-tools").hidden,false);
 assert.match(document.getElementById("online-save-character").textContent,/Aurore/);
 button.click();await settle();assert.deepEqual(calls,[["/api/account/export-solo"]]);assert.deepEqual(downloads,[Array.from(Buffer.from("SQLite format 3\0"))]);assert.equal(context.gameMode,"online");assert.equal(context.busy,false);assert.match(messages.at(-1)[0],/solo/i);
});
test("solo mode hides online export and cannot upload a local save",async()=>{
 const {context,document,calls}=setup();context.gameMode="solo";context.updateSaveTools();assert(document.getElementById("online-save-tools").hidden);assert(document.getElementById("online-export").disabled);
 await context.exportOnlineSave();assert.equal(calls.length,0);
});
test("export errors release controls and do not modify a local save",async()=>{
 const {context,document,downloads,messages}=setup();context.api=async()=>{throw Error("Connexion interrompue");};context.updateSaveTools();await context.exportOnlineSave();
 assert.equal(context.busy,false);assert.equal(downloads.length,0);assert.match(messages.at(-1)[0],/Connexion interrompue/);assert.equal(document.getElementById("online-export").disabled,false);
 context.accountState.selected=null;context.updateSaveTools();assert(document.getElementById("online-export").disabled);
});
