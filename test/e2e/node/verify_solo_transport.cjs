"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

function setup({stallInit = false} = {}) {
  let locked = false;
  const workers = [];
  const timers = new Map(); let timerId = 0;
  class Worker {
    constructor() { this.messages = []; workers.push(this); }
    postMessage(message) {
      this.messages.push(message);
      if (message.type === "init" && !stallInit || message.type === "flush") queueMicrotask(() => this.reply(message, true));
    }
    reply(message, result) { this.onmessage({data: {id: message.id, result}}); }
    terminate() { this.terminated = true; }
  }
  const context = {Worker, Response, DOMException,
    setTimeout: fn => {const id=++timerId;timers.set(id,fn);return id;}, clearTimeout: id => timers.delete(id),
    document: {querySelector: () => null}, navigator: {locks: {request: async (_name, _options, action) => {
      if (locked) return action(null);
      locked = true;
      try { return await action({}); } finally { locked = false; }
    }}}};
  vm.createContext(context);
  vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/solo_transport.js", "utf8"), context);
  return {create: () => context.createRpgSoloTransport(), workers, timers, locked: () => locked};
}

test("a worker crash rejects pending and future work, releases the lock and allows restart", async () => {
  const s = setup(), transport = await s.create(), worker = s.workers[0];
  const pending = transport.request("/api/state");
  const rejection = assert.rejects(pending, /crash/);
  worker.onerror({message: "worker crash"});
  await rejection;
  assert.equal(transport.connected, false);
  assert.equal(worker.terminated, true);
  await assert.rejects(transport.request("/api/state"), /crash|interrompu|fermé/);
  await assert.rejects(transport.flush(), /crash|interrompu|fermé/);
  await transport.close();
  assert.equal(s.locked(), false);
  const restarted = await s.create();
  assert.equal(restarted.connected, true);
  await restarted.close();
});

test("aborting a sent request ends only that wait and ignores its late response", async () => {
  const s = setup(), transport = await s.create(), worker = s.workers[0];
  const controller = new AbortController();
  const pending = transport.request("/api/state", {signal: controller.signal});
  const sent = worker.messages.at(-1);
  const observed = pending.then(() => "resolved", error => error.name);
  controller.abort();
  assert.equal(await Promise.race([observed, new Promise(resolve => setTimeout(() => resolve("pending"), 40))]), "AbortError");
  worker.reply(sent, {status: 200, body: {old: true}});
  const next = transport.request("/api/state");
  worker.reply(worker.messages.at(-1), {status: 200, body: {ok: true}});
  assert.deepEqual(await (await next).json(), {ok: true});
  await transport.close();
});

test("an already aborted request is never sent and normal close flushes first", async () => {
  const s = setup(), transport = await s.create(), worker = s.workers[0];
  const controller = new AbortController(); controller.abort();
  await assert.rejects(transport.request("/api/state", {signal: controller.signal}), {name: "AbortError"});
  assert.equal(worker.messages.length, 1);
  await transport.close();
  assert.equal(worker.messages.at(-1).type, "flush");
  assert.equal(worker.terminated, true);
  assert.equal(s.locked(), false);
});

test("a save failure prevents a normal close and permits retry", async () => {
  const s = setup(), transport = await s.create(), worker = s.workers[0];
  const original = worker.postMessage.bind(worker);
  worker.postMessage = message => queueMicrotask(() => worker.onmessage({data: {id: message.id, error: "quota exceeded"}}));
  await assert.rejects(transport.close(), /quota/);
  assert.equal(transport.connected, true);
  assert.equal(s.locked(), true);
  worker.postMessage = original;
  await transport.close();
  assert.equal(s.locked(), false);
});

test("a silent initialization timeout releases the solo lock instead of hanging forever", async () => {
  const s = setup({stallInit:true}), starting = s.create();
  const rejection = assert.rejects(starting, /chargement|lent|délai/i);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(s.timers.size, 1);
  for(const timeout of [...s.timers.values()])timeout();
  await rejection;
  assert.equal(s.workers[0].terminated, true);
  assert.equal(s.locked(), false);
  assert.equal(s.timers.size, 0);
});

test("desktop migration resumes after interruption between backup and primary writes", async () => {
  const legacy = new Map([
    ["game", new Uint8Array([2])],
    ["previous", new Uint8Array([1])],
  ]);
  const native = new Map();
  let interrupted = true;
  const indexedDB = {open() {
    const request = {result: {
      transaction() {
        const tx = {objectStore: () => ({
          get: key => ({result: legacy.get(key)}),
          put: (value, key) => legacy.set(key, value),
          delete: key => legacy.delete(key),
        })};
        queueMicrotask(() => tx.oncomplete());
        return tx;
      },
      close() {},
    }};
    queueMicrotask(() => request.onsuccess());
    return request;
  }};
  const fetch = async (url, options) => {
    const key = url.split("/").at(-1);
    if (options.method !== "POST") {
      return native.has(key) ? new Response(native.get(key)) : new Response(null, {status: 404});
    }
    if (key === "game" && interrupted) return new Response(null, {status: 500});
    native.set(key, options.body);
    return new Response();
  };
  const open = () => {
    const context = vm.createContext({location: {protocol: "rpg:"}, fetch, indexedDB, onmessage: null, Uint8Array, setInterval: () => {}});
    vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/solo_worker.js", "utf8"), context);
    return context.openStorage();
  };

  await assert.rejects(open(), /Écriture/);
  assert.deepEqual(native.get("previous"), legacy.get("previous"));
  assert.equal(native.has("game"), false);
  interrupted = false;
  await open();
  assert.deepEqual(native.get("game"), legacy.get("game"));

  native.delete("game");
  await open();
  assert.equal(native.has("game"), false);
});

test("reset replaces the active solo database and clears its recovery copies", async () => {
  const local = new Map([
    ["game", new Uint8Array([9])],
    ["previous", new Uint8Array([8])],
    ["damaged", new Uint8Array([7])],
  ]);
  const empty = new Uint8Array([1]);
  const context = vm.createContext({onmessage: null, setInterval: () => {}, local, empty});
  vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/solo_worker.js", "utf8"), context);
  await vm.runInContext(`
    let replaced = false;
    loadSaved = bytes => { if (bytes !== null) throw new Error("Old save loaded"); };
    snapshot = () => empty;
    selectCandidate = () => { replaced = true; activeToken = ""; subscribed = false; };
    transaction = async (_mode, action) => action(local);
    local.put = (bytes, key) => local.set(key, bytes);
    dirty = true;
    activeToken = "old";
    subscribed = true;
    resetSave().then(() => save());
  `, context);
  assert.deepEqual([...local], [["game", empty]]);
  assert.equal(vm.runInContext('replaced && !dirty && !subscribed && activeToken === ""', context), true);
});

test("failed native reset leaves the legacy copy and active game untouched", async () => {
  const calls = [];
  const context = vm.createContext({
    location: {protocol: "rpg:"}, calls, onmessage: null, setInterval: () => {},
    fetch: async (url, options) => {
      calls.push([url, options.method]);
      return new Response(null, {status: 500});
    },
  });
  vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/solo_worker.js", "utf8"), context);
  await assert.rejects(vm.runInContext(`
    loadSaved = () => {};
    snapshot = () => "empty";
    clearLegacyStorage = async () => { calls.push("clear"); };
    selectCandidate = () => { calls.push("select"); };
    python = {runPython: () => { calls.push("close candidate"); }};
    resetSave();
  `, context), /AppData/);
  assert.deepEqual(calls, [["/local-save/reset", "POST"], "close candidate"]);
});
