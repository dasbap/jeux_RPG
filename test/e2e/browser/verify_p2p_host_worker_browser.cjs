"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const {execFileSync} = require("node:child_process");
const {chromium, firefox} = require("../../../.ui-test/node_modules/playwright");

const browserName = process.env.PLAYWRIGHT_BROWSER || "chromium";
const browserType = {chromium, firefox}[browserName];
if (!browserType) throw new Error("Navigateur Playwright non pris en charge.");

const workerSource = fs.readFileSync(
  "jeuxRPG/multiplayer/web/p2p_host_worker.js",
);
const engineArchive = execFileSync(
  process.env.PYTHON || "python",
  [
    "-c",
    "import sys; from jeuxRPG.multiplayer.browser_solo_assets import engine_archive; sys.stdout.buffer.write(engine_archive())",
  ],
);

const server = http.createServer((request, response) => {
  if (request.url.startsWith("/p2p_host_worker.js")) {
    response.writeHead(200, {
      "Content-Type": "text/javascript; charset=utf-8",
      "Content-Security-Policy": "default-src 'none'; script-src 'self' 'wasm-unsafe-eval' https://cdn.jsdelivr.net/pyodide/v314.0.7/full/; connect-src 'self' https://cdn.jsdelivr.net/pyodide/v314.0.7/full/; worker-src 'self'; base-uri 'none'",
    });
    response.end(workerSource);
    return;
  }
  if (request.url === "/solo-engine.zip") {
    response.writeHead(200, {"Content-Type": "application/zip"});
    response.end(engineArchive);
    return;
  }
  response.writeHead(200, {"Content-Type": "text/html; charset=utf-8"});
  response.end("<!doctype html><meta charset=utf-8><title>P2P host test</title>");
});

async function connect(page, origin, runtimeId) {
  await page.goto(origin);
  await page.evaluate(runtimeId => {
    const shared = new SharedWorker(`/p2p_host_worker.js?runtime=${runtimeId}`);
    const port = shared.port;
    const pending = new Map();
    let sequence = 0;
    port.addEventListener("message", ({data}) => {
      const task = pending.get(data.id);
      if (!task) return;
      pending.delete(data.id);
      task.resolve(data.result);
    });
    port.start();
    window.p2pPort = port;
    window.p2pSend = (type, payload = {}) => {
      const id = ++sequence;
      return new Promise(resolve => {
        pending.set(id, {resolve});
        port.postMessage({id, type, payload});
      });
    };
  }, runtimeId);
}

async function send(page, type, payload) {
  return page.evaluate(
    ({messageType, messagePayload}) => window.p2pSend(messageType, messagePayload),
    {messageType: type, messagePayload: payload},
  );
}

(async () => {
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const address = server.address();
  const origin = `http://127.0.0.1:${address.port}/`;
  const browser = await browserType.launch({headless: true});
  try {
    const context = await browser.newContext();
    const firstPage = await context.newPage();
    await connect(firstPage, origin, "first");
    const registered = await send(firstPage, "register", {
      client_id: "browser-p2p-client",
      name: "Client navigateur",
      class_name: "Knight",
    });
    assert.equal(registered.status, 200);
    const createStarted = performance.now();
    const created = await send(firstPage, "command", {
      request_id: "browser-p2p-create",
      action: "create",
      params: {},
    });
    const createLatencyMs = performance.now() - createStarted;
    assert.equal(created.status, 200);
    const sessionId = created.body.session.id;
    const revision = created.body.session.revision;
    const resumeToken = registered.body.resume_token;
    await firstPage.evaluate(() => window.p2pPort.close());
    await firstPage.close();

    const restartedPage = await context.newPage();
    await connect(restartedPage, origin, "restarted");
    const resumeStarted = performance.now();
    const resumed = await send(restartedPage, "resume", {
      client_id: "browser-p2p-client",
      resume_token: resumeToken,
      session_id: sessionId,
    });
    const resumeLatencyMs = performance.now() - resumeStarted;
    assert.equal(resumed.status, 200);
    assert.equal(resumed.body.state.revision, revision);
    assert.notEqual(resumed.body.resume_token, resumeToken);
    const state = await send(restartedPage, "state", {session_id: sessionId});
    assert.equal(state.status, 200);
    assert.equal(state.body.revision, revision);
    const storage = await restartedPage.evaluate(async () => {
      const estimate = await navigator.storage.estimate();
      return {
        usage: estimate.usage,
        quota: estimate.quota,
      };
    });
    assert.equal(Number.isFinite(storage.usage), true);
    assert.equal(Number.isFinite(storage.quota), true);
    assert(storage.quota >= storage.usage);
    process.stdout.write(JSON.stringify({
      browser: browserName,
      createLatencyMs: Number(createLatencyMs.toFixed(2)),
      resumeLatencyMs: Number(resumeLatencyMs.toFixed(2)),
      storageUsageBytes: storage.usage,
      storageQuotaBytes: storage.quota,
    }) + "\\n");
    await context.close();
  } finally {
    await browser.close();
    await new Promise(resolve => server.close(resolve));
  }
})().catch(error => {
  process.exitCode = 1;
  process.stderr.write(String(error.stack || error) + "\n");
});
