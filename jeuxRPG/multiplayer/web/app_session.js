"use strict";
let soloRecovery=null;
let talkInFlight=false;
function recoverSoloResume(error) {
  if(soloRecovery)return soloRecovery;
  soloRecovery=(async()=>{
    stateEpoch++;
    await soloTransport?.subscribe(false)?.catch?.(()=>{});
    try { accountState=await api("/api/account/me",undefined,false); } catch {}
    if(accountState)renderCharacters();else $("registration").hidden=false;
    $("connection").textContent="Solo \u00b7 reprise interrompue";
    const detail=String(error.message||error).includes("migration de catalogue")?"Cette sauvegarde utilise une ancienne version du monde.":"Impossible de reprendre ce personnage.";
    message(`${detail} Vos personnages sont conserv\u00e9s. Choisissez un personnage pour r\u00e9essayer.`,true);
  })().finally(()=>{soloRecovery=null;});
  return soloRecovery;
}
async function refresh(force = false) {
  if (gameMode !== "solo" && globalThis.navigator?.onLine === false) return;
  if (!$("characters").hidden) return;
  if (!token) {
    $("connection").textContent = "Prêt · connectez-vous à votre compte";
    return;
  }
  if (polling || (!force && Date.now() < nextRefreshAt)) return;
  polling = true;
  const loading=!lastPlayer?globalThis.RPGLoading?.begin("Reprise de votre aventure", "Lecture du personnage et du monde."):null;
  const epoch = stateEpoch;
  try {
    if (!accountState) {
      try { accountState = await api("/api/account/me"); }
      catch (error) { if (error.code !== "unauthorized") throw error; }
      if (accountState && !accountState.selected) { renderCharacters(); return; }
    }
    const state = await api("/api/state");
    if (epoch !== stateEpoch) return;
    if(globalThis.RPGMotion?RPGMotion.accept(session,state.session)===false:(state.session&&session&&state.session.id===session.id&&state.session.revision<session.revision))return;
    if (state.session) {
      session = state.session;
      sessionId = session.id;
    } else if (sessionId) {
      const updated = await api(`/api/sessions/${sessionId}`);
      if (epoch !== stateEpoch || (globalThis.RPGMotion?RPGMotion.accept(session,updated)===false:(updated.id === session?.id && updated.revision < session.revision))) return;
      session = updated;
    } else session = null;
    remember();
    refreshFailures = 0;
    nextRefreshAt = 0;
    render(state);
  } catch (error) {
    if (epoch !== stateEpoch) return;
    if(gameMode==="solo"){await recoverSoloResume(error);return;}
    refreshFailures++;
    nextRefreshAt = Date.now() + Math.round(Math.min(30000, 1000 * 2 ** Math.min(5, refreshFailures - 1)) * (.9 + Math.random() * .2));
    $("connection").textContent = "Reconnexion automatique · " + (error.code === "timeout" ? "tunnel lent" : "serveur indisponible");
    if (error.code === "unauthorized") {
      token = "";
      sessionId = "";
      remember();
      $("registration").hidden = false;
      $("lobby").hidden = true;
      $("battle").hidden = true;
      message("Votre session a expiré. Connectez-vous avec votre compte.", true);
    } else if (error.code === "character_required") {
      accountState = await api("/api/account/me");
      renderCharacters();
    } else if (error.code === "not_found") {
      sessionId = "";
      session = null;
      remember();
    }
  } finally { loading?.finish(); polling = false; scheduleRefresh(); }
}
function showOptimisticNpcDialog(adventure, npcId) {
  const points = adventure.world?.places?.flatMap(place => place.points || []) || [];
  const site = (adventure.field_interactions || []).find(item => item.id === npcId) || points.find(item => item.id === npcId) || {};
  const point = points.find(item => item.id === npcId) || {};
  let dialog = $("story-dialog");
  if (!dialog) {
    dialog = document.createElement("dialog");
    dialog.id = "story-dialog";
    dialog.setAttribute("aria-labelledby", "story-speaker");
    dialog.innerHTML = '<div class="story-heading"><h2 id="story-speaker"></h2><button type="button" id="story-close" class="secondary">Fermer</button></div><p id="story-response" aria-live="polite"></p><section id="story-factions" hidden><h3>Relations entre factions</h3><ul id="story-faction-list"></ul></section><div id="story-choices" class="story-choices"></div><h3>Parler de…</h3><div id="story-topics" class="actions"></div><div id="story-service" class="actions"></div><h3 id="story-quest-heading">Quêtes facultatives</h3><div id="story-quests"></div>';
    $("battle").append(dialog);
  }
  dialog.dataset.npc = npcId;
  delete dialog.dataset.dismissed;
  $("story-speaker").textContent = site.name || point.name || npcId;
  $("story-response").textContent = adventure.narrative?.greetings?.[npcId] || site.dialogue || point.dialogue || site.description || point.description || "Bonjour, voyageur.";
  $("story-choices").replaceChildren();
  $("story-topics").replaceChildren();
  $("story-service").replaceChildren();
  $("story-quests").replaceChildren();
  $("story-quest-heading").hidden = true;
  $("story-factions").hidden = true;
  if (!dialog.open) dialog.showModal();
}
async function command(action, params = {}) {
  const isTalk = action === "talk";
  if (busy && !isTalk || isTalk && talkInFlight) return;
  const ownsBusy = !busy;
  if (isTalk) talkInFlight = true;
  const loading=["tutorial","explore","travel","move","join","start"].includes(action)?globalThis.RPGLoading?.begin("Chargement de votre aventure", "Le monde se met en place."):null;
  stateEpoch++;
  if (ownsBusy) busy = true;
  if (session?.tutorial) renderGame(session.tutorial);
  if (action === "talk" && session?.tutorial && params.npc) showOptimisticNpcDialog(session.tutorial, params.npc);
  message("");
  $("attack").disabled = true;
  try {
    let data;
    let currentParams = ["pace","strike","skill","harvest","inn","buy","sell","bag_upgrade","bank","lore"].includes(action)?{...params,...(globalThis.RPGMotion?.report?.()||{})}:params;
    for (let attempt = 0; attempt < 5; attempt++) {
      try {
        data = await api("/api/commands", {request_id: requestId(), action, params: currentParams});
        break;
      } catch (error) {
        if (error.code !== "stale_revision" || !currentParams.session_id || attempt === 4) throw error;
        const state = await api("/api/state");
        if (!state.session || state.session.id !== currentParams.session_id) throw error;
        // After an explicit rejection, the server snapshot is authoritative even
        // if its revision went backwards (for example after a server restart).
        stateEpoch++;
        globalThis.RPGMotion?.rebase();
        session = state.session;
        currentParams = {...currentParams, revision: session.revision, ...(["move", "travel", "explore", "talk"].includes(action) && session.tutorial?.world_context ? {world_context: session.tutorial.world_context} : {})};
        if (["move", "travel"].includes(action)) { const paths = worldPaths(session.tutorial, currentParams.destination); if (paths) currentParams.paths = paths; }
        if (["walk", "battle_move"].includes(action) && session.tutorial?.battle) {
          const battle = session.tutorial.battle;
          currentParams.path = gridPath(battle.map, battle.players[session.me].position, [currentParams.x, currentParams.y]);
        }
        if (action === "unit_order" && currentParams.order === "move" && session.tutorial?.battle) {
          const battle = session.tutorial.battle;
          currentParams.paths = Object.fromEntries(currentParams.units.map(id => [id, gridPath(battle.map, battle.summons[id].position, currentParams.target)]));
        }
      }
    }
    if (data.session.acknowledged) {
      if (session?.id === data.session.id && data.session.revision >= session.revision) {
        globalThis.RPGMotion?.receiveVision(session, data);
        session = {...session, revision: data.session.revision, state: data.session.state};
      }
    } else if (globalThis.RPGMotion?RPGMotion.accept(session,data.session):(!session || session.id !== data.session.id || data.session.revision >= session.revision)) session = data.session;
    if (!session) return;
    globalThis.RPGTutorialGuide?.record(action,params);
    globalThis.RPGAudio?.confirmed(action);
    if (action === "talk") $("story-dialog")?.removeAttribute("data-dismissed");
    if (action === "talk") message(data.session.events?.at(-1)?.message || "Dialogue mis à jour dans le journal de quête.");
    if (action === "talk" && params.npc === "forge" && !session.tutorial?.narrative) openForge();
    if (["craft", "upgrade"].includes(action)) $("forge-feedback").textContent = data.session.events?.at(-1)?.message || "Équipement mis à jour.";
    sessionId = session.id;
    remember();
    if (data.invite) {
      rpgSessionStorage.setItem("rpg-invite", data.invite);
      rpgSessionStorage.setItem("rpg-invite-session", session.id);
      $("invite-code").textContent = data.invite;
      $("invite-link").value = invitationLink(data.invite);
      $("invite-status").textContent = "Invitation créée · valable 30 minutes. Partagez le lien ou le code avec votre compagnon.";
      message("Invitation créée. Le lien et le code sont affichés ci-dessus.");
      $("party-tutorial").disabled = session.players.length < 2;
      $("invitation").hidden = false;
    }
    if (action === "join") message("Vous avez rejoint votre compagnon. Le créateur peut démarrer le tutoriel.");
    if (session.state !== "lobby") $("invitation").hidden = true;
  } catch (error) {
    if (action === "talk") {
      const dialog = $("story-dialog");
      if (dialog?.open) dialog.close();
      if (dialog) dialog.dataset.dismissed = "true";
    }
    message(error.message, true);
    if (["craft", "upgrade"].includes(action) || action === "talk" && params.npc === "forge") $("forge-feedback").textContent = error.message;
  } finally {
    loading?.finish();
    if (ownsBusy) busy = false;
    if (isTalk) talkInFlight = false;
    if (lastPlayer && $("characters").hidden) render({player: lastPlayer});
    else if (session?.tutorial) renderGame(session.tutorial);
    const pending = pendingBattleMove;
    pendingBattleMove = null;
    if (pending && session?.id === pending.sessionId && session.tutorial?.battle && session.tutorial.encounter_number === pending.encounter) {
      const actor = session.tutorial.players.find(player => player.id === session.me);
      if (actor.hp > 0 && !actor.stunned && !actor.casting && (!pending.controlledIds || JSON.stringify(pending.controlledIds) === JSON.stringify(controlledUnits(session.tutorial, session.me).map(([id]) => id).sort()))) await moveControlled(session.tutorial, actor, pending.destination);
    }
    if (!globalThis.rpgRealtime) await refresh(true);
    scheduleRefresh();
  }
}
$("register-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  busy = true;
  const loading=globalThis.RPGLoading?.begin("Création de votre compte", "Lecture de vos personnages.");
  try {
    const data = await api("/api/account/signup", {username: $("account-name").value, password: $("account-password").value}, false);
    token = data.token;
    accountState = data;
    remember();
    accountState = await api("/api/account/character", {action: "create", name: $("name").value, class_name: $("class-name").value});
    sessionId = "";
    $("account-password").value = "";
    message("Compte créé. Commencez le tutoriel et retrouvez vos alliés dans Social.");
  } catch (error) { message(error.message, true); if (token && accountState) renderCharacters(); }
  finally { busy = false; try { await refresh(true); } finally { loading?.finish(); } }
});
$("restore-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  busy = true;
  const loading=globalThis.RPGLoading?.begin("Connexion à votre compte", "Lecture de vos personnages.");
  try {
    const data = await api("/api/account/login", {username: $("login-name").value, password: $("login-password").value}, false);
    token = data.token;
    accountState = data;
    sessionId = "";
    $("login-password").value = "";
    remember();
    renderCharacters();
    message("Choisissez votre personnage.");
  } catch (error) { message(error.message, true); }
  finally { busy = false; loading?.finish(); }
});
for (const view of ["social", "options", "stats", "equipment", "inventory", "quest", "map", "bestiary", "achievements"]) $(`show-${view}`).addEventListener("click", () => showView(view));
$("map-place").addEventListener("change", () => { mapPlace = $("map-place").value; mapPoint = ""; showView("map", {toggle: false}); });
$("game-menu-toggle").addEventListener("click", () => toggleGameMenu());
document.addEventListener("keydown", event => {if (document.body.classList.contains("rpg-loading") || event.key !== "Escape" || !session?.tutorial || document.querySelector("dialog[open]")) return;event.preventDefault();if (document.body.classList.contains("hud-menu-open")) {$("back-view").click();toggleGameMenu(true);} else toggleGameMenu();});
$("back-view").addEventListener("click", () => {if(globalThis.RPGJournal?.isOpen())return RPGJournal.back();toggleGameMenu(false);document.body.classList.remove("hud-menu-open"); currentView="map"; if(session?.tutorial) renderGame(session.tutorial);});
$("combat-target").addEventListener("change", () => {
  combatTarget = $("combat-target").value;
  focusedMob = combatTarget;
  focusedEnemy = session?.tutorial?.mobs?.some(mob => mob.combat_id === focusedMob && mob.stats.hp.current > 0) ? focusedMob : "";
  if (session?.tutorial) renderGame(session.tutorial);
});
$("chat-form").addEventListener("submit", async event => {
  event.preventDefault();
  if ($("send-chat").disabled) return;
  $("send-chat").disabled = true;
  try {
    const chat = await api("/api/chat", {channel: $("chat-channel").value, message: $("chat-message").value, session_id: session?.id || null});
    $("chat-message").value = ""; $("chat-status").textContent = "Message envoyé."; renderChat(chat);
  } catch (error) { $("chat-status").textContent = error.message; }
  finally { $("send-chat").disabled = false; }
});
$("create").addEventListener("click", () => command("create"));
$("tutorial").addEventListener("click", () => command("tutorial", {field_mode: true}));
$("party-tutorial").addEventListener("click", () => command("tutorial", {field_mode: true}));
$("join-form").addEventListener("submit", event => {
  event.preventDefault();
  command("join", {invite: invitationCode($("invite-input").value)});
});
for (const action of ["start", "attack", "leave"]) $(action).addEventListener("click", () => {
  if (session) command(action, {session_id: session.id, revision: session.revision, ...(action === "attack" ? {target: $("duel-target").value} : {})});
});
$("new-room").addEventListener("click", () => command("create"));
async function logout() {
  if (gameMode === "solo") { await switchGameMode("online"); return; }
  try { await api("/api/account/logout", {}); }
  catch (error) {
    if (!["unauthorized", "account_suspended"].includes(error.code)) {
      message("Déconnexion non confirmée. Vérifiez votre connexion et réessayez.", true);
      return;
    }
  }
  globalThis.rpgRealtime?.close();
  stateEpoch++;
  $("chat-panel").hidden = true;
  token = "";
  accountState = null;
  session = null;
  sessionId = "";
  for (const key of ["rpg-token", "rpg-session", "rpg-invite", "rpg-invite-session"]) rpgSessionStorage.removeItem(key);
  location.reload();
}
$("logout").addEventListener("click", logout);
$("logout-options").addEventListener("click", logout);
async function copy(text, outputId) {
  try { await navigator.clipboard.writeText(text); message("Copié."); }
  catch { $(outputId).hidden = false; $(outputId).textContent = text; message("Sélectionnez le texte pour le copier."); }
}
$("copy-invite-link").addEventListener("click", () => copy($("invite-link").value, "invite-link"));
$("copy-invite").addEventListener("click", () => copy($("invite-code").textContent, "invite-code"));
const incomingInvite = location.hash.match(/^#invite=([A-Za-z0-9_-]{16,64})$/)?.[1];
if (incomingInvite) { $("invite-input").value = incomingInvite; history.replaceState(null, "", location.pathname + location.search); }
const invite = rpgSessionStorage.getItem("rpg-invite");
if (invite) { $("invite-code").textContent = invite; $("invite-link").value = invitationLink(invite); $("invitation").hidden = false; }
let refreshTimer = null;
function refreshInterval() {
  if (!token || !$("characters").hidden || gameMode !== "solo" && globalThis.navigator?.onLine === false) return 30000;
  if (document.hidden || globalThis.rpgRealtime?.connected) return 20000;
  const tutorial = session?.tutorial;
  if(tutorial?.battle?.movement_model==="continuous-v1"&&!document.body.classList.contains("hud-menu-open"))return 250;
  const activeBattle = tutorial?.battle && (!tutorial.field_map || tutorial.mobs?.some(mob => mob.alerted && mob.stats?.hp?.current > 0) || [...Object.values(tutorial.battle.players || {}), ...Object.values(tutorial.battle.summons || {})].some(unit => unit.route?.length || unit.casting));
  if (activeBattle || tutorial?.transit) return location.hostname === "localhost" || location.hostname === "127.0.0.1" ? 250 : 1000;
  if (!session?.tutorial) return 5000;
  return currentView === "map" ? 3600 : 15000;
}
function scheduleRefresh() {
  clearTimeout(refreshTimer);
  const delay = Math.max(Math.round(refreshInterval() * (.9 + Math.random() * .2)), nextRefreshAt - Date.now());
  refreshTimer = setTimeout(async () => {
    try { if (!globalThis.rpgRealtime?.connected) await refresh(); }
    finally { scheduleRefresh(); }
  }, delay);
}
async function resumeRefresh() {
  try { await refresh(true); }
  finally { scheduleRefresh(); }
}
window.addEventListener("online", resumeRefresh);
window.addEventListener("pageshow", resumeRefresh);
document.addEventListener("visibilitychange", () => { if (!document.hidden) return resumeRefresh(); scheduleRefresh(); });
function bindTransport() {
  if (!globalThis.rpgRealtime) return;
  const boundTransport = globalThis.rpgRealtime;
  globalThis.rpgRealtime.onConnection = scheduleRefresh;
  globalThis.rpgRealtime.onState = result => {
    if (boundTransport !== globalThis.rpgRealtime || !token || result.status !== 200 || !$("characters").hidden) return;
    const state = result.body;
    if (accountState?.selected && state.player?.id !== accountState.selected) return;
    if (lastPlayer && state.player?.id !== lastPlayer.id) return;
    if(globalThis.RPGMotion?RPGMotion.accept(session,state.session)===false:(state.session&&session&&state.session.id===session.id&&state.session.revision<session.revision))return;
    session = state.session || null;
    sessionId = session?.id || "";
    bundleHashes = result.hashes || {};
    bundleValues = result.bundles || {};
    remember();
    render(state);
  };
}
bindTransport();
if (typeof restoreSolo === "undefined" || !restoreSolo) resumeRefresh();
