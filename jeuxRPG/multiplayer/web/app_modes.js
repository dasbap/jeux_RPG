"use strict";

function updateSaveTools() {
  const options = $("options-view");
  if (!options) return;
  let storageTools = $("browser-storage-tools");
  if (!storageTools) {
    storageTools = document.createElement("section");
    storageTools.id = "browser-storage-tools";
    const title = document.createElement("h4");
    title.textContent = "Protection des sauvegardes navigateur";
    const help = document.createElement("p");
    help.textContent = "Demandez au navigateur de protéger les données de ce site contre l’éviction automatique. Cela ne remplace pas une sauvegarde exportée et le navigateur peut refuser.";
    const status = document.createElement("p");
    status.id = "browser-storage-status";
    status.setAttribute("role", "status");
    const button = document.createElement("button");
    button.id = "browser-storage-request";
    button.type = "button";
    button.textContent = "Demander la protection du stockage";
    button.addEventListener("click", requestBrowserStorage);
    storageTools.append(title, help, status, button);
    options.append(storageTools);
  }
  let tools = $("online-save-tools");
  if (!tools) {
    tools = document.createElement("section"); tools.id = "online-save-tools";
    const title = document.createElement("h4"); title.textContent = "Continuer hors ligne";
    const character = document.createElement("p"); character.id = "online-save-character";
    const help = document.createElement("p");
    help.textContent = "Téléchargez votre personnage, puis ouvrez Solo et Importer. Votre progression solo reste locale et ne peut pas être envoyée en ligne.";
    const button = document.createElement("button"); button.id = "online-export"; button.type = "button";
    button.textContent = "Télécharger pour jouer en solo";
    button.addEventListener("click", exportOnlineSave);
    tools.append(title, character, help, button);
    options.insertBefore(tools, options.firstElementChild?.nextSibling || null);
  }
  let resetButton = $("solo-reset-options");
  if (!resetButton) {
    resetButton = document.createElement("button");
    resetButton.id = "solo-reset-options";
    resetButton.type = "button";
    resetButton.textContent = "Effacer la sauvegarde solo";
    resetButton.addEventListener("click", resetSolo);
    tools.after(resetButton);
  }
  resetButton.hidden = gameMode !== "solo";
  resetButton.disabled = busy || !soloTransport?.connected;
  const selected = accountState?.characters?.find(character => character.id === accountState.selected);
  tools.hidden = gameMode !== "online";
  $("online-export").disabled = gameMode !== "online" || busy || !token || !selected;
  $("online-save-character").textContent = selected ? `Personnage : ${selected.name}` : "Choisissez un personnage en ligne pour le télécharger.";
}


async function requestBrowserStorage() {
  const button = $("browser-storage-request");
  const status = $("browser-storage-status");
  if (!button || !status || typeof globalThis.requestRpgStoragePersistence !== "function") return;
  button.disabled = true;
  status.textContent = "Demande de protection en cours…";
  try {
    const result = await globalThis.requestRpgStoragePersistence();
    if (!result.supported) {
      status.textContent = "Ce navigateur ne propose pas l’API de protection du stockage.";
      return;
    }
    const usage = result.usage === null ? "inconnue" : (result.usage / 1048576).toFixed(1) + " Mio";
    const quota = result.quota === null ? "inconnu" : (result.quota / 1048576).toFixed(1) + " Mio";
    status.textContent = result.persisted
      ? "Protection accordée. Utilisation : " + usage + " sur " + quota + "."
      : "Protection refusée ou non accordée. Utilisation : " + usage + " sur " + quota + ". Exportez régulièrement vos sauvegardes.";
  } catch (error) {
    status.textContent = "Impossible de demander la protection : " + error.message;
  } finally {
    button.disabled = false;
  }
}

async function downloadSaveFile(bytes, filename) {
  if (globalThis.rpgSaveFiles) return await rpgSaveFiles.exportSave(bytes);
  const url = URL.createObjectURL(new Blob([bytes], {type:"application/octet-stream"}));
  const link = document.createElement("a"); link.href = url; link.download = filename;
  document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return true;
}

async function exportOnlineSave() {
  if (busy || gameMode !== "online" || !token || !accountState?.selected) return;
  busy = true; updateSaveTools();
  try {
    const saved = await api("/api/account/export-solo");
    if (typeof saved.data !== "string" || saved.data.length > Math.ceil(32 * 1024 * 1024 / 3) * 4) throw new Error("Copie solo invalide (maximum 32 Mo).");
    const bytes = Uint8Array.from(atob(saved.data), character => character.charCodeAt(0));
    if (!bytes.byteLength || bytes.byteLength > 32 * 1024 * 1024) throw new Error("Copie solo invalide (maximum 32 Mo).");
    if (await downloadSaveFile(bytes, "jeux-rpg-online-vers-solo.sqlite3")) message("Copie téléchargée. Ouvrez Solo puis Importer pour continuer hors ligne.");
  } catch (error) { message(soloSaveError(error), true); }
  finally { busy = false; updateSaveTools(); }
}

async function switchGameMode(mode, {resume = false, importBytes, reset} = {}) {
  if (busy || mode === gameMode && !(mode === "solo" && soloTransport?.connected === false)) return;
  let resumeSelected = false;
  const loading=globalThis.RPGLoading?.begin(mode === "solo" ? "Ouverture du mode solo" : "Connexion au monde en ligne");
  busy = true;
  stateEpoch++;
  message(mode === "solo" ? "Chargement du moteur solo… La première ouverture nécessite Internet." : "Ouverture du mode en ligne…");
  try {
    if (mode === "solo") {
      const local = await createRpgSoloTransport({importBytes,reset,onProgress:progress=>loading?.update(progress.title,progress.detail)});
      let preparedAccount, available;
      try {
        const read = async path => {
          const response = await local.request(path);
          const data = await response.json();
          if (!response.ok) throw new Error(data.message || "Initialisation du mode solo impossible.");
          return data;
        };
        preparedAccount = await read("/api/account/me");
        available = await read("/api/classes");
      } catch (error) {
        // No gameplay command has run: discard this incomplete initialization.
        await local.close({discard: true});
        throw error;
      }
      globalThis.rpgRealtime?.close();
      soloTransport = local;
      globalThis.rpgRealtime = local;
      gameMode = "solo";
      token = preparedAccount.token;
      accountState = preparedAccount;
      bindTransport();
      local.onError = error => {
        if (gameMode !== "solo" || soloTransport !== local) return;
        if (!local.connected) {
          recoverSoloResume(error).finally(() => message("Moteur solo interrompu. Cliquez sur Solo pour le relancer depuis la dernière sauvegarde.", true));
        } else if (error.operation === "state") recoverSoloResume(error);
        else message("Sauvegarde solo : " + error.message, true);
      };
      local.onSave = () => { if (gameMode === "solo") $("connection").textContent = "Solo · sauvegarde locale effectuée"; };
      for (const item of available) {
        classes[item.id] = item.name;
        for (const id of ["class-name", "new-character-class"]) if (![...$(id).options].some(option => option.value === item.id)) {
          const option = document.createElement("option"); option.value = item.id; option.textContent = item.name; $(id).append(option);
        }
      }
    } else {
      await soloTransport.close();
      soloTransport = null;
      globalThis.rpgRealtime = onlineTransport;
      gameMode = "online";
      token = rpgSessionStorage.getItem("rpg-token") || "";
      accountState = null;
      bindTransport();
    }
    rpgLocalStorage.setItem("rpg-mode", gameMode);
    if (gameMode === "online") startWebAnalytics();
    resumeSelected = gameMode === "solo" && resume && Boolean(accountState.selected) && accountState.characters.length <= 1;
    stateEpoch++;
    session = null; sessionId = ""; lastPlayer = null; socialState = null; presenceState = null;
    bundleToken = ""; bundleHashes = {}; bundleValues = {}; sectionSignatures.clear();
    currentView = "map"; refreshFailures = 0; nextRefreshAt = 0;
    $("show-social").hidden = gameMode === "solo";
    if ($("solo-save-tools")) $("solo-save-tools").hidden = gameMode !== "solo";
    for (const id of ["lobby", "battle", "character-menu", "chat-panel", "characters", "invitation"]) $(id).hidden = true;
    $("registration").hidden = Boolean(token) || gameMode === "solo";
    document.body.classList.remove("combat-active", "hud-menu-open", "chat-open", "character-select");
    if (gameMode === "solo") {
      if (resumeSelected) soloTransport.subscribe(true);
      else renderCharacters();
    }
    else if (token) { accountState = await api("/api/account/me"); renderCharacters(); }
    message(soloTransport?.recoveryNotice || (resumeSelected ? "Reprise de votre aventure solo…" : gameMode === "solo" ? "Choisissez ou créez votre personnage solo." : "Mode en ligne."));
  } catch (error) {
    if (gameMode === "online" && !accountState) $("registration").hidden = false;
    message(mode === "solo" ? soloSaveError(error) : error.message, true);
  }
  finally {
    busy = false;
    updateSaveTools();
    try { if (resumeSelected) await refresh(true); }
    finally { loading?.finish(); scheduleRefresh(); }
  }
}
function soloSaveError(error) {
  const detail = String(error.message || error);
  if (detail.includes("Base plus récente")) return "Cette sauvegarde provient d'une version plus récente du jeu. Mettez le jeu à jour pour l'ouvrir.";
  if (/Traceback|PythonError|SQLite|database/i.test(detail)) return "Sauvegarde illisible ou incompatible. Choisissez une autre copie.";
  return detail;
}
$("solo-entry").addEventListener("click", () => switchGameMode("solo"));
$("mode-solo").addEventListener("click", () => switchGameMode("solo"));

async function replaceSoloSave(operation, success = "Sauvegarde restaurée. Choisissez votre personnage.") {
  if (busy || !soloTransport?.connected) return;
  busy = true;
  const loading = globalThis.RPGLoading?.begin("Restauration de la sauvegarde solo");
  const wasPlaying = $("characters").hidden;
  try {
    await soloTransport.subscribe(false);
    await operation();
    stateEpoch++;
    accountState = await api("/api/account/me", undefined, false);
    token = accountState.token;
    session = null; sessionId = ""; lastPlayer = null;
    bundleToken = ""; bundleHashes = {}; bundleValues = {}; sectionSignatures.clear();
    for (const id of ["lobby", "battle", "chat-panel"]) $(id).hidden = true;
    document.body.classList.remove("combat-active", "hud-menu-open", "chat-open");
    renderCharacters();
    message(success);
  } catch (error) {
    if (wasPlaying) await soloTransport.subscribe(true).catch(() => {});
    message(soloSaveError(error), true);
  } finally { busy = false; loading?.finish(); }
}
$("solo-export")?.addEventListener("click", async () => {
  if (busy || !soloTransport?.connected) return;
  try {
    const bytes = await soloTransport.exportSave();
    if (!bytes?.byteLength) throw new Error("Créez un personnage avant d'exporter.");
    if (await downloadSaveFile(bytes, `jeux-rpg-solo-${new Date().toISOString().slice(0,10)}.sqlite3`)) message("Copie de sauvegarde exportée.");
  } catch (error) { message(soloSaveError(error), true); }
});
async function importSoloBytes(bytes) {
  if (!bytes || busy) return;
  if (!bytes.byteLength || bytes.byteLength > 32 * 1024 * 1024) throw new Error("Sauvegarde invalide (maximum 32 Mo).");
  if (!confirm("Importer ce fichier remplacera tous les personnages solo de cet appareil. Continuer ?")) return;
  if (gameMode === "solo" && soloTransport?.connected) await replaceSoloSave(() => soloTransport.importSave(bytes));
  else await switchGameMode("solo", {importBytes: bytes});
}
for (const id of ["solo-import"]) $(id)?.addEventListener("click", async () => {
  if (busy) return;
  try {
    if (globalThis.rpgSaveFiles) await importSoloBytes(await rpgSaveFiles.importSave());
    else $("solo-save-file").click();
  } catch (error) { message(soloSaveError(error), true); }
});
$("solo-save-file")?.addEventListener("change", async event => {
  const file = event.target.files[0]; event.target.value = "";
  if (!file || busy) return;
  try {
    if (file.size > 32 * 1024 * 1024) throw new Error("Sauvegarde trop volumineuse (maximum 32 Mo).");
    await importSoloBytes(new Uint8Array(await file.arrayBuffer()));
  } catch (error) { message(soloSaveError(error), true); }
});
async function resetSolo() {
  if (busy) return;
  if (!confirm("Effacer définitivement tous les personnages solo, le monde et les copies locales de restauration ?")) return;
  if (gameMode === "solo" && soloTransport?.connected) {
    await replaceSoloSave(() => soloTransport.resetSave(), "Sauvegarde solo effacée. Créez un personnage.");
  } else {
    await switchGameMode("solo", {reset: true});
  }
}
for (const id of ["solo-reset", "solo-reset-start"]) $(id)?.addEventListener("click", resetSolo);
$("solo-restore")?.addEventListener("click", () => {
  if (!busy && confirm("Revenir à la sauvegarde précédente ? La progression actuelle sera conservée comme copie précédente.")) replaceSoloSave(() => soloTransport.restorePrevious());
});
$("mode-online").addEventListener("click", () => switchGameMode("online"));
document.addEventListener("visibilitychange", () => { if (document.hidden) soloTransport?.flush().catch(error => message(error.message, true)); });

async function restoreGameMode() {
  if (restoreSolo) return switchGameMode("solo", {resume: true});
  if (rpgLocalStorage.getItem("rpg-mode") || token || !globalThis.indexedDB?.databases) return;
  try {
    const databases = await indexedDB.databases();
    if (databases.some(database => database.name === "jeux-rpg-solo")) await switchGameMode("solo", {resume: true});
  } catch (error) { message("Reprise solo : " + error.message, true); }
}
function startWebAnalytics() {
  const publicHosts = new Set(["jeux-rpg.vercel.app", "mmo.dasbap.fr"]);
  if (
    gameMode !== "online" ||
    globalThis.location?.protocol !== "https:" ||
    !publicHosts.has(globalThis.location.hostname) ||
    globalThis.navigator?.onLine === false ||
    document.getElementById("rpg-web-analytics")
  ) return;
  globalThis.va = globalThis.va || function () {
    (globalThis.vaq = globalThis.vaq || []).push(arguments);
  };
  const script = document.createElement("script");
  script.id = "rpg-web-analytics";
  script.src = "/_vercel/insights/script.js";
  script.defer = true;
  document.head.append(script);
}

restoreGameMode().then(startWebAnalytics);

