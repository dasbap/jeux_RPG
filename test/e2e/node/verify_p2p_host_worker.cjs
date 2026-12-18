"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const {execFileSync} = require("node:child_process");
require("../../../.solo-test/node_modules/fake-indexeddb/auto");
const {IDBDatabase} = require("../../../.solo-test/node_modules/fake-indexeddb");
const {loadPyodide} = require("../../../.solo-test/node_modules/pyodide/pyodide.js");

const archive = execFileSync(
  process.env.PYTHON || "python",
  [
    "-c",
    "import sys; from jeuxRPG.multiplayer.browser_solo_assets import engine_archive; sys.stdout.buffer.write(engine_archive())",
  ],
);

let cryptoSequence = 0;
let abortNextWriteTransaction = false;
const originalTransaction = IDBDatabase.prototype.transaction;
IDBDatabase.prototype.transaction = function(...args) {
  const transaction = originalTransaction.apply(this, args);
  if (abortNextWriteTransaction && args[1] === "readwrite") {
    abortNextWriteTransaction = false;
    const originalObjectStore = transaction.objectStore.bind(transaction);
    transaction.objectStore = name => {
      const store = originalObjectStore(name);
      const originalPut = store.put.bind(store);
      store.put = (...values) => {
        const request = originalPut(...values);
        transaction.abort();
        return request;
      };
      return store;
    };
  }
  return transaction;
};

function sharedWorker() {
  let nextId = 0;
  const pending = new Map();
  let failNextSync = false;
  let failAfterSync = false;
  let failPopulateSync = false;
  let failNextQuotaSync = false;
  const timers = [];
  const context = {
    Uint8Array,
    crypto: {
      getRandomValues(bytes) {
        cryptoSequence += 1;
        bytes.fill(cryptoSequence);
        return bytes;
      },
    },
    onconnect: null,
    Promise,
    JSON,
    Number,
    Object,
    String,
    WeakMap,
    Error,
    setInterval(callback, delay) {
      timers.push({callback, delay});
      return timers.length;
    },
    loadPyodide: async () => {
      const python = await loadPyodide();
      const syncfs = python.FS.syncfs.bind(python.FS);
      python.FS.syncfs = (populate, callback) => {
        if (failPopulateSync && populate) {
          failPopulateSync = false;
          callback(new Error("Échec de restauration IndexedDB simulé."));
          return;
        }
        if (failNextQuotaSync && !populate) {
          failNextQuotaSync = false;
          callback(Object.assign(new Error("Quota IndexedDB dépassé."), {name: "QuotaExceededError"}));
          return;
        }
        if (failNextSync && !populate) {
          failNextSync = false;
          callback(new Error("Échec IndexedDB simulé."));
          return;
        }
        if (failAfterSync && !populate) {
          failAfterSync = false;
          syncfs(populate, error => callback(error || new Error("Accusé de synchronisation interrompu.")));
          return;
        }
        syncfs(populate, callback);
      };
      return python;
    },
    fetch: async url => {
      assert.equal(url, "/solo-engine.zip");
      return {
        ok: true,
        arrayBuffer: async () => new Uint8Array(archive).buffer,
      };
    },
  };
  vm.createContext(context);
  const source = fs.readFileSync(
    "jeuxRPG/multiplayer/web/p2p_host_worker.js",
    "utf8",
  );
  const loaderImport = 'const {loadPyodide} = await import("https://cdn.jsdelivr.net/pyodide/v314.0.7/full/pyodide.mjs");';
  assert(source.includes(loaderImport));
  vm.runInContext(
    source.replace(loaderImport, "const loadPyodide = globalThis.loadPyodide;"),
    context,
  );
  function connect() {
    const port = {
      onmessage: null,
      start() {},
      postMessage(message) {
        const task = pending.get(message.id);
        if (!task) return;
        pending.delete(message.id);
        if (message.error) task.reject(new Error(message.error));
        else task.resolve(message.result);
      },
    };
    context.onconnect({ports: [port]});
    return {
      send(type, payload = {}) {
        const id = ++nextId;
        return new Promise((resolve, reject) => {
          pending.set(id, {resolve, reject});
          port.onmessage({data: {id, type, payload}});
        });
      },
    };
  }
  return {
    connect,
    getRuntime: () => context.runtime(),
    async getRuntimeError() {
      try {
        await context.runtime();
        return null;
      } catch (error) {
        return String(error.stack || error);
      }
    },
    async runScheduledTick() {
      const timer = timers[0];
      assert.ok(timer);
      assert.equal(timer.delay, 200);
      timer.callback();
      await vm.runInContext("queue", context);
    },
    failNextSync: () => { failNextSync = true; },
    abortDuringSync: () => { abortNextWriteTransaction = true; },
    failNextQuotaSync: () => { failNextQuotaSync = true; },
    failAfterSync: () => { failAfterSync = true; },
    failPopulateSync: () => { failPopulateSync = true; },
  };
}

(async () => {
  const worker = sharedWorker();
  const first = worker.connect();
  const second = worker.connect();

  const [registeredFirst, registeredSecond] = await Promise.all([
    first.send("register", {
      client_id: "local-client-1",
      name: "Joueur local 1",
      class_name: "Knight",
    }),
    second.send("register", {
      client_id: "local-client-2",
      name: "Joueur local 2",
      class_name: "Mage",
    }),
  ]);
  assert.equal(
    registeredFirst.status,
    200,
    JSON.stringify(registeredFirst.body) + "\\n" + await worker.getRuntimeError(),
  );
  assert.equal(registeredSecond.status, 200, JSON.stringify(registeredSecond.body));
  assert.equal(registeredFirst.body.player.name, "Joueur local 1");
  assert.equal("token" in registeredFirst.body, false);
  assert.equal(registeredSecond.body.player.name, "Joueur local 2");
  assert.match(registeredFirst.body.resume_token, /^[0-9a-f]{64}$/);
  assert.match(registeredSecond.body.resume_token, /^[0-9a-f]{64}$/);

  const created = await first.send("command", {
    request_id: "local-host-create",
    action: "create",
    params: {},
  });
  assert.equal(created.status, 200);
  const sessionId = created.body.session.id;
  const joined = await second.send("command", {
    request_id: "local-host-join",
    action: "join",
    params: {invite: created.body.invite},
  });
  assert.equal(joined.status, 200);
  assert.equal(joined.body.session.id, sessionId);
  assert.equal(joined.body.session.players.length, 2);

  const started = await first.send("command", {
    request_id: "local-host-start",
    action: "start",
    params: {
      session_id: sessionId,
      revision: joined.body.session.revision,
    },
  });
  assert.equal(started.status, 200);
  assert.equal(started.body.session.state, "running");

  const before = await second.send("state", {session_id: sessionId});
  assert.equal(before.status, 200);
  assert.equal(before.body.players.length, 2);
  const attacked = await first.send("command", {
    request_id: "local-host-attack",
    action: "attack",
    params: {
      session_id: sessionId,
      revision: before.body.revision,
    },
  });
  assert.equal(attacked.status, 200);

  const afterFirst = await first.send("state", {session_id: sessionId});
  const afterSecond = await second.send("state", {session_id: sessionId});
  assert.equal(afterFirst.body.revision, afterSecond.body.revision);
  const sharedPlayers = session => session.players.map(player => ({
    id: player.id,
    hp: player.hp,
    max_hp: player.max_hp,
    damage: player.damage,
  }));
  assert.deepEqual(
    sharedPlayers(afterFirst.body),
    sharedPlayers(afterSecond.body),
  );
  assert(
    afterSecond.body.events.some(event => event.message.includes("attaque")),
  );
  const latestEvent = afterSecond.body.events.at(-1);
  assert.equal(latestEvent.event_type, "message");
  assert.equal(latestEvent.tick, afterSecond.body.revision);
  assert(latestEvent.sequence > 0);

  const third = worker.connect();
  const registeredThird = await third.send("register", {
    client_id: "local-client-3",
    name: "Joueur local 3",
    class_name: "Knight",
  });
  assert.equal(registeredThird.status, 200);
  const adventure = await third.send("command", {
    request_id: "local-host-tutorial",
    action: "tutorial",
    params: {},
  });
  assert.equal(adventure.status, 200);
  const tickPython = await worker.getRuntime();
  tickPython.globals.set("tick_session_id", adventure.body.session.id);
  const beforeTick = Number(tickPython.runPython(
    "host.service.simulation_store.load_state(tick_session_id).tick",
  ));
  await worker.runScheduledTick();
  const afterTick = Number(tickPython.runPython(
    "host.service.simulation_store.load_state(tick_session_id).tick",
  ));
  assert.equal(afterTick, beforeTick + 1);

  const reconnectedFirst = worker.connect();
  const resumed = await reconnectedFirst.send("resume", {
    client_id: "local-client-1",
    resume_token: registeredFirst.body.resume_token,
    session_id: sessionId,
  });
  assert.equal(resumed.status, 200);
  assert.equal(resumed.body.state.revision, attacked.body.session.revision);
  assert.match(resumed.body.resume_token, /^[0-9a-f]{64}$/);
  assert.notEqual(resumed.body.resume_token, registeredFirst.body.resume_token);
  const invalidResume = await worker.connect().send("resume", {
    client_id: "local-client-1",
    resume_token: "0".repeat(64),
    session_id: sessionId,
  });
  assert.equal(invalidResume.status, 401);

  await assert.rejects(
    first.send("register", {
      client_id: "local-client-1-again",
      name: "Doublon",
      class_name: "Knight",
    }),
    /déjà enregistré/,
  );

  const restartedWorker = sharedWorker();
  const restartedPython = await restartedWorker.getRuntime();
  restartedPython.globals.set("expected_session_id", sessionId);
  const persisted = JSON.parse(restartedPython.runPython([
    "import json",
    "row = host.db.execute('SELECT revision FROM sessions WHERE id=?', (expected_session_id,)).fetchone()",
    "json.dumps({'found': row is not None, 'revision': row['revision'] if row else None})",
  ].join("\n")).toString());
  assert.equal(persisted.found, true);
  assert.equal(persisted.revision, attacked.body.session.revision);

  const restartedClient = restartedWorker.connect();
  const resumedAfterRestart = await restartedClient.send("resume", {
    client_id: "local-client-1",
    resume_token: resumed.body.resume_token,
    session_id: sessionId,
  });
  assert.equal(resumedAfterRestart.status, 200);
  assert.equal(resumedAfterRestart.body.state.revision, attacked.body.session.revision);
  assert.notEqual(resumedAfterRestart.body.resume_token, resumed.body.resume_token);
  const reusedAfterRotation = await restartedWorker.connect().send("resume", {
    client_id: "local-client-1",
    resume_token: resumed.body.resume_token,
    session_id: sessionId,
  });
  assert.equal(reusedAfterRotation.status, 401);
  const revoked = await restartedClient.send("revoke");
  assert.equal(revoked.status, 200);
  assert.equal(revoked.body.revoked, true);
  const rejectedAfterRevocation = await sharedWorker().connect().send("resume", {
    client_id: "local-client-1",
    resume_token: resumedAfterRestart.body.resume_token,
    session_id: sessionId,
  });
  assert.equal(rejectedAfterRevocation.status, 401);
  restartedPython.runPython("host.close()");

  worker.failNextSync();
  const failedSyncClient = worker.connect();
  const failedWrite = await failedSyncClient.send("register", {
    client_id: "local-client-failed-sync",
    name: "Joueur local 3",
    class_name: "Knight",
  });
  assert.equal(failedWrite.status, 503);
  assert.equal(failedWrite.body.error, "persistence_unavailable");
  const blockedRead = await second.send("state", {session_id: sessionId});
  assert.equal(blockedRead.status, 503);
  assert.equal(blockedRead.body.error, "persistence_unavailable");

  const recoveredWorker = sharedWorker();
  const recoveredPython = await recoveredWorker.getRuntime();
  recoveredPython.globals.set("failed_client_id", "local-client-failed-sync");
  const failedRegistration = JSON.parse(recoveredPython.runPython([
    "import json",
    "row = host.db.execute('SELECT 1 FROM p2p_clients WHERE client_id=?', (failed_client_id,)).fetchone()",
    "json.dumps({'persisted': row is not None})",
  ].join("\n")).toString());
  assert.equal(failedRegistration.persisted, false);
  recoveredPython.runPython("host.close()");

  const ambiguousWorker = sharedWorker();
  const ambiguousClient = ambiguousWorker.connect();
  const ambiguousRegistration = await ambiguousClient.send("register", {
    client_id: "ambiguous-client",
    name: "Joueur après interruption",
    class_name: "Knight",
  });
  assert.equal(ambiguousRegistration.status, 200);
  ambiguousWorker.failAfterSync();
  const interruptedAcknowledgement = await ambiguousClient.send("command", {
    request_id: "ambiguous-create-session",
    action: "create",
    params: {},
  });
  assert.equal(interruptedAcknowledgement.status, 503);
  assert.equal(interruptedAcknowledgement.body.error, "persistence_unavailable");

  const resumedWorker = sharedWorker();
  const resumedPython = await resumedWorker.getRuntime();
  const resumedClient = resumedWorker.connect();
  const resumedAfterInterruption = await resumedClient.send("resume", {
    client_id: "ambiguous-client",
    resume_token: ambiguousRegistration.body.resume_token,
  });
  assert.equal(resumedAfterInterruption.status, 200);
  const sessionsBeforeRetry = Number(resumedPython.runPython(
    "host.db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]",
  ));
  const committedSessionId = String(resumedPython.runPython(
    "host.db.execute('SELECT id FROM sessions ORDER BY created DESC LIMIT 1').fetchone()[0]",
  ));
  const retriedCreate = await resumedClient.send("command", {
    request_id: "ambiguous-create-session",
    action: "create",
    params: {},
  });
  assert.equal(retriedCreate.status, 200);
  assert.equal(retriedCreate.body.session.id, committedSessionId);
  const sessionsAfterRetry = Number(resumedPython.runPython(
    "host.db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]",
  ));
  assert.equal(sessionsAfterRetry, sessionsBeforeRetry);
  resumedPython.runPython("host.close()");

  const interruptedSyncWorker = sharedWorker();
  const interruptedSyncClient = interruptedSyncWorker.connect();
  const interruptedSyncRegistration = await interruptedSyncClient.send("register", {
    client_id: "interrupted-sync-client",
    name: "Joueur sync interrompue",
    class_name: "Knight",
  });
  assert.equal(interruptedSyncRegistration.status, 200);
  const interruptedSyncPython = await interruptedSyncWorker.getRuntime();
  const sessionsBeforeInterruptedSync = Number(interruptedSyncPython.runPython(
    "host.db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]",
  ));
  interruptedSyncWorker.abortDuringSync();
  const interruptedSyncMutation = await interruptedSyncClient.send("command", {
    request_id: "interrupted-sync-create",
    action: "create",
    params: {},
  });
  assert.equal(interruptedSyncMutation.status, 503);
  assert.equal(interruptedSyncMutation.body.error, "persistence_unavailable");

  const restoredAfterInterruptedSync = sharedWorker();
  const restoredAfterInterruptedSyncPython = await restoredAfterInterruptedSync.getRuntime();
  assert.equal(
    Number(restoredAfterInterruptedSyncPython.runPython(
      "host.db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]",
    )),
    sessionsBeforeInterruptedSync,
  );
  const resumedInterruptedSyncClient = restoredAfterInterruptedSync.connect();
  const resumedInterruptedSync = await resumedInterruptedSyncClient.send("resume", {
    client_id: "interrupted-sync-client",
    resume_token: interruptedSyncRegistration.body.resume_token,
  });
  assert.equal(resumedInterruptedSync.status, 200);
  const retriedInterruptedSync = await resumedInterruptedSyncClient.send("command", {
    request_id: "interrupted-sync-create",
    action: "create",
    params: {},
  });
  assert.equal(retriedInterruptedSync.status, 200);
  assert.equal(
    Number(restoredAfterInterruptedSyncPython.runPython(
      "host.db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]",
    )),
    sessionsBeforeInterruptedSync + 1,
  );
  restoredAfterInterruptedSyncPython.runPython("host.close()");

  const quotaWorker = sharedWorker();
  quotaWorker.failNextQuotaSync();
  const quotaResponse = await quotaWorker.connect().send("register", {
    client_id: "quota-exhausted-client",
    name: "Quota épuisé",
    class_name: "Knight",
  });
  assert.equal(quotaResponse.status, 503);
  assert.equal(quotaResponse.body.error, "storage_quota_exceeded");
  const blockedByQuota = await quotaWorker.connect().send("register", {
    client_id: "quota-still-exhausted-client",
    name: "Quota toujours épuisé",
    class_name: "Knight",
  });
  assert.equal(blockedByQuota.status, 503);
  assert.equal(blockedByQuota.body.error, "storage_quota_exceeded");

  const startupFailureWorker = sharedWorker();
  startupFailureWorker.failPopulateSync();
  const startupFailure = await startupFailureWorker.connect().send("register", {
    client_id: "startup-storage-failure",
    name: "Stockage indisponible",
    class_name: "Knight",
  });
  assert.equal(startupFailure.status, 503);
  assert.equal(startupFailure.body.error, "persistence_unavailable");
  const blockedStartup = await startupFailureWorker.connect().send("register", {
    client_id: "startup-storage-failure-2",
    name: "Stockage toujours indisponible",
    class_name: "Knight",
  });
  assert.equal(blockedStartup.status, 503);
  assert.equal(blockedStartup.body.error, "persistence_unavailable");
})().catch(error => {
  process.exitCode = 1;
  process.stderr.write(String(error.stack || error) + "\n");
});
