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
