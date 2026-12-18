"use strict";
globalThis.createRpgSoloTransport = async function ({onProgress, importBytes, reset} = {}) {
  if (!navigator.locks) throw new Error("Ce navigateur ne permet pas la sauvegarde solo sécurisée. Utilisez un navigateur récent.");
  let release, readyResolve, readyReject;
  const locked = new Promise((resolve, reject) => { readyResolve = resolve; readyReject = reject; });
  const lockTask = navigator.locks.request("jeux-rpg-solo", {ifAvailable: true}, async lock => {
    if (!lock) { readyReject(new Error("Le mode solo est déjà ouvert dans un autre onglet.")); return; }
    readyResolve();
    await new Promise(resolve => { release = resolve; });
  }).catch(readyReject);
  await locked;
  let worker;
  try { worker = new Worker(document.querySelector('meta[name="rpg-solo-worker"]')?.content || "/solo_worker.js", {type: "module"}); }
  catch (error) { release(); await lockTask; throw error; }
  const pending = new Map();
  let sequence = 0, closed = false, terminalError = null;
  const transport = {connected: true, onState: null, onConnection: null, onSave: null, onError: null, onProgress};
  function terminate(error) {
    if (closed) return;
    closed = true; terminalError = error; transport.connected = false;
    worker.terminate(); release();
    for (const task of [...pending.values()]) task.reject(error);
    transport.onConnection?.();
  }
  function send(type, payload, signal) {
    if (closed) return Promise.reject(terminalError || new Error("Le mode solo est fermé."));
    if (signal?.aborted) return Promise.reject(new DOMException("Requête annulée", "AbortError"));
    const id = ++sequence;
    return new Promise((resolve, reject) => {
      const finish = (callback, value) => { pending.delete(id); signal?.removeEventListener("abort", abort); callback(value); };
      const abort = () => finish(reject, new DOMException("Requête annulée", "AbortError"));
      pending.set(id, {resolve: value => finish(resolve, value), reject: error => finish(reject, error)});
      signal?.addEventListener("abort", abort, {once: true});
      try { worker.postMessage({id, type, payload}); }
      catch (error) { finish(reject, error); }
    });
  }
  worker.onmessage = ({data}) => {
    if (closed) return;
    if (data.type === "progress") { transport.onProgress?.(data); return; }
    if (data.type === "recovered") { transport.recoveryNotice = data.message; return; }
    if (data.type === "state") { transport.onState?.(data.result); return; }
    if (data.type === "saved") { transport.onSave?.(data.at); return; }
    if (data.type === "error") { transport.onError?.(Object.assign(new Error(data.error),{operation:data.operation})); return; }
    const task = pending.get(data.id);
    if (!task) return;
    if (data.error) task.reject(new Error(data.error)); else task.resolve(data.result);
  };
  worker.onerror = event => {
    if (closed) return;
    event.preventDefault?.();
    const error = new Error(event.message || "Le moteur solo a été interrompu.");
    terminate(error); transport.onError?.(error);
  };
  worker.onmessageerror = () => { if (closed) return; const error = new Error("Réponse du moteur solo illisible."); terminate(error); transport.onError?.(error); };
  transport.request = async (path, options = {}) => {
    if (options.signal?.aborted) throw new DOMException("Aborted", "AbortError");
    const result = await send("request", {path, body: options.body ? JSON.parse(options.body) : null, token: (options.headers?.Authorization || "").replace(/^Bearer /, "")}, options.signal);
    return new Response(JSON.stringify(result.body), {status: result.status, headers: {"Content-Type": "application/json"}});
  };
  transport.subscribe = value => send("subscribe", value);
  transport.flush = () => send("flush");
  transport.exportSave = () => send("export");
  transport.importSave = bytes => send("import", bytes);
  transport.resetSave = () => send("reset");
  transport.restorePrevious = () => send("restore");
  transport.close = async ({discard = false} = {}) => {
    if (!closed) {
      if (!discard) await transport.flush();
      terminate(new Error("Mode solo fermé."));
    }
    await lockTask;
  };
  const startupDeadline = setTimeout(() => terminate(new Error("Le chargement du moteur solo dépasse le délai prévu. Réessayez.")), 120000);
  try { await send("init", {importBytes, reset}); } catch (error) { terminate(error); await lockTask; throw error; }
  finally { clearTimeout(startupDeadline); }
  return transport;
};
