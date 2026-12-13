"use strict";

let runtimePromise;
let queue = Promise.resolve();
let persistenceDegraded = false;
let persistenceFailureCode = "persistence_unavailable";
let hostUnavailable = false;
let tickerStarted = false;
let tickQueued = false;
const clients = new WeakMap();

function createResumeToken() {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return Array.from(bytes, value => value.toString(16).padStart(2, "0")).join("");
}

function persistenceErrorCode(error) {
  return error?.name === "QuotaExceededError"
    ? "storage_quota_exceeded"
    : "persistence_unavailable";
}

async function synchronize(python) {
  await new Promise((resolve, reject) => {
    python.FS.syncfs(false, error => error ? reject(error) : resolve());
  });
}

function startTicker(python) {
  if (tickerStarted) return;
  tickerStarted = true;
  setInterval(() => {
    if (tickQueued || persistenceDegraded || hostUnavailable) return;
    tickQueued = true;
    queue = queue
      .then(async () => {
        if (persistenceDegraded || hostUnavailable) return;
        const advanced = python.runPython("host.tick()");
        if (!advanced) return;
        try {
          await synchronize(python);
        } catch (error) {
          persistenceDegraded = true;
          persistenceFailureCode = persistenceErrorCode(error);
        }
      })
      .catch(() => {
        hostUnavailable = true;
      })
      .finally(() => {
        tickQueued = false;
      });
  }, 200);
}

async function initialize() {
  const archivePromise = fetch("/solo-engine.zip")
    .then(async response => {
      if (!response.ok) throw new Error("Archive du moteur P2P indisponible.");
      return response.arrayBuffer();
    })
    .then(
      buffer => ({buffer}),
      error => ({error}),
    );
  const {loadPyodide} = await import("https://cdn.jsdelivr.net/pyodide/v314.0.7/full/pyodide.mjs");
  const python = await loadPyodide({
    indexURL: "https://cdn.jsdelivr.net/pyodide/v314.0.7/full/",
  });
  const dataDirectory = "/p2p-data";
  if (!python.FS.analyzePath(dataDirectory).exists) python.FS.mkdir(dataDirectory);
  python.FS.mount(python.FS.filesystems.IDBFS, {}, dataDirectory);
  try {
    await new Promise((resolve, reject) => {
      python.FS.syncfs(true, error => error ? reject(error) : resolve());
    });
  } catch (error) {
    persistenceDegraded = true;
    persistenceFailureCode = persistenceErrorCode(error);
    throw new Error("Le stockage persistant de l'hôte local est indisponible.");
  }
  const archive = await archivePromise;
  if (archive.error) throw archive.error;
  python.unpackArchive(archive.buffer, "zip", {extractDir: "/engine"});
  const seedValue = new URL(self.location.href).searchParams.get("benchmark_seed");
  const benchmarkSeed = /^\d{1,10}$/.test(seedValue || "") ? Number(seedValue) : null;
  const seedSource = benchmarkSeed === null
    ? ""
    : `import random\nrandom.seed(${benchmarkSeed})\nrandom_source = random.Random(${benchmarkSeed}).random\n`;
  const randomArgument = benchmarkSeed === null ? "" : ", random_source=random_source";
  python.runPython(
    `import sys\nsys.path.insert(0, '/engine')\nfrom jeuxRPG.multiplayer.p2p_host import P2PHostRuntime\n${seedSource}host = P2PHostRuntime(database_path='/p2p-data/host.sqlite3', living_world=True${randomArgument})`,
  );
  startTicker(python);
  return python;
}

function runtime() {
  if (!runtimePromise) {
    runtimePromise = initialize().catch(error => {
      hostUnavailable = true;
      throw error;
    });
  }
  return runtimePromise;
}

async function dispatch(port, message) {
  const id = message?.id;
  try {
    if (!Number.isSafeInteger(id) || id < 1 || typeof message.type !== "string") {
      throw new Error("Message du client local invalide.");
    }
    const payload = message.payload && typeof message.payload === "object"
      ? message.payload
      : {};
    let clientId = clients.get(port);
    let resumeToken;
    if (message.type === "register") {
      if (clientId) throw new Error("Ce client local est déjà enregistré.");
      resumeToken = createResumeToken();
    } else if (message.type === "resume") {
      if (clientId) throw new Error("Ce client local est déjà enregistré.");
      if (typeof payload.client_id !== "string" || typeof payload.resume_token !== "string") {
        throw new Error("Identifiants de reprise invalides.");
      }
      clientId = payload.client_id;
      resumeToken = createResumeToken();
    } else if (!clientId) {
      throw new Error("Enregistrez ou reprenez le client local avant de jouer.");
    }
    const request = {
      ...payload,
      type: message.type,
      ...(message.type === "register" ? {resume_token: resumeToken} : {}),
      ...(message.type === "resume" ? {next_resume_token: resumeToken} : {}),
      ...(message.type === "register" || message.type === "resume" ? {client_id: clientId || payload.client_id} : {client_id: clientId}),
    };
    const python = await runtime();
    if (persistenceDegraded) {
      port.postMessage({
        id,
        result: {
          status: 503,
          body: {
            error: persistenceFailureCode,
            message: persistenceFailureCode === "storage_quota_exceeded"
              ? "Le quota de stockage du navigateur est épuisé. Libérez de l'espace avant de redémarrer l'hôte."
              : "Le stockage local n'est plus fiable ; redémarrez l'hôte.",
          },
        },
      });
      return;
    }
    python.globals.set("p2p_host_request", JSON.stringify(request));
    const result = JSON.parse(python.runPython("host.handle(p2p_host_request)"));
    if (result.status === 200 && ["register", "resume", "command", "revoke"].includes(message.type)) {
      try {
        await synchronize(python);
      } catch (error) {
        persistenceDegraded = true;
        persistenceFailureCode = persistenceErrorCode(error);
        port.postMessage({
          id,
          result: {
            status: 503,
            body: {
              error: persistenceFailureCode,
              message: persistenceFailureCode === "storage_quota_exceeded"
                ? "Le quota de stockage du navigateur est épuisé ; la commande n'a pas été confirmée durablement."
                : "La commande n'a pas pu être confirmée durablement.",
            },
          },
        });
        return;
      }
    }
    if (message.type === "register" && result.status === 200) {
      clientId = payload.client_id;
      clients.set(port, clientId);
      result.body.resume_token = resumeToken;
    }
    if (message.type === "resume" && result.status === 200) {
      clients.set(port, clientId);
    }
    if (message.type === "revoke" && result.status === 200) {
      clients.delete(port);
    }
    port.postMessage({id, result});
  } catch (error) {
    if (hostUnavailable) {
      port.postMessage({
        id,
        result: {
          status: 503,
          body: {
            error: persistenceDegraded ? persistenceFailureCode : "host_unavailable",
            message: persistenceDegraded
              ? "Le stockage persistant de l'hôte local est indisponible."
              : "L'hôte local n'a pas pu démarrer.",
          },
        },
      });
    } else {
      port.postMessage({id, error: String(error.message || error)});
    }
  }
}

onconnect = event => {
  const port = event.ports[0];
  port.onmessage = ({data}) => {
    queue = queue
      .then(() => dispatch(port, data))
      .catch(error => port.postMessage({
        id: data?.id,
        error: String(error.message || error),
      }));
  };
  port.start();
};
