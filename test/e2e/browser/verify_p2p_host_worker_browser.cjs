"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const {execFileSync} = require("node:child_process");
const {chromium, firefox, webkit} = require("../../../.ui-test/node_modules/playwright");

const benchmarkScenario = JSON.parse(fs.readFileSync("test/performance/p2p_runtime_scenario.json", "utf8"));
const benchmarkClientCount = Number(process.env.P2P_BENCHMARK_CLIENT_COUNT || benchmarkScenario.clients.length);
if (!Number.isInteger(benchmarkClientCount) || benchmarkClientCount < 2 || benchmarkClientCount % 2 !== 0) {
  throw new Error("Le benchmark P2P exige au moins deux clients.");
}
const benchmarkClients = Array.from({length: benchmarkClientCount}, (_, index) => ({
  client_id: `benchmark-client-${index + 1}`,
  name: `Client benchmark ${index + 1}`,
  class_name: index % 2 === 0 ? "Knight" : "Mage",
  resume_token: (index + 1).toString(16).padStart(64, "0"),
  next_resume_token: (index + 1001).toString(16).padStart(64, "0"),
}));
const browserName = process.env.PLAYWRIGHT_BROWSER || "chromium";
const browserType = {chromium, firefox, webkit}[browserName];
if (!browserType) throw new Error("Navigateur Playwright non pris en charge.");

const workerSource = fs.readFileSync(
  "jeuxRPG/multiplayer/web/p2p_host_worker.js",
  "utf8",
)
  .replace(
    "  startTicker(python);\n  return python;",
    "  return python;",
  )
  .replace(
    `    runtimePromise = initialize().catch(error => {
      hostUnavailable = true;
      globalThis.__p2pStartupError = String(error.stack || error);
      throw error;
    });`,
    `    runtimePromise = initialize().catch(error => {
      hostUnavailable = true;
      globalThis.__p2pStartupError = String(error.stack || error);
      throw error;
    });`,
  )
  .replace(
    `message: "L'hôte local n'a pas pu démarrer.",`,
    `message: "L'hôte local n'a pas pu démarrer.", diagnostic: globalThis.__p2pStartupError || null,`,
  )
  .replace(
    `    const python = await runtime();
    if (persistenceDegraded)`,
    `    const python = await runtime();
    if (message.type === "benchmark_seed_rng") {
      python.globals.set("p2p_benchmark_client_id", clientId);
      python.globals.set("p2p_benchmark_session_id", payload.session_id);
      python.globals.set("p2p_benchmark_rng_seed", payload.random_seed);
      python.runPython("party = host.service.simulation_store.load_tutorial_data(p2p_benchmark_session_id); party['_simulation_rng'] = {'version': 1, 'algorithm': 'splitmix64', 'state': int(p2p_benchmark_rng_seed)}; expected_revision = host.state(p2p_benchmark_client_id, p2p_benchmark_session_id)['revision']; host.service.simulation_store.save_tutorial_data(p2p_benchmark_session_id, party, expected_revision=expected_revision)");
      await synchronize(python);
      const revision = Number(python.runPython("host.state(p2p_benchmark_client_id, p2p_benchmark_session_id).get('revision')"));
      port.postMessage({id, result: {status: 200, body: {revision}}});
      return;
    }
    if (message.type === "benchmark_tick") {
      if (typeof payload.session_id !== "string" || !payload.session_id) {
        throw new Error("La session de référence du benchmark est absente.");
      }
      python.globals.set("p2p_benchmark_session_id", payload.session_id);
      const tickStarted = performance.now();
      python.runPython("import time, tracemalloc\\nif not tracemalloc.is_tracing(): tracemalloc.start()\\n__p2p_tick_cpu_started = time.process_time()\\n__p2p_tick_advanced = host.tick()\\n__p2p_tick_cpu_ms = (time.process_time() - __p2p_tick_cpu_started) * 1000\\n__p2p_tick_memory_current, __p2p_tick_memory_peak = tracemalloc.get_traced_memory()");
      const advanced = Boolean(python.runPython("__p2p_tick_advanced"));
      if (!advanced) {
        port.postMessage({id, result: {status: 409, body: {error: "tick_not_advanced"}}});
        return;
      }
      await synchronize(python);
      globalThis.__p2pTickSequence = (globalThis.__p2pTickSequence || 0) + 1;
      globalThis.__p2pLastTickMetrics = {
        sequence: globalThis.__p2pTickSequence,
        tickAndSyncMs: performance.now() - tickStarted,
        tickCpuMs: Number(python.runPython("__p2p_tick_cpu_ms")),
        memoryCurrentBytes: Number(python.runPython("__p2p_tick_memory_current")),
        memoryPeakBytes: Number(python.runPython("__p2p_tick_memory_peak")),
        wasmHeapBytes: Number(python._module?.HEAP8?.buffer?.byteLength || 0),
        entityCount: Number(python.runPython("host.service.simulation_entity_count()")),
        sessionCount: Number(python.runPython("host.service.simulation_session_count()")),
        characterCount: Number(python.runPython("list(host.service.simulation_entity_counts().values())[0]")),
        mobCount: Number(python.runPython("list(host.service.simulation_entity_counts().values())[1]")),
        position: String(python.runPython("host.service.simulation_store.load_tutorial_data(p2p_benchmark_session_id)['position']")),
        step: String(python.runPython("host.service.simulation_store.load_tutorial_data(p2p_benchmark_session_id)['step']")),
        levels: String(python.runPython("str(sorted(character.get('level') for character in host.service.simulation_store.load_tutorial_data(p2p_benchmark_session_id)['characters'].values()))")),
        rngState: String(python.runPython("str(host.service.simulation_store.load_tutorial_data(p2p_benchmark_session_id)['_simulation_rng']['state'])")),
        spawnerCount: Number(python.runPython("len(__import__('jeuxRPG.multiplayer.map_building', fromlist=['spawners']).spawners(__import__('jeuxRPG.multiplayer.fields', fromlist=['MAPS']).MAPS['clearing']))")),
        mapsFile: String(python.runPython("str(__import__('os').environ.get('RPG_MAPS_FILE', ''))")),
      };
      port.postMessage({id, result: {status: 200, body: globalThis.__p2pLastTickMetrics}});
      return;
    }
    if (persistenceDegraded)`,
  );
const engineArchive = execFileSync(
  process.env.PYTHON || "python",
  [
    "-c",
    `import io
import pathlib
import sys
import zipfile
from jeuxRPG.multiplayer.browser_solo_assets import engine_archive

data = io.BytesIO(engine_archive())
with zipfile.ZipFile(data, "a", zipfile.ZIP_DEFLATED) as archive:
    root = pathlib.Path("test/fixtures/reference_world")
    for path in sorted(root.glob("*.json")):
        archive.write(path, f"test/fixtures/reference_world/{path.name}")
sys.stdout.buffer.write(data.getvalue())`,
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
  await page.evaluate(({runtimeId, seed}) => {
    const shared = new SharedWorker(
      `/p2p_host_worker.js?runtime=${runtimeId}`,
    );
    const port = shared.port;
    const pending = new Map();
    let sequence = 0;
    port.addEventListener("message", ({data}) => {
      const task = pending.get(data.id);
      if (!task) return;
      pending.delete(data.id);
      task.resolve(data.result || {
        status: 500,
        error: data.error || "worker_error",
      });
    });
    port.start();
    window.p2pPort = port;
    window.p2pSend = (type, payload = {}) => {
      const id = ++sequence;
      return new Promise(resolve => {
        const timeout = setTimeout(() => {
          pending.delete(id);
          resolve({
            status: 504,
            body: {
              error: "worker_timeout",
              message: `L'hôte P2P n'a pas répondu à la requête ${type} après 120 secondes.`,
            },
          });
        }, 120000);
        pending.set(id, {
          resolve: result => {
            clearTimeout(timeout);
            resolve(result);
          },
        });
        port.postMessage({id, type, payload});
      });
    };
  }, {runtimeId, seed: benchmarkScenario.random_seed});
}

async function send(page, type, payload) {
  const started = Date.now();
  const result = await page.evaluate(
    ({messageType, messagePayload}) => window.p2pSend(messageType, messagePayload),
    {messageType: type, messagePayload: payload},
  );
  process.stdout.write(`P2P browser: ${type} terminé en ${Date.now() - started} ms (HTTP ${result.status})${result.status >= 400 ? ` ${JSON.stringify(result.body || result.error)}` : ""}.\\n`);
  if (result.status === 504) throw new Error(result.body.message);
  if (result.error) throw new Error(result.error);
  return result;
}

(async () => {
  assert.deepEqual(benchmarkScenario.actions, [
    "create:first",
    "join:second",
    "tutorial:first:field_mode=true",
  ]);
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const address = server.address();
  const origin = `http://127.0.0.1:${address.port}/`;
  const browser = await browserType.launch({headless: true, timeout: 30000});
  try {
    const context = await browser.newContext();
    context.setDefaultTimeout(30000);
    const firstPage = await context.newPage();
    await connect(firstPage, origin, "shared");
    const clientPages = [firstPage];
    const registeredClients = [];
    let registerLatencyMs = 0;
    for (let index = 0; index < benchmarkClients.length; index += 1) {
      const client = benchmarkClients[index];
      const page = index === 0 ? firstPage : await context.newPage();
      if (index > 0) {
        await connect(page, origin, "shared");
        clientPages.push(page);
      }
      const registerStarted = performance.now();
      const registered = await send(page, "register", {
        client_id: client.client_id,
        name: client.name,
        class_name: client.class_name,
      });
      if (index === 0) registerLatencyMs = performance.now() - registerStarted;
      assert.equal(registered.status, 200);
      registeredClients.push(registered);
    }

    const sessionIds = [];
    let createLatencyMs = 0;
    let firstView = null;
    let postTicks = null;
    for (let pairIndex = 0; pairIndex < benchmarkClients.length; pairIndex += 2) {
      const ownerPage = clientPages[pairIndex];
      const memberPage = clientPages[pairIndex + 1];
      const createStarted = performance.now();
      const created = await send(ownerPage, "command", {
        request_id: `browser-p2p-create-${pairIndex / 2}`,
        action: "create",
        params: {},
      });
      if (pairIndex === 0) createLatencyMs = performance.now() - createStarted;
      assert.equal(created.status, 200);
      const sessionId = created.body.session.id;
      sessionIds.push(sessionId);
      const joined = await send(memberPage, "command", {
        request_id: `browser-p2p-join-${pairIndex / 2}`,
        action: "join",
        params: {invite: created.body.invite},
      });
      assert.equal(joined.status, 200);
      assert.equal(joined.body.session.id, sessionId);
      assert.equal(joined.body.session.players.length, 2);
      const started = await send(ownerPage, "command", {
        request_id: `browser-p2p-tutorial-${pairIndex / 2}`,
        action: "tutorial",
        params: {field_mode: true},
      });
      assert.equal(started.status, 200);
      assert.equal(started.body.session.state, "running");
      const seeded = await send(ownerPage, "benchmark_seed_rng", {
        session_id: sessionId,
        random_seed: benchmarkScenario.random_seed + pairIndex / 2,
      });
      assert.equal(seeded.status, 200);
      const ownerView = await send(ownerPage, "state", {session_id: sessionId});
      const memberView = await send(memberPage, "state", {session_id: sessionId});
      assert.equal(ownerView.status, 200);
      assert.equal(memberView.status, 200);
      assert.equal(ownerView.body.revision, started.body.session.revision + 1);
      assert.equal(memberView.body.revision, ownerView.body.revision);
      assert(ownerView.body.events.some(event => event.message.includes("Bienvenue dans la clairière")));
      if (pairIndex === 0) firstView = ownerView;
    }

    const tickSamples = [];
    for (let index = 0; index < benchmarkScenario.tick_count; index += 1) {
      const measured = await send(firstPage, "benchmark_tick", {
        session_id: sessionIds[0],
      });
      assert.equal(measured.status, 200);
      tickSamples.push(measured.body);
      if (index + 1 < benchmarkScenario.tick_count) {
        await new Promise(resolve => setTimeout(resolve, benchmarkScenario.tick_interval_ms));
      }
    }
    const tickWallTimes = tickSamples.map(sample => sample.tickAndSyncMs).sort((a, b) => a - b);
    const tickCpuTimes = tickSamples.map(sample => sample.tickCpuMs).sort((a, b) => a - b);
    const tickMemoryCurrentBytes = Math.max(...tickSamples.map(sample => sample.memoryCurrentBytes));
    const tickMemoryPeakBytes = Math.max(...tickSamples.map(sample => sample.memoryPeakBytes));
    const tickWasmHeapBytes = Math.max(...tickSamples.map(sample => sample.wasmHeapBytes));
    assert.equal(tickSamples[0].sessionCount, benchmarkClients.length / 2);
    assert(tickWasmHeapBytes > 0, "La taille du tas WebAssembly Pyodide doit être mesurable.");
    assert(tickWasmHeapBytes < 512 * 1024 * 1024, "Le tas WebAssembly dépasse 512 Mio.");
    assert(tickMemoryCurrentBytes > 0 && tickMemoryPeakBytes >= tickMemoryCurrentBytes, "La mémoire Python du runtime Pyodide doit être mesurable.");
    assert(tickMemoryPeakBytes < benchmarkScenario.max_python_memory_bytes, "La mémoire Python tracée dépasse 256 Mio.");
    const tickWallP95Ms = tickWallTimes[Math.min(tickWallTimes.length - 1, Math.round((tickWallTimes.length - 1) * 0.95))];
    const tickCpuP95Ms = tickCpuTimes[Math.min(tickCpuTimes.length - 1, Math.round((tickCpuTimes.length - 1) * 0.95))];
    assert(
      tickCpuP95Ms / (benchmarkClients.length / 2) < benchmarkScenario.max_tick_cpu_ms,
      `Le CPU p95 par session (${(tickCpuP95Ms / (benchmarkClients.length / 2)).toFixed(2)} ms) dépasse le budget.`,
    );

    postTicks = await send(firstPage, "state", {session_id: sessionIds[0]});
    assert.equal(postTicks.status, 200);
    assert.equal(
      postTicks.body.revision,
      firstView.body.revision + benchmarkScenario.tick_count,
    );
    for (const page of clientPages) {
      await page.evaluate(() => window.p2pPort.close());
      await page.close();
    }
    await new Promise(resolve => setTimeout(resolve, 1000));

    const restartedPages = [];
    let resumeLatencyMs = 0;
    for (let index = 0; index < benchmarkClients.length; index += 1) {
      const client = benchmarkClients[index];
      const page = await context.newPage();
      await connect(page, origin, "restarted");
      const resumeStarted = performance.now();
      const resumed = await send(page, "resume", {
        client_id: client.client_id,
        resume_token: registeredClients[index].body.resume_token,
        session_id: sessionIds[Math.floor(index / 2)],
      });
      if (index === 0) resumeLatencyMs = performance.now() - resumeStarted;
      assert.equal(resumed.status, 200);
      assert(resumed.body.state.revision >= postTicks.body.revision);
      assert.notEqual(resumed.body.resume_token, registeredClients[index].body.resume_token);
      restartedPages.push(page);
    }

    const restoredViews = [];
    for (let index = 0; index < restartedPages.length; index += 1) {
      const restored = await send(restartedPages[index], "state", {
        session_id: sessionIds[Math.floor(index / 2)],
      });
      assert.equal(restored.status, 200);
      restoredViews.push(restored.body);
    }
    assert(restoredViews.every(view => view.revision >= postTicks.body.revision));
    assert(restoredViews.every(view => view.revision === restoredViews[0].revision));

    process.stdout.write("P2P browser: validation du stockage navigateur.\\n");
    const storage = await restartedPages[0].evaluate(async () => {
      const within = async (operation, label) => {
        let timeout;
        try {
          return await Promise.race([
            operation,
            new Promise((_, reject) => {
              timeout = setTimeout(
                () => reject(new Error(`navigator.storage.${label} n'a pas répondu après 10 secondes.`)),
                10000,
              );
            }),
          ]);
        } finally {
          clearTimeout(timeout);
        }
      };
      if (typeof navigator.storage?.estimate !== "function") {
        return {usage: null, quota: null, persisted: null};
      }
      const estimate = await within(navigator.storage.estimate(), "estimate");
      const persisted = typeof navigator.storage.persisted === "function"
        ? await within(navigator.storage.persisted(), "persisted")
        : null;
      return {
        usage: Number.isFinite(estimate.usage) ? estimate.usage : null,
        quota: Number.isFinite(estimate.quota) ? estimate.quota : null,
        persisted,
      };
    });
    assert(storage.usage === null || Number.isFinite(storage.usage));
    assert(storage.quota === null || Number.isFinite(storage.quota));
    if (storage.usage !== null && storage.quota !== null) {
      assert(storage.quota >= storage.usage);
    }
    assert(storage.persisted === null || typeof storage.persisted === "boolean");
    assert(Number.isFinite(registerLatencyMs) && registerLatencyMs < 8000);
    assert(Number.isFinite(createLatencyMs) && createLatencyMs < 200);
    assert(Number.isFinite(resumeLatencyMs) && resumeLatencyMs < 8000);
    const report = {
      runtime: "pyodide-sharedworker",
      randomSeed: benchmarkScenario.random_seed,
      entityCount: tickSamples[0].entityCount,
      sessionCount: tickSamples[0].sessionCount,
      entityCounts: {
        characters: tickSamples[0].characterCount,
        mobs: tickSamples[0].mobCount,
      },
      simulationDiagnostics: {
        position: tickSamples[tickSamples.length - 1].position,
        step: tickSamples[tickSamples.length - 1].step,
        levels: tickSamples[tickSamples.length - 1].levels,
        rng_state: tickSamples[tickSamples.length - 1].rngState,
        spawner_count: tickSamples[tickSamples.length - 1].spawnerCount,
        rpg_maps_file: tickSamples[0].mapsFile,
      },
      browser: browserName,
      scenarioId: benchmarkScenario.scenario_id,
      actions: benchmarkScenario.actions,
      clientCount: benchmarkClients.length,
      tickCount: tickSamples.length,
      tickIntervalMs: benchmarkScenario.tick_interval_ms,
      initialRevision: firstView.body.revision,
      finalRevision: restoredViews[0].revision,
      registerLatencyMs: Number(registerLatencyMs.toFixed(2)),
      createLatencyMs: Number(createLatencyMs.toFixed(2)),
      resumeLatencyMs: Number(resumeLatencyMs.toFixed(2)),
      tickWallSamplesMs: tickSamples.map(sample => Number(sample.tickAndSyncMs.toFixed(4))),
      tickCpuSamplesMs: tickSamples.map(sample => Number(sample.tickCpuMs.toFixed(4))),
      cpuClock: "process_time",
      tickWallP95Ms: Number(tickWallP95Ms.toFixed(2)),
      tickCpuP95Ms: Number(tickCpuP95Ms.toFixed(2)),
      pythonMemoryCurrentBytes: tickMemoryCurrentBytes,
      pythonMemoryPeakBytes: tickMemoryPeakBytes,
      wasmHeapBytes: tickWasmHeapBytes,
      storageUsageBytes: storage.usage,
      storageQuotaBytes: storage.quota,
      storagePersistenceGranted: storage.persisted,
    };
    if (process.env.P2P_BENCHMARK_OUTPUT) {
      fs.writeFileSync(
        process.env.P2P_BENCHMARK_OUTPUT,
        JSON.stringify(report, null, 2) + "\n",
      );
    }
    process.stdout.write(JSON.stringify(report) + "\n");
    await context.close();
  } finally {
    await browser.close();
    server.closeAllConnections();
    await new Promise(resolve => server.close(resolve));
  }
})().catch(error => {
  process.exitCode = 1;
  process.stderr.write(String(error.stack || error) + "\n");
});
