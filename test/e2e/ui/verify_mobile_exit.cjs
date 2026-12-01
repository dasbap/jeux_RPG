"use strict";
const {test} = require("node:test"), assert = require("node:assert/strict"), fs = require("node:fs"), vm = require("node:vm");
const {JSDOM} = require("../../../.ui-test/node_modules/jsdom");
test("Android save picker transfers binary files and reports cancel and write failure", async () => {
  const dom=new JSDOM('<main></main>',{url:"https://mobile.test",runScripts:"outside-only"}),w=dom.window;
  const sent=[];
  w.fetch=async()=>{};w.Request=Request;w.Response=Response;
  w.rpgNativeApi={postMessage:raw=>sent.push(JSON.parse(raw))};
  const reply=result=>w.rpgNativeApi.onmessage({data:JSON.stringify({id:sent.at(-1).id,...result})});
  try {
    vm.runInContext(fs.readFileSync("android/mobile_bridge.js","utf8"),dom.getInternalVMContext());
    const bytes=Uint8Array.from([0,255,1,127,80]);
    const exporting=w.rpgSaveFiles.exportSave(bytes);
    assert.equal(sent.at(-1).type,"save_export");
    assert.deepEqual(Buffer.from(sent.at(-1).data,"base64"),Buffer.from(bytes));
    reply({cancelled:true});assert.equal(await exporting,false);
    const importing=w.rpgSaveFiles.importSave();
    assert.equal(sent.at(-1).type,"save_import");
    reply({data:Buffer.from(bytes).toString("base64")});
    assert.deepEqual(Buffer.from(await importing),Buffer.from(bytes));
    const failed=w.rpgSaveFiles.exportSave(bytes);
    reply({error:"Disk full"});await assert.rejects(failed,/Disk full/);
  } finally {w.close();}
});
test("Android back preserves the game on save failure and retries on the next press", async () => {
  const dom = new JSDOM('<main><p id="message"></p></main>', {url: "https://mobile.test", runScripts: "outside-only"}), w = dom.window;
  const sent = []; let fail = true, writes = 0;
  w.fetch = async () => {}; w.Request = Request; w.Response = Response;
  w.rpgNativeApi = {postMessage: raw => sent.push(JSON.parse(raw))};
  w.soloTransport = {flush: async () => {writes++; if (fail) throw new Error("quota exceeded");}};
  w.message = text => {w.document.getElementById("message").textContent = text;};
  try {
    vm.runInContext(fs.readFileSync("android/mobile_bridge.js", "utf8"), dom.getInternalVMContext());
    await w.rpgMobile.exit();
    assert.equal(sent.length, 0); assert.match(w.document.getElementById("message").textContent, /sauvegarde/i);
    fail = false; await w.rpgMobile.exit();
    assert.equal(writes, 2); assert.deepEqual(sent, [{type: "finish"}]);
  } finally {w.close();}
});

test("repeated Android back presses wait for one save and finish only once", async () => {
  const dom = new JSDOM('<main><p id="message"></p></main>', {url: "https://mobile.test", runScripts: "outside-only"}), w = dom.window;
  const sent = []; let complete, writes = 0;
  w.fetch = async () => {}; w.Request = Request; w.Response = Response;
  w.rpgNativeApi = {postMessage: raw => sent.push(JSON.parse(raw))};
  w.soloTransport = {flush: () => {writes++;return new Promise(resolve => {complete=resolve;});}};
  try {
    vm.runInContext(fs.readFileSync("android/mobile_bridge.js", "utf8"), dom.getInternalVMContext());
    const first = w.rpgMobile.exit(), second = w.rpgMobile.exit();
    assert.equal(writes, 1); assert.equal(sent.length, 0);
    complete(); await Promise.all([first, second]);
    assert.deepEqual(sent, [{type: "finish"}]);
  } finally {w.close();}
});
