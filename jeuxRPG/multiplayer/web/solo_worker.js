"use strict";
let python, database, activeToken = "", subscribed = false, dirty = false, stateQueued = false;
let queue = Promise.resolve();
let lastSaved = null;
function transaction(mode, operation) {
  return new Promise((resolve, reject) => {
    const tx = database.transaction("saves", mode);
    const request = operation(tx.objectStore("saves"));
    tx.oncomplete = () => resolve(request.result);
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}
async function save() {
  if (!dirty) return;
  const bytes = snapshot("solo.save()");
  if (bytes.byteLength > 32 * 1024 * 1024) throw new Error("Sauvegarde trop volumineuse (maximum 32 Mo).");
  if (lastSaved && bytes.length === lastSaved.length && bytes.every((value, index) => value === lastSaved[index])) { dirty = false; return; }
  await transaction("readwrite", store => {
    if (lastSaved) store.put(lastSaved, "previous");
    return store.put(bytes, "game");
  });
  lastSaved = bytes;
  dirty = false;
  postMessage({type: "saved", at: Date.now()});
}
function snapshot(expression) {
  const proxy = python.runPython(expression);
  let bytes;
  try { bytes = new Uint8Array(proxy.toJs()); } finally { proxy.destroy(); }
  return bytes;
}
function progress(title,detail) { postMessage({type:"progress",title,detail}); }
function loadSaved(bytes) {
  if (bytes == null) { python.runPython("candidate = SoloGame()"); return; }
  python.FS.writeFile("/incoming.sqlite3", new Uint8Array(bytes));
  try { python.runPython("with open('/incoming.sqlite3', 'rb') as saved_file: candidate = SoloGame(saved_file.read())"); }
  finally { python.FS.unlink("/incoming.sqlite3"); }
}
function selectCandidate() {
  python.runPython("if 'solo' in globals(): solo.close()\nsolo = candidate\ndel candidate");
  activeToken = ""; subscribed = false;
}
async function replaceSave(bytes) {
  if (!bytes?.byteLength || bytes.byteLength > 32 * 1024 * 1024) throw new Error("Sauvegarde invalide (maximum 32 Mo).");
  loadSaved(bytes);
  const normalized = snapshot("candidate.save()");
  if (normalized.byteLength > 32 * 1024 * 1024) {
    python.runPython("candidate.close()\ndel candidate");
    throw new Error("Sauvegarde trop volumineuse après migration (maximum 32 Mo).");
  }
  try {
    await transaction("readwrite", store => {
      if (lastSaved) store.put(lastSaved, "previous");
      return store.put(normalized, "game");
    });
  } catch (error) { python.runPython("candidate.close()\ndel candidate"); throw error; }
  selectCandidate(); lastSaved = normalized; dirty = false;
  return true;
}
async function initialize(importBytes) {
  progress("Ouverture de la sauvegarde", "Lecture des personnages sur cet appareil.");
  database = await new Promise((resolve, reject) => {
    const request = indexedDB.open("jeux-rpg-solo", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("saves");
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
  const saved = await transaction("readonly", store => store.get("game"));
  const previous = await transaction("readonly", store => store.get("previous"));
  progress("Chargement du moteur solo", "Initialisation du moteur Python et WebAssembly.");
  const {loadPyodide} = await import("https://cdn.jsdelivr.net/pyodide/v314.0.7/full/pyodide.mjs");
  python = await loadPyodide({indexURL: "https://cdn.jsdelivr.net/pyodide/v314.0.7/full/"});
  progress("Chargement du monde", "Lecture des cartes, des classes et des aventures.");
  const response = await fetch("/solo-engine.zip");
  if (!response.ok) throw new Error("Moteur solo indisponible.");
  python.unpackArchive(await response.arrayBuffer(), "zip", {extractDir: "/engine"});
  progress("Restauration des personnages", "Ouverture de votre aventure locale.");
  python.runPython("import sys, json\nsys.path.insert(0, '/engine')\nfrom jeuxRPG.multiplayer.browser_solo import SoloGame");
  if (importBytes) {
    try {
      loadSaved(saved); python.runPython("candidate.close()\ndel candidate");
      lastSaved = saved || null;
    } catch {
      if (saved) await transaction("readwrite", store => store.put(saved, "damaged"));
    }
    await replaceSave(importBytes); return;
  }
  try {
    if (saved == null && previous != null) throw new Error("Sauvegarde principale absente.");
    loadSaved(saved); lastSaved = saved || null;
  }
  catch (error) {
    // Never replace a save created by a newer engine with an older backup.
    if (!previous || String(error).includes("Base plus récente")) throw error;
    loadSaved(previous);
    if (saved != null) await transaction("readwrite", store => store.put(saved, "damaged"));
    lastSaved = previous; dirty = true;
    postMessage({type:"recovered", message:"Sauvegarde principale illisible : la version précédente a été récupérée. Exportez une copie de votre aventure."});
  }
  selectCandidate();
}
function request(message) {
  python.globals.set("request_json", JSON.stringify(message));
  return JSON.parse(python.runPython("solo.request(json.loads(request_json))"));
}
onmessage = event => {
  queue = queue.then(async () => {
    const {id, type, payload} = event.data;
    try {
      let result;
      if (type === "init") { await initialize(payload?.importBytes); result = true; }
      else if (type === "flush") { await save(); result = true; }
      else if (type === "export") {
        // Rescue the current in-memory adventure even when IndexedDB is full.
        result = snapshot("solo.save()");
        if (result.byteLength > 32 * 1024 * 1024) throw new Error("Sauvegarde trop volumineuse (maximum 32 Mo).");
      }
      else if (type === "import") { await save(); result = await replaceSave(payload); }
      else if (type === "restore") {
        const previous = await transaction("readonly", store => store.get("previous"));
        if (!previous) throw new Error("Aucune sauvegarde précédente disponible.");
        await save();
        result = await replaceSave(previous);
      }
      else if (type === "subscribe") { subscribed = payload; result = true; }
      else {
        result = request(payload);
        dirty = true;
        if (payload.path === "/api/account/character" && result.status === 200) activeToken = result.body.token;
        if (payload.path === "/api/state") activeToken = payload.token;
        if (payload.path === "/api/account/logout") { activeToken = ""; subscribed = false; }
        if (payload.path.startsWith("/api/account/")) await save();
        if (payload.path === "/api/commands" && result.status === 200) postMessage({type: "state", result: request({path: "/api/state", token: activeToken})});
      }
      postMessage({id, result});
    } catch (error) { postMessage({id, error: String(error.message || error)}); }
  });
};
setInterval(() => {
  if (!python || !subscribed || !activeToken || stateQueued) return;
  stateQueued=true;
  queue = queue.then(() => {
    const result = request({path: "/api/state", token: activeToken});
    dirty = true;
    postMessage({type: "state", result});
  }).catch(error => postMessage({type: "error", operation: "state", error: String(error)})).finally(()=>{stateQueued=false;});
}, 100);
setInterval(() => { if (python) queue = queue.then(save).catch(error => postMessage({type: "error", error: String(error)})); }, 5000);
