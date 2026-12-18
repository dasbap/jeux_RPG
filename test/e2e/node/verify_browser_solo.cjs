"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const {execFileSync} = require("node:child_process");
const {indexedDB} = require("../../../.solo-test/node_modules/fake-indexeddb");
const {loadPyodide} = require("../../../.solo-test/node_modules/pyodide/pyodide.js");
const archive = execFileSync(process.env.PYTHON || "python", ["-c", "import sys; from jeuxRPG.multiplayer.browser_solo_assets import engine_archive; sys.stdout.buffer.write(engine_archive())"]);
let requests = 0;
function worker() {
  let nextId = 0;
  const pending = new Map(), timers = [], notices = [];
  const context = {indexedDB, Uint8Array, Promise, JSON, Date, console,
    loadPyodide: () => loadPyodide(),
    fetch: async url => { requests++; assert.equal(url, "/solo-engine.zip"); return {ok: true, arrayBuffer: async () => new Uint8Array(archive).buffer}; },
    setInterval: (fn, delay) => timers.push({fn, delay}),
    postMessage(message) {
      if (message.type === "recovered") notices.push(message.message);
      const task = pending.get(message.id);
      if (!task) return;
      pending.delete(message.id);
      if (message.error) task.reject(new Error(message.error)); else task.resolve(message.result);
    }
  };
  vm.createContext(context);
  const source = fs.readFileSync("jeuxRPG/multiplayer/web/solo_worker.js", "utf8");
  const loaderImport = 'const {loadPyodide} = await import("https://cdn.jsdelivr.net/pyodide/v314.0.7/full/pyodide.mjs");';
  assert(source.includes(loaderImport));
  vm.runInContext(source.replace(loaderImport, ""), context);
  context.failWrites=false;
  vm.runInContext('const actualTransaction = transaction; transaction = (mode, operation) => failWrites && mode === "readwrite" ? Promise.reject(new Error("quota exceeded")) : actualTransaction(mode, operation);',context);
  return {notices, rejectWrites(value){context.failWrites=value;}, send(type, payload) { const id = ++nextId; return new Promise((resolve, reject) => { pending.set(id, {resolve, reject}); context.onmessage({data: {id, type, payload}}); }); }};
}
async function stored(operation) {
  const db = await new Promise((resolve,reject) => {
    const open=indexedDB.open("jeux-rpg-solo",1); open.onsuccess=()=>resolve(open.result);open.onerror=()=>reject(open.error);
  });
  try { return await new Promise((resolve,reject)=>{
    const tx=db.transaction("saves","readwrite"), request=operation(tx.objectStore("saves"));
    tx.oncomplete=()=>resolve(request.result);tx.onabort=tx.onerror=()=>reject(tx.error);
  }); } finally { db.close(); }
}
(async () => {
  const first = worker();
  await first.send("init");
  const account = await first.send("request", {path: "/api/account/character", body: {action: "create", name: "Navigateur", class_name: "Knight"}});
  assert.equal(account.status, 200);
  const token = account.body.token;
  const before = requests;
  const tutorial = await first.send("request", {path: "/api/commands", token, body: {request_id: "browser-solo-test", action: "tutorial", params: {field_mode: true}}});
  assert.equal(tutorial.status, 200);
  assert(tutorial.body.session.tutorial);
  await first.send("flush");
  assert.equal(requests, before, "Le jeu solo ne doit effectuer aucun appel serveur");
  const second = worker();
  await second.send("init");
  const restored = await second.send("request", {path: "/api/account/me"});
  assert.equal(restored.body.token, token);
  const state = await second.send("request", {path: "/api/state", token});
  assert.equal(state.body.session.id, tutorial.body.session.id);
  const exported = await second.send("export");
  assert(exported.byteLength > 100);
  await assert.rejects(second.send("import", new Uint8Array([1,2,3])), /database|SQLite|sauvegarde/i);
  assert.equal((await second.send("request", {path:"/api/account/me"})).body.token,token);
  assert.deepEqual(Buffer.from(await stored(store=>store.get("game"))),Buffer.from(exported));
  await second.send("import", exported);
  assert.equal((await second.send("request",{path:"/api/account/me"})).body.token,token);
  await stored(store=>store.put(new Uint8Array([1,2,3]),"game"));
  const third=worker();
  await third.send("init");
  assert.equal(third.notices.length,1);
  assert.equal((await third.send("request", {path:"/api/account/me"})).body.token,token);
  assert.equal((await stored(store=>store.get("damaged"))).byteLength,3);
  await third.send("flush");
  await third.send("restore");
  assert.equal((await third.send("request", {path:"/api/account/me"})).body.token,token);
  const singleCharacter = await third.send("export");
  await third.send("request",{path:"/api/account/character",body:{action:"create",name:"Seconde",class_name:"Mage"}});
  await third.send("import",singleCharacter);
  assert.equal((await third.send("request",{path:"/api/account/me"})).body.characters.length,1);
  await third.send("restore");
  assert.equal((await third.send("request",{path:"/api/account/me"})).body.characters.length,2,"Reading the imported roster must not erase the previous save");
  const rosterBeforeDelete = await third.send("request", {path:"/api/account/me"});
  const selectedBeforeDelete = rosterBeforeDelete.body.selected;
  const otherCharacter = rosterBeforeDelete.body.characters.find(character => character.id !== selectedBeforeDelete);
  assert(otherCharacter, "Two solo characters must be independently removable");
  const afterOtherDelete = await third.send("request", {path:"/api/account/character", body:{action:"delete", player_id:otherCharacter.id}});
  assert.equal(afterOtherDelete.body.characters.length, 1);
  assert.equal(afterOtherDelete.body.selected, selectedBeforeDelete);
  assert.equal(afterOtherDelete.body.token, rosterBeforeDelete.body.token);
  const afterSelectedDelete = await third.send("request", {path:"/api/account/character", body:{action:"delete", player_id:selectedBeforeDelete}});
  assert.equal(afterSelectedDelete.body.characters.length, 0);
  assert.equal(afterSelectedDelete.body.token, "");
  const valid = await third.send("export");
  const bloated=execFileSync(process.env.PYTHON||"python",["-c","import sys,sqlite3; db=sqlite3.connect(':memory:',isolation_level=None); db.deserialize(sys.stdin.buffer.read()); db.execute('CREATE TABLE obsolete_cache(data BLOB)'); db.execute('INSERT INTO obsolete_cache VALUES(zeroblob(35651584))'); db.execute('DROP TABLE obsolete_cache'); sys.stdout.buffer.write(db.serialize())"],{input:Buffer.from(valid),maxBuffer:64*1024*1024});
  assert(bloated.byteLength>32*1024*1024);
  await stored(store=>store.put(new Uint8Array(bloated),"game"));
  const compacted=worker();
  await compacted.send("init");
  assert.deepEqual((await compacted.send("request",{path:"/api/account/me"})).body,(await third.send("request",{path:"/api/account/me"})).body);
  await compacted.send("flush");
  assert((await stored(store=>store.get("game"))).byteLength<32*1024*1024,"A legacy save with free pages must reopen and persist compactly in real WebAssembly");
  third.rejectWrites(true);
  await assert.rejects(third.send("request",{path:"/api/account/character",body:{action:"create",name:"Secours",class_name:"Priest"}}),/quota/);
  const rescued = await third.send("export");
  const count=execFileSync(process.env.PYTHON||"python",["-c","import sys,sqlite3; db=sqlite3.connect(':memory:'); db.deserialize(sys.stdin.buffer.read()); print(db.execute('SELECT count(*) FROM browser_characters').fetchone()[0])"],{input:Buffer.from(rescued)});
  assert.equal(String(count).trim(),"1","Export must rescue the newly created character when IndexedDB rejects writes");
  third.rejectWrites(false);
  await third.send("import",valid);
  await stored(store=>store.delete("game"));
  const missing=worker();
  await missing.send("init");
  assert.equal(missing.notices.length,1);
  assert.equal((await missing.send("request",{path:"/api/account/me"})).body.characters.length,1,"A missing primary save must recover the previous adventure instead of creating an empty game");
  const future=execFileSync(process.env.PYTHON||"python",["-c","import sys,sqlite3; db=sqlite3.connect(':memory:',isolation_level=None); db.deserialize(sys.stdin.buffer.read()); db.execute('UPDATE schema_version SET version=999 WHERE id=1'); sys.stdout.buffer.write(db.serialize())"],{input:Buffer.from(valid)});
  await stored(store=>store.put(new Uint8Array(future),"game"));
  const fourth=worker();
  await assert.rejects(fourth.send("init"),/Base plus récente/);
  assert.deepEqual(Buffer.from(await stored(store=>store.get("game"))),future,"A newer save must remain untouched instead of falling back to an older version");
  console.log("Solo WebAssembly : création, tutoriel, sauvegarde IndexedDB et restauration vérifiés ; aucun appel API pendant le jeu.");
})().catch(error => {console.error(String(error).slice(-5000)); process.exitCode = 1;});
