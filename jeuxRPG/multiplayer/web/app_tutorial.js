"use strict";
function renderCombatFeedback(adventure) {
  const events = (session.events || []).filter(event => event.game_time >= (adventure.battle?.started_at || 0)).slice(-12);
  const latest = events.at(-1);
  const notice = $("combat-notice");
  if (notice.dataset.event !== String(latest?.id || "")) {
    notice.dataset.event = String(latest?.id || "");
    notice.textContent = latest && /PV perdus|repéré|vaincu|mort|interromp|insuffisant/i.test(latest.message) ? latest.message : "";
    notice.classList.toggle("damage-notice", /PV perdus/.test(latest?.message || ""));
    notice.classList.toggle("detection-notice", /repéré/.test(latest?.message || ""));
  }
  const log = $("combat-events"), retained = new Set();
  const followLatest = log.scrollTop + log.clientHeight >= log.scrollHeight - 12;
  for (const event of events) {
    let row = [...log.children].find(child => child.dataset.event === String(event.id));
    if (!row) { row = document.createElement("li"); row.dataset.event = String(event.id); row.textContent = event.message; log.append(row); }
    retained.add(row);
  }
  for (const row of [...log.children]) if (!retained.has(row)) row.remove();
  if (followLatest) log.scrollTop = log.scrollHeight;
}
function interfaceNumber(value, fallback, low, high) {
  return Math.min(high,Math.max(low,Number.isFinite(value)?value:fallback));
}
function applyInterface(value = {}) {
  if (!sectionChanged("interface-settings",value)) return;
  const menu=value.menus || {},quests=value.quests || {},mini=value.minimap || {},theme=value.theme || {};
  const width=interfaceNumber(menu.width_percent,75,40,95),height=interfaceNumber(menu.height_percent,75,35,95);
  const position=["left","right"].includes(menu.position)?menu.position:"center";
  const properties={
    "--ui-menu-width":`${width}vw`,"--ui-menu-height":`${height}dvh`,"--ui-menu-top":`${(100-height)/2}dvh`,
    "--ui-menu-left":position==="right"?"auto":position==="left"?"12px":`${(100-width)/2}vw`,
    "--ui-menu-right":position==="right"?"12px":"auto",
    "--ui-quest-min-width":`${interfaceNumber(quests.card_min_width_px,300,200,600)}px`,
    "--ui-quest-padding":`${interfaceNumber(quests.padding_px,10,4,24)}px`,
    "--ui-quest-gap":`${interfaceNumber(quests.gap_px,10,4,24)}px`,
    "--ui-minimap-width":`${interfaceNumber(mini.width_px,224,120,360)}px`,
    "--ui-minimap-height":`${interfaceNumber(mini.height_px,126,60,240)}px`,
    "--ui-font-size":`${interfaceNumber(theme.font_size_px,16,12,22)}px`,
  };
  for(const [key,fallback] of [["accent_color","#b7a0ff"],["panel_color","#13202f"],["text_color","#eceef3"]]) {
    properties[`--ui-${key.replace("_color","")}`]=/^#[0-9a-f]{6}$/i.test(theme[key] || "")?theme[key]:fallback;
  }
  for(const [key,setting] of Object.entries(properties))document.documentElement.style.setProperty(key,setting);
  document.body.classList.toggle("ui-relaxed-quests",quests.compact===false);
}
function renderReligionActions(me, parent, moving) {
  let panel = $("religion-actions");
  const data = me.religion;
  if (!data) {
    if (panel) panel.hidden = true;
    return;
  }
  if (!panel) {
    panel = document.createElement("section");
    panel.id = "religion-actions";
    const title = document.createElement("h3");
    title.textContent = "Croyances et prière";
    const status = document.createElement("p");
    status.id = "religion-status";
    const deityLabel = document.createElement("label");
    deityLabel.textContent = "Divinité ";
    const deity = document.createElement("select");
    deity.id = "prayer-deity";
    deityLabel.append(deity);
    const churchLabel = document.createElement("label");
    churchLabel.textContent = "Lieu de prière ";
    const church = document.createElement("select");
    church.id = "prayer-church";
    churchLabel.append(church);
    const description = document.createElement("p");
    description.id = "prayer-description";
    const pray = document.createElement("button");
    pray.id = "prayer-confirm";
    pray.type = "button";
    const commitments = document.createElement("div");
    commitments.id = "religion-commitments";
    panel.append(title, status, deityLabel, churchLabel, description, pray, commitments);
    parent.append(panel);
  }
  panel.hidden = false;
  const deity = $("prayer-deity"), church = $("prayer-church"), pray = $("prayer-confirm");
  const disabled = busy || moving || me.hp <= 0 || me.stunned || Boolean(me.casting) || me.cooldown_real_seconds > 0;
  const name = id => data.churches.find(item => item.id === id)?.name || "Église non répertoriée";
  const deityName = id => data.deities.find(item => item.id === id)?.name || "";
  $("religion-status").textContent = [
    data.membership ? `Allégeance : ${name(data.membership)}` : "Sans allégeance religieuse",
    data.service ? `Service : ${name(data.service)}${data.role ? ` · ${data.role}` : ""}` : "Aucun service direct",
    data.prayer ? `Prière : ${deityName(data.prayer.deity)}${data.prayer.church ? ` · ${name(data.prayer.church)}` : ""}` : "",
  ].filter(Boolean).join(" · ");
  function updateOptions(select, choices) {
    const signature = JSON.stringify(choices);
    if (select.dataset.signature === signature) return;
    const selected = select.value;
    select.replaceChildren();
    for (const [value, label] of choices) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      select.append(option);
    }
    if (choices.some(([value]) => value === selected)) select.value = selected;
    select.dataset.signature = signature;
  }
  updateOptions(deity, data.deities.map(item => [item.id, item.name]));
  function updatePrayer() {
    updateOptions(church, [["", "Prière individuelle"], ...data.churches.filter(item => item.nearby && item.deity === deity.value).map(item => [item.id, item.name])]);
    $("prayer-description").textContent = data.deities.find(item => item.id === deity.value)?.description || "";
    pray.textContent = `J’adresse ma prière à ${deityName(deity.value)}`;
    pray.disabled = disabled || !deity.value;
  }
  deity.onchange = updatePrayer;
  church.onchange = updatePrayer;
  deity.disabled = disabled;
  church.disabled = disabled;
  updatePrayer();
  pray.onclick = () => tutorialCommand("religion", {operation: "pray", deity: deity.value, church: church.value});
  const commitments = $("religion-commitments");
  const available = data.churches.filter(item => item.nearby && (!data.membership || data.membership === item.id));
  if (data.membership && !data.churches.some(item => item.id === data.membership)) available.push({id: data.membership, name: "mon ancienne Église", description: "Cette Église n’est plus répertoriée."});
  const signature = JSON.stringify([data.membership, available.map(item => [item.id, item.name, item.description])]);
  if (commitments.dataset.signature !== signature) {
    commitments.replaceChildren();
    for (const item of available) {
      const description = document.createElement("p");
      description.textContent = `${item.name} : ${item.description}`;
      const control = document.createElement("button");
      control.type = "button";
      control.dataset.church = item.id;
      control.textContent = data.membership === item.id ? `Je quitte ${item.name}` : `Je prête allégeance à ${item.name}`;
      commitments.append(description, control);
    }
    commitments.dataset.signature = signature;
  }
  for (const control of commitments.querySelectorAll("button")) {
    control.disabled = disabled;
    control.onclick = () => tutorialCommand("religion", {operation: data.membership === control.dataset.church ? "leave" : "join", church: control.dataset.church, deity: ""});
  }
}
function renderGame(adventure, preserveBattle = false) {
  globalThis.updateSaveTools?.();
  globalThis.RPGLoading?.scene(adventure);
  applyInterface(adventure.interface);
  syncRegionTravel(adventure);
  renderJourney(adventure);
  if (adventure.living_world || $("municipal-view") || $("caravan-view")) renderLivingWorld(adventure);
  if (currentView === "bestiary") renderBestiary(adventure);
  if ($("craft-view").parentElement !== $("battle")) $("battle").append($("craft-view"));
  if ($("combat-view").firstElementChild !== $("fighters")) $("combat-view").prepend($("fighters"));
  const me = adventure.players.find(player => player.id === session.me);
  const hasBattle = Boolean(adventure.battle);
  const fighting = Boolean(hasBattle && me?.in_combat);
  if (fighting) {
    if ($("message").parentElement !== $("combat-action-panel")) $("combat-action-panel").prepend($("message"));
  } else if ($("message").parentElement === $("combat-action-panel")) $("registration").before($("message"));
  $("combat-layout").hidden = !hasBattle;
  $("field-camera").hidden = true;
  let touchMove = $("field-move-selected");
  if (!touchMove) {
    touchMove = document.createElement("button");
    touchMove.id = "field-move-selected";
    touchMove.textContent = "Marcher ici";
    touchMove.title = "Touchez une case de la carte, puis ce bouton pour vous déplacer.";
    touchMove.addEventListener("click", () => {
      if (!session?.tutorial?.battle || !inspectedCell || busy) return;
      const me = session.tutorial.players.find(player => player.id === session.me);
      if (focusedMob && entityPosition(session.tutorial, focusedMob)?.join(",") === inspectedCell.join(",")) approachEntity(inspectedCell);
      else moveControlled(session.tutorial, me, inspectedCell);
    });
    $("field-camera").append(touchMove);
  }
  let autoTarget = $("combat-auto-target");
  if (!autoTarget) {autoTarget = document.createElement("button"); autoTarget.id = "combat-auto-target"; autoTarget.textContent = "Ciblage auto"; autoTarget.onclick = () => {focusedMob=""; focusedEnemy=""; combatTarget=""; renderGame(session.tutorial);}; $("field-camera").append(autoTarget);}
  let returnField = $("return-field");
  if (!returnField) {returnField = document.createElement("button");returnField.id = "return-field";returnField.textContent = "↩";returnField.title = "Reprendre l’exploration à pied";returnField.setAttribute("aria-label", returnField.title);returnField.onclick = () => tutorialCommand("enter_zone");$("field-camera").append(returnField);}
  returnField.hidden = hasBattle;
  returnField.disabled = busy || adventure.moving;
  autoTarget.hidden = true;
  touchMove.hidden = !hasBattle;
  $("field-location").textContent = hasBattle ? adventure.battle.map.name : "Cliquez sur une carte pour choisir celle à zoomer";
  if (hasBattle) {
    for (const [parent, child] of [["combat-action-panel", "combat-view"], ["combat-player-panel", "combat-allies"], ["combat-player-panel", "unit-controls"], ["combat-map-panel", "map-strip"], ["combat-enemy-panel", "combat-enemies"]]) {
      if ($(child).parentElement !== $(parent)) $(parent).append($(child));
    }
  } else {
    const actions = document.querySelector(".zone-actions"), grid = document.querySelector(".adventure-grid");
    if ($("combat-view").parentElement !== actions) actions.append($("combat-view"));
    if ($("map-strip").nextElementSibling !== grid) $("tutorial-panel").insertBefore($("map-strip"), grid);
    if ($("combat-enemies").parentElement !== $("combat-view")) $("combat-view").append($("combat-enemies"));
  }
  $("battle").classList.toggle("combat-mode", hasBattle);
  $("outing-vitals").hidden = hasBattle;
  if (!hasBattle) renderVitals("outing-vitals", adventure.players);
  document.body.classList.toggle("combat-active", Boolean(session?.tutorial));
  $("chat-toggle").hidden = gameMode === "solo" || !session?.tutorial;
  if (!hasBattle) combatFullscreenRequested = false;
  if (!hasBattle && document.fullscreenElement === $("battle")) document.exitFullscreen?.().catch(() => {});
  $("map-help").textContent = adventure.field_map ? "Carte fixe : double clic pour marcher, molette pour zoomer, flèches pour déplacer la vue. Les sorties relient les zones." : hasBattle ? "Un clic inspecte les entités d’une case ; un double clic déplace le personnage ou les alliés contrôlés. Les blocs bruns servent de couverture." : "Un clic consulte un lieu ou un point ; un double clic lance le déplacement.";
  $("character-menu").hidden = false;
  $("lobby").hidden = hasBattle;
  const context = `${session.id}:${adventure.step}:${hasBattle}:${fighting}:${adventure.encounter_number || 0}`;
  if (context !== viewContext) {
    if (!["social", "options", "stats", "equipment", "inventory", "quest", "map", "bestiary", "achievements", "guide", "biography"].includes(currentView)) currentView = "map";
    combatTarget = "";
    focusedMob = "";
    focusedEnemy = "";
    inspectedCell = null;
    mapPlace = "";
    mapPoint = "";
    viewContext = context;
  }
  touchMove.disabled = busy || !inspectedCell;
  globalThis.RPGAudio?.sync(adventure,session.me,gameMode);
  globalThis.RPGTutorialGuide?.update(adventure,session.me,gameMode);
  renderCoachStations(adventure);
  renderInnServices(adventure);
  const vest = me.gear.find(piece => piece.slot === "torso");
  const fieldInteractions = adventure.field_interactions || [];
  const fieldSites = new Set(fieldInteractions.map(site => site.id));
  const worldPoints = adventure.world?.places?.flatMap(place => place.points || []) || [];
  const currentPoint = worldPoints.find(point => point.id === adventure.position);
  const nearbyNpc = fieldInteractions.filter(site => !site.coach_stop).map(site => ({...worldPoints.find(point => point.id === site.id), ...site})).find(site => site.dialogue || site.type === "pnj") || (!hasBattle && currentPoint?.type === "pnj" ? currentPoint : null);
  const canTalk = Boolean(nearbyNpc) && !adventure.moving;
  const atForge = (adventure.position === "forge" && !hasBattle || fieldSites.has("forge")) && !adventure.moving;
  const forgeUnlocked = adventure.forge_unlocked ?? adventure.quest === "completed";
  const canCraft = atForge && adventure.step === "craft" && !me.equipment;
  const activeQuest = activeHudQuest(adventure);
  const menuNames = {biography:"Biographie",stats:"Personnage",equipment:"Équipement",inventory:"Inventaire",map:"Carte de la région",bestiary:"Bestiaire",achievements:"Succès",social:"Social",options:"Options"};
  document.querySelector(".consultation > h2").textContent = menuNames[currentView] || "Menu";
  $("map-view").hidden = false;
  for (const view of ["social", "options", "stats", "equipment", "inventory", "bestiary", "achievements"]) $(`${view}-view`).hidden = currentView !== view;
  if ($("guide-view")) $("guide-view").hidden = currentView !== "guide";
  if ($("biography-view")) $("biography-view").hidden = currentView !== "biography";
  $("quest-view").hidden = currentView !== "quest";
  $("combat-view").hidden = !hasBattle;
  $("npc-view").hidden = !canTalk;
  if (!atForge && $("craft-view").open) $("craft-view").close();
  for (const id of ["npc-view"]) { const parent = hasBattle ? $("battle") : document.querySelector(".zone-actions"); if ($(id).parentElement !== parent) parent.append($(id)); }
  const questParent = currentView === "quest" && globalThis.RPGJournal?.isOpen() ? $("journal-content") : document.querySelector(".quest-box");
  if ($("quest-view").parentElement !== questParent) questParent.append($("quest-view"));
  $("standby-view").hidden = hasBattle || canTalk || atForge;
  $("fighters").hidden = true;
  for (const view of ["social", "options", "stats", "equipment", "inventory", "quest", "map", "bestiary", "achievements"]) {
    $(`show-${view}`).setAttribute("aria-pressed", String(currentView === view));
  }
  $("back-view").hidden = !document.body.classList.contains("hud-menu-open");
  $("back-view").textContent = hasBattle ? "Retour au champ de bataille" : "Retour à l'exploration";
  $("back-view").title = $("back-view").textContent;
  $("battle-title").textContent = adventure.narrative?.title || (adventure.step === "complete" ? "Aventure accomplie" : "Votre tutoriel");
  $("attack").hidden = true;
  $("leave").hidden = true;
  $("result").textContent = adventure.step === "complete" ? adventure.narrative ? "Brume est découverte. Oriel et Élyne vous accueillent ; l’exploration continue." : "Vous êtes arrivé au village de Brume." : "";
  $("location").textContent = adventure.location;
  const currentZone = adventure.world?.places?.find(place => place.id === adventure.world.current);
  const zoneKey = `${session.id}:${adventure.field_map || adventure.world.current}:${adventure.battle?.map.id || ""}`;
  if (!adventure.field_map && !adventure.battle) {
    clearTimeout(zoneBannerTimer);
    $("zone-banner").hidden = true;
    $("zone-banner").dataset.zone = "";
  } else if ($("zone-banner").dataset.zone !== zoneKey) {
    clearTimeout(zoneBannerTimer);
    $("zone-banner").dataset.zone = zoneKey;
    $("zone-banner").hidden = false;
    $("zone-banner").classList.remove("zone-arrival");
    void $("zone-banner").offsetWidth;
    $("zone-banner").classList.add("zone-arrival");
    zoneBannerTimer = setTimeout(() => {$("zone-banner").hidden = true;}, interfaceNumber(adventure.interface?.hud?.zone_banner_seconds,3,1,15)*1000);
  }
  $("zone-name").textContent = hasBattle ? adventure.battle.map.name : adventure.location;
  $("zone-level").textContent = `Niv. ${currentZone?.level ?? me.level}`;
  const environment=adventure.battle?.environment||adventure.environment;
  let clock=$("world-time");if(!clock){clock=document.createElement("span");clock.id="world-time";$("battle").append(clock);}
  clock.hidden=!environment?.enabled||!adventure.battle;
  if(environment?.enabled){const minute=Math.floor(environment.hour*60)%1440,hour=String(Math.floor(minute/60)).padStart(2,"0"),minutes=String(minute%60).padStart(2,"0");clock.textContent=`${environment.phase==="night"?"☾":"☀"} ${{day:"Jour",night:"Nuit",dawn:"Aube",dusk:"Crépuscule"}[environment.phase]} · ${hour}:${minutes}`;}
  $("position-label").textContent = `Vous êtes ici : ${adventure.location}${hasBattle && adventure.transit ? " · Trajet suspendu pendant le combat" : adventure.moving ? ` · Marche : ${adventure.travel_remaining_real_seconds.toFixed(1)} s avant le prochain point` : ""}`;
  $("objective").textContent = adventure.objective;
  renderEndgame(adventure);
  const quests = adventure.quest_journal || [];
  $("quest-progress").textContent = quests.length ? quests.map(quest => `${quest.name} : ${quest.progress}/${quest.count} (${quest.status === "completed" ? "accomplie" : "en cours"})`).join(" · ") : "Aucune quête acceptée.";
  $("quest-description").textContent = activeQuest?.description || "Consultez les PNJ pour obtenir des quêtes.";
  renderQuestJournal(adventure);
  if (sectionChanged("character", [session.id, me])) {
  renderVitals("character-vitals", [me, ...me.invocations]);
  $("character-details").replaceChildren();
  $("character-details").append(menuNode("p","character-class-description",me.class_description||""));
  const stats=menuNode("dl","character-stat-grid");
  for(const [key,label]of [["force","Force"],["endurance","Endurance"],["intelligence","Intelligence"],["sagesse","Sagesse"]]){const tile=menuNode("div");tile.append(menuNode("dt","",label),menuNode("dd","",me.stats[key]));stats.append(tile);}$("character-details").append(stats);
  const experience=menuNode("progress","character-experience");experience.max=me.next_level_exp;experience.value=me.exp;experience.setAttribute("aria-label",`Expérience du niveau ${me.level}`);$("character-details").append(experience);
  for (const text of [
    `Expérience : ${me.exp}/${me.next_level_exp} · niveau ${me.level}`,
    `Prochain niveau : encore ${Math.max(0,me.next_level_exp-me.exp)} XP`,
    `Renommée globale : ${me.reputation?.points||0} · ${me.reputation?.known_services?.length||0} service(s) reconnu(s)`,
    "Cette renommée résume vos exploits ; elle ne signifie pas que chaque habitant vous reconnaît. Les nouvelles connues localement restent distinctes.",
    `Invocations : ${me.invocations.map(i => `${i.name} (${i.hp} PV)`).join(", ") || "aucune"}`,
    `Statuts : ${statusText(me)}`,
    `Compétences acquises : ${me.skills.map(s => `${s.name} (${s.cost} ${s.energy})`).join(", ")}`,
    `Prochaines compétences : ${me.upcoming_skills.map(s => `${s.name} au niveau ${s.level}`).join(", ") || "aucune dans les cinq prochains niveaux"}`,
  ]) {
    const p = document.createElement("p");
    p.textContent = text;
    $("character-details").append(p);
  }
  for (const invocation of me.invocations) { const text = document.createElement("p"); text.textContent = statsText(invocation); $("character-details").append(text); }
  }
  const stableActions = new Map(["tutorial-actions", "npc-actions", "quest-actions", "craft-actions", "combat-actions", "skills", "self-skills", "unit-control-actions"].map(id => [id, new Set()]));
  function button(container, label, handler, disabled = false) {
    const retained = stableActions.get(container);
    const existing = retained && [...$(container).children].find(child => child.dataset.actionLabel === label);
    const element = existing || document.createElement("button");
    element.dataset.actionLabel = label;
    element.textContent = label;
    element.disabled = busy || disabled;
    element.onclick = handler;
    if (!existing) $(container).append(element);
    if (retained) retained.add(element);
    return element;
  }
  function action(container, label, name, params = {}, disabled = false) {
    return button(container, label, () => tutorialCommand(name, params), disabled);
  }
  let recoveryPanel = $("recovery-actions");
  if (me.fatigue) {
    if (!recoveryPanel) {
      recoveryPanel = document.createElement("div");
      recoveryPanel.id = "recovery-actions";
      recoveryPanel.className = "actions";
      const summary = document.createElement("span");
      summary.setAttribute("aria-live", "polite");
      recoveryPanel.append(summary);
      for (const [mode, label] of [["rest", "Se reposer"], ["meditation", "Méditer"], ["prayer", "Prier"], ["idle", "Reprendre"]]) {
        const control = document.createElement("button");
        control.type = "button";
        control.dataset.recovery = mode;
        control.id = `show-recovery_${mode}`;
        control.textContent = label;
        recoveryPanel.append(control);
      }
      const pace = document.createElement("button");
      pace.type = "button";
      pace.dataset.pace = "true";
      pace.id = "show-pace";
      recoveryPanel.append(pace);
    }
    const parent = $("recovery-menu");
    parent.hidden = false;
    if (recoveryPanel.parentElement !== parent) parent.append(recoveryPanel);
    recoveryPanel.hidden = false;
    const labels = {idle: "Inactif", rest: "Repos", meditation: "Méditation", prayer: "Prière", inn: "Repos en auberge"};
    recoveryPanel.firstElementChild.textContent = `${labels[me.fatigue.activity] || "Inactif"} · Endurance ${me.fatigue.current.toFixed(1)}/${me.fatigue.max} · Durée des actions ×${me.fatigue.duration_factor.toFixed(2)}`;
    const unit = adventure.battle?.players?.[me.id];
    const moving = Boolean(adventure.moving || unit?.route?.length || (unit?.motion_axis?.some(Boolean) && unit.motion_until > adventure.battle.visual_now) || globalThis.RPGMotion?.axis?.some(Boolean) || globalThis.RPGMotion?.pending);
    const pace = recoveryPanel.querySelector("[data-pace]");
    const running = me.fatigue.pace === "run";
    pace.hidden = !hasBattle;
    pace.textContent = running ? "Marcher" : "Courir";
    pace.setAttribute("aria-pressed", String(running));
    const paceCooling = (me.fatigue.pace_ready_at || 0) > (adventure.battle?.visual_now || 0);
    pace.disabled = busy || me.fatigue.activity === "inn" || paceCooling ||
      !unit || me.hp <= 0 || me.stunned || Boolean(me.casting) ||
      (!running && (!me.fatigue.can_run || unit.hidden));
    pace.onclick = () => tutorialCommand("pace", {pace: running ? "walk" : "run"});
    for (const control of recoveryPanel.querySelectorAll("[data-recovery]")) {
      const mode = control.dataset.recovery;
      control.setAttribute("aria-pressed", String(mode === me.fatigue.activity));
      control.disabled = busy || me.fatigue.activity==="inn" || mode === me.fatigue.activity || (mode !== "idle" && (me.hp <= 0 || me.stunned || me.casting || me.cooldown_real_seconds > 0 || moving));
      control.onclick = () => tutorialCommand("recovery", {mode});
    }
    for (const control of recoveryPanel.querySelectorAll("button[id^=show-]")) {
      const shortcut = globalThis.RPGKeybindings?.label(control.id.slice(5));
      if (shortcut) {
        control.title = `${control.textContent} (${shortcut})`;
        control.setAttribute("aria-keyshortcuts", shortcut === "Espace" ? "Space" : shortcut);
      }
    }
    renderReligionActions(me, recoveryPanel, moving);
  } else if (recoveryPanel) {
    recoveryPanel.hidden = true;
    $("recovery-menu").hidden = true;
    $("recovery-menu").open = false;
  }
  $("standby-title").textContent = adventure.moving ? "En chemin" : "Exploration";
  $("standby-description").textContent = adventure.moving ? "Vous marchez vers votre destination. Une rencontre peut interrompre le trajet." : ["clearing", "clearing_fight", "lisiere", "hunt", "training"].includes(adventure.position) ? "Explorez les alentours pour rencontrer des créatures." : adventure.position === "rosee" ? "Cliquez sur Mira pour parler de sa quête, ou sur la forge pour consulter son accès." : "Choisissez un point sur la carte pour poursuivre votre aventure.";
  if (!hasBattle && !adventure.moving) {
    for (const route of adventure.world.routes.filter(route => route.destination)) {
      const destination = adventure.world.places.flatMap(place => [place, ...place.points]).find(point => point.id === route.destination);
      action("tutorial-actions", `Rejoindre ${destination?.name || route.name}`, "travel", {destination: route.destination});
    }
    if (!adventure.moving && !adventure.world.routes.some(route => route.id === adventure.position)) action("tutorial-actions", "Explorer à pied", "enter_zone");
    if (!adventure.field_mode && ["clearing", "clearing_fight", "lisiere", "hunt", "training"].includes(adventure.position)) action("tutorial-actions", "Explorer ce lieu", "explore");
  }
  if (!hasBattle) { if (!(adventure.coaches?.enabled && adventure.moving) && currentView !== "bestiary" && sectionChanged("world", [adventure.world, me, currentView, mapPlace, mapPoint, mapMarker, adventure.position, adventure.moving, adventure.travel_remaining_real_seconds, busy])) renderWorld(adventure, me); renderAchievements(adventure.achievements); }
  $("npc-title").textContent = nearbyNpc ? `${nearbyNpc.interaction==="inspect"?"Examiner":"Parler à"} ${nearbyNpc.name}` : "Dialogue";
  $("npc-dialogue").textContent = nearbyNpc ? `${nearbyNpc.name} : ${adventure.narrative?.greetings?.[nearbyNpc.id] || nearbyNpc.dialogue || nearbyNpc.description || "Bonjour, voyageur."}` : "Approchez-vous d'un PNJ pour lui parler.";
  if (canTalk && nearbyNpc) action("npc-actions", nearbyNpc.interaction==="inspect"?"Examiner":nearbyNpc.id === "forge" ? "Parler à Garrik" : "Parler", "talk", {npc: nearbyNpc.id});
  if(adventure.merchant)button("npc-actions","Commercer",openMarket,Boolean(adventure.merchant.locked_reason));
  if(adventure.bank?.nearby.length)button("npc-actions","Consulter mes dépôts",openBank);
  if(adventure.guild_lore)button("npc-actions","Consulter les relevés de la guilde",openGuildLore);
  if(adventure.living_world?.administration)button("npc-actions","Consulter les registres",()=>openMunicipal("administration"));
  if(adventure.living_world?.warehouse)button("npc-actions","Consulter les réserves",()=>openMunicipal("warehouse"));
  if(adventure.living_world?.can_trade)button("npc-actions","Commercer avec la caravane",openCaravan);
  if (activeQuest) button("quest-actions", `Localiser : ${activeQuest.name}`, () => { const target = hudQuestTarget(adventure); mapMarker = {zone: target.zone, point: target.point}; mapPlace = target.zone; showView("map", {toggle:false}); message("La destination de la quête est repérée sur la carte."); });
  const materialName = item => adventure.material_names?.[item] || item;
  $("forge-keeper").textContent = nearbyNpc?.id === "forge" ? nearbyNpc.name : adventure.world?.places?.flatMap(place => place.points || []).find(point => point.id === "forge")?.name || "Forgeron";
  const forgeMaximum = me.forge?.[0]?.max_level ?? 10;
  $("forge-description").textContent = `Fabriquez ${me.forge?.length || 0} pièces indépendantes et améliorez-les jusqu’à +${forgeMaximum}. Les coûts figurent dans le catalogue.`;
  $("forge-status").textContent = `Fabriquez ou améliorez chaque pièce indépendamment jusqu’à +${forgeMaximum}.`;
  if (vest && adventure.step === "travel" && atForge && !adventure.moving) action("craft-actions", "Rejoindre Village de Brume", "travel", {destination: "brume"});
  $("forge-status").textContent = forgeUnlocked ? "Forge de Rosée débloquée. Fabriquez et améliorez chaque équipement indépendamment." : `Terminez « ${adventure.forge_unlock_quest?.name || "Protéger la lisière"} » auprès de Mira pour utiliser la forge de Rosée. Vous pouvez continuer à explorer librement.`;
  $("craft-materials").textContent = `Votre sac : ${Object.entries(me.inventory).map(([item, quantity]) => `${quantity} ${materialName(item)}`).join(", ") || "aucun matériau"}.`;
  if (sectionChanged("forge", [session.id, atForge, me.class_name, $("forge-class-filter")?.value, me.forge, me.equipment_sets, adventure.material_names, adventure.quest, forgeUnlocked, busy])) {
  if (sectionChanged("forge-catalogue", [session.id, me.id, me.class_name, $("forge-class-filter")?.value, me.forge, me.equipment_sets, me.inventory, adventure.material_names, adventure.step, forgeUnlocked, busy])) {
  $("forge-catalogue").replaceChildren();
  if (atForge) for (const recipe of me.forge) {
    if($("forge-class-filter")?.value!=="all"&&recipe.compatible===false)continue;
    const owned=recipe.owned||recipe.equipped;
    const card = document.createElement("article"); card.className = "codex-card"; card.dataset.recipe = recipe.recipe;
    if (adventure.step === "craft" && recipe.slot === "torso") { card.classList.add("quest-recipe"); const goal = document.createElement("p"); goal.textContent = "Objectif de Mira"; card.append(goal); }
    card.append(menuIcon(recipe.weapon_type||recipe.slot));
    const compatibility=itemClasses(recipe,me);if(compatibility)card.append(compatibility);
    const title = document.createElement("h4"); title.textContent = owned ? `${owned.name} +${owned.level}` : recipe.name; card.append(title);
    const info = document.createElement("p"); info.textContent = recipe.cost ? `Matériaux requis : ${Object.entries(recipe.cost).map(([k,v]) => `${v} ${materialName(k)} (sur soi : ${me.inventory[k]||0} ; banque : ${recipe.bank_materials?.[k]||0})`).join(", ")}. Seuls les matériaux sur soi seront utilisés.` : `Amélioration maximale +${recipe.max_level ?? forgeMaximum} atteinte.`; card.append(info);
    if(recipe.bank_equipment?.length&&!recipe.owned)card.append(menuNode("p","forge-bank-warning",`Vous possédez déjà cette pièce en banque : ${recipe.bank_equipment.map(id=>adventure.bank?.branches.find(branch=>branch.id===id)?.name||id).join(", ")}. Vous pouvez aller la chercher ou fabriquer un nouvel exemplaire.`));
    if (recipe.cost && !recipe.affordable) { const missing = document.createElement("p"); missing.textContent = `Il manque : ${Object.entries(recipe.cost).filter(([item, quantity]) => (me.inventory[item] || 0) < quantity).map(([item, quantity]) => `${quantity - (me.inventory[item] || 0)} ${materialName(item)}`).join(", ")}.`; card.append(missing); }
    const bonus = document.createElement("p"); bonus.textContent = `Bonus : ${equipmentBonuses(owned || recipe)}.`; card.append(bonus);
    const set=itemSetBonuses(recipe,me);if(set)card.append(set);
    const adjective = document.createElement("p"); adjective.textContent = `À +${recipe.max_level ?? forgeMaximum} : ${recipe.name} ${recipe.adjective}. Chaque pièce s'améliore indépendamment.`; card.append(adjective);
    if (recipe.cost) { const craft = document.createElement("button"); craft.dataset.action = owned ? "upgrade" : "craft"; craft.textContent = owned ? `Améliorer à +${owned.level + 1}` : "Fabriquer et équiper"; craft.disabled = busy || !forgeUnlocked || !recipe.affordable || recipe.compatible===false; craft.title=recipe.compatibility_reason||""; craft.addEventListener("click", () => tutorialCommand(owned ? "upgrade" : "craft", {recipe: recipe.recipe})); card.append(craft); }
    $("forge-catalogue").append(card);
  }
  }
  }
  $("mob-name").textContent = hasBattle ? `${(adventure.mobs || []).length} créature(s) visible(s)` : "";
  $("mob-hp").textContent = hasBattle ? (adventure.mobs || [adventure.mob]).map(m => `${m.name} : ${m.stats.hp.current}/${m.stats.hp.max} PV`).join(" · ") : "";
  const enemies = hasBattle ? (adventure.mobs ?? (adventure.mob ? [{...adventure.mob, combat_id: "mob"}] : [])).map(m => ({id: m.combat_id, name: m.name, position: m.position, hp: m.stats.hp.current, max_hp: m.stats.hp.max, enemy: true})) : [];
  const mob = enemies[0] || null;
  const canAttack = target => Boolean(target.enemy && target.hp > 0 && me.hp > 0 && !me.stunned && !me.casting && me.cooldown_real_seconds <= 0 && me.can_attack && battleAllowed(adventure, me.id, target.id, me.attack_range));
  if (focusedMob && (enemies.some(target => target.id === focusedMob && target.hp <= 0) || focusedEnemy === focusedMob && !enemies.some(target => target.id === focusedEnemy && target.hp > 0))) {focusedMob = ""; focusedEnemy = ""; combatTarget = "";}
  const offensive = target => canAttack(target) || me.skills.some(skill => ["DAMAGE", "DEBUFF"].includes(skill.type) && skillAllowed(me, skill, target, mob));
  const distanceToMe = target => {const position = adventure.battle?.players[me.id]?.position; return position && target.position ? Math.hypot(position[0]-target.position[0], position[1]-target.position[1]) : Infinity;};
  const sortedEnemies = enemies.filter(target => target.hp > 0).sort((a,b) => Number(offensive(b))-Number(offensive(a)) || (offensive(a) ? a.hp-b.hp : distanceToMe(a)-distanceToMe(b)) || a.id.localeCompare(b.id));
  if (fighting && !focusedMob) {
    const supports = target => !controlledUnits(adventure, me.id).length && me.skills.some(skill => ["HEAL", "BUFF"].includes(skill.type) && skillAllowed(me, skill, target, mob));
    const current = [...enemies, ...adventure.players].find(target => target.id === combatTarget);
    const ready = !me.casting && !me.stunned && me.cooldown_real_seconds <= 0;
    if (!current || current.hp <= 0 || ready && (current.enemy ? !offensive(current) : !supports(current))) {
      const ally = adventure.players.filter(target => target.hp > 0 && supports(target)).sort((a, b) => a.hp / a.max_hp - b.hp / b.max_hp || a.id.localeCompare(b.id))[0];
      const enemy = sortedEnemies[0];
      combatTarget = ally?.id || enemy?.id || "";
    }
  }
  const possibleTargets = fighting ? [...enemies, ...adventure.players].filter(target => (!focusedMob || target.id === focusedMob) && (target.enemy || me.skills.some(skill => skillAllowed(me, skill, target, mob)))) : [];
  const targetOptions = possibleTargets.map(target => [target.id, `${target.name}${target.id === me.id ? " · vous" : ""}`]);
  if (!combatTarget && possibleTargets.length) targetOptions.unshift(["", "Sélectionnez une entité sur la carte"]);
  syncSelectOptions($("combat-target"), targetOptions, combatTarget);
  $("target-controls").hidden = true;
  const selected = [...enemies, ...adventure.players].find(target => target.id === combatTarget);
  $("combat-status").textContent = !hasBattle ? "" : me.hp <= 0 ? "Vous êtes à terre. Vous ne pouvez plus attaquer." : !fighting ? "Aucun ennemi ne vous poursuit actuellement. Vous pouvez observer le combat et vous déplacer sur le champ de bataille." : !adventure.battle.hostiles_alive ? "" : me.casting ? `${me.casting.name} · incantation : ${me.casting.remaining_seconds.toFixed(1)} s · immobile${me.casting.concentration ? " · dégâts = interruption" : ""}` : me.cooldown_real_seconds > 0 ? `Prochaine action dans ${me.cooldown_real_seconds.toFixed(1)} s.` : me.stunned ? "Vous êtes étourdi : aucune action n'est disponible." : selected ? selected.name : "";
  if (hasBattle) renderCombatFeedback(adventure);
  if (fighting) {
    const playerUnit = adventure.battle.players[me.id];
    if (playerUnit.hidden && playerUnit.route.length) $("combat-status").textContent = "Déplacement discret : vitesse réduite, dissimulation maintenue tant que vous restez couvert.";
  }
  if (hasBattle && !preserveBattle && !(currentView === "bestiary" && document.body.classList.contains("hud-menu-open"))) renderBattle(adventure, me);
  if (hasBattle && !fighting) $("combat-action-title").textContent = "Situation du combat";
  if (hasBattle) {
    renderUnitControls(adventure, me, fighting ? action : (container, label, name, params = {}, disabled = false) => action(container, label, name, params, true));
    renderSelection(adventure, me);
  }
  if (fighting) {
    const controlled = controlledUnits(adventure, me.id);
    if (controlled.length) {
      const single = controlled.length === 1 ? controlled[0][1] : null;
      $("combat-action-title").textContent = single ? `Actions · ${unitName({...single,id:controlled[0][0]})}` : "Actions · groupe d’alliés";
      action("combat-actions", single ? "Attaque simple · invocation" : "Attaquer avec les alliés contrôlés", "unit_order", {units: controlled.map(([id]) => id), order: "attack", target: selected?.id, paths: {}}, !selected?.enemy || controlled.some(([,unit]) => unit.index === undefined) || me.casting || me.cooldown_real_seconds > 0 || me.stunned || me.hp <= 0 || controlled.some(([,unit]) => unit.casting));
      for (const skill of single?.skills || []) {
        const targetAllowed = selected?.enemy && Math.hypot(single.position[0] - selected.position[0], single.position[1] - selected.position[1]) <= skill.range && gridSight(adventure.battle.map, single.position, selected.position);
        action("skills", `${skill.name} · ${skill.cost} ${skill.energy} · ${skill.cast_seconds} s`, "unit_skill", {units: [controlled[0][0]], skill_name: skill.name, target: selected?.id}, !targetAllowed || !skill.available || Boolean(single.casting) || me.casting || me.cooldown_real_seconds > 0 || me.stunned || me.hp <= 0);
      }
      if (single?.casting) $("combat-status").textContent = `${single.name} · ${single.casting.skill_name} · incantation en cours`;
    } else $("combat-action-title").textContent = `Actions · ${me.name}`;
  }
  if (fighting && !controlledUnits(adventure, me.id).length) {
    const attackTarget = focusedMob ? selected : sortedEnemies.find(canAttack) || sortedEnemies[0];
    action("combat-actions", "Attaque simple", "strike", {target: attackTarget?.id}, !attackTarget || !canAttack(attackTarget));
    for (const skill of me.skills.filter(s => s.type === "INVOCATION")) {
      const element = action("self-skills", `Invoquer · ${skill.name} · ${skill.cost} ${skill.energy} · ${skill.cast_seconds} s`, "skill", {skill_name: skill.name, target: me.id}, !skillAllowed(me, skill, me, mob));
      element.title = me.casting ? "Incantation en cours." : me.invocations.length >= me.invocation_limit ? "Limite d’invocations atteinte." : "Invoquer sur soi, sans changer la cible sélectionnée.";
    }
    for (const skill of me.skills.filter(s => s.type !== "INVOCATION")) {
      const skillTarget = focusedMob ? selected : [...(skill.type === "RESURRECT" ? adventure.players.filter(target => target.hp <= 0) : ["HEAL", "BUFF"].includes(skill.type) ? adventure.players.filter(target => target.hp > 0).sort((a,b) => a.hp/a.max_hp-b.hp/b.max_hp) : sortedEnemies)].find(target => skillAllowed(me, skill, target, mob));
      const element = action("skills", `${skill.name} · ${skill.cost} ${skill.energy} · ${skill.cast_seconds} s${skill.concentration ? " · concentration" : ""}`, "skill", {skill_name: skill.name, target: skillTarget?.id}, !skillTarget || !skillAllowed(me, skill, skillTarget, mob));
      element.className = "secondary";
      element.title = skill.description;
    }
  }
  const regionOpen = Boolean(session?.tutorial) && document.body.classList.contains("hud-menu-open") && currentView === "map";
  const regionJustOpened = regionOpen && $("region-view").hidden;
  $("region-view").hidden = !regionOpen;
  $("region-view").querySelector("h3").textContent = "Atlas du monde";
  const detailsParent = regionOpen ? $("region-view") : $("map-view");
  if ($("map-details").parentElement !== detailsParent) detailsParent.append($("map-details"));
  if (document.body.classList.contains("hud-menu-open") && ["map", "equipment", "inventory", "achievements"].includes(currentView) && sectionChanged("hud-consultation", [session.id, currentView, adventure.world, me.gear, me.stored_gear, me.equipment_locked_reason, me.equipment_sets, me.forge, me.inventory, me.bag, me.gold, adventure.bank, adventure.achievements, socialState?.team, mapPlace, mapPoint, mapMarker, busy])) {
    renderWorld(adventure, me, $("region-map"));
    renderAchievements(adventure.achievements);
    if (regionJustOpened) $("map-details").open = false;
  }
  const controlledHud = fighting && controlledUnits(adventure, me.id).length > 0;
  $("combat-view").classList.toggle("controlled-hud", controlledHud);
  $("skill-hud").hidden = !fighting || controlledHud;
  $("combat-actions").hidden = !controlledHud;
  $("skills").hidden = !controlledHud;
  if (fighting && !controlledHud) renderSkillHud(adventure, me, mob, canAttack, selected);
  if (currentView === "options") renderFavoriteSkillOptions(me, () => {
    if (session?.tutorial) renderGame(session.tutorial);
  });
  renderHudNavigation(adventure);
  renderMarket(adventure,me);
  renderBank(adventure,me);
  renderGuildLore(adventure,me);
  renderNarrative(adventure);
  if (!fighting) $("unit-controls").hidden = true;
  for (const [id, retained] of stableActions) for (const child of [...$(id).children]) if (!retained.has(child)) child.remove();
  $("combat-auto-target").setAttribute("aria-pressed", String(!focusedMob));
  touchControls?.sync();
  globalThis.RPGJournal?.sync({id:session.id,view:currentView,open:document.body.classList.contains("hud-menu-open")&&$("characters").hidden,adventure,actor:me});
}
