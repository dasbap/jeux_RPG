"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const {test} = require("node:test");

function load() {
  const context = vm.createContext({navigator: {}});
  vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/browser_storage.js", "utf8"), context);
  return context.requestRpgStoragePersistence;
}

test("browser storage permission is requested explicitly and quota information is returned", async () => {
  const request = load();
  let calls = 0;
  const result = await request({
    persist: async () => { calls += 1; return true; },
    persisted: async () => true,
    estimate: async () => ({usage: 120, quota: 1000}),
  });
  assert.equal(calls, 1);
  assert.deepEqual({...result}, {
    supported: true,
    granted: true,
    persisted: true,
    usage: 120,
    quota: 1000,
  });
});

test("browser storage denial is reported without claiming durability", async () => {
  const request = load();
  const result = await request({
    persist: async () => false,
    persisted: async () => false,
    estimate: async () => ({usage: 50, quota: 500}),
  });
  assert.equal(result.granted, false);
  assert.equal(result.persisted, false);
});

test("unsupported browsers are reported without attempting persistence", async () => {
  const request = load();
  assert.deepEqual({...await request({})}, {
    supported: false,
    granted: false,
    persisted: false,
    usage: null,
    quota: null,
  });
});
