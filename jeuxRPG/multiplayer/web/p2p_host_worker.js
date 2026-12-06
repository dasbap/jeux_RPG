"use strict";

let runtimePromise;
let queue = Promise.resolve();
const clients = new WeakMap();

async function initialize() {
  const {loadPyodide} = await import("https://cdn.jsdelivr.net/pyodide/v314.0.7/full/pyodide.mjs");
  const python = await loadPyodide({
    indexURL: "https://cdn.jsdelivr.net/pyodide/v314.0.7/full/",
  });
  const response = await fetch("/solo-engine.zip");
  if (!response.ok) throw new Error("Archive du moteur P2P indisponible.");
  python.unpackArchive(await response.arrayBuffer(), "zip", {extractDir: "/engine"});
  python.runPython(
    "import sys\nsys.path.insert(0, '/engine')\nfrom jeuxRPG.multiplayer.p2p_host import P2PHostRuntime\nhost = P2PHostRuntime()",
  );
  return python;
}

function runtime() {
  if (!runtimePromise) runtimePromise = initialize();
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
    if (message.type === "register") {
      if (clientId) throw new Error("Ce client local est déjà enregistré.");
    } else if (!clientId) {
      throw new Error("Enregistrez le client local avant de jouer.");
    }
    const request = {
      ...payload,
      type: message.type,
      ...(message.type === "register" ? {} : {client_id: clientId}),
    };
    const python = await runtime();
    python.globals.set("p2p_host_request", JSON.stringify(request));
    const result = JSON.parse(python.runPython("host.handle(p2p_host_request)"));
    if (message.type === "register" && result.status === 200) {
      clientId = payload.client_id;
      clients.set(port, clientId);
    }
    port.postMessage({id, result});
  } catch (error) {
    port.postMessage({id, error: String(error.message || error)});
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
