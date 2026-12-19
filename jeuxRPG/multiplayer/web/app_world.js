"use strict";
const equipmentMenuState = {recipe:""};
let questJournalStatus="all";
const bestiarySelection={session:"",id:""};
let bestiaryDisplay="2d";try{bestiaryDisplay=localStorage.getItem("rpg-bestiary-display")==="3d"?"3d":"2d";}catch(_error){}
function moneyText(amount){const value=Math.max(0,Math.trunc(Number(amount)||0)),parts=[[Math.floor(value/2000),"or"],[Math.floor(value%2000/20),"argent"],[value%20,"bronze"]];return parts.filter(([n])=>n).map(([n,label])=>`${n} ${label}`).join(" · ")||"0 bronze";}
function mapKnowledgeText(place){return place.knowledge==="reported"?"connue, non explorée":place.visited?"explorée":"non découverte";}
function questRewardText(quest){return `${quest.reward_xp} XP${quest.reward_bronze?" · "+moneyText(quest.reward_bronze):""}`;}
function lootValueText(adventure,item){const me=adventure.players?.find(player=>player.id===session.me),price=me?.market?.find(price=>price.id===item);return price?` · revente ${moneyText(price.sell)} l’unité`:"";}
function menuNode(tag, className, text) {
  const node=document.createElement(tag);if(className)node.className=className;if(text!==undefined)node.textContent=text;return node;
}
function menuIcon(kind) {
  const paths={
    weapon:'m5 20 14-14 1-4-4 1L2 17m2-3 6 6',
    sword:'m5 20 14-14 1-4-4 1L2 17m2-3 6 6',
    bow:'M5 3q24 9 0 18L9 12zm4 9h13m-4-4 4 4-4 4',
    staff:'M6 22 16 7m-2-5 6 2-1 6-6-1-2-5z',
    head:'M7 19v-8a5 5 0 0 1 10 0v8M5 19h14M8 13h8M12 5V3',
    torso:'m8 4-5 4 3 5 2-1v9h8v-9l2 1 3-5-5-4-4 3z',
    hands:'M6 20 3 13l2-2 3 3V5a1 1 0 0 1 2 0v6-7a1 1 0 0 1 2 0v7-6a1 1 0 0 1 2 0v6-4a1 1 0 0 1 2 0v9l-3 4z',
    legs:'M7 3h10l2 18h-6l-1-10-1 10H5zM7 6h10',
    feet:'M7 3h8v10l5 3v5H4v-5l3-3zM4 18h16M10 7h5M10 10h5',
    waist:'M3 8h18v8H3zM9 7h6v10H9zM12 10v4',
    quest:'M6 3h12v18H6zM9 7h6M9 11h6M9 15h3',
    hunt:'m4 20 16-16M5 5c9-2 16 5 14 14M4 4l16 16M4 16v4h4',
    crafting:'m14 3 7 7-4 4-7-7zM12 10 3 19l2 2 9-9',
    beast:'m4 8 1-5 5 3h4l5-3 1 5v8l-5 5H9l-5-5zM8 11h1M15 11h1m-6 5h4',
    star:'m12 3 3 6 6 1-4 5 1 6-6-3-6 3 1-6-4-5 6-1z',
    check:'m5 12 4 4L19 6',
    lock:'M7 10V7a5 5 0 0 1 10 0v3M5 10h14v11H5zM12 14v3',
    coin:'M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0M12 6v12M15 8h-5v4h4v4H9',
    map:'m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15M15 6v15',
    settings:'M4 7h16M4 17h16M8 4v6M16 14v6',
    social:'M15 7a3 3 0 1 1-6 0 3 3 0 0 1 6 0M5 21v-3a7 7 0 0 1 14 0v3M18 5a3 3 0 0 1 1 6M22 21v-3a7 7 0 0 0-3-5',
  };
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  for(const [key,value]of Object.entries({viewBox:"0 0 24 24",fill:"none",stroke:"currentColor","stroke-width":"1.5","stroke-linecap":"round","stroke-linejoin":"round","aria-hidden":"true",class:"atlas-icon"}))svg.setAttribute(key,value);
  const path=document.createElementNS(svg.namespaceURI,"path");path.setAttribute("d",paths[kind]||paths.quest);svg.append(path);return svg;
}
function menuBadge(text, className="") {return menuNode("span",`atlas-badge ${className}`,text);}
function initAtlasMenus() {
  const menus={
    "region-view":["Les terres connues","Carte des régions","Choisissez une destination et préparez votre trajet."],
    "social-view":["Les liens de l’aventure","Compagnons & guildes","Retrouvez vos amis et formez votre équipe."],
    "options-view":["Votre aventure, vos choix","Options","Gérez vos personnages et votre connexion."],
    "stats-view":["Le carnet du héros","Personnage","Caractéristiques, progression et compétences acquises."],
    "inventory-view":["Dans votre sac","Inventaire","Votre matériel et vos ressources, réunis au même endroit."],
    "achievements-view":["Les traces de votre passage","Succès & titres","Les éliminations du groupe comptent une fois. Les objectifs généraux cumulent toutes les créatures ; les objectifs nommant une espèce ne comptent que cette espèce."],
    "characters":["Autour du feu","Mes personnages","Choisissez le héros de votre prochaine aventure."],
    "registration":["Bienvenue sur les terres de Rosée","Votre compte","Commencez une aventure ou retrouvez vos compagnons."],
    "chat-panel":["Le feu de camp","Discussion","Échangez avec le monde ou votre groupe."],
  };
  for(const [id,[eyebrow,title,description]]of Object.entries(menus)){
    const root=$(id);if(!root||root.querySelector(":scope > .atlas-heading"))continue;
    root.classList.add("atlas-menu");
    const heading=root.querySelector(":scope > h3, :scope > h2");if(!heading)continue;
    const header=menuNode("header","atlas-heading"),copy=menuNode("div");
    heading.textContent=title;copy.append(menuNode("p","atlas-eyebrow",eyebrow),heading,menuNode("p","",description));header.append(copy);root.prepend(header);
  }
  if(!$("forge-class-filter")){
    const filter=menuNode("label","quest-filter","Recettes "),select=menuNode("select");select.id="forge-class-filter";
    for(const [value,label] of [["compatible","Votre classe"],["all","Toutes les classes"]]){const option=menuNode("option","",label);option.value=value;select.append(option);}
    select.onchange=()=>{if(session?.tutorial)renderGame(session.tutorial);};filter.append(select);$("forge-catalogue")?.before(filter);
  }
  $("craft-view")?.classList.add("atlas-menu");
  for(const id of ["lobby","npc-view"])$(id)?.classList.add("atlas-menu");
  $("bestiary-sort-label").firstChild.textContent="Trier les créatures";
  $("bestiary-sort").options[0].textContent="Noms A → Z";$("bestiary-sort").options[1].textContent="Noms Z → A";
  $("bestiary-filters").prepend($("bestiary-search").closest("label"));
}
function pieceSetId(piece, me) {return piece.set_id||(me.forge||[]).find(recipe=>recipe.recipe===piece.recipe)?.set_id;}
function itemSetBonuses(piece, me) {
  const id=pieceSetId(piece,me),set=(me.equipment_sets||[]).find(set=>set.id===id);
  if(!set)return null;
  const panel=menuNode("section","item-set-bonuses");panel.dataset.setId=id;panel.setAttribute("aria-label",`Bonus de ${set.name}`);
  const header=menuNode("div","item-set-heading");header.append(menuIcon("star"),menuNode("strong","set-membership",set.name),menuBadge(`${set.pieces} équipées`));panel.append(header);
  const projected=(me.gear||[]).filter(item=>item.slot!==piece.slot&&pieceSetId(item,me)===id).length+1;
  for(const tier of set.tiers){
    const row=menuNode("p",`item-set-tier ${tier.active?"active":""}`);row.dataset.pieces=tier.pieces;
    row.append(menuNode("span","",`${tier.pieces} pièces · ${tier.active?"Actif":"Inactif"}`),menuNode("strong","",equipmentBonuses(tier.bonuses)||"Aucun bonus"));
    if(!tier.active&&projected>=tier.pieces)row.append(menuNode("small","stat-positive","S’activera avec cette pièce"));panel.append(row);
  }
  return panel;
}
function equipmentSlotNames(me) {
  const armor={head:"T\u00eate",torso:"Torse",hands:"Mains",legs:"Jambes",feet:"Pieds",waist:"Ceinture"};
  return [...(me.forge||[]),...(me.gear||[]),...(me.stored_gear||[])].some(item=>item.slot==="weapon")?{weapon:"Arme",...armor}:armor;
}
function itemCompatible(item,me){return !item.classes?.length||item.classes.includes(me.class_name);}
function itemClasses(item,me){
  if(!item.classes?.length)return null;
  const panel=menuNode("p","item-classes",`Classes : ${(item.class_names||item.classes).join(", ")}`);
  if(!itemCompatible(item,me))panel.append(menuBadge("Incompatible avec votre classe","badge-incompatible"));
  return panel;
}
function equipmentCard(item,me) {
  const names=equipmentSlotNames(me);
  const card=menuNode("article",`gear-card ${item.worn?"is-equipped":""}`);card.dataset.recipe=item.recipe;
  const header=menuNode("div","gear-card-heading"),icon=menuNode("span","item-icon");icon.append(menuIcon(item.weapon_type||item.slot));
  const heading=menuNode("div");heading.append(menuNode("span","atlas-eyebrow",names[item.slot]||item.slot),menuNode("h4","",item.name));
  header.append(icon,heading,menuBadge(`+${item.level}`,"upgrade-badge"));card.append(header,menuBadge(item.known?"Connu · non possédé":item.worn?"Équipé":"En réserve",item.worn?"badge-green":""));
  card.append(menuNode("p","gear-bonuses",equipmentBonuses(item)||"Aucun bonus"));
  const compatibility=itemClasses(item,me);if(compatibility)card.append(compatibility);
  const set=itemSetBonuses(item,me);if(set)card.append(set);
  const details=menuNode("details","gear-comparison"),summary=menuNode("summary","","Comparer les bonus de la pièce");details.append(summary);
  details.open=equipmentMenuState.recipe===item.recipe;
  const worn=(me.gear||[]).find(piece=>piece.slot===item.slot);
  details.append(menuNode("p","comparison-items",`${item.name} · face à ${worn?.name||"un emplacement vide"}`));
  const titles=menuNode("div","comparison-row comparison-header");for(const title of ["Attribut","Cette pièce","Portée","Écart"])titles.append(menuNode("span","",title));details.append(titles);
  for(const [key,label]of [["hp","Points de vie"],["force","Force"],["endurance","Endurance"],["intelligence","Intelligence"],["sagesse","Sagesse"]]){
    const delta=(item[key]||0)-(worn?.[key]||0),row=menuNode("div","comparison-row");
    row.append(menuNode("span","",label),menuNode("strong","",String(item[key]||0)),menuNode("strong","",String(worn?.[key]||0)),menuNode("span",delta>0?"stat-positive":delta<0?"stat-negative":"stat-neutral",item.worn?"Porté":`${delta>0?"+":""}${delta}`));details.append(row);
  }
  details.append(menuNode("p","muted","Comparaison des pièces seules ; les paliers de panoplie sont détaillés ci-dessus."));card.append(details);
  const reveal=()=>{details.open=true;},restore=()=>{details.open=equipmentMenuState.recipe===item.recipe;};card.addEventListener("pointerenter",reveal);card.addEventListener("focusin",reveal);card.addEventListener("pointerleave",restore);card.addEventListener("focusout",event=>{if(!card.contains(event.relatedTarget))restore();});
  const action=menuNode("button",`gear-action ${item.worn?"secondary":""}`,item.known?"Non possédé":item.worn?"Déséquiper":"Équiper");action.type="button";action.dataset.equipmentAction=item.worn?"unequip":"equip";action.disabled=item.known||busy||Boolean(me.equipment_locked_reason)||!item.worn&&!itemCompatible(item,me);action.title=me.equipment_locked_reason||(!item.worn&&!itemCompatible(item,me)?"Cette classe ne peut pas utiliser cette arme.":"");
  action.onclick=()=>{equipmentMenuState.recipe=item.recipe;tutorialCommand(item.worn?"unequip":"equip",{recipe:item.recipe});};card.append(action);return card;
}
function bankPurchaseButton(adventure,me,merchant,kind,item,quantity,price){
  const total=quantity*price;if(total<(adventure.bank?.large_purchase_bronze||200)||(adventure.bank?.funds||0)<total)return null;
  const permit=adventure.bank_permission,offer=kind==="bag_upgrade"?"bag_upgrade":`buy:${item}`,matches=permit&&permit.npc===merchant.id&&permit.item===offer&&permit.quantity===quantity&&permit.unit_price===price;
  const button=menuNode("button","bank-purchase",matches?`Je conclus cet achat · ${moneyText(total)}`:`Je vous autorise à prélever ${moneyText(total)} sur mon compte pour cet achat`);button.type="button";button.disabled=busy||Boolean(merchant.locked_reason);
  button.title=matches?"Le montant convenu sera prélevé une seule fois.":"Cet accord ne vaut que pour cette offre ; aucun fonds ne sera encore prélevé.";
  button.onclick=()=>{globalThis.RPGMotion?.set([0,0]);if(matches)tutorialCommand(kind,{npc:merchant.id,...(kind==="buy"?{item,quantity}:{}),unit_price:price,bank_permission:permit.token});else tutorialCommand("bank",{npc:merchant.id,operation:"authorize",item:offer,quantity,branch:"",unit_price:price});};return button;
}
function mountFullscreenOption() {
  const root = $("options-view");
  if (!root || $("options-fullscreen")) return;
  const button = menuNode("button", "", "Plein écran");
  button.id = "options-fullscreen";
  button.type = "button";
  const supported = document.fullscreenEnabled !== false &&
    typeof document.documentElement.requestFullscreen === "function" &&
    typeof document.exitFullscreen === "function";
  let pending = false;
  function sync() {
    const active = Boolean(document.fullscreenElement);
    button.textContent = active ? "Quitter le plein écran" : "Plein écran";
    button.setAttribute("aria-pressed", String(active));
    button.disabled = !supported || pending;
    button.title = supported ? "Modifier le mode d’affichage" : "Plein écran indisponible sur ce client.";
  }
  button.onclick = async () => {
    if (!supported || pending) return;
    pending = true;
    sync();
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
    } catch (error) {
      message("Le plein écran n’a pas pu être modifié.", true);
    } finally {
      pending = false;
      sync();
    }
  };
  document.addEventListener("fullscreenchange", sync);
  root.append(button);
  sync();
}
function openMarket(){
  const adventure=session?.tutorial,me=adventure?.players.find(player=>player.id===session.me);
  if(!me||!adventure.merchant)return;
  globalThis.RPGMotion?.set([0,0]);globalThis.RPGJournal?.close();
  renderMarket(adventure,me);
  const dialog=$("trade-view");if(dialog&&!dialog.open)dialog.showModal();
}
function renderMarket(adventure,me){
  if($("gold-balance")){$("gold-balance").textContent=`Monnaie sur soi : ${moneyText(me.gold)}`;$("gold-balance").title=`Fonds en banque : ${moneyText(adventure.bank?.funds||0)}`;}
  const panel=$("market-panel");if(!panel)return;panel.hidden=!adventure.merchant;if(panel.hidden){if($("trade-view")?.open)$("trade-view").close();return;}
  if($("trade-close"))$("trade-close").onclick=()=>$("trade-view").close();
  let wallet=$("market-wallet");if(!wallet){wallet=menuNode("p","atlas-wallet market-wallet");wallet.id="market-wallet";panel.insertBefore(wallet,$("market-details"));}wallet.textContent=`Disponible : ${moneyText(me.gold)}`;
  if(!$("market-tools")){
    const tools=menuNode("div","atlas-toolbar");tools.id="market-tools";
    for(const [id,text,type] of [["market-search","Rechercher une ressource","search"],["market-quantity","Quantité du lot","number"],["market-owned","Mes ressources uniquement","checkbox"]]){
      const label=menuNode("label","",text),input=document.createElement("input");input.id=id;input.type=type;
      if(type==="number"){input.value="1";input.min="1";input.step="1";input.inputMode="numeric";}
      label.append(input);tools.append(label);
    }
    const status=menuNode("p","muted");status.id="market-status";panel.insertBefore(tools,$("market-details"));panel.insertBefore(status,$("market-details"));
  }
  const redraw=()=>renderMarket(adventure,me);$("market-search").oninput=redraw;$("market-quantity").oninput=redraw;$("market-owned").onchange=redraw;
  const limit=me.market_max_quantity||999;$("market-quantity").max=String(limit);
  const quantity=Number($("market-quantity").value),valid=Number.isInteger(quantity)&&quantity>=1&&quantity<=limit;
  const query=$("market-search").value.trim().toLocaleLowerCase(),owned=$("market-owned").checked,merchant=adventure.merchant;
  if(!sectionChanged("market",[session.id,me.gold,me.inventory,me.bag,me.market,me.gear_market,adventure.bank?.funds,adventure.bank_permission,limit,merchant,query,owned,quantity,valid,busy]))return;
  $("market-title").textContent=`Commerce · ${merchant.name}`;
  $("market-status").textContent=merchant.locked_reason||(!valid?`Choisissez une quantité entière de 1 à ${limit}.`:"1 argent = 20 bronze · 1 or = 100 argent. Les totaux du lot sont indiqués avant échange.");
  const root=$("market-details");root.replaceChildren();
  if(me.bag?.upgrade_price!=null){
    const row=menuNode("article","codex-card market-card");row.append(menuNode("strong","","Un sac plus grand"),menuNode("p","",`${me.bag.capacity} emplacements actuellement · ${moneyText(me.bag.upgrade_price)}`));
    const button=menuNode("button","","Remplacer le sac");button.id="bag-upgrade";button.type="button";button.disabled=busy||Boolean(merchant.locked_reason)||me.gold<me.bag.upgrade_price;button.onclick=()=>tutorialCommand("bag_upgrade",{npc:merchant.id,unit_price:me.bag.upgrade_price});row.append(button);const bankButton=bankPurchaseButton(adventure,me,merchant,"bag_upgrade","",1,me.bag.upgrade_price);if(bankButton)row.append(bankButton);root.append(row);
  }
  const prices=(me.market||[]).filter(price=>(!owned||(me.inventory[price.id]||0)>0)&&`${price.name} ${price.id}`.toLocaleLowerCase().includes(query)).sort((a,b)=>a.name.localeCompare(b.name));
  for(const price of prices){
    const row=menuNode("article","codex-card market-card");row.dataset.marketItem=price.id;
    row.append(menuNode("strong","",price.name),menuNode("p","muted",`Unité : achat ${moneyText(price.buy)} · revente ${moneyText(price.sell)} · possédés : ${me.inventory[price.id]||0}`));
    const availability=merchant.availability,stock=availability?.stock?.[price.id]||0,capacity=availability?.sell_capacity?.[price.id];
    if(availability)row.append(menuNode("p","muted",`Stock marchand : ${stock} · Rachat possible : ${capacity??"sans limite"}`));
    row.append(menuNode("p","market-total",valid?`Lot ×${quantity} : achat ${moneyText(price.buy*quantity)} · revente ${moneyText(price.sell*quantity)}`:"Quantité invalide"));
    const actions=menuNode("div","actions");
    for(const [operation,label] of [["buy","Acheter"],["sell","Vendre"]]){
      const button=menuNode("button","",`${label}${valid?` ×${quantity}`:""}`);button.type="button";button.dataset.marketAction=operation;
      button.disabled=busy||!valid||Boolean(merchant.locked_reason)||(operation==="buy"?(me.gold||0)<price.buy*quantity||Boolean(availability&&stock<quantity):(me.inventory[price.id]||0)<quantity||Boolean(availability&&capacity!=null&&capacity<quantity));
      button.onclick=()=>{globalThis.RPGMotion?.set([0,0]);tutorialCommand(operation,{npc:merchant.id,item:price.id,quantity,unit_price:price[operation]});};actions.append(button);
    }
    if(valid&&(!availability||stock>=quantity)){const bankButton=bankPurchaseButton(adventure,me,merchant,"buy",price.id,quantity,price.buy);if(bankButton)actions.append(bankButton);}row.append(actions);root.append(row);
  }
  if(!prices.length)root.append(menuNode("p","muted","Aucune ressource ne correspond à ces filtres."));
  for(const offer of (merchant.availability?.equipment||[]).filter(piece=>piece.name.toLocaleLowerCase().includes(query))){
    const row=menuNode("article","codex-card market-card");row.dataset.usedEquipment=offer.id;
    row.append(menuNode("strong","",`${offer.name} +${offer.level}`),menuNode("p","",`Occasion · ${moneyText(offer.price)} · Stock : ${offer.quantity}`));
    const button=menuNode("button","","Acheter l’équipement");button.type="button";button.disabled=busy||Boolean(merchant.locked_reason)||me.gold<offer.price||[...(me.gear||[]),...(me.stored_gear||[])].some(piece=>piece.recipe===offer.recipe);
    button.onclick=()=>{globalThis.RPGMotion?.set([0,0]);tutorialCommand("buy",{npc:merchant.id,item:offer.id,quantity:1,unit_price:offer.price});};row.append(button);root.append(row);
  }
  for(const piece of (me.gear_market||[]).filter(piece=>piece.name.toLocaleLowerCase().includes(query))){
    const row=menuNode("article","codex-card market-card");row.dataset.gearSale=piece.recipe;row.append(menuNode("strong","",`${piece.name} +${piece.level}`),menuNode("p","",`Revente : ${moneyText(piece.sell)}${me.gear?.some(worn=>worn.recipe===piece.recipe)?" · pièce équipée":" · pièce en réserve"}`));
    const button=menuNode("button","","Vendre l’équipement");button.type="button";button.disabled=busy||Boolean(merchant.locked_reason)||Boolean(merchant.availability&&!merchant.availability.equipment_buyback?.[piece.recipe]);button.onclick=()=>{globalThis.RPGMotion?.set([0,0]);tutorialCommand("sell",{npc:merchant.id,item:piece.recipe,quantity:1,unit_price:piece.sell});};row.append(button);root.append(row);
  }
}

function renderInventory(adventure,me) {
  const query=$("inventory-search").value.trim().toLocaleLowerCase(),kind=$("inventory-kind").value;
  if(!sectionChanged("inventory-menu",[session.id,me.class_name,me.gear,me.stored_gear,me.equipment_sets,me.forge,me.inventory,me.bag,adventure.material_names,query,kind,busy,me.equipment_locked_reason]))return;
  let status=$("bag-status");if(!status){status=menuNode("p","bag-status");status.id="bag-status";$("gold-balance").after(status);}
  const kg=grams=>(grams/1000).toLocaleString("fr-FR",{maximumFractionDigits:2});
  status.textContent=me.bag?`Sac : ${me.bag.used_slots} / ${me.bag.capacity} emplacements · Charge : ${kg(me.bag.weight_grams)} kg · Ralentissement à ${kg(me.bag.soft_load_grams)} kg · Arrêt à ${kg(me.bag.stop_load_grams)} kg${me.bag.speed_factor===0?" · Trop chargé pour avancer":me.bag.speed_factor<1?` · Vitesse réduite de ${Math.round((1-me.bag.speed_factor)*100)} %`:""}`:"";
  status.hidden=!me.bag;
  const gear=[...(me.gear||[]).map(item=>({...item,worn:true})),...(me.stored_gear||[]).map(item=>({...item,worn:false}))];
  $("inventory-gear").replaceChildren();$("inventory-details").replaceChildren();
  const matches=item=>item.toLocaleLowerCase().includes(query);
  const pieces=kind&&kind!=="gear"?[]:gear.filter(item=>matches(item.name));
  for(const piece of pieces)$("inventory-gear").append(equipmentCard(piece,me));
  const stacks=me.bag?.stacks||Object.entries(me.inventory||{}).map(([id,quantity])=>({id,quantity,name:adventure.material_names?.[id]||id,category:"material"}));
  const materials=kind==="gear"?[]:stacks.filter(item=>item.quantity>0&&matches(item.name)&&(!kind||(kind==="resources"?["material","loot"].includes(item.category):item.category===kind)));
  const categories={consumable:"Consommable",loot:"Ressource",material:"Ressource"};
  for(const item of materials){const card=menuNode("article","material-card"),icon=menuNode("span","item-icon");icon.append(menuIcon(item.category==="quest"?"quest":"crafting"));card.dataset.material=item.id;card.dataset.quantity=item.quantity;card.append(icon,menuNode("strong","",item.name),menuBadge(`× ${item.quantity}`),menuNode("p","muted",item.category==="quest"?"Objet de quête · sans emplacement":`${item.stack_limit?`Pile de ${item.stack_limit} au maximum · `:""}${categories[item.category]||"Ressource"}`));$("inventory-details").append(card);}
  $("inventory-empty").hidden=Boolean(pieces.length+materials.length);
  $("inventory-equipment-title").hidden=!pieces.length;$("inventory-materials-title").hidden=!materials.length;
  globalThis.RPGJournal?.refresh();
}
function renderEquipment(adventure, me) {
  const gear=me.gear||[],bag=me.stored_gear||[],slot=$("equipment-slot").value,query=$("equipment-search").value.trim().toLocaleLowerCase();
  if(!sectionChanged("equipment-menu",[session.id,me.class_name,gear,bag,me.equipment_sets,me.forge,slot,query,busy,me.equipment_locked_reason,equipmentMenuState.recipe]))return;
  const names=equipmentSlotNames(me);
  $("equipment-count").textContent=`${gear.length} / ${Object.keys(names).length} équipés`;
  $("equipment-status").textContent=me.equipment_locked_reason||"Les pièces retirées restent dans votre réserve. Sélectionnez une pièce pour comparer ses bonus.";
  const root=$("equipment-details"),layout=menuNode("div","loadout-layout"),loadout=menuNode("section","loadout-panel"),reserve=menuNode("section","reserve-panel");
  loadout.append(menuNode("h4","atlas-section-title","Sur votre personnage"));
  const slots=menuNode("div","equipment-slots");
  for(const [key,name] of Object.entries(names)){
    const piece=gear.find(item=>item.slot===key),button=menuNode("button",`equipment-slot ${piece?"filled":"empty"}`);
    button.type="button";button.dataset.slot=key;button.setAttribute("aria-label",`${name} : ${piece?piece.name:"emplacement vide"}`);
    button.append(menuIcon(key),menuNode("span","slot-label",name),menuNode("strong","",piece?piece.name:"Emplacement libre"));
    if(piece)button.append(menuBadge(`+${piece.level}`));
    button.onclick=()=>{$("equipment-slot").value=key;equipmentMenuState.recipe=piece?.recipe||"";renderEquipment(adventure,me);};
    slots.append(button);
  }
  loadout.append(slots);
  const summary=menuNode("div","loadout-summary");summary.append(menuNode("span","atlas-eyebrow","Bonus des pièces portées"));
  const total=Object.fromEntries(["hp","endurance","force","intelligence","sagesse"].map(stat=>[stat,gear.reduce((sum,piece)=>sum+(piece[stat]||0),0)]));
  summary.append(menuNode("p","",equipmentBonuses(total)||"Équipez vos premières pièces à la forge."));loadout.append(summary);
  const heading=menuNode("div","reserve-heading");heading.append(menuNode("h4","atlas-section-title","Pièces & réserve"),menuBadge(`${bag.length} en réserve`));reserve.append(heading);
  const list=menuNode("div","gear-grid");
  const known=(me.forge||[]).filter(item=>!item.owned&&!gear.some(piece=>piece.recipe===item.recipe)&&!bag.some(piece=>piece.recipe===item.recipe)).map(item=>({...item,known:true,level:0}));
  const items=[...gear.map(item=>({...item,worn:true})),...bag.map(item=>({...item,worn:false})),...known].filter(item=>(!slot||item.slot===slot)&&item.name.toLocaleLowerCase().includes(query));
  for(const item of items)list.append(equipmentCard(item,me));
  if(!items.length){const empty=menuNode("div","atlas-empty");empty.append(menuIcon("torso"),menuNode("h4","",gear.length+bag.length?"Aucune pièce correspondante":"Votre aventure commence ici"),menuNode("p","",gear.length+bag.length?"Essayez un autre emplacement ou un autre nom.":"Fabriquez votre premier équipement à la forge. Il apparaîtra ici."));list.append(empty);}
  reserve.append(list);layout.append(loadout,reserve);root.replaceChildren(layout);
  globalThis.RPGJournal?.refresh();
}
function openGuildLore(){
  const adventure=session?.tutorial,me=adventure?.players.find(player=>player.id===session.me);if(!me||!adventure.guild_lore)return;
  globalThis.RPGMotion?.set([0,0]);globalThis.RPGJournal?.close();renderGuildLore(adventure,me);const dialog=$("guild-lore-view");if(dialog&&!dialog.open)dialog.showModal();
}
function renderGuildLore(adventure,me){
  let dialog=$("guild-lore-view");const guild=adventure.guild_lore;
  if(!guild){if(dialog?.open)dialog.close();return;}
  if(!dialog){dialog=menuNode("dialog","local-service-dialog");dialog.id="guild-lore-view";dialog.setAttribute("aria-labelledby","guild-lore-title");const header=menuNode("header","trade-heading"),title=menuNode("h2"),close=menuNode("button","","Fermer");title.id="guild-lore-title";close.type="button";close.onclick=()=>dialog.close();header.append(title,close);const label=menuNode("label","","Rechercher une créature "),input=menuNode("input");input.id="guild-lore-search";input.type="search";label.append(input);const details=menuNode("div");details.id="guild-lore-details";dialog.append(header,label,details);document.body.append(dialog);}
  $("guild-lore-search").oninput=()=>renderGuildLore(adventure,me);const query=$("guild-lore-search").value.trim().toLocaleLowerCase();
  if(!sectionChanged("guild-lore",[session.id,guild,me.gold,query,busy]))return;
  $("guild-lore-title").textContent=guild.name;const root=$("guild-lore-details");root.replaceChildren();root.append(menuNode("p","",`Monnaie sur soi : ${moneyText(me.gold)}`),menuNode("p","","Ces relevés complètent votre carnet ; ils ne remplacent pas votre expérience de chasse."));
  for(const offer of guild.offers.filter(offer=>offer.name.toLocaleLowerCase().includes(query)).sort((a,b)=>a.name.localeCompare(b.name))){
    const row=menuNode("article","bank-row");row.dataset.loreSpecies=offer.id;row.append(menuNode("strong","",offer.name));const button=menuNode("button","",offer.purchased?"Relevés déjà acquis":`Copier les relevés · ${moneyText(offer.price)}`);button.type="button";button.disabled=busy||offer.purchased||me.gold<offer.price;button.onclick=()=>tutorialCommand("lore",{npc:guild.npc,species:offer.id,unit_price:offer.price});row.append(button);root.append(row);
  }
}
function openBank(){
  const adventure=session?.tutorial,me=adventure?.players.find(player=>player.id===session.me);if(!me||!adventure.bank?.nearby.length)return;
  globalThis.RPGMotion?.set([0,0]);globalThis.RPGJournal?.close();renderBank(adventure,me);const dialog=$("bank-view");if(dialog&&!dialog.open)dialog.showModal();
}
function renderBank(adventure,me){
  let dialog=$("bank-view");const bank=adventure.bank;
  if(!bank?.nearby.length){if(dialog?.open)dialog.close();return;}
  if(!dialog){dialog=menuNode("dialog","local-service-dialog");dialog.id="bank-view";dialog.setAttribute("aria-labelledby","bank-title");const header=menuNode("header","trade-heading"),title=menuNode("h2","","Banque"),close=menuNode("button","","Fermer");title.id="bank-title";close.type="button";close.onclick=()=>dialog.close();header.append(title,close);const label=menuNode("label","","Quantité (en bronze pour la monnaie) "),input=menuNode("input");input.id="bank-quantity";input.type="number";input.min="1";input.step="1";input.value="1";label.append(input);const details=menuNode("div");details.id="bank-details";dialog.append(header,label,details);document.body.append(dialog);}
  $("bank-quantity").oninput=()=>renderBank(adventure,me);
  const quantity=Number($("bank-quantity").value),valid=Number.isInteger(quantity)&&quantity>0&&quantity<=1000000000,npc=bank.nearby[0];
  if(!sectionChanged("bank-menu",[session.id,bank,me.inventory,me.gear,me.stored_gear,me.gold,quantity,busy]))return;
  $("bank-title").textContent=bank.branches.find(branch=>branch.id===npc)?.name||"Banque";
  const root=$("bank-details");root.replaceChildren();root.append(menuNode("p","",`Sur soi : ${moneyText(me.gold)} · Fonds déposés : ${moneyText(bank.funds)}`));
  const act=(operation,item="",branch="",unit_price=0)=>tutorialCommand("bank",{npc,operation,item,quantity,branch,unit_price});
  const button=(text,handler,disabled)=>{const node=menuNode("button","",text);node.type="button";node.disabled=busy||!valid||disabled;node.onclick=handler;return node;};
  const coins=menuNode("div","actions");coins.append(button("Déposer la monnaie",()=>act("deposit_money"),me.gold<quantity),button("Retirer la monnaie",()=>act("withdraw_money"),bank.funds<quantity));root.append(coins,menuNode("h3","","Sur vous"));
  for(const [id,count]of Object.entries(me.inventory||{}).filter(([,count])=>count>0)){const row=menuNode("article","bank-row");row.append(menuNode("span","",`${adventure.material_names?.[id]||id} ×${count}`),button("Déposer",()=>act("deposit",id),count<quantity));root.append(row);}
  for(const piece of [...(me.gear||[]),...(me.stored_gear||[])]){const row=menuNode("article","bank-row");row.append(menuNode("span","",`${piece.name} +${piece.level}`),button("Déposer la pièce",()=>act("deposit",`gear:${piece.recipe}`),quantity!==1));root.append(row);}
  for(const branch of bank.branches){
    const local=branch.id===npc;root.append(menuNode("h3","",`${branch.name}${local?" · ici":""}`));
    const entries=[...Object.entries(branch.materials).filter(([,count])=>count>0).map(([id,count])=>({id,count,name:adventure.material_names?.[id]||id})),...Object.entries(branch.equipment).map(([id,piece])=>({id:`gear:${id}`,count:1,name:`${piece.name} +${piece.level}`}))];
    if(!entries.length)root.append(menuNode("p","muted","Aucun objet déposé."));
    for(const item of entries){const price=bank.transfer_base_bronze+(branch.transfer_unit_bronze||0)*quantity,row=menuNode("article","bank-row");row.dataset.bankItem=item.id;row.dataset.bankBranch=branch.id;
      row.append(menuNode("span","",`${item.name} ×${item.count}`),button(local?"Retirer dans le sac":`Faire venir · ${moneyText(price)}`,()=>act(local?"withdraw":"transport",item.id,branch.id,local?0:price),item.count<quantity||item.id.startsWith("gear:")&&quantity!==1||!local&&(branch.transfer_unit_bronze==null||me.gold<price)));root.append(row);
    }
  }
}
function openMunicipal(kind){
  const life=session?.tutorial?.living_world;if(!life?.[kind])return;
  globalThis.RPGMotion?.set([0,0]);globalThis.RPGJournal?.close();
  const dialog=$("municipal-view");if(!dialog)return;dialog.dataset.kind=kind;
  renderLivingWorld(session.tutorial);if(!dialog.open)dialog.showModal();
}
function openCaravan(){
  if(!session?.tutorial?.living_world?.can_trade)return;
  globalThis.RPGMotion?.set([0,0]);globalThis.RPGJournal?.close();
  const dialog=$("caravan-view");if(dialog&&!dialog.open)dialog.showModal();
}
function appendLocalNews(parent,reports){
  if(!reports?.length)return;
  const heading=document.createElement("h3");heading.textContent="Nouvelles reçues";parent.append(heading);
  const sources={world:"Monde",adventurer:"Aventurier",bard:"Barde",caravan:"Caravane"};
  const confidence={observed:"Observé",reported:"Rapporté",rumour:"Rumeur"};
  for(const report of reports){
    const line=document.createElement("p");
    const origin=report.carrier?("via "+(sources[report.carrier]||report.carrier)):(sources[report.source]||"Source inconnue");
    line.textContent=[report.message,origin,confidence[report.confidence]||""].filter(Boolean).join(" · ");
    parent.append(line);
  }
}
function renderLivingWorld(adventure){
  const life=adventure.living_world;
  if(!life){for(const id of ["municipal-view","caravan-view"]){const dialog=$(id);if(dialog?.open)dialog.close();}return;}
  function serviceDialog(id,title){
    let dialog=$(id);if(dialog)return dialog;
    dialog=document.createElement("dialog");dialog.id=id;dialog.className="local-service-dialog";
    const heading=document.createElement("header"),name=document.createElement("h2"),close=document.createElement("button"),body=document.createElement("div");
    heading.className="trade-heading";name.id=id+"-title";name.textContent=title;close.type="button";close.textContent="Fermer";close.onclick=()=>dialog.close();heading.append(name,close);body.className="local-service-content";
    dialog.setAttribute("aria-labelledby",name.id);dialog.append(heading,body);document.body.append(dialog);return dialog;
  }
  const municipal=serviceDialog("municipal-view","Registres de la localité"),kind=municipal.dataset.kind,record=life[kind];
  const body=municipal.querySelector(".local-service-content");
  if(!record){if(municipal.open)municipal.close();body.replaceChildren();}
  else if(sectionChanged("municipal-records",[kind,record,busy,life.catching_up,life.local_news])||!body.firstChild){
    body.replaceChildren();$("municipal-view-title").textContent=(kind==="administration"?"Mairie · ":"Entrepôt · ")+record.name;
    const text=document.createElement("p");
    const statuses={peaceful:"Paisible",warning:"Menace annoncée",siege:"Siège",rebuilding:"Reconstruction"};
    text.textContent=kind==="administration"?`${statuses[record.status]||record.status} · État des bâtiments : ${record.integrity}/100 · Gardes : ${record.guards}`:`Vivres : ${record.food} · Bois : ${record.wood} · Pierre : ${record.stone}`;
    body.append(text);
    if(kind==="administration")appendLocalNews(body,life.local_news);
    const actions=kind==="administration"?[["defend","Contribuer à la garde"],["rebuild","Contribuer aux réparations"]]:[["supply","Contribuer au ravitaillement"]];
    for(const [action,label] of actions){const button=document.createElement("button");button.type="button";button.textContent=`${label} · ${moneyText(10)}`;button.disabled=busy||life.catching_up||(action==="defend"&&!record.raid)||(action==="rebuild"&&(record.raid||record.integrity>=100));button.onclick=()=>tutorialCommand("world_help",{town:record.id,kind:action});body.append(button);}
  }
  const caravan=serviceDialog("caravan-view","Caravane"),market=caravan.querySelector(".local-service-content");
  const me=adventure.players?.find(player=>player.id===session.me);
  if(!life.can_trade){if(caravan.open)caravan.close();market.replaceChildren();}
  else if(sectionChanged("local-caravan-market",[life.merchant,me?.inventory,me?.gold,busy,life.catching_up,life.local_news])||!market.firstChild){
    market.replaceChildren();$("caravan-view-title").textContent=life.merchant.name;
    appendLocalNews(market,life.local_news);
    for(const offer of life.merchant.stock){const button=document.createElement("button");button.type="button";button.textContent=`${offer.name} · ${moneyText(offer.unit_price)} · Stock : ${offer.quantity}`;button.disabled=busy||life.catching_up||offer.quantity<1||(me&&me.gold<offer.unit_price);button.onclick=()=>tutorialCommand("world_buy",{item:offer.id,quantity:1,unit_price:offer.unit_price});market.append(button);if(offer.sell_price>0){const sell=document.createElement("button");sell.type="button";sell.textContent=`Vendre ${offer.name} · ${moneyText(offer.sell_price)}`;sell.disabled=busy||life.catching_up||!offer.sell_capacity||!(me?.inventory?.[offer.id]>0);sell.onclick=()=>tutorialCommand("world_sell",{item:offer.id,quantity:1,unit_price:offer.sell_price});market.append(sell);}}
  }
}

function syncRegionTravel(adventure) {
  const previous = regionTravelState;
  const field = adventure.field_map || null;
  regionTravelState = {session: session.id, field, moving: Boolean(adventure.moving)};
  if (!adventure.coaches?.enabled && previous?.session === session.id && previous.field && !field && !adventure.moving) {
    currentView = "map";
    document.body.classList.add("hud-menu-open");
    toggleGameMenu(false);
  }
  if (previous?.session === session.id && currentView === "map" &&
      (adventure.moving && !previous.moving || field && previous.field !== field)) {
    document.body.classList.remove("hud-menu-open");
    toggleGameMenu(false);
  }
}
function routeEndpoint(world, route, point) {
  if (point === route.id) return .5;
  if ([route.from,route.from_point,world.zone_entries?.[route.from]].some(id=>id!=null&&id===point)) return 0;
  if ([route.to,route.to_point,world.zone_entries?.[route.to]].some(id=>id!=null&&id===point)) return 1;
  return null;
}
function worldRoutePosition(adventure, route) {
  const transit=adventure.transit;
  if (!transit) return .5;
  const source=routeEndpoint(adventure.world,route,transit.source),target=routeEndpoint(adventure.world,route,transit.destination);
  if (source===null||target===null) return .5;
  const progress=Math.max(0,Math.min(1,adventure.travel_progress ?? 0));
  return source+(target-source)*progress;
}
function journeyRoutePresentation(adventure) {
  const route=adventure.world?.routes?.find(route=>route.id===adventure.position),transit=adventure.transit;
  if (!route||!transit) return null;
  const goal=adventure.journey?.[adventure.journey.length-1] || transit.destination;
  const end=routeEndpoint(adventure.world,route,goal),source=routeEndpoint(adventure.world,route,transit.source),target=routeEndpoint(adventure.world,route,transit.destination);
  if (source===null||target===null||![0,1].includes(end)||end!==(target>source?1:0)) return null;
  const progress=end===1?worldRoutePosition(adventure,route):1-worldRoutePosition(adventure,route);
  const from=adventure.world.places.find(place=>place.id===(end===1?route.from:route.to));
  const to=adventure.world.places.find(place=>place.id===(end===1?route.to:route.from));
  if (!from||!to||!Number.isFinite(route.duration_real_seconds)) return null;
  return {source:from.name,destination:to.name,progress,remaining:Math.max(0,(1-progress)*route.duration_real_seconds)};
}
function renderJourney(adventure) {
  let panel = $("journey-view");
  if (!panel) {
    panel = document.createElement("section");panel.id="journey-view";
    panel.setAttribute("aria-label","Déplacement en cours");
    panel.innerHTML='<strong id="journey-title"></strong><p id="journey-route"></p><div class="journey-track"><span class="journey-start" aria-hidden="true">●</span><span id="journey-player"><svg viewBox="0 0 40 48" aria-hidden="true"><circle cx="20" cy="12" r="7"/><path d="M20 21v13m0-9-10 7m10-7 10 7M20 34l-9 11m9-11 9 11"/></svg><span>Vous</span></span><span class="journey-end" aria-hidden="true">⚑</span></div><progress id="journey-progress" max="1" aria-label="Progression du trajet"></progress><p id="journey-remaining" role="timer"></p>';
    $("battle").append(panel);
  }
  panel.hidden = !adventure.moving || Boolean(adventure.battle);
  const coach = adventure.transit?.mode === "coach";
  document.body.classList.toggle("journey-active", !panel.hidden);
  panel.classList.toggle("coach-journey", coach);
  if (!$("journey-coach")) panel.querySelector(".journey-track").insertAdjacentHTML("beforeend", coachArtwork());
  $("journey-player").hidden = coach;
  $("journey-coach").hidden = !coach;
  if (panel.hidden) return;
  const road=journeyRoutePresentation(adventure);
  const progress = road?.progress ?? adventure.travel_progress ?? 0;
  $("journey-title").textContent=coach?"Voyage en diligence":"Déplacement en cours";
  $("journey-route").textContent=road?`${road.source} → ${road.destination}`:`${adventure.travel_source_name || adventure.location} → ${adventure.travel_goal_name || adventure.travel_destination_name || "Destination"}`;
  $("journey-player").style.left=`${Math.max(0,Math.min(1,progress))*100}%`;
  $("journey-coach").style.left=`${12+Math.max(0,Math.min(1,progress))*76}%`;
  $("journey-progress").value=progress;
  $("journey-remaining").textContent=`${Math.ceil(road?.remaining ?? adventure.travel_remaining_real_seconds)} s restantes ${road?"sur ce chemin":"pour cette étape"}`;
}
function worldRouteGroups(routes) {
  const groups = new Map();
  for (const route of routes) {
    const key = [route.from,route.to].sort().join(":");
    if (!groups.has(key)) groups.set(key,{key,routes:[]});
    groups.get(key).routes.push(route);
  }
  return [...groups.values()].map(group => ({...group, name:[...new Set(group.routes.map(route=>route.name.replace(/^Retour\s+(?:(?:[àa·:—-]|vers)\s+)?/i,"").trim()))].join(" / ")}));
}
function worldRouteLabels(groups, places, width, height, measure = text => text.length * 7) {
  const occupied = places.flatMap(place => [
    {x:place.x-20,y:place.y-20,width:40,height:40},
    {x:place.x-measure(place.name || "")*22/24-6,y:place.y+10,width:measure(place.name || "")*22/12+12,height:32},
    {x:place.x-48,y:place.y-38,width:96,height:18},
  ]);
  const overlap = (a,b) => Math.max(0,Math.min(a.x+a.width,b.x+b.width)-Math.max(a.x,b.x))*Math.max(0,Math.min(a.y+a.height,b.y+b.height)-Math.max(a.y,b.y));
  return groups.map(group => {
    const route=group.routes[0],from=places.find(place=>place.id===route.from),to=places.find(place=>place.id===route.to);
    const lines=[];let line="";
    for (const word of group.name.split(/\s+/)) {
      if(line && measure(line+" "+word)>150) {lines.push(line);line="";}
      if(line) line+=" ";
      for(const char of word) {
        if(line && measure(line+char)>150) {lines.push(line);line="";}
        line+=char;
      }
    }
    if(line) lines.push(line);
    const boxWidth=Math.max(30,...lines.map(measure))+16,boxHeight=lines.length*16+10;
    const dx=to.x-from.x,dy=to.y-from.y,length=Math.hypot(dx,dy)||1;
    let best=null;
    for(const fraction of [.5,.35,.65,.2,.8]) for(const side of [-1,1]) for(const gap of [10,28,48]) {
      const offset=(Math.abs(dy/length)*boxWidth+Math.abs(dx/length)*boxHeight)/2+gap;
      const candidate={x:Math.max(6,Math.min(width-boxWidth-6,from.x+dx*fraction-dy/length*offset*side-boxWidth/2)),y:Math.max(6,Math.min(height-boxHeight-6,from.y+dy*fraction+dx/length*offset*side-boxHeight/2)),width:boxWidth,height:boxHeight};
      const score=occupied.reduce((total,box)=>total+overlap(candidate,box),0)*1000+Math.abs(fraction-.5)*length+gap+(side===1?2:0);
      if(!best || score<best.score) best={...candidate,score};
    }
    occupied.push({x:best.x-4,y:best.y-4,width:best.width+8,height:best.height+8});
    return {...best,lines,group};
  });
}
function worldPaths(adventure, destination) {
  destination = adventure.world.zone_entries?.[destination] || destination;
  const graph = adventure.world.graph;
  if (!graph) return null;
  const sources = new Set([adventure.position]);
  if (adventure.transit) { sources.add(adventure.transit.source); sources.add(adventure.transit.destination); }
  return Object.fromEntries([...sources].map(source => {
    const queue = [[source, []]], visited = new Set();
    for (const [node, route] of queue) {
      if (node === destination) return [source, route];
      if (visited.has(node)) continue;
      visited.add(node);
      for (const next of graph[node] || []) if (!visited.has(next)) queue.push([next, [...route, next]]);
    }
    return [source, null];
  }));
}
function renderFactionRelations(relations) {
  const labels = new Map([
    ["allied", "alliée"], ["friendly", "amicale"], ["neutral", "neutre"],
    ["rival", "rivale"], ["hostile", "hostile"],
  ]);
  const list = $("story-faction-list");
  list.replaceChildren(...(relations || []).flatMap(({faction, relation}) => {
    if (!labels.has(relation)) return [];
    const item = document.createElement("li");
    item.textContent = `${faction} · ${labels.get(relation)}`;
    return [item];
  }));
  $("story-factions").hidden = !list.childElementCount;
}
function renderNarrative(adventure) {
  const story=adventure.narrative, conversation=story?.conversation;
  let dialog=$("story-dialog");
  if(!dialog && story) {
    dialog=document.createElement("dialog");dialog.id="story-dialog";
    dialog.setAttribute("aria-labelledby","story-speaker");
    dialog.innerHTML='<div class="story-heading"><h2 id="story-speaker"></h2><button type="button" id="story-close" class="secondary">Fermer</button></div><p id="story-response" aria-live="polite"></p><section id="story-factions" hidden><h3>Relations entre factions</h3><ul id="story-faction-list"></ul></section><div id="story-choices" class="story-choices"></div><h3>Parler de…</h3><div id="story-topics" class="actions"></div><div id="story-service" class="actions"></div><h3 id="story-quest-heading">Quêtes facultatives</h3><div id="story-quests"></div>';
    $("battle").append(dialog);
    const dismiss=()=>{dialog.dataset.dismissed="true";dialog.close();if(!busy)tutorialCommand("story",{npc:dialog.dataset.npc,choice:"close"});};
    $("story-close").onclick=dismiss;
    dialog.addEventListener("cancel",event=>{event.preventDefault();dismiss();});
  }
  if(dialog && !conversation) {if(dialog.open)dialog.close();delete dialog.dataset.dismissed;}
  if(conversation) {
    dialog.dataset.npc=conversation.npc;
    if($("story-speaker").textContent!==conversation.name)$("story-speaker").textContent=conversation.name;
    if($("story-response").textContent!==conversation.text)$("story-response").textContent=conversation.text;
    renderFactionRelations(conversation.faction_relations);
    const send=choice=>tutorialCommand("story",{npc:conversation.npc,choice});
    function buttons(root,entries) {
      const kept=new Set();
      for(const entry of entries) {
        let button=[...root.children].find(node=>node.dataset.storyKey===entry.id);
        if(!button){button=document.createElement("button");button.type="button";button.dataset.storyKey=entry.id;root.append(button);}
        if(button.textContent!==entry.label)button.textContent=entry.label;
        button.disabled=busy || Boolean(entry.disabled);button.onclick=entry.click;kept.add(button);
      }
      for(const node of [...root.children])if(!kept.has(node))node.remove();
    }
    buttons($("story-topics"),conversation.topics.map(topic=>({id:topic.id,label:topic.label,click:()=>send("topic:"+topic.id)})));
    buttons($("story-choices"),conversation.choices.map(choice=>({id:choice.id,label:choice.label+(choice.description?" — "+choice.description:""),click:()=>send("answer:"+choice.id)})));
    buttons($("story-service"),conversation.service==="forge" ? [{id:"forge",label:adventure.forge_unlocked?"Puis-je travailler à l’atelier ?":"L’atelier attend l’accord de Mira",disabled:!adventure.forge_unlocked,click:async()=>{dialog.dataset.dismissed="true";dialog.close();await send("close");openForge();}}] : []);
    const offers=conversation.quests.filter(quest=>quest.status!=="completed"&&quest.status!=="locked"&&!quest.missing_requirements?.length);
    $("story-quest-heading").hidden=!offers.length;
    const kept=new Set();
    for(const quest of offers) {
      let card=[...$("story-quests").children].find(node=>node.dataset.quest===quest.id);
      if(!card){card=document.createElement("article");card.className="story-quest";card.dataset.quest=quest.id;card.append(document.createElement("h4"),document.createElement("p"),document.createElement("p"),document.createElement("div"));$("story-quests").append(card);}
      const [title,description,meta,actions]=card.children;
      if(title.textContent!==quest.name)title.textContent=quest.name;
      if(description.textContent!==quest.description)description.textContent=quest.description;
      const text=`${quest.recommended_level?`Niveau conseillé : ${quest.recommended_level} · `:""}${questRewardText(quest)}${quest.reward_title?" · Titre : "+quest.reward_title:""}${quest.missing_requirements.length?" · "+quest.missing_requirements.join(" ; "):""}${quest.status==="completed"?" · Terminée":""}`;
      if(meta.textContent!==text)meta.textContent=text;
      const ready=quest.status==="ready",available=quest.status==="available";
      buttons(actions,[{id:quest.id,label:ready?"Voici ce que j’ai accompli.":available?(quest.repeat_offer?"Je vous aiderai encore.":"Je m’en charge."):quest.status==="locked"?"Je dois encore me préparer.":`Mon engagement : ${quest.progress}/${quest.count}`,disabled:!(ready||available),click:()=>send((ready?"claim:":"accept:")+quest.id)}]);
      kept.add(card);
    }
    for(const card of [...$("story-quests").children])if(!kept.has(card))card.remove();
    if(!dialog.open && !dialog.dataset.dismissed)dialog.showModal();
  }
  let notes=$("story-notes");
  if(!notes && story){notes=document.createElement("details");notes.id="story-notes";const title=document.createElement("summary");title.textContent="Indices et histoire";notes.append(title,document.createElement("div"));$("quest-view").append(notes);}
  if(notes){
    notes.hidden=!story;
    if(story && sectionChanged("story-notes",[session.id,story.notes,story.ending])) {
      const list=notes.lastElementChild;list.replaceChildren();
      for(const note of story.notes){const item=document.createElement("p");const title=document.createElement("strong");title.textContent=note.name+" : ";item.append(title,document.createTextNode(note.description));list.append(item);}
      if(!story.notes.length){const empty=document.createElement("p");empty.textContent="Les témoignages et les inscriptions lus seront conservés ici.";list.append(empty);}
      if(story.ending){const ending=document.createElement("p");ending.textContent=`${story.ending.name} : ${story.ending.text}`;list.append(ending);}
    }
  }
}
function tutorialCommand(action, params = {}) {
  if (["move", "travel"].includes(action) && session?.tutorial) {
    const paths = worldPaths(session.tutorial, params.destination);
    if (paths) params = {...params, paths};
  }
  if (session) return command(action, {session_id: session.id, revision: session.revision, ...(["walk", "move_axis", "battle_move", "stop_move", "pace", "unit_order", "strike", "skill", "hide", "harvest", "control_units", "unit_skill", "leave_battle", "inn", "buy", "sell", "bag_upgrade", "bank", "lore"].includes(action) ? {encounter: session.tutorial.encounter_number} : {}), ...(["move", "travel", "explore", "talk"].includes(action) && session.tutorial.world_context ? {world_context: session.tutorial.world_context} : {}), ...params});
}
function paragraphs(container, texts) {
  $(container).replaceChildren();
  for (const text of texts) {
    const p = document.createElement("p");
    p.textContent = text;
    $(container).append(p);
  }
}
function atlasOverviewBounds(svg, width, height, measure = null) {
  const padding = 12;
  let left = 0;
  let top = 0;
  let right = width;
  let bottom = height;
  const extend = (x, y, w, h) => {
    left = Math.min(left, x - padding);
    top = Math.min(top, y - padding);
    right = Math.max(right, x + w + padding);
    bottom = Math.max(bottom, y + h + padding);
  };
  const textWidth = measure || (text => Array.from(text).length * 22);
  for (const text of svg.querySelectorAll("text.place-label")) {
    const x = Number(text.getAttribute("x"));
    const y = Number(text.getAttribute("y"));
    const lines = [...text.querySelectorAll("tspan")];
    const labels = lines.length ? lines.map(line => line.textContent) : [text.textContent];
    const labelWidth = Math.max(...labels.map(textWidth));
    extend(x - labelWidth / 2, y - 25, labelWidth, 32 + (labels.length - 1) * 21);
  }
  for (const circle of svg.querySelectorAll("circle")) {
    const x = Number(circle.getAttribute("cx"));
    const y = Number(circle.getAttribute("cy"));
    const radius = Number(circle.getAttribute("r"));
    extend(x - radius, y - radius, radius * 2, radius * 2);
  }
  left = Math.floor(left);
  top = Math.floor(top);
  return [left, top, Math.ceil(right) - left, Math.ceil(bottom) - top];
}

function mountWorldMap(source, container = $("world-map")) {
  source.dataset.mapBounds = source.getAttribute("viewBox");
  const retained = [...container.children].find(node => node.dataset.map === source.dataset.map);
  if (!retained) { container.append(source); installWorldCamera(source); return source; }
  function update(target, fresh) {
    for (const attr of [...target.attributes]) target.removeAttribute(attr.name);
    for (const attr of fresh.attributes) target.setAttribute(attr.name, attr.value);
    target.onclick = fresh.onclick; target.ondblclick = fresh.ondblclick; target.onkeydown = fresh.onkeydown;
    if (!fresh.children.length) { target.textContent = fresh.textContent; return; }
    const old = [...target.children];
    const kept = [...fresh.children].map((child, index) => {
      const destination = child.dataset.destination, point = child.dataset.point;
      const existing = destination ? old.find(node => node.dataset.destination === destination) : point ? old.find(node => node.dataset.point === point) : old[index]?.tagName === child.tagName && !old[index].dataset.destination && !old[index].dataset.point ? old[index] : null;
      if (existing) { update(existing, child); return existing; }
      return child;
    });
    for (const child of old) if (!kept.includes(child)) child.remove();
    for (const child of kept) if (child.parentElement !== target) target.append(child);
  }
  update(retained, source);
  installWorldCamera(retained);
  return retained;
}
function activeHudQuest(adventure) {
  const quests = adventure.quest_journal || [];
  return quests.find(quest => quest.id === trackedQuestId && ["active","ready"].includes(quest.status)) || quests.find(quest => ["active","ready"].includes(quest.status));
}
function questDestination(adventure, quest) {
  const ready = quest.progress >= quest.count;
  const step = quest.steps?.find(step=>!step.done);
  const destination = ready || ["craft","upgrade"].includes(quest.kind) ? quest.npc : step?.npc || quest.map || quest.zone;
  const place = adventure.world.places.find(place => place.id === destination || place.points?.some(point => point.id === destination));
  return {zone: place?.id || quest.zone || adventure.world.current, point: ready ? quest.npc : step?.npc || quest.map || (place?.id !== destination ? destination : null), label: ready ? `À rendre : ${quest.name}` : `${quest.name} · ${quest.progress}/${quest.count}`};
}
function hudQuestTarget(adventure) {
  const active = activeHudQuest(adventure);
  if (active) {
    return questDestination(adventure, active);
  }
  const contract = (adventure.endgame || []).find(item => item.status === "claimable") || (adventure.endgame || []).find(item => item.status === "active");
  if (contract) return {zone: contract.zone || adventure.world.current, point: null, label: `${contract.name} · ${contract.progress}/${contract.count}`};
  return {zone: adventure.world.current, point: null, label: adventure.objective || "Explorer"};
}
function atlasBranchLayout(nodes,links,rootId){
  const points=new Map(nodes.map(point=>[point.id,point])),edges=new Map(),adjacency=new Map(nodes.map(point=>[point.id,[]]));
  for(const link of links){
    if(link.from===link.to||!points.has(link.from)||!points.has(link.to))continue;
    const key=JSON.stringify([link.from,link.to].sort());let edge=edges.get(key);
    if(!edge){edge={from:link.from,to:link.to,forward:false,backward:false,links:[]};edges.set(key,edge);adjacency.get(link.from).push(edge);adjacency.get(link.to).push(edge);}
    edge[link.from===edge.from?"forward":"backward"]=true;if(link.bidirectional!==false)edge.forward=edge.backward=true;edge.links.push(link);
  }
  const positions=new Map(),seen=new Set(),used=new Set(),roots=[],branches=[],references=[];let ref=0;
  for(const id of [rootId,...points.keys()]){
    if(!points.has(id)||seen.has(id))continue;
    const root={id,children:[]};roots.push(root);seen.add(id);const queue=[root];
    for(let i=0;i<queue.length;i++)for(const edge of adjacency.get(queue[i].id)){
      if(used.has(edge))continue;used.add(edge);
      const parent=queue[i],target=edge.from===parent.id?edge.to:edge.from;
      const child={id:seen.has(target)?`atlas-reference-${ref++}`:target,children:[]};
      if(seen.has(target))references.push({id:child.id,target,source:parent.id});else{seen.add(target);queue.push(child);}
      parent.children.push(child);branches.push({from:parent.id,to:child.id,target,edge,forward:edge.from===parent.id?edge.forward:edge.backward,backward:edge.from===parent.id?edge.backward:edge.forward});
    }
  }
  let cursor=90;
  const arrange=(node,depth)=>{for(const child of node.children)arrange(child,depth+1);const y=node.children.length?(positions.get(node.children[0].id).y+positions.get(node.children.at(-1).id).y)/2:cursor;if(!node.children.length)cursor+=115;positions.set(node.id,{x:90+depth*360,y});};
  for(const root of roots){arrange(root,0);cursor+=80;}
  return {positions,branches,references};
}
function atlasBranchSegments(branch,positions){
  const a=positions.get(branch.from),b=positions.get(branch.to);
  return [[a.x+18,a.y],[a.x+145,a.y],[a.x+145,b.y],[b.x-18,b.y]];
}
function atlasPointKind(point){
  if(point.service==="inn"||point.inn)return "inn";
  if(point.service==="coach"||point.coach_stop||point.id?.startsWith("coach_"))return "coach";
  return ({pnj:"pnj",carte:"carte",atelier:"atelier",rencontre:"rencontre",indice:"repère",repère:"repère"})[point.type]||"repère";
}
function atlasPointIcon(point){
  return ({pnj:"P",inn:"☾",coach:"♞",carte:"▤",atelier:"⚒",rencontre:"⚔",repère:"◆"})[atlasPointKind(point)];
}
function focusAtlasLocation(container,id){
  const svg=[...container.querySelectorAll("svg[data-map]")].find(node=>node.dataset.map===activeWorldMap),camera=svg&&worldCameras.get(activeWorldMap),rect=svg?.getBoundingClientRect();
  if(!camera||!rect.width||!rect.height)return;
  const point=[...svg.querySelectorAll("[data-point],[data-destination]")].find(node=>(node.dataset.point||node.dataset.destination)===id);
  const circle=point?.querySelector("circle")||svg.querySelector('[aria-current="location"] circle')||svg.querySelector('[data-atlas-entry]')||svg.querySelector("circle");
  if(!circle)return;
  camera.zoom=Math.max(camera.zoom,Math.min(6,Math.max(camera.width/rect.width,camera.height/rect.height)*.82));
  const center=(value,start,size,span)=>span>=size?start+size/2:Math.max(start+span/2,Math.min(start+size-span/2,value));
  camera.x=center(+circle.getAttribute("cx"),camera.left,camera.width,camera.width/camera.zoom);
  camera.y=center(+circle.getAttribute("cy"),camera.top,camera.height,camera.height/camera.zoom);
  camera.atlasReadable=true;installWorldCamera(svg);
}
function atlasNavigation(container,adventure,place,overview,controls={}){
  let nav=container.querySelector("[data-atlas-navigation]");
  if(!nav){nav=document.createElement("nav");nav.dataset.atlasNavigation="true";nav.className="atlas-navigation";nav.setAttribute("aria-label","Niveaux de carte");
    nav.innerHTML=`<p class="atlas-eyebrow">Atlas et navigation</p>
      <div class="atlas-levels"><button type="button" data-atlas-world>Monde</button><button type="button" data-atlas-detail>Détail de la zone</button></div>
      <label class="atlas-zone-picker">Zone à consulter<select data-atlas-zone></select></label><button type="button" data-atlas-current>Revenir à ma zone</button><p data-atlas-location></p>
      <div class="atlas-map-legend" aria-label="Légende"><span data-map-kind="pnj">P · PNJ</span><span data-map-kind="coach">♞ · Relais</span><span data-map-kind="inn">☾ · Auberge</span><span data-map-kind="carte">▤ · Carte</span><span data-map-kind="atelier">⚒ · Atelier</span><span data-map-kind="rencontre">⚔ · Rencontre</span><span data-map-kind="repère">◆ · Indice / repère</span><span class="atlas-zone-visited-key">● · Zone explorée</span><span class="atlas-zone-unknown-key">○ · Zone non découverte</span><span class="atlas-exit-key">↗ · Passage dirigé</span><span class="atlas-reference-key">↪ · Renvoi</span></div>
      <section data-atlas-selection aria-live="polite"></section>
      <details class="atlas-directory" open><summary>Points de la zone <span data-atlas-count></span></summary><label>Rechercher un lieu<input type="search" data-atlas-search placeholder="PNJ, carte, atelier…"></label><label>Filtrer la liste<select data-atlas-filter><option value="">Tous les points</option><option value="pnj">Personnages</option><option value="coach">Relais de diligence</option><option value="inn">Auberges</option><option value="carte">Cartes</option><option value="atelier">Ateliers</option><option value="rencontre">Rencontres</option><option value="repère">Indices et repères</option></select></label><div data-atlas-points></div></details>
      <p class="atlas-map-instructions">Plan en branches, sans croisement. « Accès vers » est un renvoi cliquable vers un lieu déjà affiché. Les flèches indiquent un sens unique. Glissez et zoomez pour explorer. Sélectionnez pour consulter ; « Rejoindre » lance la marche.</p>`;container.prepend(nav);
  }
  const focus=(key,moveFocus=true,fit=false)=>{
    const maps=[...container.querySelectorAll("svg[data-map]")],node=maps.find(node=>node.dataset.map===key);if(!node)return;
    activeWorldMap=key;for(const map of maps)map.toggleAttribute("hidden",map!==node);
    nav.querySelector("[data-atlas-world]").setAttribute("aria-pressed",String(key==="general"));nav.querySelector("[data-atlas-detail]").setAttribute("aria-pressed",String(key!=="general"));
    const camera=worldCameras.get(key);
    if(key==="general"&&camera){
      // The overview opens on the whole graph; snapshots retain manual zoom/pan.
      if(fit||!camera.atlasReadable)adjustFieldCamera("center",node);
      camera.atlasReadable=true;
    }else if(!camera?.atlasReadable)focusAtlasLocation(container,mapPoint||adventure.position);
    node.setAttribute("tabindex","0");if(moveFocus)node.focus?.({preventScroll:true});
  };
  nav.applyMapLevel=()=>focus(activeWorldMap==="general"&&overview?"general":"detail:"+place.id,false);
  nav.querySelector("[data-atlas-world]").disabled=!overview;
  nav.querySelector("[data-atlas-world]").onclick=()=>focus("general",true,true);
  nav.querySelector("[data-atlas-detail]").disabled=false;
  nav.querySelector("[data-atlas-detail]").onclick=()=>focus("detail:"+place.id);
  nav.querySelector("[data-atlas-current]").onclick=()=>{mapPlace=adventure.world.current;mapPoint="";if(session?.tutorial)renderGame(session.tutorial);focus("detail:"+mapPlace);};
  const current=adventure.world.places.find(p=>p.id===adventure.world.current);
  nav.querySelector("[data-atlas-current]").disabled=!current;
  nav.querySelector("[data-atlas-location]").textContent=`Vous êtes dans ${current?.name||adventure.location}. Zone consultée : ${place.name}.`;
  const zones=nav.querySelector("[data-atlas-zone]");zones.replaceChildren();
  for(const p of [...adventure.world.places].sort((a,b)=>a.name.localeCompare(b.name,"fr"))){const option=document.createElement("option");option.value=p.id;option.textContent=`${p.id===adventure.world.current?"⌖ ":""}${p.name} · ${mapKnowledgeText(p)}`;zones.append(option);}zones.value=place.id;
  zones.onchange=()=>{mapPlace=zones.value;mapPoint="";activeWorldMap="detail:"+mapPlace;if(session?.tutorial)renderGame(session.tutorial);};
  const list=nav.querySelector("[data-atlas-points]"),search=nav.querySelector("[data-atlas-search]"),filter=nav.querySelector("[data-atlas-filter]");
  if(nav.dataset.place!==place.id){search.value="";filter.value="";nav.dataset.place=place.id;}
  const paint=()=>{list.replaceChildren();const query=search.value.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();let count=0;
    for(const point of place.points){if(filter.value&&filter.value!==atlasPointKind(point)||!point.name.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().includes(query))continue;
      const button=document.createElement("button");button.type="button";button.dataset.atlasPoint=point.id;button.dataset.mapKind=atlasPointKind(point);button.setAttribute("aria-pressed",String(mapPoint===point.id));button.textContent=`${atlasPointIcon(point)} · ${point.name}`;
      button.onclick=()=>{activeWorldMap="detail:"+place.id;controls.selectPoint?.(point);focusAtlasLocation(container,point.id);};list.append(button);count++;
    }
    nav.querySelector("[data-atlas-count]").textContent=`(${count}/${place.points.length})`;if(!count){const empty=document.createElement("p");empty.textContent=place.points.length?"Aucun point ne correspond à votre recherche.":"Les lieux de cette zone seront révélés lors de votre visite.";list.append(empty);}
  };search.oninput=paint;filter.onchange=paint;paint();
  const selected=place.points.find(point=>point.id===mapPoint),details=nav.querySelector("[data-atlas-selection]");details.replaceChildren();
  if(selected){const title=document.createElement("h4"),description=document.createElement("p"),move=document.createElement("button");title.textContent=selected.name;description.textContent=selected.description||"Point connu de cette zone.";move.type="button";move.textContent="Rejoindre ce point";move.disabled=Boolean(controls.locked);move.onclick=()=>controls.visitPoint?.(selected);details.append(title,description,move);}
  return nav;
}
function renderHudNavigation(adventure) {
  const svg = $("hud-minimap");
  if (!svg) return;
  const miniLegend=$("hud-navigation").querySelector(".minimap-legend");
  for(const [kind,text] of [["coach","♞ Relais"],["inn","☾ Auberge"]])if(!miniLegend.querySelector(`.legend-${kind}`)){const label=document.createElement("span"),key=document.createElement("i");key.className=`legend-${kind}`;label.append(key,document.createTextNode(text));miniLegend.append(label);}
  const ns = "http://www.w3.org/2000/svg", target = hudQuestTarget(adventure), battle = adventure.battle, map = battle?.map;
  $("hud-objective").textContent = target.label;
  $("hud-objective").title = target.label;
  $("minimap-location").textContent = map?.name || adventure.location;
  $("minimap-location").title = map?.name || adventure.location;
  svg.toggleAttribute("hidden", !map);
  $("minimap-exits").hidden = !map;
  $("minimap-world").hidden = Boolean(map);
  $("minimap-toggle").disabled = !map;
  $("hud-navigation").querySelector(".minimap-legend").hidden = !map;
  if (!map) return;
  const element = (tag, attrs = {}, text = "") => {
    const node = document.createElementNS(ns, tag);
    for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
    if (text) node.textContent = text;
    return node;
  };
  svg.setAttribute("viewBox", `-2 -2 ${map.width + 4} ${map.height + 4}`);
  svg.setAttribute("aria-label", `Carte de ${map.name}. Votre position, le terrain découvert et les sorties.`);
  svg.dataset.biome=map.biome||"forest";
  svg.dataset.waterStyle=/\bport\b/i.test(map.name||"")?"port":map.biome||"forest";
  const explored = adventure.field_map ? new Set((battle.explored || []).map(point => point.join(","))) : null;
  const discovered = point => !explored || explored.has(point.join(","));
  if (sectionChanged("minimap-terrain", [session.id, map.id, map.biome, map.terrain_version, map.width, map.height, map.paths, map.water, map.bridges, map.cover, map.blocked, map.decorations, battle.explored])) {
    svg.replaceChildren();
    svg.append(element("rect", {x:0,y:0,width:map.width,height:map.height,class:"mini-fog"}));
    const sets = Object.fromEntries(["paths", "water", "bridges", "cover", "blocked"].map(key => [key, new Set((map[key] || []).map(point => point.join(",")))]));
    const buildings = new Set((map.decorations || []).filter(item=>["house","camp"].includes(item.kind)).map(item=>item.position.join(",")));
    const paths = {};
    for (let y = 0; y < map.height; y++) for (let x = 0; x < map.width; x++) {
      if (!discovered([x,y])) continue;
      const key = `${x},${y}`;
      const kind = sets.bridges.has(key) ? "bridge" : sets.water.has(key) ? "water" : buildings.has(key) ? "building" : sets.cover.has(key) || sets.blocked.has(key) ? "wall" : sets.paths.has(key) ? "road" : "ground";
      paths[kind] = (paths[kind] || "") + `M${x} ${y}h1v1h-1z`;
    }
    for (const [kind, d] of Object.entries(paths)) svg.append(element("path", {d,class:`mini-terrain mini-${kind}`}));
    svg.append(element("g", {"data-mini-overlay":"true"}));
  }
  const overlay = svg.querySelector("[data-mini-overlay]");
  overlay.replaceChildren();
  const radius = Math.max(map.width, map.height) / 65;
  function mark(point, kind, label, id, glyph = "") {
    const [x,y] = point.map(value => value + .5);
    const markerRadius = kind === "exit" ? radius*2.2 : radius;
    const node = element("g", {class:`mini-marker mini-${kind}`, "data-mini-point":id});
    node.append(element("title", {}, label));
    node.append(kind === "exit" ? element("rect", {x:x-markerRadius,y:y-markerRadius,width:markerRadius*2,height:markerRadius*2,rx:markerRadius*.2}) : element("circle", {cx:x,cy:y,r:markerRadius}));
    if (glyph) node.append(element("text", {x,y:y+markerRadius*.4,"font-size":markerRadius*1.5,"text-anchor":"middle"},glyph));
    overlay.append(node);
    return node;
  }
  const quest = activeHudQuest(adventure), ready = quest && quest.progress >= quest.count;
  const questHere = quest && (!quest.map || quest.map === adventure.field_map) && (!quest.zone || [adventure.world.current,adventure.field_map,adventure.position].includes(quest.zone));
  const objective = node => {node.classList.add("mini-objective");node.dataset.miniObjective="true";};
  for (const site of map.sites || []) if (discovered(site.position)) {
    const coach=site.coach_stop||site.service==="coach",node=mark(site.position,"site",site.name,site.id,site.inn?"☾":coach?"♞":"P");if(coach)node.classList.add("mini-coach");if(site.inn)node.classList.add("mini-inn");
    if (ready && site.id === quest.npc) objective(node);
  }
  for (const mob of adventure.mobs || []) if (mob.stats.hp.current > 0) {
    const node=mark(mob.position,"enemy",mob.name,mob.combat_id);
    if (questHere && !ready && quest.kind === "kill" && quest.target === mob.mob_id) objective(node);
  }
  for (const [index, exit] of (map.exits || []).entries()) {
    const node=mark(exit.position,"exit",exit.name,`exit-${index}`,String(index+1));
    if(exit.changes_zone){node.classList.add("mini-zone-exit");node.setAttribute("role","button");node.setAttribute("tabindex","0");node.setAttribute("aria-label",exit.destination_known===false?"Rejoindre la sortie":`Rejoindre la sortie vers ${exit.destination_zone_name}`);
      node.onclick=event=>{event.stopPropagation();navigateZonePassage(adventure,adventure.players.find(p=>p.id===session.me),{source:adventure.field_map,position:exit.position});};
      node.onkeydown=event=>{if(["Enter"," "].includes(event.key)){event.stopPropagation();event.preventDefault();node.onclick(event);}};
    }
  }
  const actor = battle.players[session.me];
  if (actor) {
    const [x,y] = actor.position.map(value => value+.5);
    const player = element("path", {d:`M${x} ${y-radius*2.3}l${radius*1.5} ${radius*3.5}l${-radius*1.5} ${-radius*.7}l${-radius*1.5} ${radius*.7}z`,class:"mini-player", "data-mini-point":"player"});
    player.append(element("title", {}, "Vous êtes ici"));overlay.append(player);
  }
  const scene=$("world-map").querySelector(".rpg-canvas3d")?.scene3D,camera=scene?.camera,tilt=scene?.stats?.tilt;
  const view = camera&&Number.isFinite(tilt)&&tilt>0?[(camera.x-camera.halfW+.5)*40,(camera.z-camera.halfH/tilt+.5)*40,camera.halfW*80,camera.halfH/tilt*80]:$("world-map").querySelector(".battle-map")?.getAttribute("viewBox")?.split(/\s+/).map(Number);
  if (view?.length === 4) overlay.append(element("rect", {x:view[0]/40,y:view[1]/40,width:view[2]/40,height:view[3]/40,class:"mini-viewport"}));
  if (sectionChanged("minimap-exits", [session.id, map.id, map.exits])) {
    $("minimap-exits").replaceChildren();
    for (const [index, exit] of (map.exits || []).entries()) {
      const button = document.createElement("button");
      button.type = "button";button.textContent = `${index+1} · ${exit.name}`;button.title = `Repérer : ${exit.name}`;
      if(exit.changes_zone){button.classList.add("zone-exit-button");button.title=exit.destination_known===false?"Marcher vers la sortie":`Marcher vers ${exit.destination_zone_name}`;}
      button.onclick = () => exit.changes_zone ? navigateZonePassage(adventure,adventure.players.find(p=>p.id===session.me),{source:adventure.field_map,position:exit.position}) : focusMinimapPoint(exit.position);
      $("minimap-exits").append(button);
    }
  }
  svg.onclick = event => {
    const matrix = svg.getScreenCTM?.();
    if (!matrix) return;
    const point = svg.createSVGPoint();point.x = event.clientX;point.y = event.clientY;
    const cell = point.matrixTransform(matrix.inverse());
    if (cell.x >= 0 && cell.y >= 0 && cell.x < map.width && cell.y < map.height) focusMinimapPoint([cell.x,cell.y]);
  };
  svg.onkeydown = event => {if (["Enter"," "].includes(event.key)) {event.preventDefault();returnCameraToPlayer();}};
}
function focusMinimapPoint(point) {
  const adventure = session?.tutorial;
  if (!adventure?.battle || !fieldCamera) return;
  clearTimeout(cameraReturnTimer);
  fieldCamera.follow = false;[fieldCamera.x,fieldCamera.y] = point;
  renderGame(adventure);
  cameraReturnTimer = setTimeout(returnCameraToPlayer, 5000);
}
function questJournalType(quest) {
  return quest.quest_type || (["main", "side", "tutorial"].includes(quest.category) ? quest.category : "side");
}
function matchesQuestType(quest, type) {
  return !type || (type === "repeatable" ? Boolean(quest.repeatable) : questJournalType(quest) === type);
}
function renderQuestJournal(adventure) {
  const quests = adventure.quest_journal || [], active = activeHudQuest(adventure);
  const categories = {hunt:"Chasse",boss:"Créature d’élite",crafting:"Artisanat",upgrade:"Perfectionnement",standard:"Contrat",main:"Aventure",side:"Contrat",tutorial:"Découverte",investigation:"Enquête",exploration:"Exploration",service:"Service",encounter:"Rencontre",dialogue:"Dialogue"};
  const types = {main:"Mon histoire",side:"Engagement",tutorial:"Premiers pas"};
  let filters = $("quest-filters");
  if (!filters) {
    filters=document.createElement("div");filters.id="quest-filters";filters.className="atlas-toolbar";
    for (const [id,title,options] of [
      ["quest-category","Catégorie",[["","Toutes"],...Object.entries(categories)]],
      ["quest-type","Carnet",[["","Tous"],["main","Mon histoire"],["side","Engagements"],["repeatable","Services renouvelables"],["tutorial","Premiers pas"]]],
    ]) {
      const label=document.createElement("label");label.className="quest-filter";label.textContent=title;
      const select=document.createElement("select");select.id=id;
      for (const [value,name] of options) {const option=document.createElement("option");option.value=value;option.textContent=name;select.append(option);}
      select.onchange=()=>renderGame(session.tutorial);label.append(select);filters.append(label);
    }
    $("quest-description").after(filters);
    const searchLabel=menuNode("label","quest-filter","Rechercher"),search=menuNode("input");search.type="search";search.id="quest-search";search.placeholder="Un objectif, une histoire…";search.oninput=()=>renderQuestJournal(session.tutorial);searchLabel.append(search);filters.append(searchLabel);
    const tabs=menuNode("div","atlas-tabs");tabs.id="quest-status-tabs";tabs.setAttribute("role","group");tabs.setAttribute("aria-label","État des quêtes");
    for(const [value,label]of [["all","Toutes"],["active","En cours"],["ready","À rendre"],["completed","Terminées"]]){
      const tab=menuNode("button","",label);tab.type="button";tab.dataset.status=value;tab.onclick=()=>{questJournalStatus=value;renderQuestJournal(session.tutorial);};tabs.append(tab);
    }
    filters.before(tabs);
  }
  const filter=$("quest-category"),typeFilter=$("quest-type");
  let list = $("quest-list");
  if (!list) {list=document.createElement("div");list.id="quest-list";filters.after(list);}
  for (const option of filter.options) {
    const hidden = Boolean(option.value && !quests.some(quest=>quest.category===option.value));
    if(option.hidden !== hidden) option.hidden = hidden;
  }
  if (filter.selectedOptions[0]?.hidden) filter.value="";
  $("quest-progress").hidden = true;$("quest-description").hidden = true;
  const query=$("quest-search").value.trim().toLocaleLowerCase();
  const matches=quest=>Boolean(quest)&&(!filter.value||quest.category===filter.value)&&matchesQuestType(quest,typeFilter.value)&&`${quest.name} ${quest.description}`.toLocaleLowerCase().includes(query)&&(questJournalStatus==="all"||questJournalStatus==="completed"&&quest.status==="completed"||questJournalStatus==="ready"&&quest.status!=="completed"&&quest.status!=="locked"&&quest.progress>=quest.count||questJournalStatus==="active"&&quest.status!=="completed"&&quest.status!=="locked"&&quest.progress<quest.count);
  for(const tab of $("quest-status-tabs").children)tab.setAttribute("aria-pressed",String(tab.dataset.status===questJournalStatus));
  const completedCount=quests.filter(quest=>quest.status==="completed").length;
  $("quest-count").textContent=`${completedCount} / ${quests.length} terminées`;
  $("quest-actions").hidden = !matches(active);
  if (!sectionChanged("quest-cards", [session.id, quests, active?.id,filter.value,typeFilter.value,query,questJournalStatus,adventure.players?.map(player=>player.gear)])) return;
  list.replaceChildren();
  const visible = quests.filter(matches);
  if (!visible.length) {const text=document.createElement("p");text.textContent=quests.length?"Aucune quête ne correspond à ces filtres.":"Aucune quête acceptée. Les habitants proposent des contrats facultatifs.";list.append(text);}
  for (const quest of visible) {
    const card=document.createElement("article");card.className="quest-card";card.dataset.quest=quest.id;
    card.classList.toggle("tracked",quest.id===active?.id);
    const ready=quest.progress>=quest.count, completed=quest.status==="completed", locked=quest.status==="locked";
    card.classList.add(completed?"quest-completed":locked?"quest-locked":ready?"quest-ready":"quest-active");
    const heading=document.createElement("h4");heading.textContent=quest.name;
    const header=document.createElement("div");header.className="quest-heading";const emblem=menuNode("span","quest-emblem");emblem.append(menuIcon(completed?"check":locked?"lock":quest.category==="hunt"||quest.category==="boss"?"hunt":quest.category==="crafting"||quest.category==="upgrade"?"crafting":"quest"));header.append(emblem,heading);
    const status=document.createElement("span");status.className="quest-status";status.textContent=`${categories[quest.category] || "Contrat"} · ${types[questJournalType(quest)] || "Engagement"}${quest.repeatable?" · Renouvelable":""} · ${completed?"Accompli":locked?"À préparer":ready?"Rapport prêt":"En cours"}`;
    const description=document.createElement("p");description.className="quest-personal-note";description.textContent=quest.journal_note||quest.description;
    if (quest.id===adventure.forge_unlock_quest?.id && !quest.journal_note) description.textContent+=" Je dois obtenir l’accord de Mira pour travailler à la forge de Rosée.";
    if(quest.requirements?.quests?.length)description.textContent+=` Suite de : ${quest.requirements.quests.map(id=>quests.find(previous=>previous.id===id)?.name || id).join(", ")}.`;
    if(locked)description.textContent+=" Je dois d’abord régler mes engagements précédents ou mieux me préparer.";
    const gearLevel=Math.max(0,...(adventure.players || []).flatMap(player=>(player.gear || []).filter(piece=>piece.recipe===quest.target).map(piece=>piece.level)));
    const progress=document.createElement("progress");progress.max=quest.kind==="upgrade"?quest.upgrade_level || 1:quest.count;progress.value=quest.kind==="upgrade"?(ready?progress.max:gearLevel):quest.progress;progress.setAttribute("aria-label",`Progression : ${quest.name}`);
    const giver=adventure.world?.places?.flatMap(place=>place.points||[]).find(point=>point.id===quest.npc)?.name?.split(" · ")[0]||"mon interlocuteur";
    const details=document.createElement("p");details.className="quest-meta";details.textContent=`${quest.kind==="upgrade"?`Équipement +${ready?quest.upgrade_level || 1:gearLevel} / +${quest.upgrade_level || 1} requis`:`${quest.progress}/${quest.count}`}${ready&&!completed&&!locked?` · Faire le point avec ${giver}`:""}`;
    const progressRow=document.createElement("div");progressRow.className="quest-progress-row";progressRow.append(progress,details);
    const reward=menuNode("span","quest-reward");reward.append(menuIcon("star"),menuNode("strong","",questRewardText(quest)));
    card.append(header,status,description,progressRow,reward);
    if(quest.steps?.length) {
      const steps=document.createElement("ul");steps.className="quest-steps";
      for(const step of quest.steps) {const row=document.createElement("li");row.textContent=`${step.done?"✓":"○"} ${step.name}`;steps.append(row);}
      card.append(steps);
    }
    if (!completed && !locked) {
      const follow=document.createElement("button");follow.type="button";follow.dataset.trackQuest=quest.id;follow.textContent=quest.id===active?.id?"Suivie":"Suivre";follow.setAttribute("aria-label",`Suivre cette quête : ${quest.name}`);follow.setAttribute("aria-pressed",String(quest.id===active?.id));
      follow.onclick=()=>{trackedQuestId=quest.id;renderGame(session.tutorial);};header.append(follow);
    }
    list.append(card);
  }
  globalThis.RPGJournal?.refresh();
}
function equipmentBonuses(piece) {
  return [["hp", "PV"], ["endurance", "endurance"], ["force", "force"], ["intelligence", "intelligence"], ["sagesse", "sagesse"]].filter(([key]) => piece[key] > 0).map(([key, label]) => `+${piece[key]} ${label}`).join(" · ");
}
function renderWorld(adventure, me, mapContainer = $("world-map"), {overview = true} = {}) {
  renderEquipment(adventure, me);
  let setPanel=$("equipment-set-details");
  if(!setPanel){setPanel=document.createElement("div");setPanel.id="equipment-set-details";$("equipment-details").after(setPanel);}
  setPanel.replaceChildren();
  for(const set of me.equipment_sets || []) {
    if(!set.pieces)continue;
    const card=document.createElement("article");card.className="codex-card equipment-set";card.dataset.set=set.id;
    const title=document.createElement("h4");title.textContent=`${set.name} · ${set.pieces} pièce(s) équipée(s)`;card.append(title);
    for(const tier of set.tiers) {
      const row=document.createElement("p");row.className="set-tier";row.classList.toggle("active",tier.active);row.dataset.pieces=tier.pieces;
      row.textContent=`${tier.pieces} pièces · ${tier.active?"Actif":"Inactif"} · ${equipmentBonuses(tier.bonuses)}`;card.append(row);
    }
    const total=document.createElement("p");total.className="set-total";total.textContent=`Bonus cumulés : ${equipmentBonuses(set.bonuses) || "aucun palier actif"}`;card.append(total);
    setPanel.append(card);
  }
  renderInventory(adventure,me);
  renderMarket(adventure,me);
  const places = adventure.world.places;
  const visiblePlaces = new Set(places.map(place => place.id));
  const world = {...adventure.world, routes: adventure.world.routes.filter(route => visiblePlaces.has(route.from) && visiblePlaces.has(route.to))};
  const locked = busy || Boolean(adventure.battle && (!adventure.field_map || adventure.battle.hostiles_alive));
  function keepMapOpen() {
    currentView = "map";
    document.body.classList.add("hud-menu-open");
    if (session?.tutorial) renderGame(session.tutorial);
  }
  function choosePoint(point) {
    mapPoint = point.id;
    if (point.locked_reason) message(point.locked_reason);
    keepMapOpen();
  }
  function visitPoint(point) {
    if (locked) return;
    if (point.id === "leon" && point.can_interact) return tutorialCommand("talk", {npc: "leon"});
    if (adventure.position !== point.id || adventure.moving) return requestTravel(point.id);
    if (point.locked_reason) return message(point.locked_reason);
    if (point.action === "explore") return tutorialCommand("explore");
    choosePoint(point);
  }
  if (!places.some(p => p.id === mapPlace)) mapPlace = places.find(p => p.id === world.current)?.id || places[0]?.id;
  const place = places.find(p => p.id === mapPlace);
  syncSelectOptions($("map-place"), places.map(p => [p.id, `${p.name} · ${mapKnowledgeText(p)}`]), mapPlace);
  const namespace = "http://www.w3.org/2000/svg";
  function svgElement(tag, attrs = {}, text = "") {
    const element = document.createElementNS(namespace, tag);
    for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, String(value));
    if (text) element.textContent = text;
    return element;
  }
  function routeBranch(canvas,branch,positions,scope){
    const oneWay=!(branch.forward&&branch.backward),points=atlasBranchSegments(branch,positions);
    if(!branch.forward)points.reverse();
    const directions=[...new Set(branch.edge.links.map(link=>link.direction).filter(Boolean))];
    const attrs={d:points.map((p,i)=>(i?"L":"M")+p.join(" ")).join(" "),class:"known-route atlas-branch","data-route-from":branch.from,"data-route-to":branch.target,"data-branch-parent":branch.from,"data-cardinal-directions":directions.join(" ")};
    if(branch.edge.links.some(link=>link.passage))attrs.class+=" zone-passage-link";
    if(oneWay){const id=`atlas-arrow-${mapContainer.id||"map"}-${scope}`;
      if(!canvas.querySelector("defs")){const defs=svgElement("defs"),marker=svgElement("marker",{id,viewBox:"0 0 8 8",refX:8,refY:4,markerWidth:6,markerHeight:6,orient:"auto"});marker.append(svgElement("path",{d:"M0 0L8 4L0 8z",class:"atlas-direction-arrow"}));defs.append(marker);canvas.append(defs);}
      attrs["marker-end"]=`url(#${id})`;attrs.class+=" one-way-route";
    }
    const line=svgElement("path",attrs);line.append(svgElement("title",{},[...branch.edge.links.map(link=>link.name).filter(Boolean),...directions.map(direction=>"Sortie "+direction),...(oneWay?["Sens unique"]:[])].join(" · ")));canvas.append(line);
    if(directions.length){
      const middle=points[Math.floor(points.length/2)],labels={Nord:"N",Est:"E",Sud:"S",Ouest:"O"};
      canvas.append(svgElement("text",{x:middle[0],y:middle[1]-10,class:"atlas-route-cardinal","aria-label":"Direction cardinale"},directions.map(direction=>labels[direction]).join("·")));
    }
  }
  function mapLabel(canvas,x,y,name,extraClass=""){
    const text=svgElement("text",{x,y,class:"place-label "+extraClass}),lines=[""];
    for(const word of name.split(/\s+/)){if(lines.at(-1).length+word.length>26&&lines.at(-1))lines.push("");lines[lines.length-1]+=(lines.at(-1)?" ":"")+word;}
    lines.forEach((line,index)=>text.append(svgElement("tspan",{x,dy:index?21:0},line)));canvas.append(text);
  }
  function references(canvas,layout,items,onChoose){
    for(const reference of layout.references){const target=items.find(point=>point.id===reference.target);if(!target)continue;const {x,y}=layout.positions.get(reference.id);
      const node=svgElement("g",{class:"map-node atlas-reference",role:"button",tabindex:0,"data-map-reference":reference.target,"aria-label":"Accès vers "+target.name});
      node.append(svgElement("circle",{cx:x,cy:y,r:14}),svgElement("text",{x,y:y+5,class:"point-icon"},"↪"));mapLabel(node,x,y+27,"Accès vers "+target.name);
      const choose=()=>{onChoose(target);focusAtlasLocation(mapContainer,target.id);};node.onclick=event=>{event.stopPropagation();choose();};node.onkeydown=event=>{if(["Enter"," "].includes(event.key)){event.preventDefault();choose();}};canvas.append(node);
    }
  }
  const generalPositions=new Map(places.map((place,index)=>[place.id,{
    x:Number.isFinite(place.x)?place.x:70+index*220,
    y:Number.isFinite(place.y)?place.y:300
  }]));
  const generalWidth=Math.max(610,...[...generalPositions.values()].map(point=>point.x+190));
  const generalHeight=Math.max(260,...[...generalPositions.values()].map(point=>point.y+120));
  const svg=svgElement("svg",{viewBox:`0 0 ${generalWidth} ${generalHeight}`,role:"group","aria-label":"Carte générale du monde connu, orientée au nord et positionnée selon le plan du Builder",class:"zone-map"});
  const compass=svgElement("g",{class:"atlas-compass","aria-label":"Orientation cardinale"});
  compass.append(svgElement("circle",{cx:70,cy:70,r:28}),svgElement("path",{d:"M70 34V106M34 70H106"}));
  for(const [label,x,y] of [["N",70,22],["E",118,75],["S",70,128],["O",22,75]])compass.append(svgElement("text",{x,y,class:"atlas-compass-label"},label));
  compass.append(svgElement("path",{d:"M70 39L65 52L70 48L75 52Z",class:"atlas-compass-north"}));
  svg.append(compass);
  const routeGroups=new Map();
  for(const route of world.routes){
    const key=[route.from,route.to].sort().join(":");
    if(!routeGroups.has(key))routeGroups.set(key,[]);
    routeGroups.get(key).push(route);
  }
  const cardinalLabels={Nord:"N",Est:"E",Sud:"S",Ouest:"O"};
  let routeMarker=null;
  for(const route of world.routes){
    const from=generalPositions.get(route.from),to=generalPositions.get(route.to);
    if(!from||!to||route.from===route.to)continue;
    const siblings=routeGroups.get([route.from,route.to].sort().join(":"));
    const lane=siblings.indexOf(route),offset=(lane-(siblings.length-1)/2)*26;
    const dx=to.x-from.x,dy=to.y-from.y,length=Math.hypot(dx,dy)||1;
    const control={x:(from.x+to.x)/2-dy/length*offset,y:(from.y+to.y)/2+dx/length*offset};
    const hasPhysicalReverse=world.routes.some(other=>other!==route&&other.from===route.to&&other.to===route.from);
    const oneWay=route.bidirectional===false&&!hasPhysicalReverse;
    const path=svgElement("path",{
      d:`M${from.x} ${from.y} Q${control.x} ${control.y} ${to.x} ${to.y}`,
      class:"known-route atlas-branch"+(route.kind==="passage"?" zone-passage-link":"")+(oneWay?" one-way-route":""),
      "data-route-id":route.id,
      "data-route-from":route.from,
      "data-route-to":route.to,
      "data-cardinal-directions":route.direction||""
    });
    if(oneWay){
      if(!routeMarker){
        const id=`atlas-arrow-${mapContainer.id||"map"}-general`;
        const defs=svgElement("defs"),marker=svgElement("marker",{id,viewBox:"0 0 8 8",refX:8,refY:4,markerWidth:6,markerHeight:6,orient:"auto"});
        marker.append(svgElement("path",{d:"M0 0L8 4L0 8z",class:"atlas-direction-arrow"}));defs.append(marker);svg.append(defs);routeMarker=`url(#${id})`;
      }
      path.setAttribute("marker-end",routeMarker);
    }
    const direction=route.direction? "Sortie "+route.direction:"Direction non renseignée";
    path.append(svgElement("title",{},[route.name,direction,oneWay?"Sens unique":""].filter(Boolean).join(" · ")));
    svg.append(path);
    if(route.direction){
      const labelX=.25*from.x+.5*control.x+.25*to.x;
      const labelY=.25*from.y+.5*control.y+.25*to.y-10;
      svg.append(svgElement("text",{x:labelX,y:labelY,class:"atlas-route-cardinal","aria-label":"Direction cardinale"},cardinalLabels[route.direction]));
    }
    if(adventure.position===route.id){
      const t=worldRoutePosition(adventure,route),remaining=1-t;
      const x=remaining*remaining*from.x+2*remaining*t*control.x+t*t*to.x;
      const y=remaining*remaining*from.y+2*remaining*t*control.y+t*t*to.y;
      svg.append(svgElement("circle",{cx:x,cy:y,r:8,class:"visited-node world-traveller","data-route":route.id}));
      svg.append(svgElement("text",{x,y:y-20,class:"place-label"},"Vous êtes ici"));
    }
  }
  const chooseZone=p=>{mapPlace=p.id;mapPoint="";activeWorldMap="detail:"+p.id;keepMapOpen();};
  for (const original of places) {
    const p={...original,...generalPositions.get(original.id)};
    const group = svgElement("g", {role: "button", tabindex: "0", "aria-label": `${p.name}, ${mapKnowledgeText(p)}`, "aria-pressed": String(p.id === mapPlace), class: "map-node", "data-destination": p.id});
    group.append(svgElement("circle", {cx: p.x, cy: p.y, r: p.id === world.current ? 15 : 11, class: p.visited ? "visited-node" : p.knowledge === "reported" ? "known-node" : "unknown-node"}));
    if(p.points.some(point=>atlasPointKind(point)==="coach")){group.dataset.service="coach";group.append(svgElement("text",{x:p.x,y:p.y+5,class:"point-icon"},"♞"));}
    mapLabel(group,p.x,p.y+29,p.name);
    if (p.id === world.current && !world.routes.some(r => r.id === adventure.position)) group.append(svgElement("text", {x: p.x, y: p.y - 24, class: "place-label"}, "Vous êtes ici"));
    const choose = () => chooseZone(p);
    group.onclick = event => {event.stopPropagation();choose();};
    if(p.id===world.current)group.setAttribute("aria-current","location");
    group.ondblclick = () => requestTravel(p.id);
    group.onkeydown = event => { if (["Enter", " "].includes(event.key)) { event.preventDefault(); choose(); } };
    svg.append(group);
  }
  for (const member of socialState?.team?.members || []) {
    if (!member.online || member.in_inn || member.player_id === me.id) continue;
    const place = generalPositions.get(member.zone);
    if (!place) continue;
    const group = svgElement("g", {class: "world-player world-ally", "data-ally": member.player_id});
    group.append(svgElement("circle", {cx: place.x + 24, cy: place.y - 12, r: 8}));
    group.append(svgElement("text", {x: place.x + 24, y: place.y - 28, class: "place-label"}, member.name));
    group.append(svgElement("title", {}, `${member.name} · ${member.location} · serveur ${member.realm}`));
    svg.append(group);
  }
  if (mapMarker) {
    const marker = world.objectives.find(m => m.zone === mapMarker.zone && m.point === mapMarker.point);
    const position=marker&&generalPositions.get(marker.zone);
    if (position) svg.append(svgElement("circle", {cx: position.x, cy: position.y, r: 24, class: "objective-ring", "aria-label": "Objectif à découvrir ou rejoindre"}));
  }
  svg.dataset.map = "general";
  let measure = null;
  if (typeof globalThis.CanvasRenderingContext2D === "function") {
    const context = document.createElement("canvas").getContext("2d");
    if (context) {
      context.font = "600 22px system-ui, sans-serif";
      measure = text => context.measureText(text).width + 4;
    }
  }
  svg.setAttribute("viewBox", atlasOverviewBounds(svg, generalWidth, generalHeight, measure).join(" "));
  const worldMapNodes = [atlasNavigation(mapContainer,adventure,place,overview,{selectPoint:choosePoint,visitPoint,locked}),...(overview ? [mountWorldMap(svg, mapContainer)] : [])];
  {
    const passages=place.passages||[],localNodes=[{id:place.id},...place.points,...passages.map(passage=>({...passage,id:"atlas-passage:"+passage.id}))],links=[];
    for(const point of localNodes)for(const destination of world.graph[point.id]||[])links.push({from:point.id,to:destination,bidirectional:false});
    for(const passage of passages)links.push({from:passage.source,to:"atlas-passage:"+passage.id,bidirectional:false,passage:true});
    const layout=atlasBranchLayout(localNodes,links,place.id),positions=layout.positions;
    const entry = [positions.get(place.id).x,positions.get(place.id).y];
    const crossings=passages.map(passage=>({...passage,...positions.get("atlas-passage:"+passage.id)}));
    const localPoints = [...positions.values()];
    const localLeft = Math.min(0,...localPoints.map(point=>point.x-150)), localTop = Math.min(0,...localPoints.map(point=>point.y-45));
    const localRight = Math.max(610,...localPoints.map(point=>point.x+150)), localBottom = Math.max(220,...localPoints.map(point=>point.y+70));
    const local = svgElement("svg", {viewBox: `${localLeft} ${localTop} ${localRight-localLeft} ${localBottom-localTop}`, role: "group", "aria-label": `Points de ${place.name}`, class: "zone-map"});
    local.append(svgElement("text", {x: (localLeft+localRight) / 2, y: localTop+20, class: "place-label"}, `Plan de ${place.name}`));
    local.append(svgElement("circle", {cx: entry[0], cy: entry[1], r: 10, class: "visited-node", "data-atlas-entry":place.id}));
    local.append(svgElement("text", {x: entry[0], y: entry[1] + 28, class: "place-label"}, "Entrée"));
    if (adventure.position === place.id) local.append(svgElement("text", {x: entry[0], y: entry[1] - 25, class: "place-label"}, "Vous êtes ici"));
    for(const branch of layout.branches)routeBranch(local,branch,positions,"detail");
    references(local,layout,place.points,choosePoint);
    place.points.forEach(point => {
      const {x, y} = positions.get(point.id);
      const node = svgElement("g", {role: "button", tabindex: "0", "aria-label": `${point.name} · ${point.type}`, "data-point": point.id, "data-map-kind":atlasPointKind(point), "aria-pressed":String(point.id===mapPoint),class: "map-node"});
      node.append(svgElement("circle", {cx: x, cy: y, r: adventure.position === point.id ? 17 : 14, class: "visited-node"}));
      node.append(svgElement("text", {x, y: y + 5, class: "point-icon"}, atlasPointIcon(point)));
      const label = svgElement("text", {x, y: y + 25, class: "place-label"});
      const lines = [""];
      for (const word of point.name.split(/\s+/)) {
        if (lines.at(-1).length + word.length > 24 && lines.at(-1)) lines.push("");
        lines[lines.length - 1] += `${lines.at(-1) ? " " : ""}${word}`;
      }
      lines.forEach((line, index) => label.append(svgElement("tspan", {x, dy: index ? 22 : 0}, line)));
      node.append(label, svgElement("title", {}, point.name));
      if (mapMarker?.zone === place.id && mapMarker.point === point.id) node.append(svgElement("circle", {cx: x, cy: y, r: 23, class: "objective-ring"}));
      if (adventure.position === point.id) node.append(svgElement("text", {x, y: y - 25, class: "place-label"}, "Vous êtes ici"));
      const choose = () => choosePoint(point);
      node.onclick = choose;
      node.ondblclick = () => visitPoint(point);
      node.onkeydown = event => { if (["Enter", " "].includes(event.key)) { event.preventDefault(); choose(); } };
      local.append(node);
    });
    for(const passage of crossings) {
      const node=svgElement("g",{class:"map-node zone-passage",role:"button",tabindex:"0","data-zone-passage":passage.id,"aria-label":`${passage.source_name} : passage vers ${passage.zone_name}`});
      node.append(svgElement("circle",{cx:passage.x,cy:passage.y,r:13}),svgElement("text",{x:passage.x,y:passage.y+5,class:"point-icon"},"↗"));
      mapLabel(node,passage.x,passage.y+30,passage.zone_name);
      node.append(svgElement("title",{},`${passage.name} — cliquer pour rejoindre cette sortie à pied.`));
      node.onclick=()=>navigateZonePassage(adventure,me,passage);
      node.onkeydown=event=>{if(["Enter"," "].includes(event.key)){event.preventDefault();navigateZonePassage(adventure,me,passage);}};
      local.append(node);
    }
    local.dataset.map = `detail:${place.id}`;
    worldMapNodes.push(mountWorldMap(local, mapContainer));
  }
  for (const child of [...mapContainer.children]) if (!worldMapNodes.includes(child)) child.remove();
  worldMapNodes[0].applyMapLevel();
  paragraphs("place-details", [`${place.name} · ${place.type} · ${place.id === world.current ? "vous êtes ici" : place.visited ? "déjà visité" : "encore non visité"}`, place.description,...(place.passages?.length?["● Rouge : passage vers une autre zone. Cliquez pour rejoindre la sortie depuis sa carte de départ."]:[])]);
  $("map-routes").replaceChildren();
  for (const route of world.routes.filter(r => r.from === place.id || r.to === place.id)) {
    const p = document.createElement("p");
    const duration = route.kind === "passage" ? "Passage immédiat" : `${(route.duration_real_seconds ?? route.distance_km / 6 * 3600 / 3).toFixed(1)} s réelles de trajet`;
    p.textContent = `${route.name} · ${duration} : ${route.from_map_name || places.find(p => p.id === route.from).name} ${route.bidirectional === false ? "→" : "↔"} ${route.to_map_name || places.find(p => p.id === route.to).name}`;
    $("map-routes").append(p);

  }
  $("map-points").replaceChildren();
  $("point-actions").replaceChildren();
  for (const point of place.points) {
    const button = document.createElement("button");
    button.textContent = point.name;
    button.className = "secondary";
    button.setAttribute("aria-pressed", String(point.id === mapPoint));
    button.addEventListener("click", () => choosePoint(point));
    $("map-points").append(button);
  }
  const point = place.points.find(p => p.id === mapPoint);
  paragraphs("point-details", point ? [`${point.name} · ${point.type}${adventure.position === point.id ? " · Vous êtes ici" : ""}`, point.description, point.locked_reason || (point.action ? "Une interaction est disponible ici." : adventure.mob ? "Terminez le combat pour interagir avec les lieux." : "Aucune interaction disponible à cette étape.")] : [place.points.length ? "Sélectionnez un point pour consulter ses détails et interactions." : "Les points de ce lieu seront révélés lors de votre visite."]);
  if (!locked && point && (adventure.position !== point.id || adventure.moving) && point.id !== "leon") {
    const move = document.createElement("button");
    move.textContent = "Se déplacer à ce point";
    move.disabled = busy;
    move.addEventListener("click", () => requestTravel(point.id, point.name, place.id));
    $("point-actions").append(move);
  }
  if (!locked && (place.id !== world.current || adventure.moving) && !world.routes.some(route => route.destination === place.id)) {
    const move = document.createElement("button");
    move.textContent = `Rejoindre ${place.name}`;
    move.disabled = busy;
    move.addEventListener("click", () => requestTravel(place.id, place.name, place.id));
    $("map-routes").append(move);
  }
  const nearbyPoint = point && (adventure.field_interactions || []).find(site => site.id === point.id);
  if (!locked && nearbyPoint?.dialogue) {
    const talk = document.createElement("button");
    talk.textContent = `Parler à ${nearbyPoint.name}`;
    talk.disabled = busy;
    talk.addEventListener("click", () => tutorialCommand("talk", {npc: nearbyPoint.id}));
    $("point-actions").append(talk);
  }
  if (!locked && point?.action) {
    const button = document.createElement("button");
    button.textContent = point.action === "explore" ? "Explorer ce point" : point.action === "dialogue" ? "Parler" : "Ouvrir la forge";
    button.disabled = busy;
    button.addEventListener("click", () => point.action === "explore" ? tutorialCommand("explore") : point.action === "dialogue" ? tutorialCommand("talk", {npc: point.id}) : showView("craft"));
    $("point-actions").append(button);
  }
}
function renderBestiary(adventure) {
  const bestiary = adventure.world?.bestiary || [];
  const damageTypes = {PHYSICAL: "physique", MAGIC: "magique", SACRED: "sacré"};
  const selectedMap = $("bestiary-map").value;
  const maps = [...new Map(bestiary.flatMap(m => m.spawn_maps || []).map(m => [m.id, m])).values()];
  syncSelectOptions($("bestiary-map"), [["", "Toutes les cartes découvertes"], ...maps.map(map => [map.id, map.name])], selectedMap);
  $("bestiary-sort-label").hidden = bestiary.length < 2;
  const query = $("bestiary-search").value.trim().toLocaleLowerCase();
  const map = $("bestiary-map").value, sort = $("bestiary-sort").value;
  const filtered = bestiary.filter(m => (!map || (m.spawn_maps || []).some(p => p.id === map)) && `${m.name} ${[...m.loot,...(m.rare_loot||[])].map(p => `${p.item} ${adventure.material_names?.[p.item]||""}`).join(" ")}`.toLocaleLowerCase().includes(query)).sort((a,b)=>a.name.localeCompare(b.name)*(sort==="desc"?-1:1));
  if(bestiarySelection.session!==session.id){bestiarySelection.session=session.id;bestiarySelection.id="";}
  if(!filtered.some(mob=>mob.id===bestiarySelection.id))bestiarySelection.id=filtered[0]?.id||"";
  if (!sectionChanged("bestiary", [session.id, bestiary, map, query, sort, adventure.sprites,adventure.material_names,adventure.players?.find(player=>player.id===session.me)?.market,bestiarySelection.id,bestiaryDisplay])) return;
  $("bestiary-count").textContent=`${filtered.length} / ${bestiary.length} créatures`;
  const root=$("bestiary-details");
  root.querySelector(".bestiary-model3d")?.preview3D?.dispose();
  if (!bestiary.length || !filtered.length) {
    root.replaceChildren(menuNode("p","atlas-empty",bestiary.length?"Aucune créature découverte ne correspond à ces filtres.":"Aucun monstre rencontré. Le bestiaire se complète à chaque découverte."));return;
  }
  const portrait=mob=>adventure.sprites&&typeof spriteThumbnail==="function"?spriteThumbnail(adventure,[`mob:${mob.id}`])||menuIcon("beast"):menuIcon("beast");
  const mob=filtered.find(mob=>mob.id===bestiarySelection.id),layout=menuNode("div","bestiary-layout"),card=menuNode("article","bestiary-selected");card.dataset.mob=mob.id;card.setAttribute("aria-labelledby","bestiary-selected-name");
  const modes=menuNode("div","bestiary-preview-modes");modes.setAttribute("aria-label","Affichage de la créature");
  for(const [value,label] of [["2d","Sprite 2D"],["3d","Modèle 3D"]]){const button=menuNode("button","",label);button.type="button";button.dataset.bestiaryMode=value;button.setAttribute("aria-pressed",String(bestiaryDisplay===value));button.onclick=()=>{bestiaryDisplay=value;try{localStorage.setItem("rpg-bestiary-display",value);}catch(_error){}renderBestiary(adventure);root.querySelector(`[data-bestiary-mode="${value}"]`)?.focus({preventScroll:true});};modes.append(button);}card.append(modes);
  const hero=menuNode("div","bestiary-hero"),image=menuNode("div","bestiary-large-portrait");
  let modelPreview=null;if(bestiaryDisplay==="3d"){const sprites=adventure.sprites||{},target=`mob:${mob.id}`,id=sprites.bindings?.[target];if(id)modelPreview=globalThis.RPGScene3D?.preview(image,{id,target,weapon:sprites.equipment?.[target]||"",color:sprites.colors?.[target]||sprites.assets?.[id]?.palette?.[3]});}
  if(!modelPreview){image.append(portrait(mob));if(bestiaryDisplay==="3d")image.append(menuNode("p","muted","Aperçu 3D indisponible : sprite 2D affiché."));}
  const intro=menuNode("div","bestiary-intro"),name=menuNode("h4","",mob.name);name.id="bestiary-selected-name";
  intro.append(menuNode("p","atlas-eyebrow","Créature sélectionnée"),name,menuBadge(`Rang ${mob.rank??"inconnu"}`,"badge-amber"),menuNode("p","",mob.description));
  if(mob.knowledge){const known=mob.knowledge;intro.append(menuNode("p","bestiary-knowledge",`Connaissance : ${["Découverte","Premières notes","Familier","Étudié"][known.level]} · ${known.kills} élimination(s)${known.next_kills?` · prochain palier à ${known.next_kills}`:""}${known.purchased?" · Relevés de guilde acquis":""}`));}
  hero.append(image,intro);card.append(hero);
  const stats=menuNode("dl","bestiary-stat-grid");
  for(const [label,value]of [["PV de référence",mob.hp.hunt],["Première rencontre",mob.hp.first_encounter==null?null:`${mob.hp.first_encounter} PV`],["Force",mob.stats.force],["Endurance",mob.stats.endurance],["Intelligence",mob.stats.intelligence],["Sagesse",mob.stats.sagesse]]){const tile=menuNode("div");tile.append(menuNode("dt","",label),menuNode("dd","",value??"Inconnu"));stats.append(tile);}card.append(stats);
  const affinities=menuNode("div","bestiary-affinity-grid");
  for(const [label,values,cls]of [["Faiblesses",mob.weaknesses,"badge-green"],["Résistances",mob.resistances,"badge-amber"]]){const group=menuNode("section");group.append(menuNode("h5","",label));for(const value of values)group.append(menuBadge(damageTypes[value]||value,cls));if(!values.length)group.append(menuNode("p","muted","Aucune connue"));affinities.append(group);}card.append(affinities);
  const info=menuNode("div","bestiary-information");
  const section=title=>{const node=menuNode("section");node.append(menuNode("h5","",title));info.append(node);return node;};
  const attack=section("Attaques & capacités");attack.append(menuNode("p","",`${mob.attack_name||(mob.knowledge?"Attaque encore inconnue":"Attaque classique")}${mob.attack_range==null?"":` · portée ${mob.attack_range} cases · ligne de vue requise`}`));
  for(const ability of mob.abilities||[])attack.append(menuNode("p","",`${ability.name} · niveau ${ability.level}${ability.description?` · ${ability.description}`:""}`));
  if(mob.knowledge&&!mob.abilities?.length)attack.append(menuNode("p","muted","Aucune capacité encore observée ou renseignée."));
  const loot=section("Butin de victoire"),lootList=menuNode("ul","bestiary-loot");
  for(const item of mob.loot)lootList.append(menuNode("li","",`${adventure.material_names?.[item.item]||item.item} · ${item.quantity}${item.max_quantity!=null&&item.max_quantity!==item.quantity?`–${item.max_quantity}`:""} · ${item.chance==null?"chance encore inconnue":`${(item.chance*100).toFixed(1)} %`}${item.attempts==null?"":` · ${item.attempts} tirage(s)`}${lootValueText(adventure,item.item)}`));
  if(!mob.loot.length)lootList.append(menuNode("li","","Aucun matériau de victoire connu"));loot.append(lootList);
  const rare=section("Dépeçage · matériaux rares");for(const item of mob.rare_loot||[])rare.append(menuNode("p","",`${adventure.material_names?.[item.item]||item.item} · ${item.min}–${item.max} par réussite · ${(item.chance*100).toFixed(1)} % · ${item.attempts} tirage(s)${lootValueText(adventure,item.item)}`));if(!mob.rare_loot?.length)rare.append(menuNode("p","muted","Aucun matériau rare connu"));
  const habitats=section("Habitats découverts");habitats.append(menuNode("p","",[...(mob.spawn_maps||[])].sort((a,b)=>a.name.localeCompare(b.name)).map(place=>place.name).join(", ")||"Aucun habitat découvert"));
  const behavior=section("Comportement");behavior.append(menuNode("p","",mob.behavior||"Comportement encore à étudier."));
  if(mob.materials_usage){const usage=section("Utilisation des matériaux");usage.append(menuNode("p","",mob.materials_usage));}
  card.append(info,menuNode("p","bestiary-reference-note","Valeurs de référence du catalogue : les caractéristiques en combat évoluent avec le niveau."));
  const rail=menuNode("aside","bestiary-rail");rail.setAttribute("aria-label","Autres créatures découvertes");rail.append(menuNode("h4","atlas-section-title","Les créatures"));
  const entries=menuNode("div","bestiary-entries");
  for(const entry of filtered){
    const button=menuNode("button","bestiary-entry");button.type="button";button.dataset.mob=entry.id;button.setAttribute("aria-pressed",String(entry.id===mob.id));button.setAttribute("aria-label",`Afficher ${entry.name}`);
    const thumbnail=menuNode("span","bestiary-entry-portrait"),text=menuNode("span","bestiary-entry-copy");thumbnail.append(portrait(entry));text.append(menuNode("strong","",entry.name),menuNode("small","",`Rang ${entry.rank??"inconnu"}`));button.append(thumbnail,text);
    button.onclick=()=>{bestiarySelection.id=entry.id;renderBestiary(adventure);[...root.querySelectorAll(".bestiary-entry")].find(node=>node.dataset.mob===entry.id)?.focus({preventScroll:true});};entries.append(button);
  }
  rail.append(entries);layout.append(card,rail);root.replaceChildren(layout);
  globalThis.RPGJournal?.refresh();
}
function toggleGameMenu(open = $("game-menu-items").hidden) {
  $("game-menu-items").hidden = !open;
  $("game-menu-toggle").setAttribute("aria-expanded", String(open));
  document.body.classList.toggle("gear-menu-open",open);
}
function openForge() {
  if (!session?.tutorial) return;
  renderGame(session.tutorial);
  $("forge-feedback").textContent = "";
  if (!$("craft-view").open) $("craft-view").showModal();
}
function showView(view, {toggle = true} = {}) {
  globalThis.RPGTutorialGuide?.record("view",{view});
  if (view === "craft") return tutorialCommand("talk", {npc: "forge"});
  toggleGameMenu(false);
  if (toggle && currentView === view && document.body.classList.contains("hud-menu-open")) {document.body.classList.remove("hud-menu-open");currentView = "map";if(session?.tutorial) renderGame(session.tutorial);return;}
  if (["social", "options", "stats", "equipment", "inventory", "quest", "map", "bestiary", "achievements", "guide", "biography"].includes(view)) currentView = view;
  document.body.classList.toggle("hud-menu-open", Boolean(session?.tutorial));
  renderSocial();
  if (session && session.tutorial) renderGame(session.tutorial);
  const frame=document.querySelector(".adventure-grid");if(frame)frame.scrollTop=0;
  const heading=$(view==="map"?"region-view":`${view}-view`)?.querySelector(".atlas-heading h3");
  if(heading){heading.tabIndex=-1;heading.focus({preventScroll:true});}
}

function renderEndgame(adventure) {
  const contracts = adventure.endgame || [];
  $("endgame-contracts").hidden = !contracts.length;
  if (!sectionChanged("endgame", [session.id, contracts, busy, Boolean(adventure.battle), Boolean(adventure.transit)])) return;
  $("endgame-list").replaceChildren();
  for (const contract of contracts) {
    const row = document.createElement("article");
    row.dataset.endgameId = contract.id;
    const description = document.createElement("p");
    const status = {locked: `Verrouillé · tutoriel terminé et niveau ${contract.min_level} requis`, active: "En cours", claimable: "Récompense disponible", completed: "Accompli"}[contract.status];
    description.textContent = `${contract.name} · ${contract.progress}/${contract.count} · ${questRewardText(contract)} · ${contract.repeatable ? "Répétable" : "Unique"} · ${status}`;
    row.append(description);
    if (contract.status === "claimable") {
      const claim = document.createElement("button");
      claim.textContent = "Recevoir la récompense";
      claim.disabled = busy || Boolean(adventure.battle) || Boolean(adventure.transit);
      claim.onclick = () => tutorialCommand("endgame_claim", {challenge: contract.id});
      row.append(claim);
    }
    $("endgame-list").append(row);
  }
}

function coachArtwork() {
  return `<span id="journey-coach" hidden><svg viewBox="0 0 260 130" role="img" aria-label="Un cheval tire une diligence">
    <g class="coach-body"><path d="M22 38h86l8 55H16z" fill="#683c35" stroke="#e4bc72" stroke-width="3"/><path d="M20 37q40-30 88 0" fill="#302d36" stroke="#e4bc72" stroke-width="4"/><path d="M30 45h26v25H29zm40 0h26l3 25H70z" fill="#99c5cd" stroke="#d8b36c" stroke-width="3"/><path d="M62 42v48m-43-9h94" stroke="#dab16b" stroke-width="3"/><path d="M109 68h23v20h-18" fill="#8c6342"/><circle cx="121" cy="47" r="7" fill="#d4ac8b"/><path d="M119 54l11 18h-15" fill="#344d56"/><path d="M126 56l55 12" stroke="#d6bd88" stroke-width="2"/></g>
    <g class="coach-wheel rear-wheel"><circle cx="36" cy="100" r="22"/><path d="M14 100h44m-22-22v44m-16-38l32 32m0-32l-32 32"/></g>
    <g class="coach-wheel front-wheel"><circle cx="100" cy="100" r="19"/><path d="M81 100h38m-19-19v38m-14-33l28 28m0-28l-28 28"/></g>
    <path d="M118 88l76-10" stroke="#cba96a" stroke-width="4"/>
    <g class="coach-horse"><path d="M165 77l-9 35m21-34l8 34" class="horse-leg rear"/><path d="M207 77l-7 35m14-35l14 34" class="horse-leg front"/><path d="M163 56q18-14 46 0l8-28 14-9 13 12-5 19-15 1-7 28q-30 16-55-1z" fill="#b58a61" stroke="#573d32" stroke-width="3"/><path d="M215 31l6-15 6 6m-63 35q-18-10-24 11m74-17l9-25" stroke="#302c2b" stroke-width="7" fill="none"/><circle cx="235" cy="33" r="2" fill="#161d23"/><path d="M226 45l16-5m-65 13v32" stroke="#e5bf75" stroke-width="4"/></g>
    </svg><span>En route</span></span>`;
}
function renderCoachStations(adventure) {
  let panel=$("coach-view");
  if (!panel) { panel=document.createElement("section");panel.id="coach-view";panel.setAttribute("aria-label","Diligences");$("battle").append(panel); }
  const stop=adventure.coaches?.nearby?.[0];
  panel.hidden=!stop || adventure.moving;
  if(panel.hidden){panel.coachQuote=null;panel.coachSignature=null;return;}
  const wallet=adventure.coaches.wallet_bronze;
  const available=route=>Number.isSafeInteger(route.fare_bronze)&&route.fare_bronze>0&&(wallet>=route.fare_bronze||route.sponsored);
  const cost=route=>wallet>=route.fare_bronze?route.fare_bronze:route.sponsored?0:route.fare_bronze;
  const quote=panel.coachQuote;
  if(quote&&(quote.session!==session.id||quote.station!==stop.id||!stop.routes.some(route=>route.id===quote.route&&cost(route)===quote.cost)))panel.coachQuote=null;
  const signature=JSON.stringify([session.id,stop,wallet,adventure.coaches.locked_reason,busy,panel.coachQuote]);
  if(panel.coachSignature===signature)return;
  panel.coachSignature=signature;panel.replaceChildren();
  const title=document.createElement("h3");title.textContent=stop.name;panel.append(title);
  const info=document.createElement("p");info.textContent=stop.boarding?`Choisissez votre destination. Vous payez pour le groupe. Monnaie sur soi : ${moneyText(wallet)}.`:"Dépose uniquement — aucune diligence ne repart de cet arrêt.";panel.append(info);
  for(const route of stop.routes) {
    const button=document.createElement("button");button.type="button";button.dataset.coachRoute=route.id;
    button.textContent=`${route.destination} · ${route.duration_seconds} s · ${moneyText(route.fare_bronze)}${route.arrival_only?" · dépose uniquement":""}${route.sponsored&&cost(route)===0?" · financé par un tiers":available(route)?"":" · fonds insuffisants"}`;
    button.disabled=busy||Boolean(adventure.coaches.locked_reason)||!available(route);
    button.onclick=()=>{panel.coachQuote={session:session.id,station:stop.id,route:route.id,cost:cost(route)};renderCoachStations(adventure);};panel.append(button);
  }
  const selected=stop.routes.find(route=>route.id===panel.coachQuote?.route);
  if(selected){
    const confirm=document.createElement("button");confirm.type="button";confirm.dataset.coachConfirm=selected.id;
    confirm.textContent=cost(selected)===0?`Accepter le financement de ${moneyText(selected.fare_bronze)} et monter vers ${selected.destination}`:`Payer ${moneyText(selected.fare_bronze)} et monter vers ${selected.destination}`;
    confirm.disabled=busy||Boolean(adventure.coaches.locked_reason)||!available(selected);
    confirm.onclick=()=>{panel.coachQuote=null;renderCoachStations(adventure);globalThis.RPGMotion?.set([0,0]);toggleGameMenu(false);tutorialCommand("coach",{station:stop.id,destination:selected.id,expected_cost:cost(selected)});};panel.append(confirm);
    const cancel=document.createElement("button");cancel.type="button";cancel.dataset.coachCancel="true";cancel.textContent="Annuler";cancel.onclick=()=>{panel.coachQuote=null;renderCoachStations(adventure);};panel.append(cancel);
  }
  if(adventure.coaches.locked_reason && stop.boarding) {const reason=document.createElement("p");reason.setAttribute("role","status");reason.textContent=adventure.coaches.locked_reason;panel.append(reason);}
}

function navigateZonePassage(adventure,me,passage) {
  if(busy||adventure.moving||!me)return;
  if(!adventure.battle||adventure.field_map!==passage.source)return message(`Rejoignez d’abord ${passage.source_name||"la carte de départ"} pour emprunter ce passage.`);
  if(me.hp<=0||me.stunned||me.casting)return message("Vous ne pouvez pas marcher pour le moment.");
  document.body.classList.remove("hud-menu-open");toggleGameMenu(false);
  moveControlled(adventure,me,passage.position);
}

function renderInnServices(adventure){
  let panel=$("inn-services");if(!panel){panel=document.createElement("section");panel.id="inn-services";$("npc-view").append(panel);}
  const data = adventure.inns;
  const me = adventure.players?.find(player => player.id === session.me);
  const staying = me?.fatigue?.activity === "inn";
  let leave = $("inn-leave-hud");
  if (!leave) {
    leave = menuNode("button", "", "Quitter l’auberge");
    leave.id = "inn-leave-hud";
    leave.type = "button";
    $("battle").append(leave);
  }
  leave.hidden = !staying;
  leave.disabled = busy;
  leave.onclick = () => tutorialCommand("inn", {
    inn: me.fatigue.inn_id,
    operation: "leave",
    payment: "auto",
    expected_cost: 0,
  });
  const inn = data?.nearby?.[0];
  panel.hidden = !inn || staying;
  if (panel.hidden) return;
  const days=Math.ceil(inn.remaining_game_seconds/data.day_game_seconds),choices=inn.payments||[inn.quote],previous=panel.querySelector("select")?.value;
  if(!sectionChanged("inn-services",[session.id,inn.id,days,choices,inn.sponsored,inn.active_respawn,inn.locked_reason,busy]))return;
  panel.replaceChildren();const heading=menuNode("h4","",inn.name),wallet=menuNode("p","",`Chambre : ${data.price_bronze} bronze pour ${data.days} jours en jeu.`),status=menuNode("p","",days?`Votre chambre reste disponible ${days} jour(s).`:"Aucune chambre active ici.");panel.append(heading,wallet,status);
  const label=menuNode("label","","Paiement et monnaie rendue"),select=document.createElement("select");select.id="inn-payment";
  for(const quote of choices){const option=document.createElement("option");option.value=quote.payment;option.textContent=`Payer ${moneyText(quote.paid_bronze)} → rendu ${moneyText(quote.change_bronze)} · coût ${moneyText(quote.cost_bronze)}${quote.reduced?" · tarif réduit":""}`;select.append(option);}select.value=choices.some(q=>q.payment===previous)?previous:inn.quote.payment;label.append(select);panel.append(label);
  const cost=menuNode("p","");cost.id="inn-cost";const showCost=()=>{cost.textContent=`Coût réellement débité : ${moneyText(choices.find(q=>q.payment===select.value)?.cost_bronze||0)}.`;};select.onchange=showCost;showCost();panel.append(cost);
  const actions=menuNode("div","actions");
  const act=(operation,quote=null)=>{globalThis.RPGMotion?.set([0,0]);return tutorialCommand("inn",{inn:inn.id,operation,payment:quote?.payment||"auto",expected_cost:quote?.cost_bronze||0});};
  const rent=menuNode("button","",days?`Prolonger de ${data.days} jours`:`Louer pour ${data.days} jours`);rent.type="button";rent.dataset.innAction="rent";rent.disabled=busy||Boolean(inn.locked_reason);rent.onclick=()=>act("rent",choices.find(q=>q.payment===select.value));actions.append(rent);
  if(inn.sponsored){const sponsored=menuNode("button","",`Accepter le financement de ${moneyText(data.price_bronze)} pour ${data.days} jours`);sponsored.type="button";sponsored.dataset.innAction="sponsored";sponsored.disabled=busy||Boolean(inn.locked_reason);sponsored.onclick=()=>act("rent",{payment:"sponsored",cost_bronze:0});actions.append(sponsored);}
  const rest=menuNode("button","","Se reposer dans sa chambre");rest.type="button";rest.dataset.innAction="rest";rest.disabled=busy||!days||Boolean(inn.locked_reason);rest.onclick=()=>act("rest");actions.append(rest);
  const bind=menuNode("button","",inn.active_respawn?"Point de réapparition actif":"Choisir ce point de réapparition");bind.type="button";bind.dataset.innAction="bind";bind.disabled=busy||inn.active_respawn||Boolean(inn.locked_reason);bind.onclick=()=>act("bind");actions.append(bind);panel.append(actions);
  panel.append(menuNode("p","muted","Un seul point de réapparition reste actif. Après la première auberge, le spawn de départ ne peut plus être sélectionné."));
  if(inn.locked_reason)panel.append(menuNode("p","",inn.locked_reason));
}
