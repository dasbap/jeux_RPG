"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const net = require("node:net");
const {spawn, execFileSync} = require("node:child_process");
const {chromium} = require("../../../.ui-test/node_modules/playwright");
(async () => {
  const listener = net.createServer();
  await new Promise(resolve => listener.listen(0, "127.0.0.1", resolve));
  const port = listener.address().port;
  await new Promise(resolve => listener.close(resolve));
  const localEnv={...process.env};
  for(const key of Object.keys(localEnv))if(/REDIS|UPSTASH|TURSO|VERCEL|RPG_D1|KV_REST/.test(key))delete localEnv[key];
  const server = spawn(process.env.PYTHON || "python", ["-c", `import uvicorn; from jeuxRPG.multiplayer.realtime import create_app; uvicorn.run(create_app({'VERCEL_URL': '127.0.0.1:${port}'}), host='127.0.0.1', port=${port}, log_level='error')`], {stdio: ["ignore", "ignore", "pipe"],env:localEnv});
  let serverError = "";
  server.stderr.on("data", data => {serverError += data;});
  let browser;
  try {
    const base = `http://127.0.0.1:${port}`;
    for (let attempt = 0; attempt < 100; attempt++) {
      try { if ((await fetch(base + "/health")).ok) break; } catch {}
      if (server.exitCode !== null) throw new Error(serverError);
      await new Promise(resolve => setTimeout(resolve, 100));
    }
    browser = await chromium.launch({headless: true, ...(process.env.RPG_CHROMIUM_EXECUTABLE ? {executablePath:process.env.RPG_CHROMIUM_EXECUTABLE} : {})});
    const context = await browser.newContext();
    await context.route("https://cdn.jsdelivr.net/pyodide/v314.0.7/full/**", async route => {
      const name = path.basename(new URL(route.request().url()).pathname);
      const file = path.join(__dirname, "../../../.solo-test/node_modules/pyodide", name);
      const contentType = name.endsWith(".wasm") ? "application/wasm" : name.endsWith(".zip") ? "application/zip" : name.endsWith(".json") ? "application/json" : "text/javascript";
      await route.fulfill({status: 200, body: fs.readFileSync(file), contentType, headers: {"Access-Control-Allow-Origin": "*"}});
    });
    let apiCalls = 0;
    await context.route("**/api/**", route => {
      apiCalls++;
      if (new URL(route.request().url()).pathname === "/api/classes") return route.continue();
      return route.fulfill({status: 503, contentType: "application/json", body: JSON.stringify({error: "unavailable", message: "Moteur distant indisponible"})});
    });
    const page = await context.newPage();
    await page.addInitScript(() => {
      const NativeWorker = Worker;
      window.Worker = class extends NativeWorker { constructor(...args) {super(...args);window.recoveryWorker = this;} };
    });
    page.setDefaultTimeout(20000);
    page.on("console",message=>{if(message.text().startsWith("loading-trace:"))console.log(message.text());});
    await page.addInitScript(()=>{let last="";new MutationObserver(()=>{const title=document.getElementById("loading-title")?.textContent;if(title&&title!==last){last=title;console.info("loading-trace: "+title);}}).observe(document,{childList:true,subtree:true,characterData:true});});
    const errors = [];
    page.on("pageerror", error => errors.push(String(error)));
    page.on("console", message => {
      if (message.type() === "error" && /Content Security Policy|Traceback|Stat value must be an integer/.test(message.text())) errors.push(message.text());
    });
    const home = await page.goto(base);
    assert.equal(home.status(), 200);
    // A partially initialized real Worker must be discarded before a retry.
    await page.evaluate(() => {
      window.originalSoloFactory = createRpgSoloTransport;
      window.createRpgSoloTransport = async options => {
        const transport = await originalSoloFactory(options), request = transport.request;
        transport.request = (path, ...args) => path === "/api/classes" ? Promise.reject(new Error("Classes de test indisponibles")) : request(path, ...args);
        return transport;
      };
    });
    await page.locator("#solo-entry").click();
    await page.waitForFunction(() => !busy && document.getElementById("message").textContent.includes("Classes de test"), null, {timeout:60000});
    assert.equal(await page.evaluate(() => gameMode), "online");
    await page.evaluate(() => {window.createRpgSoloTransport = originalSoloFactory;});
    await page.locator("#solo-entry").click();
    await page.locator("#loading-screen").waitFor({state:"visible"});
    await page.screenshot({path:path.resolve(".data/loading-solo.png")});
    await page.locator("#characters:not([hidden])").waitFor({timeout: 60000});
    console.log("Solo engine ready");
    const before = apiCalls;
    await page.locator("#new-character-name").fill("Navigateur");
    await page.locator("#new-character-class").selectOption("Knight");
    await page.locator("#character-create button").click();
    await page.locator("#tutorial").click();
    await page.waitForFunction(() => Boolean(session?.tutorial), null, {timeout: 30000});
    console.log("First tutorial ready");
    const sessionId = await page.evaluate(() => session.id);
    console.log("Flushing save");await page.evaluate(() => soloTransport.flush());console.log("Save flushed");
    assert.equal(apiCalls, before);
    // Inject a fatal Worker error after a confirmed save and restart via the UI.
    await page.evaluate(() => recoveryWorker.dispatchEvent(new ErrorEvent("error", {message:"Injected worker crash", cancelable:true})));
    await page.waitForFunction(() => !soloTransport.connected && !document.getElementById("characters").hidden);
    await page.locator("#mode-solo").click();
    await page.waitForFunction(() => soloTransport.connected && !busy, null, {timeout:60000});
    await page.locator("[data-character]").first().click();
    await page.waitForFunction(expected => session?.id === expected, sessionId);
    console.log("Solo recovery: failed startup, released lock, worker crash and UI restart verified");
    // Resume a progressed save: the packaged boss has decimal stat bases.
    console.log("Reading save bytes");
    const saved = await page.evaluate(async () => {
      const db = await new Promise((resolve, reject) => {
        const request = indexedDB.open("jeux-rpg-solo", 1);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      try {
        return await new Promise((resolve, reject) => {
          const tx = db.transaction("saves", "readonly");
          const request = tx.objectStore("saves").get("game");
          tx.oncomplete = () => resolve(btoa(Array.from(new Uint8Array(request.result),byte=>String.fromCharCode(byte)).join("")));
          tx.onerror = () => reject(tx.error);
        });
      } finally { db.close(); }
    });
    console.log("Read save bytes",saved.length);
    const progressed = execFileSync(process.env.PYTHON || "python", ["-c", [
      "import json, sqlite3, sys",
      "db = sqlite3.connect(':memory:')",
      "db.deserialize(sys.stdin.buffer.read())",
      "row = db.execute('SELECT session_id, data FROM tutorials').fetchone()",
      "party = json.loads(row[1])",
      "party['seen_mobs'] = ['goblin', 'gobelin_boss']",
      "db.execute('UPDATE tutorials SET data=? WHERE session_id=?', (json.dumps(party), row[0]))",
      "db.commit()",
      "sys.stdout.buffer.write(db.serialize())",
      "db.close()"
    ].join("\n")], {input: Buffer.from(saved,"base64")});
    // Close the worker before replacing the fixture so autosave cannot overwrite it.
    console.log("Closing worker");await page.evaluate(() => soloTransport.close());console.log("Worker closed");
    await page.evaluate(async bytes => {
      const db = await new Promise((resolve, reject) => {
        const request = indexedDB.open("jeux-rpg-solo", 1);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      try {
        await new Promise((resolve, reject) => {
          const tx = db.transaction("saves", "readwrite");
          tx.objectStore("saves").put(Uint8Array.from(atob(bytes),char=>char.charCodeAt(0)), "game");
          tx.oncomplete = resolve;
          tx.onerror = () => reject(tx.error);
        });
      } finally { db.close(); }
    }, progressed.toString("base64"));
    await page.reload();
    await page.waitForFunction(expected => session?.id === expected && session.tutorial?.world?.bestiary.some(mob => mob.id === "gobelin_boss"), sessionId, {timeout: 60000});
    console.log("First save reloaded");
    const other = await context.newPage();
    await other.goto(base);

    await other.waitForFunction(() => document.getElementById("message").textContent.includes("autre onglet"));
    await other.close();
    await page.reload();
    await page.waitForFunction(expected => session?.id === expected, sessionId, {timeout: 60000});
    assert.equal(await page.evaluate(() => gameMode), "solo");
    assert.equal(await page.locator("#registration").isVisible(), false);
    await page.locator("#game-menu-toggle").click();
    await page.locator("#show-options").click();
    await page.locator("#choose-character-options").click();
    await page.locator("#characters:not([hidden])").waitFor();
    await page.locator("#rpg-journal").waitFor({state:"hidden"});
    assert.equal(await page.evaluate(()=>document.body.classList.contains("journal-visible")),false);
    console.log("Opening second character");
    const firstCharacter=await page.evaluate(()=>accountState.selected);
    await page.locator("#new-character-name").fill("Magicienne");
    await page.locator("#new-character-class").selectOption("Mage");
    await page.locator("#character-create button").click();
    await page.locator("#tutorial").waitFor({state:"visible"});
    await page.locator("#tutorial").click();
    await page.waitForFunction(first=>session?.tutorial&&session.id!==first,sessionId);
    const secondCharacter=await page.evaluate(()=>session.me),secondSession=await page.evaluate(()=>session.id);
    async function roster(){await page.locator("#game-menu-toggle").click();await page.locator("#choose-character-menu").click();await page.locator("#characters:not([hidden])").waitFor();}
    console.log("Second tutorial ready");
    await roster();assert.equal(await page.locator("[data-character]").count(),2);
    await page.locator(`[data-character="${firstCharacter}"]`).click();
    await page.waitForFunction(expected=>session?.id===expected,sessionId);
    assert.equal(await page.evaluate(()=>session.me),firstCharacter);
    await roster();await page.locator(`[data-character="${secondCharacter}"]`).click();
    await page.waitForFunction(expected=>session?.id===expected,secondSession);
    await page.evaluate(()=>soloTransport.flush());
    await page.reload();await page.locator("#characters:not([hidden])").waitFor({timeout:60000});
    await page.locator("#loading-screen").waitFor({state:"hidden"});
    assert.equal(await page.locator("[data-character]").count(),2);
    assert.equal(await page.locator(`[data-character="${secondCharacter}"]`).getAttribute("aria-pressed"),"true");
    const downloadEvent = page.waitForEvent("download");
    await page.locator("#solo-save-tools summary").click();
    await page.locator("#solo-export").click();
    const download = await downloadEvent, exported = fs.readFileSync(await download.path());
    assert(exported.length > 100);
    page.once("dialog", dialog => dialog.accept());
    await page.locator("#solo-save-file").setInputFiles({name:"broken.sqlite3",mimeType:"application/octet-stream",buffer:Buffer.from("broken")});
    await page.waitForFunction(()=>!busy&&/database|SQLite|sauvegarde/i.test(document.getElementById("message").textContent));
    assert.equal(await page.locator("[data-character]").count(),2);
    page.once("dialog", dialog => dialog.accept());
    await page.locator("#solo-save-file").setInputFiles({name:"backup.sqlite3",mimeType:"application/octet-stream",buffer:exported});
    await page.waitForFunction(()=>!busy&&document.getElementById("message").textContent.includes("Sauvegarde restaurée"));
    assert.equal(await page.locator("[data-character]").count(),2);
    page.once("dialog", dialog => dialog.accept());
    await page.locator("#solo-restore").click();
    await page.waitForFunction(()=>!busy&&document.getElementById("message").textContent.includes("Sauvegarde restaurée"));
    assert.equal(await page.locator("[data-character]").count(),2);
    console.log("Solo save UI: download, rejected import, valid import and previous-save restore verified");
    await page.screenshot({path:path.resolve(".data/solo-characters.png")});
    await page.setViewportSize({width:390,height:844});await page.screenshot({path:path.resolve(".data/solo-characters-mobile.png")});
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.setViewportSize({width:1280,height:900});
    await page.locator(`[data-character="${firstCharacter}"]`).click();
    await page.waitForFunction(expected=>session?.id===expected,sessionId);
    assert(await page.evaluate(()=>session.tutorial.world.bestiary.some(m=>m.id==="gobelin_boss")));
    await roster();
    await page.locator("#mode-online").click();
    await page.locator("#registration:not([hidden])").waitFor();
    // Isolate this check from the saved solo world in the main context.
    const storageContext = await browser.newContext();
    const storagePage = await storageContext.newPage();
    try {
      await storagePage.addInitScript(() => {
        for (const name of ["localStorage", "sessionStorage"]) Object.defineProperty(window, name, {get() {throw new DOMException("Storage denied", "SecurityError");}});
      });
      await storagePage.goto(base);
      await storagePage.locator("#storage-warning").waitFor();
      assert.equal(await storagePage.evaluate(() => document.querySelector("main").inert || false), false);
      assert.equal(await storagePage.evaluate(() => typeof switchGameMode), "function");
    } finally {await storageContext.close();}
    assert.deepEqual(errors, []);
    console.log("Navigateur : solo avec API 503, CSP WebAssembly, tutoriel, sauvegarde après rechargement, verrou entre onglets et retour en ligne vérifiés.");
  } catch(error){console.error("Browser step failed",error);throw error;} finally { if (browser) await browser.close(); server.kill(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
