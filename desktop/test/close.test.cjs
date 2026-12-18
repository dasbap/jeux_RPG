"use strict";
const {test} = require("node:test"), assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path"), vm = require("node:vm");
const {EventEmitter} = require("node:events");
const tick = () => new Promise(resolve => setImmediate(resolve));

async function setup(flush) {
  let window;
  const timers = new Map(), dialogs = [], answers = [];
  let timerId = 0;
  class Window extends EventEmitter {
    constructor() {
      super(); window = this; this.closed = false;
      this.webContents = Object.assign(new EventEmitter(), {setWindowOpenHandler() {}, executeJavaScript: () => flush()});
    }
    close() { let prevented = false; this.emit("close", {preventDefault() { prevented = true; }}); if (!prevented) this.closed = true; }
    isDestroyed() { return this.closed; }
    async loadURL() {}
  }
  const profile = Object.assign(new EventEmitter(), {setPermissionRequestHandler() {}, setPermissionCheckHandler() {},
    protocol: {handle() {}}, webRequest: {onBeforeRequest() {}, onBeforeSendHeaders() {}}});
  const app = Object.assign(new EventEmitter(), {setName() {}, setPath() {}, getPath: () => "/fixture", requestSingleInstanceLock: () => true,
    whenReady: () => Promise.resolve(), quit() {}, exit() {}});
  const electron = {app, BrowserWindow: Window, Menu: {buildFromTemplate: value => value, setApplicationMenu() {}},
    dialog: {showErrorBox() {}, showMessageBox: async (_window, options) => {dialogs.push(options); return {response: answers.shift() ?? 1};}},
    protocol: {registerSchemesAsPrivileged() {}}, session: {fromPartition: () => profile}};
  const context = {process: {env: {}}, __dirname: path.resolve("desktop"), URL, console,
    setTimeout: fn => {const id = ++timerId; timers.set(id, fn); return id;}, clearTimeout: id => timers.delete(id),
    require: name => name === "electron" ? electron : name === "node:path" ? path : name === "./runtime.cjs" ? {APP_ORIGIN: "rpg://client", createHandler() {}} : name === "./assets/manifest.json" ? {server: "https://fixture.test"} : name === "./save_store.cjs" ? require("../save_store.cjs") : require(name)};
  vm.runInNewContext(fs.readFileSync("desktop/main.cjs", "utf8"), context);
  await tick();
  return {window, profile, timers, dialogs, answers, timeout() { const callbacks = [...timers.values()]; timers.clear(); for (const fn of callbacks) fn(); }};
}

test("desktop permits only bounded local solo exports through a save dialog", async () => {
  const s = await setup(async () => {});
  for (const fixture of [
    {url:"blob:rpg://client/id",name:"jeux-rpg-solo-2026-11-25.sqlite3",size:4096,allowed:true},
    {url:"blob:rpg://client/id",name:"jeux-rpg-online-vers-solo.sqlite3",size:4096,allowed:true},
    {url:"blob:rpg://client/id",name:"jeux-rpg-online-vers-solo.sqlite3",size:32*1024*1024,allowed:true},
    {url:"blob:rpg://client.evil/id",name:"jeux-rpg-online-vers-solo.sqlite3",size:4096},
    {url:"blob:rpg://client/id",name:"../jeux-rpg-online-vers-solo.sqlite3",size:4096},
    {url:"blob:rpg://client/id",name:"jeux-rpg-online-vers-solo.sqlite3",size:0},
    {url:"blob:rpg://client/id",name:"jeux-rpg-online-vers-solo.sqlite3",size:32*1024*1024+1},
    {url:"https://evil.test/save",name:"jeux-rpg-solo-2026-11-25.sqlite3",size:4096},
    {url:"blob:rpg://client/id",name:"game.exe",size:4096},
    {url:"blob:rpg://client/id",name:"jeux-rpg-solo-2026-11-25.sqlite3",size:33*1024*1024},
  ]) {
    let blocked=false,options;
    s.profile.emit("will-download",{preventDefault(){blocked=true;}},{getURL:()=>fixture.url,getFilename:()=>fixture.name,getTotalBytes:()=>fixture.size,setSaveDialogOptions(value){options=value;}},s.window.webContents);
    assert.equal(!blocked,Boolean(fixture.allowed));
    if(fixture.allowed)assert.equal(options.title,"Exporter la sauvegarde solo");
  }
});

test("desktop waits for a confirmed save, including repeated close clicks", async () => {
  let complete;
  const s = await setup(() => new Promise(resolve => {complete = resolve;}));
  s.window.close(); s.window.close();
  assert.equal(s.window.closed, false);
  complete(); await tick();
  assert.equal(s.window.closed, true);
  assert.equal(s.timers.size, 0);
});

test("failed desktop save keeps the window open and a later close can retry", async () => {
  let fail = true;
  const s = await setup(async () => {if (fail) throw new Error("disk full");});
  s.window.close(); await tick();
  assert.equal(s.window.closed, false);
  assert.equal(s.dialogs.length, 1);
  assert.equal(s.dialogs[0].defaultId, 1);
  fail = false; s.window.close(); await tick();
  assert.equal(s.window.closed, true);
});

test("desktop save timeout keeps the window open and consumes late rejection", async () => {
  let reject;
  const s = await setup(() => new Promise((_resolve, fail) => {reject = fail;}));
  s.window.close(); s.timeout(); await tick();
  assert.equal(s.window.closed, false);
  assert.equal(s.dialogs.length, 1);
  reject(new Error("late failure")); await tick();
  assert.equal(s.window.closed, false);
});

test("desktop retries from the error dialog and only forces close on explicit choice", async () => {
  let attempts = 0;
  const s = await setup(async () => {if (++attempts === 1) throw new Error("temporary");});
  s.answers.push(0); s.window.close(); await tick(); await tick();
  assert.equal(attempts, 2); assert.equal(s.window.closed, true);
  const forced = await setup(async () => {throw new Error("failed");});
  forced.answers.push(2); forced.window.close(); await tick();
  assert.equal(forced.window.closed, true);
  assert.equal(forced.dialogs.length, 1);
});
