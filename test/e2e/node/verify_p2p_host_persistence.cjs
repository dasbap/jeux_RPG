"use strict";

const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
require("../../../.solo-test/node_modules/fake-indexeddb/auto");
const {loadPyodide} = require("../../../.solo-test/node_modules/pyodide/pyodide.js");

const archive = execFileSync(
  process.env.PYTHON || "python",
  [
    "-c",
    "import sys; from jeuxRPG.multiplayer.browser_solo_assets import engine_archive; sys.stdout.buffer.write(engine_archive())",
  ],
);

async function syncfs(python, populate) {
  await new Promise((resolve, reject) => {
    python.FS.syncfs(populate, error => error ? reject(error) : resolve());
  });
}

async function createRuntime() {
  const python = await loadPyodide();
  const dataDirectory = "/p2p-data";
  assert(python.FS.filesystems.IDBFS);
  if (!python.FS.analyzePath(dataDirectory).exists) python.FS.mkdir(dataDirectory);
  python.FS.mount(python.FS.filesystems.IDBFS, {}, dataDirectory);
  await syncfs(python, true);
  python.unpackArchive(new Uint8Array(archive), "zip", {extractDir: "/engine"});
  python.runPython(
    "import sys\nsys.path.insert(0, '/engine')\nfrom jeuxRPG.multiplayer.p2p_host import P2PHostRuntime",
  );
  return python;
}

(async () => {
  const firstRuntime = await createRuntime();
  firstRuntime.runPython(
    "host = P2PHostRuntime(database_path='/p2p-data/host.sqlite3')\nhost.register('persist-client', 'Joueur persistant', 'Knight', 'b' * 64)",
  );
  const created = JSON.parse(firstRuntime.runPython(
    "import json\ncreated = host.command('persist-client', 'persistent-create', 'create', {})\njson.dumps({'session_id': created['session']['id'], 'revision': created['session']['revision']})",
  ).toString());
  firstRuntime.runPython("host.close()");
  await syncfs(firstRuntime, false);
  firstRuntime.destroy();

  const secondRuntime = await createRuntime();
  secondRuntime.globals.set("expected_session_id", created.session_id);
  secondRuntime.runPython("host = P2PHostRuntime(database_path='/p2p-data/host.sqlite3')");
  const restored = JSON.parse(secondRuntime.runPython(
    "import json\nrow = host.db.execute('SELECT revision FROM sessions WHERE id=?', (expected_session_id,)).fetchone()\njson.dumps({'found': row is not None, 'revision': row['revision'] if row else None})",
  ).toString());
  assert.equal(restored.found, true);
  assert.equal(restored.revision, created.revision);
  secondRuntime.runPython("host.close()");
  secondRuntime.destroy();
  process.stdout.write("P2P IDBFS persistence: session restored after a fresh Pyodide runtime.\n");
})().catch(error => {
  process.exitCode = 1;
  process.stderr.write(String(error.stack || error) + "\n");
});
