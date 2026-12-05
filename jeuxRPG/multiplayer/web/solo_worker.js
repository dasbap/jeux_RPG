"use strict";
let python, database, activeToken = "", subscribed = false, dirty = false, stateQueued = false;
let queue = Promise.resolve();
let lastSaved = null;
const nativeStorage = globalThis.location?.protocol === "rpg:";
function transaction(mode, operation) {
  return new Promise((resolve, reject) => {
    const tx = database.transaction("saves", mode);
    const request = operation(tx.objectStore("saves"));
    tx.oncomplete = () => resolve(request.result);
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}
async function readNative(key){
  const response=await fetch("/local-save/"+key,{cache:"no-store"});
  if(response.status===404)return undefined;
  if(!response.ok)throw new Error("Lecture de la sauvegarde AppData impossible.");
  return new Uint8Array(await response.arrayBuffer());
}
async function writeNative(key,bytes){
  const response=await fetch("/local-save/"+key,{method:"POST",headers:{"Content-Type":"application/octet-stream"},body:bytes});
  if(!response.ok)throw new Error("Écriture de la sauvegarde AppData impossible.");
}
async function readSave(key){
  return nativeStorage?readNative(key):transaction("readonly",store=>store.get(key));
}
async function writeSave(bytes){
  if(nativeStorage){
    if(lastSaved)await writeNative("previous",lastSaved);
    await writeNative("game",bytes);
  }else await transaction("readwrite",store=>{
    if(lastSaved)store.put(lastSaved,"previous");
    return store.put(bytes,"game");
  });
}
async function preserveDamaged(bytes){
  if(nativeStorage)await writeNative("damaged",bytes);
  else await transaction("readwrite",store=>store.put(bytes,"damaged"));
}
const migrationKey = "native-migration-pending";
async function migrateNative(previousExists) {
  if (previousExists && !await transaction("readonly", store => store.get(migrationKey))) return;
  const saved = await transaction("readonly", store => store.get("game"));
  const previous = await transaction("readonly", store => store.get("previous"));
  const damaged = await transaction("readonly", store => store.get("damaged"));
  if (damaged) await writeNative("damaged", damaged);
  if (saved && previous) await transaction("readwrite", store => store.put(true, migrationKey));
  if (previous) await writeNative("previous", previous);
  if (saved) await writeNative("game", saved);
  if (saved && previous) await transaction("readwrite", store => store.delete(migrationKey));
}
async function openIndexedStorage() {
  database = await new Promise((resolve, reject) => {
    const request = indexedDB.open("jeux-rpg-solo", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("saves");
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}
async function openStorage() {
  let previousExists = false;
  if (nativeStorage) {
    if (await readNative("game") !== undefined) return;
    previousExists = await readNative("previous") !== undefined;
  }
  try {
    await openIndexedStorage();
  } catch (error) {
    if (previousExists) return;
    throw error;
  }
  if (nativeStorage) {
    try {
      await migrateNative(previousExists);
    } finally {
      database.close();
      database = null;
    }
  }
}
async function save() {
  if (!dirty) return;
  const bytes = snapshot("solo.save()");
  if (bytes.byteLength > 32 * 1024 * 1024) throw new Error("Sauvegarde trop volumineuse (maximum 32 Mo).");
  if (lastSaved && bytes.length === lastSaved.length && bytes.every((value, index) => value === lastSaved[index])) { dirty = false; return; }
  await writeSave(bytes);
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
    await writeSave(normalized);
  } catch (error) { python.runPython("candidate.close()\ndel candidate"); throw error; }
  selectCandidate(); lastSaved = normalized; dirty = false;
  return true;
}
async function clearLegacyStorage() {
  await openIndexedStorage();
  try {
    await transaction("readwrite", store => store.clear());
  } finally {
    database.close();
    database = null;
  }
}
async function resetSave() {
  loadSaved(null);
  try {
    const bytes = snapshot("candidate.save()");
    if (nativeStorage) {
      const response = await fetch("/local-save/reset", {
        method: "POST",
        headers: {"Content-Type": "application/octet-stream", "X-RPG-Local-Reset": "1"},
        body: bytes,
      });
      if (!response.ok) throw new Error("Effacement de la sauvegarde AppData impossible.");
      try {
        await clearLegacyStorage();
      } catch {
        postMessage({type: "error", error: "Sauvegarde AppData effacée. La suppression de l’ancienne copie navigateur a échoué."});
      }
    } else {
      await transaction("readwrite", store => {
        store.clear();
        return store.put(bytes, "game");
      });
    }
    selectCandidate();
    lastSaved = bytes;
    dirty = false;
    return true;
  } catch (error) {
    python.runPython("candidate.close()\ndel candidate");
    throw error;
  }
}
async function initialize({importBytes, reset} = {}) {
  progress("Ouverture de la sauvegarde", "Lecture des personnages sur cet appareil.");
  if (!reset) await openStorage();
  else if (!nativeStorage) await openIndexedStorage();
  const saved = reset ? undefined : await readSave("game");
  const previous = reset ? undefined : await readSave("previous");
  progress("Chargement du moteur solo", "Initialisation du moteur Python et WebAssembly.");
  const {loadPyodide} = await import("https://cdn.jsdelivr.net/pyodide/v314.0.7/full/pyodide.mjs");
  python = await loadPyodide({indexURL: "https://cdn.jsdelivr.net/pyodide/v314.0.7/full/"});
  progress("Chargement du monde", "Lecture des cartes, des classes et des aventures.");
  const response = await fetch("/solo-engine.zip");
  if (!response.ok) throw new Error("Moteur solo indisponible.");
  python.unpackArchive(await response.arrayBuffer(), "zip", {extractDir: "/engine"});
  progress("Restauration des personnages", "Ouverture de votre aventure locale.");
  python.runPython("import sys, json\nsys.path.insert(0, '/engine')\nfrom jeuxRPG.multiplayer.browser_solo import SoloGame");
  if (reset) { await resetSave(); return; }
  if (importBytes) {
    try {
      loadSaved(saved); python.runPython("candidate.close()\ndel candidate");
      lastSaved = saved || null;
    } catch {
      if (saved) await preserveDamaged(saved);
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
    if (saved != null) await preserveDamaged(saved);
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
      if (type === "init") { await initialize(payload); result = true; }
      else if (type === "reset") result = await resetSave();
      else if (type === "flush") { await save(); result = true; }
      else if (type === "export") {
        // Rescue the current in-memory adventure even when IndexedDB is full.
        result = snapshot("solo.save()");
        if (result.byteLength > 32 * 1024 * 1024) throw new Error("Sauvegarde trop volumineuse (maximum 32 Mo).");
      }
      else if (type === "import") { await save(); result = await replaceSave(payload); }
      else if (type === "restore") {
        const previous = await readSave("previous");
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
