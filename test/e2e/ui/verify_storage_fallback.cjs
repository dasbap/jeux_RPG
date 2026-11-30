"use strict";
const {test} = require("node:test"), assert = require("node:assert/strict"), fs = require("node:fs");
const {JSDOM} = require("../../../.ui-test/node_modules/jsdom");

for (const blocked of ["localStorage", "sessionStorage"]) {
  test(`${blocked} denial preserves startup, preferences and session token deletion`, async () => {
    const dom = new JSDOM(fs.readFileSync("jeuxRPG/multiplayer/web/index.html", "utf8"), {url: "https://storage.test", runScripts: "outside-only"});
    const w = dom.window;
    w.setTimeout = () => 1; w.setInterval = () => 1;
    w.fetch = async () => ({ok: true, json: async () => []});
    Object.defineProperty(w, blocked, {get() { throw new w.DOMException("Storage denied", "SecurityError"); }});
    try {
      assert.doesNotThrow(() => w.eval(require("../support/client_source.cjs")() + ";window.storageTest={remember, read:()=>token};"));
      const local = w.RPGStorage.local, session = w.RPGStorage.session;
      local.setItem("favorite", "heal"); assert.equal(local.getItem("favorite"), "heal");
      session.setItem("rpg-token", "private"); session.removeItem("rpg-token");
      assert.equal(session.getItem("rpg-token"), null);
      assert.match(w.document.getElementById("storage-warning").textContent, /session|stockage/i);
    } finally { w.close(); }
  });
}

test("a quota failure retains cached values in memory without resurrecting deleted tokens", () => {
  const dom = new JSDOM('<main><p id="message"></p></main>', {url: "https://storage.test", runScripts: "outside-only"}), w = dom.window;
  w.localStorage.setItem("existing", "saved");
  try {
    w.eval(fs.readFileSync("jeuxRPG/multiplayer/web/app_core.js", "utf8"));
    const storage = w.RPGStorage.local;
    assert.equal(storage.getItem("existing"), "saved");
    w.Storage.prototype.setItem = () => { throw new w.DOMException("Full", "QuotaExceededError"); };
    storage.setItem("new", "value");
    assert.equal(storage.getItem("existing"), "saved");
    assert.equal(storage.getItem("new"), "value");
    storage.removeItem("existing"); assert.equal(storage.getItem("existing"), null);
  } finally { w.close(); }
});
