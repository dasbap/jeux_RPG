const assert = require("node:assert/strict");
const {resumeJourneyStep} = require("./demo_authored_ui.cjs");
const {randomUUID} = require("node:crypto");
const {JSDOM, VirtualConsole} = require("jsdom");
const origin = process.env.RPG_TEST_ORIGIN || "http://127.0.0.1:8080";
const errors = [];
const clients = [];
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
async function waitFor(condition, label, timeout = 10000, diagnostics = null) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    if (await condition()) return;
    await pause(50);
  }
  const details = diagnostics ? diagnostics() : "";
  throw new Error(`Interface bloquée : ${label}${details ? " · " + details : ""}`);
}
const el = (dom, id) => dom.window.document.getElementById(id);
async function request(dom, path, body) {
  const token = dom.window.sessionStorage.getItem("rpg-token");
  const response = await fetch(new URL(path, origin), {method: body ? "POST" : "GET", headers: {Authorization: `Bearer ${token}`, ...(body ? {"Content-Type": "application/json"} : {})}, body: body ? JSON.stringify(body) : undefined});
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.message), {code: data.error});
  return data;
}
async function command(dom, action, params = {}) {
  for (let retry = 0; retry < 15; retry++) {
    const state = await request(dom, "/api/state");
    try {
      const result = await request(dom, "/api/commands", {request_id: randomUUID(), action, params: {...(action === "tutorial" || action === "create" || action === "join" ? {} : {session_id: state.session.id, revision: state.session.revision}), ...params}});
      await dom.window.demoRefresh();
      return result;
    } catch (error) { if (error.code !== "stale_revision") throw error; }
  }
  throw new Error("Révisions instables");
}
async function client(html, app, name, className) {
  const virtualConsole = new VirtualConsole();
  virtualConsole.on("jsdomError", error => errors.push(error.message));
  const dom = new JSDOM(html, {url: origin, runScripts: "outside-only", virtualConsole, pretendToBeVisual: true});
  dom.window.HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
  dom.window.HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); };
  clients.push(dom);
  dom.pollTimers = [];
  const startInterval = dom.window.setInterval.bind(dom.window);
  dom.window.setInterval = (...args) => { const id = startInterval(...args); dom.pollTimers.push(id); return id; };
  dom.window.fetch = (url, options) => fetch(new URL(url, origin), options);
  dom.window.AbortSignal = AbortSignal;
  dom.window.AbortController = AbortController;
  dom.window.crypto.randomUUID = randomUUID;
  dom.window.confirm = () => true;
  dom.window.eval(app + ";window.demoSnapshot = () => session; window.demoReady = () => !busy; window.demoRefresh = () => refresh(true); window.testFns = {battleAllowed, gridPath, requestTravel, flags: () => ({busy, polling, revision: session?.revision})};");
  el(dom, "account-name").value = "test_" + randomUUID().slice(0, 8);
  el(dom, "account-password").value = randomUUID();
  el(dom, "name").value = name;
  el(dom, "class-name").value = className;
  el(dom, "register-form").dispatchEvent(new dom.window.Event("submit", {bubbles: true, cancelable: true}));
  await waitFor(
    () => !el(dom, "lobby").hidden,
    "inscription",
    30000,
    () => `${el(dom, "message").textContent || "aucun message"} / ${el(dom, "connection").textContent || "aucun état de connexion"} / busy=${dom.window.demoReady ? !dom.window.demoReady() : "inconnu"}`
  );
  return dom;
}
async function closeClient(dom) {
  for (const timer of dom.pollTimers || []) dom.window.clearInterval(timer);
  await waitFor(() => { const flags = dom.window.testFns.flags(); return !flags.busy && !flags.polling; }, "requêtes terminées avant fermeture");
  dom.window.close();
}
async function finishCombat(dom) {
  for (let attempt = 0; attempt < 1200; attempt++) {
    const state = await request(dom, "/api/state");
    const adventure = state.session.tutorial;
    const me = adventure.players.find(p => p.id === state.session.me);
    if (!adventure.battle) {
      if (adventure.moving || adventure.transit || adventure.journey.length) { await pause(50); continue; }
      return;
    }
    if (me.casting || me.hp <= 0 || me.stunned || me.cooldown_real_seconds > 0) { await pause(50); continue; }
    for (const ally of clients.filter(client => client !== dom && !client.window.closed)) {
      const supportState = await request(ally, "/api/state");
      if (supportState.session?.id !== state.session.id) continue;
      const support = supportState.session.tutorial.players.find(p => p.id === supportState.session.me);
      const heal = support.skills.find(s => s.type === "HEAL" && s.available && s.targets.includes(me.id));
      if (me.hp < me.max_hp && heal) {
        await command(ally, "skill", {skill_name: heal.name, target: me.id});
        break;
      }
    }
    const unit = adventure.battle.players[me.id];
    if (unit.route.length) { await pause(50); continue; }
    const enemy = adventure.mobs.find(m => dom.window.testFns.battleAllowed(adventure, me.id, m.combat_id, me.attack_range));
    if (enemy) {
      const skill = me.skills.find(s => s.available && ["DAMAGE", "DEBUFF"].includes(s.type) && s.targets.includes(enemy.combat_id));
      await command(dom, skill ? "skill" : "strike", skill ? {skill_name: skill.name, target: enemy.combat_id} : {target: enemy.combat_id});
    } else if (adventure.mobs.length) {
      const target = adventure.mobs[0].position;
      const path = dom.window.testFns.gridPath(adventure.battle.map, unit.position, target);
      if (path?.length) await command(dom, "battle_move", {x: target[0], y: target[1], path});
      else await pause(50);
    } else if (adventure.battle.hostiles_alive) {
      const target = [9, 4];
      const path = dom.window.testFns.gridPath(adventure.battle.map, unit.position, target);
      if (path?.length) await command(dom, "battle_move", {x: target[0], y: target[1], path});
      else await pause(50);
    } else {
      await waitFor(async () => {
        const latest = (await request(dom, "/api/state")).session;
        const latestMe = latest.tutorial.players.find(player => player.id === latest.me);
        if (latestMe.in_combat !== false) return false;
        await dom.window.demoRefresh();
        return el(dom, "mob-cards").children.length === 0 && el(dom, "combat-status").textContent.trim() === "Aucun ennemi ne vous poursuit actuellement. Vous pouvez observer le combat et vous déplacer sur le champ de bataille.";
      }, "fin du combat individuel après mort du dernier mob", 10000, () => {
        const snapshot = dom.window.demoSnapshot()?.tutorial;
        const player = snapshot?.players.find(value => value.id === dom.window.demoSnapshot()?.me);
        return JSON.stringify({in_combat: player?.in_combat, mobs: snapshot?.mobs?.length, status: el(dom, "combat-status").textContent.trim()});
      });
      assert.equal(el(dom, "enemy-intents").querySelectorAll("tr").length, 0);
      assert.equal(el(dom, "combat-target").options.length, 0);
      assert.equal(el(dom, "mob-hp").textContent, "");
      assert(el(dom, "world-map").querySelector(".battle-map"));
      assert(!el(dom, "tactical-actions").textContent.includes("Quitter le champ de bataille"));
      assert(el(dom, "world-map").querySelector(".battle-exit"));
      const corpse = adventure.battle.corpses.find(c => !c.harvested.length);
      if (!corpse) {
        const exit = adventure.battle.exit;
        await waitFor(() => dom.window.demoReady(), "sortie disponible pour le pilote");
        if (!adventure.field_map) {
          await waitFor(() => {
            const snapshot = dom.window.demoSnapshot()?.tutorial;
            return snapshot?.battle && snapshot.encounter_number === adventure.encounter_number && !snapshot.battle.hostiles_alive && snapshot.battle.corpses.every(corpse => corpse.harvested.length);
          }, "dépeçage reçu par le client avant reprise du trajet");
          assert.equal(resumeJourneyStep(dom), true);
        }
        else el(dom, "world-map").querySelector(`[data-cell="${exit.join(",")}"]`).dispatchEvent(new dom.window.Event("dblclick", {bubbles:true}));
        try {
          await waitFor(async () => {
            const next = (await request(dom, "/api/state")).session.tutorial;
            return !next.battle || next.encounter_number !== adventure.encounter_number;
          }, "sortie effective après dépeçage");
        } catch (error) {
          throw new Error(`${error.message} · ${el(dom, "message").textContent} · ${JSON.stringify(dom.window.testFns.flags())}`);
        }
        continue;
      }
      if (Math.hypot(unit.position[0] - corpse.position[0], unit.position[1] - corpse.position[1]) <= 1.5) await command(dom, "harvest", {target: corpse.id});
      else {
        const path = dom.window.testFns.gridPath(adventure.battle.map, unit.position, corpse.position);
        const position = unit.position.join(",");
        assert(el(dom, "world-map").querySelector(".battle-exit"));
        el(dom, "world-map").querySelector(`[data-cell="${corpse.position.join(",")}"]`).dispatchEvent(new dom.window.Event("dblclick", {bubbles: true}));
        await waitFor(async () => {
          const moved = (await request(dom, "/api/state")).session.tutorial.battle.players[me.id];
          return moved.route.length > 0 || moved.position.join(",") !== position;
        }, "clic de déplacement vers un corps après victoire");
      }
    }
    await pause(30);
  }
  throw new Error("Combat bloqué");
}
async function move(dom, destination) {
  await command(dom, "move", {destination});
  await finishCombat(dom);
}
async function main() {
  const html = await (await fetch(origin)).text();
  const app = await (await fetch(new URL("/map_artwork.js", origin))).text() + "\n" + (await Promise.all(require("../support/client_source.cjs").files.map(async file => await (await fetch(new URL("/" + file, origin))).text()))).join("\n");
  try {
    const group = await client(html, app, "Groupe", "Knight");
    await command(group, "tutorial");
    await command(group, "explore");
    await waitFor(() => el(group, "battle").classList.contains("combat-mode"), "combat actif avec vision étendue");
    assert(el(group, "mob-cards").children.length <= 5);
    assert(el(group, "enemy-intents").querySelectorAll("tr").length <= 5);
    assert([...el(group, "combat-target").options].every(option => !option.value || option.value.startsWith("mob")));
    assert(!el(group, "tactical-actions").textContent.includes("Quitter le champ de bataille"));
    el(group, "world-map").querySelector('[data-cell="1,5"]').dispatchEvent(new group.window.Event("dblclick", {bubbles: true}));
    await waitFor(async () => (await request(group, "/api/state")).session.tutorial.battle.players[(await request(group, "/api/state")).session.me].position[1] === 5, "clic sur case de combat");
    await assert.rejects(command(group, "move", {destination: "clearing_fight"}), error => error.code === "in_combat");
    await closeClient(group);
    clients.splice(clients.indexOf(group), 1);
    const necromancer = await client(html, app, "Invocateur", "Necromancien");
    await command(necromancer, "tutorial");
    await command(necromancer, "explore");
    const encounter = (await request(necromancer, "/api/state")).session;
    const adventure = encounter.tutorial;
    const unit = adventure.battle.players[encounter.me];
    const approach = [];
    for (let x = 0; x < adventure.battle.map.width; x++) {
      for (let y = 0; y < adventure.battle.map.height; y++) {
        if (Math.hypot(x - 9, y - 2) > 4) continue;
        const path = necromancer.window.testFns.gridPath(adventure.battle.map, unit.position, [x, y]);
        if (path?.length) approach.push({x, y, path});
      }
    }
    approach.sort((a, b) => a.path.length - b.path.length);
    assert(approach.length, "aucun chemin praticable pour approcher la patrouille");
    await command(necromancer, "battle_move", approach[0]);
    await waitFor(async () => {
      const state = (await request(necromancer, "/api/state")).session;
      return state.tutorial.players.find(value => value.id === state.me)?.in_combat === true;
    }, "personnage engagé individuellement après approche de la patrouille", 15000, () => {
      const state = necromancer.window.demoSnapshot()?.tutorial;
      return JSON.stringify({mobs: state?.mobs?.map(mob => ({id: mob.combat_id, state: mob.state, target: mob.target})), position: state?.battle?.players?.[necromancer.window.demoSnapshot()?.me]?.position});
    });
    await waitFor(() => el(necromancer, "self-skills").querySelector("button:not(:disabled)"), "invocation accessible sans sélectionner le personnage");
    assert.equal(el(necromancer, "combat-auto-target").getAttribute("aria-pressed"), "true");
    el(necromancer, "self-skills").querySelector("button").click();
    await waitFor(async () => {
      const adventure = (await request(necromancer, "/api/state")).session.tutorial;
      return Object.keys(adventure.battle?.summons || {}).length > 0;
    }, "squelette créé par le bouton personnel");
    await waitFor(() => el(necromancer, "world-map").querySelector(".summon-unit"), "squelette affiché après invocation personnelle");
    await waitFor(async () => {
      const state = (await request(necromancer, "/api/state")).session;
      const me = state.tutorial.players.find(p => p.id === state.me);
      return me.energies.some(e => e.type === "Mana" && e.current >= 8) && me.cooldown_real_seconds <= 0 && !me.casting && !me.stunned && me.hp > 0 && el(necromancer, "combat-resources").querySelector(".companion-segment");
    }, "énergie disponible pour le contrôle du squelette");
    el(necromancer, "combat-resources").querySelector(".companion-segment").click();
    await waitFor(async () => Object.values((await request(necromancer, "/api/state")).session.tutorial.battle.summons).some(u => u.controlled), "contrôle effectif du squelette");
    const controlledState = (await request(necromancer, "/api/state")).session;
    const controlledId = Object.keys(controlledState.tutorial.battle.summons)[0];
    await waitFor(() => {
      const row = [...el(necromancer, "combat-resources").querySelectorAll(".companion-segment")].find(value => value.dataset.vitals === controlledId);
      return row?.getAttribute("aria-pressed") === "true";
    }, "contrôle du squelette reçu par l’interface");
    const controlledSummon = controlledState.tutorial.battle.summons[controlledId];
    const map = controlledState.tutorial.battle.map;
    const destinations = [];
    for (let x = 0; x < map.width; x++) {
      for (let y = 0; y < map.height; y++) {
        const point = [x, y];
        if (point.join(",") === controlledSummon.position.join(",")) continue;
        if (map.cover.some(value => value.join(",") === point.join(","))) continue;
        if ((map.water || []).some(value => value.join(",") === point.join(",")) && !(map.bridges || []).some(value => value.join(",") === point.join(","))) continue;
        const path = necromancer.window.testFns.gridPath(map, controlledSummon.position, point);
        if (path?.length) destinations.push({point, path});
      }
    }
    destinations.sort((a, b) => a.path.length - b.path.length);
    assert(destinations.length, "aucune destination accessible pour le squelette contrôlé");
    const destination = destinations[0].point;
    const originalPosition = controlledState.tutorial.battle.players[controlledState.me].position.join(",");
    el(necromancer, "world-map").querySelector(`[data-cell="${destination.join(",")}"]`).dispatchEvent(new necromancer.window.MouseEvent("dblclick", {bubbles: true}));
    await waitFor(async () => {
      const state = (await request(necromancer, "/api/state")).session.tutorial;
      return state.battle.summons[controlledId].route.length > 0 || state.battle.summons[controlledId].position.join(",") === destination.join(",");
    }, "ordre de déplacement du squelette par la carte", 10000, () => {
      const state = necromancer.window.demoSnapshot()?.tutorial;
      const summon = state?.battle?.summons?.[controlledId];
      return JSON.stringify({controlled: summon?.controlled, position: summon?.position, route: summon?.route, destination, busy: necromancer.window.testFns.flags().busy});
    });
    assert.equal((await request(necromancer, "/api/state")).session.tutorial.battle.players[controlledState.me].position.join(","), originalPosition);
    await command(necromancer, "control_units", {units: []});
    assert(!Object.values((await request(necromancer, "/api/state")).session.tutorial.battle.summons).some(u => u.controlled));
    await closeClient(necromancer);
    clients.splice(clients.indexOf(necromancer), 1);
    const first = await client(html, app, "Alice <script>", "Mage");
    const second = await client(html, app, "Bob", "Priest");
    assert.notEqual(first.window.sessionStorage.getItem("rpg-token"), second.window.sessionStorage.getItem("rpg-token"));
    assert.equal(el(first, "player-name").querySelector("script"), null);
    first.window.crypto.randomUUID = undefined;
    el(first, "create").click();
    await waitFor(() => !el(first, "invitation").hidden && el(first, "invite-link").value.includes("#invite="), "lien d’invitation visible en HTTP sans randomUUID");
    assert(el(first, "party-tutorial").disabled);
    const invitation = el(first, "invite-link").value;
    await pause(300);
    assert(!el(first, "invitation").hidden);
    el(second, "invite-input").value = invitation;
    el(second, "join-form").dispatchEvent(new second.window.Event("submit", {bubbles: true, cancelable: true}));
    await waitFor(() => !el(first, "party-tutorial").disabled, "compagnon rejoint par lien");
    await command(first, "tutorial");
    await waitFor(() => !el(first, "tutorial-panel").hidden && !el(second, "tutorial-panel").hidden, "tutoriel partagé");
    assert.equal(first.window.document.querySelector(".adventure-grid").children.length, 3);
    el(first, "chat-channel").value = "group";
    el(first, "chat-message").value = "Bonjour <script>";
    el(first, "chat-form").dispatchEvent(new first.window.Event("submit", {bubbles:true,cancelable:true}));
    await waitFor(() => el(second, "chat-group").textContent.includes("Bonjour <script>"), "chat partagé du groupe");
    assert.equal(el(second, "chat-group").querySelector("script"), null);
    await waitFor(() => !el(first, "send-chat").disabled, "envoi du groupe terminé");
    await pause(1100);
    el(first, "chat-channel").value = "global";
    el(first, "chat-message").value = "Message avant connexion";
    el(first, "chat-form").dispatchEvent(new first.window.Event("submit", {bubbles:true,cancelable:true}));
    await waitFor(() => el(second, "chat-global").textContent.includes("Message avant connexion"), "diffusion en direct du général");
    const late = await client(html, app, "Late", "Knight");
    await pause(300);
    assert(!el(late, "chat-global").textContent.includes("Message avant connexion"));
    await waitFor(() => !el(first, "send-chat").disabled, "premier envoi général terminé");
    await pause(1100);
    el(first, "chat-message").value = "Message après connexion";
    el(first, "chat-form").dispatchEvent(new first.window.Event("submit", {bubbles:true,cancelable:true}));
    await waitFor(() => el(late, "chat-global").textContent.includes("Message après connexion"), "nouveau connecté reçoit les messages suivants");
    assert(!el(late, "chat-global").textContent.includes("Message avant connexion"));
    await closeClient(late);
    clients.splice(clients.indexOf(late), 1);
    el(first, "show-achievements").click();
    assert(!el(first, "achievements-view").hidden);
    assert(el(first, "achievement-rows").children.length >= 10);
    el(first, "show-map").click();
    assert(el(first, "quest-view").closest(".quest-box"));
    assert(el(first, "combat-view").closest(".zone-actions"));
    assert(el(first, "map-view").closest(".map-strip"));
    assert(el(first, "quest-view").hidden);
    assert(!el(first, "region-view").hidden && el(first, "region-view").querySelector("[data-atlas-zone]"));
    const selected = el(first, "map-place").value;
    await first.window.demoRefresh();
    assert.equal(el(first, "map-place").value, selected);
    assert(!el(first, "region-view").hidden && el(first, "region-view").querySelector("[data-atlas-zone]"));
    assert(!el(first, "world-map").querySelector(".objective-ring"));
    assert(!el(first, "standby-view").hidden);
    assert(el(first, "world-map").textContent.includes("Vous êtes ici"));
    assert.equal(el(first, "combat-target").options.length, 0);
    el(first, "show-stats").click();
    assert(!el(first, "stats-view").hidden && !el(first, "standby-view").hidden && el(first, "quest-view").hidden);
    el(first, "show-map").click();
    const explore = [...el(first, "tutorial-actions").querySelectorAll("button")].find(b => b.textContent === "Explorer ce lieu");
    explore.click();
    await waitFor(() => !el(first, "combat-view").hidden && !el(second, "combat-view").hidden, "champ de bataille partagé");
    const firstState = (await request(first, "/api/state")).session;
    const firstAdventure = firstState.tutorial;
    const firstUnit = firstAdventure.battle.players[firstState.me];
    const firstApproach = [];
    for (let x = 0; x < firstAdventure.battle.map.width; x++) {
      for (let y = 0; y < firstAdventure.battle.map.height; y++) {
        if (Math.hypot(x - 9, y - 2) > 4) continue;
        const path = first.window.testFns.gridPath(firstAdventure.battle.map, firstUnit.position, [x, y]);
        if (path?.length) firstApproach.push({x, y, path});
      }
    }
    firstApproach.sort((a, b) => a.path.length - b.path.length);
    assert(firstApproach.length, "aucun chemin praticable pour engager le premier joueur");
    await command(first, "battle_move", firstApproach[0]);
    await waitFor(async () => {
      const state = (await request(first, "/api/state")).session;
      if (state.tutorial.players.find(value => value.id === state.me)?.in_combat !== true) return false;
      first.window.renderGame(state.tutorial);
      return Boolean(el(first, "skill-main-attack").querySelector(".skill-attack"));
    }, "HUD offensif rendu pour le personnage réellement engagé");
    assert(!el(first, "map-view").hidden && el(first, "quest-view").hidden);
    assert(el(first, "battle").classList.contains("combat-mode"));
    assert(!el(first, "character-menu").hidden);
    assert(el(first, "zone-name").textContent.length > 0);
    assert(/^Niv\. \d+$/.test(el(first, "zone-level").textContent));
    assert(el(first, "world-map").querySelector(".battle-map"));
    assert(!el(first, "combat-layout").hidden);
    assert(el(first, "combat-view").closest("#combat-action-panel"));
    assert(el(first, "skill-main-attack").querySelector(".skill-attack"));
    assert(el(first, "skill-hud").querySelectorAll(".skill-icon").length >= 2);
    assert(el(first, "map-view").closest("#combat-map-panel"));
    assert(el(first, "mob-cards").closest("#combat-enemy-panel"));
    assert(el(first, "enemy-intents").closest("#combat-enemy-panel"));
    assert.deepEqual([...el(first, "combat-layout").children].map(panel => panel.id), ["combat-player-panel", "combat-map-panel", "combat-enemy-panel", "combat-action-panel"]);
    const passiveAdventure = structuredClone((await request(second, "/api/state")).session.tutorial);
    passiveAdventure.players.forEach(player => { player.in_combat = false; });
    second.window.renderGame(passiveAdventure);
    assert(!el(second, "combat-layout").hidden);
    assert(!el(second, "combat-view").hidden);
    assert(el(second, "map-view").closest("#combat-map-panel"));
    assert(el(second, "combat-enemies").closest("#combat-enemy-panel"));
    assert(el(second, "skill-hud").hidden);
    assert(el(second, "combat-actions").hidden);
    assert.match(el(second, "combat-status").textContent, /Aucun ennemi ne vous poursuit/);
    second.window.renderGame((await request(second, "/api/state")).session.tutorial);
    await finishCombat(first);
    await waitFor(() => [...el(first, "tutorial-actions").querySelectorAll("button")].some(b => b.textContent.includes("Rejoindre") && !b.disabled), "trajet visible après premier combat");
    el(first, "map-place").value = "rosee";
    el(first, "map-place").dispatchEvent(new first.window.Event("change", {bubbles: true}));
    const roseeButtons = [...first.window.document.querySelectorAll("button")].filter(button => /^(Rejoindre|Prendre le chemin vers).*Rosée/.test(button.textContent));
    assert.equal(roseeButtons.length, 1);
    const villageNode = el(first, "world-map").querySelector('[data-destination="rosee"]');
    villageNode.dispatchEvent(new first.window.MouseEvent("click", {bubbles: true}));
    assert(villageNode.isConnected);
    villageNode.dispatchEvent(new first.window.MouseEvent("click", {bubbles: true}));
    assert(villageNode.isConnected);
    villageNode.dispatchEvent(new first.window.MouseEvent("dblclick", {bubbles: true}));
    assert.equal(el(first, "travel-confirmation"), null);
    await waitFor(async () => (await request(first, "/api/state")).session.tutorial.position !== "clearing", "départ vers Rosée");
    await finishCombat(first);
    await waitFor(() => el(first, "position-label").textContent.includes("Village de Rosée") && el(first, "combat-view").hidden, "arrivée Rosée");
    await assert.rejects(command(first, "talk", {npc: "mira"}), error => error.code === "wrong_location");
    el(first, "show-map").click();
    el(first, "map-place").value = "rosee";
    el(first, "map-place").dispatchEvent(new first.window.Event("change", {bubbles: true}));
    await waitFor(() => el(first, "world-map").querySelector('[data-point="mira"]'), "icône Mira");
    const miraNode = el(first, "world-map").querySelector('[data-point="mira"]');
    miraNode.dispatchEvent(new first.window.MouseEvent("click", {bubbles: true}));
    assert(miraNode.isConnected);
    assert(first.window.document.body.classList.contains("hud-menu-open"));
    assert(!el(first, "region-view").hidden && el(first, "region-view").querySelector("[data-atlas-zone]"));
    assert.equal((await request(first, "/api/state")).session.tutorial.position, "rosee");
    miraNode.dispatchEvent(new first.window.MouseEvent("dblclick", {bubbles: true}));
    await waitFor(() => !el(first, "npc-view").hidden && !el(second, "npc-view").hidden, "déplacement point Mira");
    await command(first, "talk", {npc: "mira"});
    await waitFor(() => el(first, "world-map").querySelector('[data-point="forge"]'), "icône Forge");
    const forgeNode = el(first, "world-map").querySelector('[data-point="forge"]');
    assert.match(forgeNode.getAttribute("aria-label"), /Garrik/);
    forgeNode.dispatchEvent(new first.window.MouseEvent("click", {bubbles: true}));
    assert(first.window.document.body.classList.contains("hud-menu-open"));
    const forgeMove = [...el(first, "point-actions").querySelectorAll("button")].find(button => button.textContent === "Se déplacer à ce point");
    assert(forgeMove, "Accès rapide à Garrik depuis la carte détaillée");
    forgeMove.click();
    await waitFor(() => !el(first, "npc-view").hidden && /Garrik/.test(el(first, "npc-title").textContent), "arrivée rapide à la forge");
    assert.match(el(first, "npc-title").textContent, /Garrik/);
    assert.match(el(first, "npc-actions").textContent, /Parler/);
    el(first, "show-inventory").click();
    assert(!el(first, "inventory-view").hidden);
    assert.match(el(first, "gold-balance").textContent, /Monnaie sur soi : (?:\d+ (?:or|argent|bronze)(?: · )?)+/);
    assert.equal(el(first, "market-panel").hidden, false);
    assert(el(first, "market-details").querySelector("button"), "Catalogue marchand disponible");
    el(first, "back-view").click();
    el(first, "npc-actions").querySelector("button").click();
    await waitFor(() => /forge de Rosée/.test(el(first, "message").textContent), "dialogue Garrik");
    assert.equal(el(first, "craft-view").open, true);
    assert(!el(first, "forge-status").textContent.includes("Forge verrouillée"));
    assert(el(first, "forge-catalogue").querySelectorAll("button").length > 0);
    await move(first, "hunt");
    while ((await request(first, "/api/state")).session.tutorial.kills < 3) {
      await command(first, "explore");
      await finishCombat(first);
    }
    await move(first, "mira");
    await command(first, "talk", {npc: "mira"});
    await move(first, "forge");
    await waitFor(() => /Garrik/.test(el(first, "npc-title").textContent) && /Garrik/.test(el(second, "npc-title").textContent), "forge partagée");
    el(first, "npc-actions").querySelector("button").click();
    await waitFor(() => el(first, "craft-view").open, "ouverture de la forge après le retour");
    assert.equal(el(first, "forge-catalogue").children.length, 6);
    assert(el(first, "forge-catalogue").textContent.includes("+2 intelligence"));
    assert(el(first, "forge-catalogue").textContent.includes("+2 force"));
    assert(el(first, "forge-catalogue").textContent.includes("+2 sagesse"));
    await command(first, "craft", {recipe: "veste"});
    await waitFor(async () => (await request(first, "/api/state")).session.tutorial.players.some(player => player.gear.some(piece => piece.slot === "torso")), "fabrication personnelle validée");
    await command(second, "craft", {recipe: "veste"});
    await waitFor(async () => (await request(first, "/api/state")).session.tutorial.step === "travel" && el(first, "craft-actions").textContent.includes("Brume"), "destination Brume après fabrication du groupe");
    await move(first, "brume");
    await waitFor(() => el(first, "battle-title").textContent === "Aventure accomplie" && el(second, "battle-title").textContent === "Aventure accomplie", "fin coopérative");
    assert(el(first, "combat-layout").hidden);
    assert(el(first, "map-view").closest(".map-strip"));
    assert(el(first, "combat-view").closest(".zone-actions"));
    el(first, "show-inventory").click();
    assert(!el(first, "inventory-view").hidden && el(first, "quest-view").hidden);
    el(first, "show-bestiary").click();
    assert.match(el(first, "bestiary-details").textContent, /rang D/i);
    el(first, "show-map").click();
    assert(el(first, "world-map").textContent.includes("Vous êtes ici"));
    assert.deepEqual(errors, []);
    console.log("UI HTTP vérifiée : deux joueurs, combat tactique, cases cliquables, PV et intentions, repère de quête, dépeçage, six recettes et tutoriel jusqu’à Brume.");
  } finally { for (const dom of clients) await closeClient(dom); }
}
main().catch(error => { console.error(error); process.exitCode = 1; });

