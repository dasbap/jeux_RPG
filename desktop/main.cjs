"use strict";
const {app, BrowserWindow, Menu, dialog, protocol, session} = require("electron");
const path = require("node:path");
const {APP_ORIGIN, createHandler} = require("./runtime.cjs");
const {createSaveStore} = require("./save_store.cjs");
app.setName("Jeux RPG");
// Keep the profile independent of the executable's name, location and build number.
app.setPath("userData", process.env.RPG_DESKTOP_DATA_DIR || path.join(app.getPath("appData"), "JeuxRPG"));
protocol.registerSchemesAsPrivileged([{scheme: "rpg", privileges: {standard: true, secure: true, supportFetchAPI: true, corsEnabled: true, allowServiceWorkers: true}}]);
let window;
let closing = false;
let closePending = false;
if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on("second-instance", () => { if (window) { if (window.isMinimized()) window.restore(); window.focus(); } });
  app.on("window-all-closed", () => app.quit());
  app.whenReady().then(async () => {
    const root = path.join(__dirname, "assets");
    const manifest = require("./assets/manifest.json");
    const profile = session.fromPartition("persist:jeux-rpg");
    profile.setPermissionRequestHandler((_webContents, _permission, callback) => callback(false));
    profile.setPermissionCheckHandler(() => false);
    profile.on("will-download", (event, item, contents) => {
      const name = item.getFilename();
      if (contents !== window?.webContents || !item.getURL().startsWith("blob:" + APP_ORIGIN + "/") ||
          !(name === "jeux-rpg-online-vers-solo.sqlite3" || /^jeux-rpg-solo-\d{4}-\d{2}-\d{2}\.sqlite3$/.test(name)) ||
          item.getTotalBytes() <= 0 || item.getTotalBytes() > 32 * 1024 * 1024) {
        event.preventDefault(); return;
      }
      item.setSaveDialogOptions({title: "Exporter la sauvegarde solo", defaultPath: path.join(app.getPath("documents"), name), filters:[{name:"Sauvegarde solo",extensions:["sqlite3"]}]});
    });
    profile.protocol.handle("rpg", createHandler({root, manifest, saveStore:createSaveStore(path.join(app.getPath("userData"),"saves")), fetchOnline: (url, options) => profile.fetch(url, options)}));
    profile.webRequest.onBeforeRequest({urls: ["https://*/*", "http://*/*", "wss://*/*", "ws://*/*"]}, (details, callback) => {
      const url = new URL(details.url);
      const origin = url.protocol === "wss:" ? url.origin.replace("wss:", "https:") : url.origin;
      callback({cancel: origin !== manifest.server || !url.pathname.startsWith("/api/")});
    });
    // The desktop is an authenticated client of the existing public server.
    const websocket = manifest.server.replace("https:", "wss:") + "/api/ws";
    profile.webRequest.onBeforeSendHeaders({urls: [websocket]}, (details, callback) => {
      const headers = {...details.requestHeaders};
      for (const key of Object.keys(headers)) if (key.toLowerCase() === "origin") delete headers[key];
      headers.Origin = manifest.server;
      callback({requestHeaders: headers});
    });
    window = new BrowserWindow({
      title: "Jeux RPG", width: 1440, height: 960, minWidth: 900, minHeight: 650, show: false,
      backgroundColor: "#101820", autoHideMenuBar: true,
      webPreferences: {session: profile, sandbox: true, contextIsolation: true, nodeIntegration: false, nodeIntegrationInWorker: false, webSecurity: true, webviewTag: false},
    });
    Menu.setApplicationMenu(Menu.buildFromTemplate([
      {label: "Jeu", submenu: [{label: "Recharger le client", role: "reload"}, {label: "Plein écran", role: "togglefullscreen"}, {type: "separator"}, {label: "Quitter", role: "quit"}]},
      {label: "Affichage", submenu: [{role: "resetZoom"}, {role: "zoomIn"}, {role: "zoomOut"}, {type: "separator"}, {label: "Outils de diagnostic", role: "toggleDevTools"}]},
    ]));
    window.webContents.setWindowOpenHandler(() => ({action: "deny"}));
    window.webContents.on("will-navigate", (event, url) => { if (url !== APP_ORIGIN + "/") event.preventDefault(); });
    window.on("ready-to-show", () => { if (process.env.RPG_DESKTOP_TEST !== "1") window.show(); });
    window.on("close", event => {
      if (closing) return;
      event.preventDefault();
      if (closePending) return;
      closePending = true;
      (async () => {
        while (!window.isDestroyed()) {
          let deadline;
          try {
            const flush = window.webContents.executeJavaScript("typeof soloTransport !== 'undefined' && soloTransport ? soloTransport.flush() : Promise.resolve()");
            await Promise.race([flush, new Promise((_resolve, reject) => {
              deadline = setTimeout(() => reject(new Error("La sauvegarde ne répond pas.")), 5000);
            })]);
            closing = true; window.close(); return;
          } catch {
            const choice = await dialog.showMessageBox(window, {
              type: "warning", title: "Sauvegarde non confirmée",
              message: "La dernière progression n'a pas pu être sauvegardée.",
              detail: "Vous pouvez réessayer ou rester dans le jeu. Quitter sans sauvegarder peut perdre les dernières actions.",
              buttons: ["Réessayer", "Rester dans le jeu", "Quitter sans sauvegarder"], defaultId: 1, cancelId: 1, noLink: true,
            });
            if (choice.response === 2) { closing = true; window.close(); return; }
            if (choice.response !== 0) return;
          } finally { clearTimeout(deadline); }
        }
      })().catch(error => dialog.showErrorBox("Jeux RPG", "Fermeture interrompue : " + error.message)).finally(() => {closePending = false;});
    });
    await window.loadURL(APP_ORIGIN + "/");
  }).catch(error => { dialog.showErrorBox("Jeux RPG", "Impossible de démarrer le client : " + error.message); app.exit(1); });
}
