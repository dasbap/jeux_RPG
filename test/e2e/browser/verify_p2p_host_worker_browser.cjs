"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const {execFileSync} = require("node:child_process");
const {chromium, firefox, webkit} = require("../../../.ui-test/node_modules/playwright");

const benchmarkScenario = JSON.parse(fs.readFileSync("test/performance/p2p_runtime_scenario.json", "utf8"));
const [firstClient, secondClient] = benchmarkScenario.clients;
const requestedClientCount = Number(process.env.P2P_BENCHMARK_CLIENT_COUNT || 2);
benchmarkScenario.scenario_id = requestedClientCount === benchmarkScenario.clients.length
  ? benchmarkScenario.scenario_id
  : `p2p-${requestedClientCount}-clients-field-simulation-100-manual-ticks-v4`;
if (!Number.isInteger(requestedClientCount) || requestedClientCount < 2 || requestedClientCount % 2) throw new Error("P2P_BENCHMARK_CLIENT_COUNT must be an even number >= 2.");
const benchmarkClients = Array.from({length: requestedClientCount}, (_, index) => ({
  ...benchmarkScenario.clients[index % benchmarkScenario.clients.length],
  client_id: `benchmark-client-${index + 1}`,
  name: `Client benchmark ${index + 1}`,
  resume_token: (index + 1).toString(16).padStart(64, "0"),
  next_resume_token: (index + 101).toString(16).padStart(64, "0"),
}));
const extraPages = [];
const extraSessions = [];
let tickSamples = [];
let tickAttempts = 0;
const latencySamples = {
  register: [],
  command: [],
  state: [],
  resume: [],
  benchmark_seed_rng: [],
};
const commandLatencySamplesByAction = {};
const statePhaseSamples = [];
let stateProfileCumulative = null;

function nearestRank(values, percentile) {
  if (!values.length || !Number.isFinite(percentile) || percentile <= 0 || percentile > 100) {
    throw new Error("Échantillons ou percentile invalides.");
  }
  const ordered = [...values];
  if (ordered.some(value => !Number.isFinite(value) || value < 0)) {
    throw new Error("Les mesures doivent être finies et positives ou nulles.");
  }
  ordered.sort((a, b) => a - b);
  return ordered[Math.ceil(ordered.length * percentile / 100) - 1];
}

function summarizeSamples(values) {
  if (!values.length) {
    return {
      sample_count: 0,
      p50: null,
      p95: null,
      p99: null,
      mean: null,
      median: null,
      population_stddev: null,
      population_variance: null,
      min: null,
      max: null,
    };
  }
  const mean = values.reduce((total, value) => total + value, 0) / values.length;
  const variance = values.reduce((total, value) => total + (value - mean) ** 2, 0) / values.length;
  const ordered = [...values].sort((a, b) => a - b);
  const middle = Math.floor(ordered.length / 2);
  return {
    sample_count: values.length,
    p50: nearestRank(values, 50),
    p95: nearestRank(values, 95),
    p99: nearestRank(values, 99),
    mean,
    median: ordered.length % 2 ? ordered[middle] : (ordered[middle - 1] + ordered[middle]) / 2,
    population_stddev: Math.sqrt(variance),
    population_variance: variance,
    min: ordered[0],
    max: ordered[ordered.length - 1],
  };
}
const browserName = process.env.PLAYWRIGHT_BROWSER || "chromium";
const browserType = {chromium, firefox, webkit}[browserName];
if (!browserType) throw new Error("Navigateur Playwright non pris en charge.");

const workerSource = fs.readFileSync(
  "jeuxRPG/multiplayer/web/p2p_host_worker.js",
  "utf8",
).replace(/\r\n/g, "\n")
  .replace(
    "host = P2PHostRuntime(database_path='/p2p-data/host.sqlite3', living_world=True)",
    "class _P2PBenchmarkClock:\\n    def __init__(self, value=1700000000.0): self.value = value\\n    def now(self): return self.value\\n    def advance(self, seconds): self.value += seconds\\np2p_benchmark_clock = _P2PBenchmarkClock()\\nhost = P2PHostRuntime(clock=p2p_benchmark_clock, database_path='/p2p-data/host.sqlite3', living_world=True)",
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
      python.globals.set("p2p_benchmark_session_id", payload.session_id);
      python.globals.set("p2p_benchmark_rng_seed", payload.random_seed);
      python.runPython("state = host.service.simulation_store.load_state(p2p_benchmark_session_id)\\nif state is None: raise RuntimeError('La session du benchmark est introuvable.')\\nstate.data['party']['_simulation_rng'] = {'version': 1, 'algorithm': 'splitmix64', 'state': int(p2p_benchmark_rng_seed)}\\nsaved_state = host.service.simulation_store.save_state(state)");
      await synchronize(python);
      const revision = Number(python.runPython("saved_state.revision"));
      port.postMessage({id, result: {status: 200, body: {revision}}});
      return;
    }
    if (message.type === "benchmark_profile_state") {
      python.globals.set("p2p_profile_client_id", clientId);
      python.globals.set("p2p_profile_session_id", payload.session_id);
      python.runPython("import json, time\\ntry:\\n import cProfile, io, pstats\\n __p2p_state_profiler = cProfile.Profile()\\nexcept ImportError:\\n __p2p_state_profiler = None\\n__p2p_profile_total_started = time.perf_counter()\\n__p2p_profile_token_started = time.perf_counter()\\n__p2p_profile_token = host._token(p2p_profile_client_id)\\n__p2p_profile_token_ms = (time.perf_counter() - __p2p_profile_token_started) * 1000\\n__p2p_profile_state_started = time.perf_counter()\\nif __p2p_state_profiler is not None: __p2p_state_profiler.enable()\\n__p2p_profile_raw_state = host.service.state(__p2p_profile_token, session_id=p2p_profile_session_id)\\nif __p2p_state_profiler is not None: __p2p_state_profiler.disable()\\n__p2p_profile_service_state_ms = (time.perf_counter() - __p2p_profile_state_started) * 1000\\n__p2p_profile_sanitize_started = time.perf_counter()\\n__p2p_profile_public_state = host._sanitize_projection(__p2p_profile_raw_state)\\n__p2p_profile_sanitize_ms = (time.perf_counter() - __p2p_profile_sanitize_started) * 1000\\n__p2p_profile_stream = io.StringIO() if __p2p_state_profiler is not None else None\\nif __p2p_state_profiler is not None: pstats.Stats(__p2p_state_profiler, stream=__p2p_profile_stream).strip_dirs().sort_stats('cumulative').print_stats(20)\\np2p_state_profile = {'token_ms': __p2p_profile_token_ms, 'service_state_ms': __p2p_profile_service_state_ms, 'sanitize_ms': __p2p_profile_sanitize_ms, 'total_ms': (time.perf_counter() - __p2p_profile_total_started) * 1000, 'cprofile_cumulative': __p2p_profile_stream.getvalue() if __p2p_profile_stream is not None else None}");
      const profile = JSON.parse(String(python.runPython("json.dumps(p2p_state_profile)")));
      port.postMessage({id, result: {status: 200, body: profile}});
      return;
    }
    if (message.type === "benchmark_checkpoint") {
      python.runPython("import sqlite3\\np2p_benchmark_clients = dict(host.clients)\\np2p_benchmark_initial_clock = p2p_benchmark_clock.value\\np2p_benchmark_memory_db = sqlite3.connect('/p2p-data/host-memory.sqlite3')\\nhost.db.backup(p2p_benchmark_memory_db)\\np2p_benchmark_memory_db.close()");
      await synchronize(python);
      port.postMessage({id, result: {status: 200, body: {checkpointed: true}}});
      return;
    }
    if (message.type === "benchmark_memory_restart") {
      python.runPython("host.close()\\np2p_benchmark_clock = _P2PBenchmarkClock(p2p_benchmark_initial_clock)\\nhost = P2PHostRuntime(clock=p2p_benchmark_clock, database_path='/p2p-data/host-memory.sqlite3', living_world=True)\\nhost.clients = p2p_benchmark_clients\\nimport tracemalloc\\ntracemalloc.start()");
      await synchronize(python);
      port.postMessage({id, result: {status: 200, body: {restarted: true}}});
      return;
    }
    if (message.type === "benchmark_stop_memory") {
      python.runPython("import tracemalloc\\nif tracemalloc.is_tracing(): tracemalloc.stop()");
      port.postMessage({id, result: {status: 200, body: {stopped: true}}});
      return;
    }
    if (message.type === "benchmark_state_digest") {
      const digest = String(python.runPython("import hashlib, json\\np2p_benchmark_snapshots = {session_id: host.service.simulation_store.load_tutorial_data(session_id) for session_id in sorted(host.service.simulation_store.list_running_sessions())}\\nhashlib.sha256(json.dumps(p2p_benchmark_snapshots, allow_nan=False, separators=(',', ':'), sort_keys=True).encode('utf-8')).hexdigest()"));
      port.postMessage({id, result: {status: 200, body: {sha256: digest}}});
      return;
    }
    if (message.type === "benchmark_tick") {
      const tickStarted = performance.now();
      python.globals.set("p2p_benchmark_trace_memory", Boolean(payload.trace_memory));
      python.globals.set("p2p_benchmark_tick_interval_seconds", Number(payload.tick_interval_ms) / 1000);
      python.runPython("import time, tracemalloc\\nif p2p_benchmark_trace_memory and not tracemalloc.is_tracing(): tracemalloc.start()\\nif not p2p_benchmark_trace_memory and tracemalloc.is_tracing(): tracemalloc.stop()\\n__p2p_tick_cpu_started = time.process_time()\\np2p_benchmark_clock.advance(p2p_benchmark_tick_interval_seconds)\\n__p2p_tick_advanced = host.tick()\\n__p2p_tick_cpu_ms = (time.process_time() - __p2p_tick_cpu_started) * 1000\\nif tracemalloc.is_tracing(): __p2p_tick_memory_current, __p2p_tick_memory_peak = tracemalloc.get_traced_memory()\\nelse: __p2p_tick_memory_current, __p2p_tick_memory_peak = 0, 0");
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
        pythonVersion: String(python.runPython("import sys; sys.version")),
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
  await page.evaluate(({runtimeId, seed, timeoutMs}) => {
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
              message: `L'hôte P2P n'a pas répondu à la requête ${type} après ${timeoutMs / 1000} secondes.`,
            },
          });
        }, timeoutMs);
        pending.set(id, {
          resolve: result => {
            clearTimeout(timeout);
            resolve(result);
          },
        });
        port.postMessage({id, type, payload});
      });
    };
  }, {
    runtimeId,
    seed: benchmarkScenario.random_seed,
    timeoutMs: benchmarkScenario.measurement_timeout_ms,
  });
}

async function send(page, type, payload) {
  const started = Date.now();
  const result = await page.evaluate(
    ({messageType, messagePayload}) => window.p2pSend(messageType, messagePayload),
    {messageType: type, messagePayload: payload},
  );
  const elapsedMs = Date.now() - started;
  if (type === "benchmark_profile_state" && result.status === 200) {
    stateProfileCumulative = result.body.cprofile_cumulative || null;
  }
  if (latencySamples[type]) latencySamples[type].push(elapsedMs);
  if (type === "command") {
    const action = payload.action || "unknown";
    (commandLatencySamplesByAction[action] ||= []).push(elapsedMs);
  }
  process.stdout.write(`P2P browser: ${type} terminé en ${elapsedMs} ms (HTTP ${result.status})${result.status >= 400 ? ` ${JSON.stringify(result.body || result.error)}` : ""}.\\n`);
  if (result.status === 504) {
    const error = new Error(result.body.message);
    error.code = "timeout";
    throw error;
  }
  if (result.error) throw new Error(result.error);
  return result;
}

(async () => {
  benchmarkScenario.scenario_id = requestedClientCount === benchmarkScenario.clients.length
    ? benchmarkScenario.scenario_id
    : `p2p-${requestedClientCount}-clients-field-simulation-100-manual-ticks-v4`;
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
    const registerStarted = performance.now();
    const registeredFirst = await send(firstPage, "register", {
      client_id: firstClient.client_id,
      name: firstClient.name,
      class_name: firstClient.class_name,
    });
    const registerLatencyMs = performance.now() - registerStarted;
    assert.equal(registeredFirst.status, 200);
    const createStarted = performance.now();
    const created = await send(firstPage, "command", {
      request_id: "browser-p2p-create",
      action: "create",
      params: {},
    });
    const createLatencyMs = performance.now() - createStarted;
    assert.equal(created.status, 200);
    const sessionId = created.body.session.id;
    const invite = created.body.invite;
    const firstResumeToken = registeredFirst.body.resume_token;

    const secondPage = await context.newPage();
    await connect(secondPage, origin, "shared");
    const registeredSecond = await send(secondPage, "register", {
      client_id: secondClient.client_id,
      name: secondClient.name,
      class_name: secondClient.class_name,
    });
    assert.equal(registeredSecond.status, 200);
    const joined = await send(secondPage, "command", {
      request_id: "browser-p2p-join",
      action: "join",
      params: {invite},
    });
    assert.equal(joined.status, 200);
    assert.equal(joined.body.session.id, sessionId);
    assert.equal(joined.body.session.players.length, 2);

    const started = await send(firstPage, "command", {
      request_id: "browser-p2p-tutorial",
      action: "tutorial",
      params: {field_mode: true},
    });
    assert.equal(started.status, 200);
    assert.equal(started.body.session.state, "running");
    const seeded = await send(firstPage, "benchmark_seed_rng", {
      session_id: sessionId,
      random_seed: benchmarkScenario.random_seed,
    });
    assert.equal(seeded.status, 200);
    const firstView = await send(firstPage, "state", {session_id: sessionId});
    const secondView = await send(secondPage, "state", {session_id: sessionId});
    assert.equal(firstView.status, 200);
    assert.equal(secondView.status, 200);
    assert.equal(firstView.body.revision, started.body.session.revision + 1);
    assert.equal(secondView.body.revision, firstView.body.revision);
    if (process.env.P2P_PROFILE_COMMAND_STATE === "1") {
      for (let index = 0; index < 5; index += 1) {
        const profiled = await send(firstPage, "benchmark_profile_state", {session_id: sessionId});
        assert.equal(profiled.status, 200);
        statePhaseSamples.push(profiled.body);
      }
    }

    const additionalPairs = [];
    for (let index = 2; index < benchmarkClients.length; index += 2) {
      const leader = benchmarkClients[index];
      const member = benchmarkClients[index + 1];
      const leaderPage = await context.newPage();
      const memberPage = await context.newPage();
      extraPages.push(leaderPage, memberPage);
      await connect(leaderPage, origin, "shared");
      await connect(memberPage, origin, "shared");
      const leaderRegistration = await send(leaderPage, "register", {
        client_id: leader.client_id, name: leader.name, class_name: leader.class_name,
      });
      const memberRegistration = await send(memberPage, "register", {
        client_id: member.client_id, name: member.name, class_name: member.class_name,
      });
      assert.equal(leaderRegistration.status, 200);
      assert.equal(memberRegistration.status, 200);
      const extraCreated = await send(leaderPage, "command", {
        request_id: `browser-p2p-create-${index}`, action: "create", params: {},
      });
      assert.equal(extraCreated.status, 200);
      const extraSessionId = extraCreated.body.session.id;
      const extraJoined = await send(memberPage, "command", {
        request_id: `browser-p2p-join-${index}`, action: "join",
        params: {invite: extraCreated.body.invite},
      });
      assert.equal(extraJoined.status, 200);
      const extraStarted = await send(leaderPage, "command", {
        request_id: `browser-p2p-tutorial-${index}`, action: "tutorial",
        params: {field_mode: true},
      });
      assert.equal(extraStarted.status, 200);
      const extraSeeded = await send(leaderPage, "benchmark_seed_rng", {
        session_id: extraSessionId, random_seed: benchmarkScenario.random_seed,
      });
      assert.equal(extraSeeded.status, 200);
      additionalPairs.push({leader, member, leaderPage, memberPage, sessionId: extraSessionId,
        leaderToken: leaderRegistration.body.resume_token,
        memberToken: memberRegistration.body.resume_token});
    }
    extraSessions.push(...additionalPairs);
    assert(firstView.body.events.some(event => event.message.includes("Bienvenue dans la clairière")));
    const checkpointed = await send(firstPage, "benchmark_checkpoint", {});
    assert.equal(checkpointed.status, 200);

    tickSamples = [];
    tickAttempts = 0;
    for (let index = 0; index < benchmarkScenario.tick_count; index += 1) {
      tickAttempts += 1;
      const measured = await send(firstPage, "benchmark_tick", {trace_memory: false, tick_interval_ms: benchmarkScenario.tick_interval_ms});
      assert.equal(measured.status, 200);
      tickSamples.push(measured.body);
      if (index + 1 < benchmarkScenario.tick_count) {
        await new Promise(resolve => setTimeout(resolve, benchmarkScenario.tick_interval_ms));
      }
    }
    const timingDigestResult = await send(firstPage, "benchmark_state_digest", {});
    assert.equal(timingDigestResult.status, 200);
    const memoryRestarted = await send(firstPage, "benchmark_memory_restart", {});
    assert.equal(memoryRestarted.status, 200);
    const memorySamples = [];
    for (let index = 0; index < benchmarkScenario.tick_count; index += 1) {
      const measured = await send(firstPage, "benchmark_tick", {trace_memory: true, tick_interval_ms: benchmarkScenario.tick_interval_ms});
      assert.equal(measured.status, 200);
      memorySamples.push(measured.body);
      if (index + 1 < benchmarkScenario.tick_count) {
        await new Promise(resolve => setTimeout(resolve, benchmarkScenario.tick_interval_ms));
      }
    }
    const memoryDigestResult = await send(firstPage, "benchmark_state_digest", {});
    assert.equal(memoryDigestResult.status, 200);
    assert.equal(memoryDigestResult.body.sha256, timingDigestResult.body.sha256, "Les passes Pyodide avec et sans tracemalloc doivent produire le même état.");
    const memoryStopped = await send(firstPage, "benchmark_stop_memory", {});
    assert.equal(memoryStopped.status, 200);
    const tickWallTimes = tickSamples.map(sample => sample.tickAndSyncMs);
    const tickCpuTimes = tickSamples.map(sample => sample.tickCpuMs);
    assert.equal(tickSamples[0].sessionCount, benchmarkClients.length / 2);
    const tickWallMetrics = summarizeSamples(tickWallTimes);
    const tickCpuMetrics = summarizeSamples(tickCpuTimes);
    assert.equal(memorySamples.length, benchmarkScenario.tick_count);
    const tickMemoryCurrentBytes = Math.max(...memorySamples.map(sample => sample.memoryCurrentBytes));
    const tickMemoryPeakBytes = Math.max(...memorySamples.map(sample => sample.memoryPeakBytes));
    const tickWasmHeapBytes = Math.max(...memorySamples.map(sample => sample.wasmHeapBytes));
    assert(tickWasmHeapBytes > 0, "La taille du tas WebAssembly Pyodide doit être mesurable.");
    assert(tickWasmHeapBytes < 512 * 1024 * 1024, "Le tas WebAssembly dépasse 512 Mio.");
    assert(tickMemoryCurrentBytes > 0 && tickMemoryPeakBytes >= tickMemoryCurrentBytes, "La mémoire Python du runtime Pyodide doit être mesurable.");
    assert(tickMemoryPeakBytes < benchmarkScenario.max_python_memory_bytes, "La mémoire Python tracée dépasse 256 Mio.");
    const tickWallP95Ms = tickWallMetrics.p95;
    const tickCpuP95Ms = tickCpuMetrics.p95;


    const postTicks = await send(firstPage, "state", {session_id: sessionId});
    assert.equal(postTicks.status, 200);
    assert.equal(
      postTicks.body.revision,
      firstView.body.revision + benchmarkScenario.tick_count,
    );
    const secondResumeToken = registeredSecond.body.resume_token;
    for (const extraPage of extraPages) {
      await extraPage.evaluate(() => window.p2pPort.close());
      await extraPage.close();
    }
    await firstPage.evaluate(() => window.p2pPort.close());
    await secondPage.evaluate(() => window.p2pPort.close());
    await firstPage.close();
    await secondPage.close();
    await new Promise(resolve => setTimeout(resolve, 1000));

    const restartedPage = await context.newPage();
    await connect(restartedPage, origin, "restarted");
    const resumeStarted = performance.now();
    const resumedFirst = await send(restartedPage, "resume", {
      client_id: firstClient.client_id,
      resume_token: firstResumeToken,
      session_id: sessionId,
    });
    const resumeLatencyMs = performance.now() - resumeStarted;
    assert.equal(resumedFirst.status, 200);
    assert(resumedFirst.body.state.revision >= postTicks.body.revision);
    assert.notEqual(resumedFirst.body.resume_token, firstResumeToken);

    const restartedSecondPage = await context.newPage();
    await connect(restartedSecondPage, origin, "restarted");
    const resumedSecond = await send(restartedSecondPage, "resume", {
      client_id: secondClient.client_id,
      resume_token: secondResumeToken,
      session_id: sessionId,
    });
    assert.equal(resumedSecond.status, 200);
    assert(resumedSecond.body.state.revision >= resumedFirst.body.state.revision);
    assert.notEqual(resumedSecond.body.resume_token, secondResumeToken);

    const firstRestoredView = await send(restartedPage, "state", {session_id: sessionId});
    const secondRestoredView = await send(restartedSecondPage, "state", {session_id: sessionId});
    assert.equal(firstRestoredView.status, 200);
    assert.equal(secondRestoredView.status, 200);
    assert(firstRestoredView.body.revision >= resumedFirst.body.state.revision);
    assert(secondRestoredView.body.revision >= resumedSecond.body.state.revision);
    assert(secondRestoredView.body.revision >= firstRestoredView.body.revision);
    for (const pair of extraSessions) {
      const leaderPage = await context.newPage();
      const memberPage = await context.newPage();
      await connect(leaderPage, origin, "restarted");
      await connect(memberPage, origin, "restarted");
      const resumedLeader = await send(leaderPage, "resume", {
        client_id: pair.leader.client_id, resume_token: pair.leaderToken,
        session_id: pair.sessionId,
      });
      const resumedMember = await send(memberPage, "resume", {
        client_id: pair.member.client_id, resume_token: pair.memberToken,
        session_id: pair.sessionId,
      });
      assert.equal(resumedLeader.status, 200);
      assert.equal(resumedMember.status, 200);
      const leaderState = await send(leaderPage, "state", {session_id: pair.sessionId});
      const memberState = await send(memberPage, "state", {session_id: pair.sessionId});
      assert.equal(leaderState.body.revision, memberState.body.revision);
      await leaderPage.close();
      await memberPage.close();
    }

    process.stdout.write("P2P browser: validation du stockage navigateur.\\n");
    const storage = await restartedPage.evaluate(async () => {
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
      metadata: {
        schema_version: 1,
        generated_at_utc: new Date().toISOString(),
        environment: {
          runtime: "browser",
          browser: browserName,
          user_agent: await restartedPage.evaluate(() => navigator.userAgent),
          platform: await restartedPage.evaluate(() => navigator.platform),
          node_version: process.version,
          python_version: tickSamples[0].pythonVersion,
        },
        scenario: {
          id: benchmarkScenario.scenario_id,
          parameters: {
            random_seed: benchmarkScenario.random_seed,
            actions: benchmarkScenario.actions,
          client_count: requestedClientCount,
            tick_count: benchmarkScenario.tick_count,
            tick_interval_ms: benchmarkScenario.tick_interval_ms,
            measurement_timeout_ms: benchmarkScenario.measurement_timeout_ms,
            max_tick_cpu_ms: benchmarkScenario.max_tick_cpu_ms,
            max_python_memory_bytes: benchmarkScenario.max_python_memory_bytes,
          },
        },
        sample_count: tickSamples.length,
        percentile_method: "nearest-rank (one-based rank, ceil(n*p))",
      },
      sample_outcomes: {
        attempts: benchmarkScenario.tick_count,
        successful: tickSamples.length,
        failed: benchmarkScenario.tick_count - tickSamples.length,
        incomplete: 0,
        timeouts: 0,
        failure_rate: (benchmarkScenario.tick_count - tickSamples.length) / benchmarkScenario.tick_count,
      },
      sample_count: tickSamples.length,
      tickWallMetricsMs: tickWallMetrics,
      tickCpuMetricsMs: tickCpuMetrics,
      performanceBudget: {
        metric: "tick_cpu_p95_ms",
        value_ms: tickCpuP95Ms,
        limit_ms: benchmarkScenario.max_tick_cpu_ms,
        met: tickCpuP95Ms < benchmarkScenario.max_tick_cpu_ms,
      },
      runtime: "pyodide-sharedworker",
      randomSeed: benchmarkScenario.random_seed,
      entityCount: tickSamples[0].entityCount,
      sessionCount: tickSamples[0].sessionCount,
      entityCounts: {
        characters: tickSamples[0].characterCount,
        mobs: tickSamples[0].mobCount,
      },
      simulationDiagnostics: {
        position: tickSamples[0].position,
        step: tickSamples[0].step,
        levels: tickSamples[0].levels,
        rng_state: tickSamples[0].rngState,
        spawner_count: tickSamples[0].spawnerCount,
        rpg_maps_file: tickSamples[0].mapsFile,
      },
      browser: browserName,
      scenarioId: benchmarkScenario.scenario_id,
      actions: benchmarkScenario.actions,
      clientCount: benchmarkClients.length,
      tickCount: tickSamples.length,
      tickIntervalMs: benchmarkScenario.tick_interval_ms,
      initialRevision: firstView.body.revision,
      finalRevision: secondRestoredView.body.revision,
      registerLatencyMs: Number(registerLatencyMs.toFixed(2)),
      createLatencyMs: Number(createLatencyMs.toFixed(2)),
      resumeLatencyMs: Number(resumeLatencyMs.toFixed(2)),
      latencyMetricsMs: Object.fromEntries(
        Object.entries(latencySamples).map(([name, values]) => [name, summarizeSamples(values)]),
      ),
      commandLatencyByActionMs: Object.fromEntries(
        Object.entries(commandLatencySamplesByAction).map(([name, values]) => [name, summarizeSamples(values)]),
      ),
      statePhaseMetricsMs: statePhaseSamples.length
        ? Object.fromEntries(
          ["token_ms", "service_state_ms", "sanitize_ms", "total_ms"].map(name => [
            name,
            summarizeSamples(statePhaseSamples.map(sample => sample[name])),
          ]),
        )
        : null,
      stateProfileCumulative,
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
    assert(
      tickCpuP95Ms < benchmarkScenario.max_tick_cpu_ms,
      `Le CPU du tick p95 (${tickCpuP95Ms.toFixed(2)} ms) dépasse le budget de ${benchmarkScenario.max_tick_cpu_ms} ms.`,
    );
    await context.close();
  } finally {
    await browser.close();
    server.closeAllConnections();
    await new Promise(resolve => server.close(resolve));
  }
})().catch(error => {
  process.exitCode = 1;
  const wallSamples = tickSamples.map(sample => sample.tickAndSyncMs);
  const cpuSamples = tickSamples.map(sample => sample.tickCpuMs);
  const failed = Math.max(0, tickAttempts - tickSamples.length);
  const timedOut = error.code === "timeout" || /timeout|n'a pas répondu/i.test(String(error.message));
  const summary = values => {
    if (!values.length) {
      return {
        sample_count: 0, p50: null, p95: null, p99: null, mean: null,
        median: null, population_stddev: null, population_variance: null,
        min: null, max: null,
      };
    }
    return summarizeSamples(values);
  };
  const partialReport = {
    metadata: {
      schema_version: 1,
      generated_at_utc: new Date().toISOString(),
      environment: {runtime: "browser", browser: browserName, node_version: process.version},
      scenario: {
        id: benchmarkScenario.scenario_id,
        parameters: {
          random_seed: benchmarkScenario.random_seed,
          actions: benchmarkScenario.actions,
            client_count: requestedClientCount,
          tick_count: benchmarkScenario.tick_count,
          tick_interval_ms: benchmarkScenario.tick_interval_ms,
          measurement_timeout_ms: benchmarkScenario.measurement_timeout_ms,
        },
      },
      sample_count: tickSamples.length,
      percentile_method: "nearest-rank (one-based rank, ceil(n*p))",
    },
    sample_count: tickSamples.length,
    sample_outcomes: {
      attempts: tickAttempts,
      successful: tickSamples.length,
      failed,
      incomplete: timedOut ? 0 : failed,
      timeouts: timedOut ? failed : 0,
      failure_rate: tickAttempts ? failed / tickAttempts : 0,
    },
    tickWallMetricsMs: summary(wallSamples),
    tickCpuMetricsMs: summary(cpuSamples),
    tickWallSamplesMs: wallSamples,
    tickCpuSamplesMs: cpuSamples,
    runtime: "pyodide-sharedworker",
    browser: browserName,
    scenarioId: benchmarkScenario.scenario_id,
    actions: benchmarkScenario.actions,
    randomSeed: benchmarkScenario.random_seed,
    clientCount: requestedClientCount,
    tickCount: tickSamples.length,
    attemptedTickCount: tickAttempts,
    comparison_valid: false,
    error: {type: error.name || "Error", message: String(error.message || error), stack: String(error.stack || error)},
    performanceBudget: {met: false, violations: ["benchmark_incomplete"]},
  };
  if (process.env.P2P_BENCHMARK_OUTPUT) {
    fs.writeFileSync(
      process.env.P2P_BENCHMARK_OUTPUT,
      JSON.stringify(partialReport, null, 2) + "\n",
    );
  }
  process.stderr.write(String(error.stack || error) + "\n");
});
