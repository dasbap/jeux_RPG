"use strict";
(function(global){
 const MENUS=[
  ["stats","Personnage","head"],["equipment","Équipement","torso"],["inventory","Inventaire","waist"],
  ["quest","Quêtes","quest"],["biography","Biographie","quest"],["map","Cartes","map"],["bestiary","Bestiaire","beast"],
  ["achievements","Succès","star"],["social","Social","social"],["guide","Guide","quest"],["options","Options","settings"],
 ];
 global.createRpgJournal=function({document:doc,onNavigate,onClose,icon,describeEquipment,onInspectEquipment,onDiscard}={}){
  if(!doc)return null;
  const $=id=>doc.getElementById(id),make=(tag,cls,text)=>{const node=doc.createElement(tag);if(cls)node.className=cls;if(text!==undefined)node.textContent=text;return node;};
  let state={open:false,view:"map",id:null},history=[],skipHistory=false,returnFocus=null,activeRoot=null,selectedItem="",detailSignature="";
  const homes=new Map(),ports=new Map();
  const root=make("section","rpg-journal");root.id="rpg-journal";root.hidden=true;root.setAttribute("role","dialog");root.setAttribute("aria-modal","true");root.setAttribute("aria-labelledby","journal-caption");
  const controls=make("header","journal-controls"),backButton=make("button","journal-return","← Retour"),caption=make("span","journal-caption"),closeButton=make("button","journal-close","Fermer ×");
  caption.id="journal-caption";backButton.id="journal-back";closeButton.id="journal-close";backButton.type=closeButton.type="button";controls.append(backButton,caption,closeButton);
  const windowNode=make("div","journal-window"),context=make("nav","journal-context");context.id="journal-context";context.setAttribute("aria-label","Filtres et sous-pages du menu actif");
  const chips=make("div","journal-filter-chips"),native=make("div","journal-native-controls"),extras=make("div","journal-extra-controls");context.append(chips,native,extras);
  const left=make("nav","journal-bookmarks journal-bookmarks-left"),right=make("nav","journal-bookmarks journal-bookmarks-right");left.setAttribute("aria-label","Rubriques précédentes");right.setAttribute("aria-label","Rubrique active et suivantes");
  const content=make("div","journal-content");content.id="journal-content";windowNode.append(context,left,content,right);root.append(controls,windowNode);doc.body.append(root);
  const bookmarks=MENUS.map(([id,label,kind])=>{const button=make("button","journal-bookmark");button.type="button";button.dataset.journalView=id;button.setAttribute("aria-label",label);if(icon)button.append(icon(kind));button.append(make("span","",label));button.onclick=()=>onNavigate?.(id);return button;});

  if(!$("biography-view")){
   const biography=make("section","atlas-menu");biography.id="biography-view";biography.hidden=true;
   const past=make("section","journal-quest-detail");past.id="biography-past";
   const present=make("section","journal-quest-detail");present.id="biography-present";
   biography.append(past,present);doc.querySelector(".consultation")?.append(biography);
  }
  if(!$("guide-view")){
   const guide=make("section","atlas-menu");guide.id="guide-view";guide.hidden=true;
   guide.append(make("h3","","Guide"));
   const intro=make("section","journal-guide-intro");intro.id="journal-guide-intro";intro.append(make("h4","","Se repérer"),make("p","","Les marque-pages ouvrent les rubriques du journal. Les filtres et la recherche en haut changent avec la rubrique choisie."),make("h4","","Commandes"),make("p","","Les touches personnalisées et leurs réglages sont disponibles dans Options."));
   const settings=make("button","","Consulter les touches");settings.type="button";settings.onclick=()=>onNavigate?.("options");intro.append(settings);
   const live=make("section","journal-guide-live");live.id="journal-guide-live";live.append(make("h4","","Découverte de votre classe"));guide.append(intro,live);doc.querySelector(".consultation")?.append(guide);
  }
  if(!$("show-guide")){
   const button=make("button","secondary","Guide");button.id="show-guide";button.type="button";button.onclick=()=>onNavigate?.("guide");$("game-menu-items")?.append(button);
  }
  function remember(node){if(node&&!homes.has(node)){const anchor=doc.createComment("journal-original-position");node.before(anchor);homes.set(node,anchor);}}
  function restorePorts(){for(const [node,anchor]of ports){if(anchor.isConnected)anchor.replaceWith(node);else node.remove();}ports.clear();native.replaceChildren();extras.replaceChildren();chips.replaceChildren();}
  function port(node,target=native){
   if(!node)return;
   if(!ports.has(node)){const anchor=doc.createComment("journal-control-position");node.before(anchor);ports.set(node,anchor);}
   if(node.parentNode!==target)target.append(node);
  }
  function release(){
   restorePorts();
   if(activeRoot){const anchor=homes.get(activeRoot);if(anchor?.isConnected)anchor.after(activeRoot);activeRoot.classList.remove("journal-active-view");activeRoot=null;}
  }
  function close(notify=true){
   if(!state.open){root.hidden=true;return;}
   release();state.open=false;root.hidden=true;doc.body.classList.remove("journal-visible");history=[];
   if(notify)onClose?.();
   const target=returnFocus?.isConnected&&!returnFocus.closest("[hidden]")?returnFocus:$("game-menu-toggle");target?.focus?.({preventScroll:true});
  }
  function back(){if(!history.length)return close();const previous=history.pop();skipHistory=true;onNavigate?.(previous);}
  backButton.onclick=back;closeButton.onclick=()=>close();
  function leafs(viewNode){
   let l=viewNode.querySelector(":scope > .journal-leaf-left"),r=viewNode.querySelector(":scope > .journal-leaf-right");
   if(!l){l=make("div","journal-leaf journal-leaf-left");r=make("div","journal-leaf journal-leaf-right");viewNode.append(l,r);}
   return [l,r];
  }
  function distribute(view,viewNode){
   if(["equipment","map","bestiary"].includes(view))return;
   const [l,r]=leafs(viewNode);
   const rightIds=new Set({stats:["character-details"],inventory:["journal-inventory-detail"],quest:["quest-actions","endgame-contracts","journal-quest-detail"],social:["social-content","social-travel","social-status"],options:["audio-settings"],achievements:["achievement-titles"],guide:["journal-guide-live"],biography:["biography-present"]}[view]||[]);
   for(const node of [...viewNode.children]){
    if(node===l||node===r)continue;
    const toRight=rightIds.has(node.id)||(view==="achievements"&&node.classList.contains("table-scroll"))||(view==="options"&&node.tagName==="FIELDSET");(toRight?r:l).append(node);
   }
  }
  function nativeToolbar(view){
   if(view==="inventory")return $("inventory-search")?.closest(".atlas-toolbar");
   if(view==="equipment")return $("equipment-search")?.closest(".atlas-toolbar");
   if(view==="bestiary")return $("bestiary-filters");
   if(view==="quest")return $("quest-filters");
   return null;
  }
  function filterChips(select){
   const signature=JSON.stringify([...select.options].filter(o=>!o.hidden).map(o=>[o.value,o.textContent]));
   if(chips.dataset.signature!==signature){
    chips.replaceChildren();chips.dataset.signature=signature;
    for(const option of select.options){if(option.hidden)continue;const button=make("button","journal-filter",option.textContent);button.type="button";button.dataset.journalFilter=option.value||"all";button.onclick=()=>{select.value=option.value;select.dispatchEvent(new doc.defaultView.Event("change",{bubbles:true}));filterChips(select);};chips.append(button);}
   }
   chips.hidden=false;select.closest("label").classList.add("journal-native-select");
   for(const button of chips.children)button.setAttribute("aria-pressed",String((button.dataset.journalFilter==="all"?"":button.dataset.journalFilter)===select.value));
  }
  function mirrorControl(key,source,label){
   if(!source)return;
   let wrapper=extras.querySelector(`[data-journal-mirror="${key}"]`),control;
   if(!wrapper){wrapper=make("label","",label);wrapper.dataset.journalMirror=key;control=make(source.tagName.toLowerCase());if(source.tagName==="INPUT")control.type=source.type;control.setAttribute("aria-label",label);wrapper.append(control);extras.append(wrapper);}
   control=wrapper.querySelector("input,select");
   if(source.tagName==="SELECT"){
    const signature=source.innerHTML;if(control.dataset.signature!==signature){control.replaceChildren(...[...source.options].map(o=>o.cloneNode(true)));control.dataset.signature=signature;}
   }
   if(doc.activeElement!==control)control.value=source.value;
   control.oninput=control.onchange=event=>{source.value=control.value;source.dispatchEvent(new doc.defaultView.Event(event.type,{bubbles:true}));};
  }
  function mapControls(viewNode){
   const nav=viewNode.querySelector("[data-atlas-navigation]");if(!nav)return;
   if(!extras.querySelector(".journal-map-levels")){
    const levels=make("div","journal-map-levels");
    for(const [selector,label]of [["[data-atlas-world]","Monde"],["[data-atlas-detail]","Détail de la zone"]]){const button=make("button","journal-filter",label);button.type="button";button.dataset.selector=selector;button.onclick=()=>{viewNode.querySelector(`[data-atlas-navigation] ${selector}`)?.click();mapControls(viewNode);};levels.append(button);}extras.prepend(levels);
   }
   for(const button of extras.querySelectorAll("[data-selector]")){const source=nav.querySelector(button.dataset.selector);button.disabled=Boolean(source?.disabled);button.setAttribute("aria-pressed",source?.getAttribute("aria-pressed")||"false");}
   mirrorControl("zone",nav.querySelector("[data-atlas-zone]"),"Zone");mirrorControl("point",nav.querySelector("[data-atlas-search]"),"Rechercher un lieu");mirrorControl("kind",nav.querySelector("[data-atlas-filter]"),"Points");
  }
  function bestiaryLayout(viewNode){
   const card=viewNode.querySelector(".bestiary-selected");if(!card)return;
   let l=card.querySelector(".journal-bestiary-left");
   if(!l){const r=make("div","journal-leaf journal-bestiary-right");l=make("div","journal-leaf journal-bestiary-left");
    for(const node of [...card.children]){if(node.classList.contains("bestiary-hero"))l.append(node);else if(!node.classList.contains("bestiary-preview-modes"))r.append(node);}card.append(l,r);
   }
   const modes=card.querySelector(".bestiary-preview-modes");if(modes)port(modes,extras);
   let navigation=extras.querySelector(".journal-creature-pages");
   if(!navigation){navigation=make("div","journal-creature-pages");for(const [direction,text]of [[-1,"‹"],[1,"›"]]){const button=make("button","",text);button.type="button";button.setAttribute("aria-label",direction<0?"Créature précédente":"Créature suivante");button.dataset.direction=direction;button.onclick=()=>{const entries=[...viewNode.querySelectorAll(".bestiary-entry")],index=entries.findIndex(e=>e.getAttribute("aria-pressed")==="true");entries[index+direction]?.click();};navigation.append(button);}navigation.insertBefore(make("span",""),navigation.lastChild);extras.append(navigation);}
   const entries=[...viewNode.querySelectorAll(".bestiary-entry")],index=entries.findIndex(e=>e.getAttribute("aria-pressed")==="true");navigation.querySelector("span").textContent=`${index+1} / ${entries.length}`;
   for(const button of navigation.querySelectorAll("button"))button.disabled=!entries[index+Number(button.dataset.direction)];
  }
  function inventoryDetail(){
   if(state.view!=="inventory"||!state.actor)return;
   const me=state.actor,viewNode=$("inventory-view");let detail=$("journal-inventory-detail");if(!detail){detail=make("section","journal-item-detail");detail.id="journal-inventory-detail";viewNode.append(detail);distribute("inventory",viewNode);viewNode.querySelector(".journal-leaf-right").prepend(detail);}
   const cards=[...$("inventory-gear").children,...$("inventory-details").children];
   for(const card of cards){const key=card.dataset.recipe?`gear:${card.dataset.recipe}`:`material:${card.dataset.material}`;card.dataset.journalItem=key;card.tabIndex=0;card.setAttribute("role","button");card.setAttribute("aria-label",card.querySelector("strong,h4")?.textContent||"Consulter cet objet");card.onclick=()=>{selectedItem=key;detailSignature="";inventoryDetail();};card.onkeydown=event=>{if(event.key==="Enter"||event.key===" "){event.preventDefault();card.click();}};}
   if(!cards.some(card=>card.dataset.journalItem===selectedItem))selectedItem=cards[0]?.dataset.journalItem||"";
   for(const card of cards)card.setAttribute("aria-pressed",String(card.dataset.journalItem===selectedItem));
   const signature=JSON.stringify([selectedItem,me.gear,me.stored_gear,me.equipment_sets,me.inventory,me.bag]);if(signature===detailSignature)return;detailSignature=signature;detail.replaceChildren();
   if(!selectedItem){detail.append(make("h3","","Votre sac"),make("p","","Sélectionnez un objet pour consulter ses informations."));return;}
   const [type,id]=selectedItem.split(":");
   if(type==="gear"){
    const worn=(me.gear||[]).find(p=>p.recipe===id),piece=worn||(me.stored_gear||[]).find(p=>p.recipe===id);if(!piece)return;
    const card=describeEquipment?.({...piece,worn:Boolean(worn)},me);
    if(card){for(const button of card.querySelectorAll("button"))button.remove();detail.append(card);}
    const action=make("button","journal-action","Voir dans Équipement");action.type="button";action.onclick=()=>onInspectEquipment?onInspectEquipment(id):onNavigate?.("equipment");detail.append(action);
   }else{
    const name=state.adventure?.material_names?.[id]||id;detail.append(make("h3","",name));if(icon)detail.append(icon("crafting"));detail.append(make("p","",`Quantité portée : ${me.inventory?.[id]||0}`));
    const item=me.bag?.items.find(item=>item.id===id);if(item){detail.append(make("p","",`Poids unitaire : ${(item.weight_grams/1000).toLocaleString("fr-FR")} kg`));
     if(item.category!=="quest"&&onDiscard){const form=make("form","journal-discard"),label=make("label","","Quantité à jeter "),input=make("input"),button=make("button","journal-action","Jeter");input.type="number";input.min="1";input.max=String(item.quantity);input.step="1";input.value="1";input.required=true;label.append(input);button.type="submit";form.append(label,button);form.onsubmit=event=>{event.preventDefault();const quantity=Number(input.value);if(Number.isInteger(quantity)&&quantity>0&&quantity<=item.quantity)onDiscard(id,quantity);};detail.append(form);}
    }
   }
  }
  function questDetail(){
   const list=$("quest-list");if(!list)return;
   let detail=$("journal-quest-detail");if(!detail){detail=make("section","journal-quest-detail");detail.id="journal-quest-detail";$("quest-view").append(detail);distribute("quest",$("quest-view"));}
   const cards=[...list.querySelectorAll(".quest-card")];
   function show(card){
    const signature=card.className+card.innerHTML;
    if(detail.dataset.quest!==card.dataset.quest||detail.dataset.signature!==signature){const copy=card.cloneNode(true);copy.removeAttribute("tabindex");for(const button of copy.querySelectorAll("button"))button.remove();detail.replaceChildren(copy);detail.dataset.quest=card.dataset.quest;detail.dataset.signature=signature;}
    for(const row of list.querySelectorAll(".quest-card"))row.setAttribute("aria-current",String(row===card));
   }
   for(const card of cards){if(card.dataset.journalBound)continue;card.dataset.journalBound="true";card.tabIndex=0;const choose=()=>show(card);card.addEventListener("click",event=>{if(!event.target.closest("button"))choose();});card.addEventListener("keydown",event=>{if(event.key==="Enter"&&event.target===card){event.preventDefault();choose();}});}
   const selected=cards.find(card=>card.dataset.quest===detail.dataset.quest);if(selected)show(selected);else{delete detail.dataset.quest;delete detail.dataset.signature;detail.replaceChildren(make("h3","","Notes et objectifs"),make("p","","Sélectionnez un engagement pour relire vos notes, les indices et les promesses reçues."));}
  }
  function biography(){
   const past=$("biography-past"),present=$("biography-present"),me=state.actor,adventure=state.adventure;if(!past||!present||!me||!adventure)return;
   const entries=(adventure.quest_journal||[]).filter(q=>{const type=q.quest_type||q.category;return ["main","class","story"].includes(type)||(type!=="side"&&(q.category==="class"||q.kind==="story"));});
   const notebook=adventure.npc_notebook||{people:[],adventurers:[],bards:[],news:[]};
   const localNews=adventure.living_world?.local_news||[];
   const signature=JSON.stringify([me.name,me.class_name,adventure.location,entries,notebook,localNews]);if(past.dataset.signature===signature)return;past.dataset.signature=signature;
   past.replaceChildren(make("h3","","Mon parcours"),make("p","",me.name),make("p","",`Classe : ${me.class_name}`),make("h4","","Chapitres accomplis"));
   present.replaceChildren(make("h3","","Ma situation actuelle"),make("p","",adventure.location||"En aventure"),make("h4","","La suite de mon histoire"));
   const done=entries.filter(q=>q.status==="completed"),active=entries.filter(q=>["active","ready","locked"].includes(q.status));
   for(const quest of done){const chapter=make("article","quest-card");chapter.append(make("h4","",quest.name),make("p","",quest.dialogue?.complete||quest.journal_note||quest.description||"Engagement accompli."));past.append(chapter);}
   if(!done.length)past.append(make("p","","Mon histoire commence. Aucun chapitre majeur n’est encore accompli."));
   for(const quest of active){const chapter=make("article","quest-card");chapter.append(make("h4","",quest.name),make("p","",quest.journal_note||quest.description||""),make("p","",quest.status==="ready"?"Je dois retourner auprès de la personne qui m’a confié cette mission.":quest.status==="locked"?"Certains engagements doivent encore être remplis.":`Objectif : ${quest.progress||0} / ${quest.count||1}`));for(const step of quest.steps||[]){if(step.done)chapter.append(make("p","",step.text||step.name||step.label||"Indice découvert."));}present.append(chapter);}
   if(!active.length)present.append(make("p","","Aucun engagement majeur en cours. Je peux poursuivre mon exploration et rencontrer de nouveaux interlocuteurs."));
   present.append(make("h4","","Carnet personnel des rencontres"));
   const people=notebook.people||[];
   if(!people.length)present.append(make("p","","Je n’ai encore consigné aucune rencontre. Les personnes visibles et les informations entendues seront ajoutées ici."));
   for(const person of people){
    const card=make("article","quest-card");
    card.append(make("h4","",person.name||"Personne rencontrée"),make("p","",(person.role||"Habitant")+" · "+(person.place||"Lieu inconnu")));
    if(person.known_affiliations?.length)card.append(make("p","","Affiliations connues : "+person.known_affiliations.join(" · ")));
    if(person.trust?.label)card.append(make("p","",person.trust.label));
    for(const quest of person.completed_quests||[])card.append(make("p","","Service accompli : "+quest.name));
    present.append(card);
   }
   const travellers=notebook.adventurers||[];
   if(travellers.length){
    present.append(make("h4","","Aventuriers rencontrés"));
    for(const traveller of travellers)present.append(make("p","",(traveller.name||"Voyageur")+" · dernière nouvelle : "+(traveller.location||"lieu inconnu")+(traveller.affiliation?" · "+traveller.affiliation:"")));
   }
   const bards=notebook.bards||[];
   if(bards.length){
    present.append(make("h4","","Bardes rencontrés"));
    for(const bard of bards)present.append(make("p","",(bard.name||"Barde")+" · dernière rencontre : "+(bard.location||"lieu inconnu")));
   }
   const reports=[...(notebook.news||[]),...(adventure.living_world?.local_news||[])];
   if(reports.length){
    present.append(make("h4","","Nouvelles entendues"));
    const sources={world:"Monde",adventurer:"Aventurier",bard:"Barde",caravan:"Caravane"};
    const confidence={observed:"Observé",reported:"Rapporté",rumour:"Rumeur"};
    for(const report of reports){
     const details=[sources[report.source]||report.source,report.carrier?"via "+(sources[report.carrier]||report.carrier):"",confidence[report.confidence]||""].filter(Boolean).join(" · ");
     present.append(make("article","quest-card",(report.message||report.text||"Une nouvelle a été rapportée.")+(details?" · "+details:"")));
    }
   }
  }
  function refresh(){
   if(!state.open||!activeRoot)return;
   for(const [node,anchor]of ports)if(!anchor.isConnected){node.remove();ports.delete(node);}
   distribute(state.view,activeRoot);
   const toolbar=nativeToolbar(state.view);port(toolbar);
   chips.hidden=true;
   if(state.view==="inventory"||state.view==="equipment")filterChips($(state.view==="inventory"?"inventory-kind":"equipment-slot"));
   if(state.view==="quest"){port($("quest-status-tabs"));questDetail();}
   if(state.view==="bestiary")bestiaryLayout(activeRoot);
   if(state.view==="map")mapControls(activeRoot);
   if(state.view==="inventory")inventoryDetail();
   if(state.view==="biography")biography();
   if(state.view==="guide"){
    const live=$("journal-guide-live");port($("adaptive-guide"),live);const reopen=$("reopen-tutorial-guide");if(reopen&&reopen.parentNode!==live)live.append(reopen);
   }
  }
  function sync(next){
   const changingSession=state.id!==next.id;
   if(changingSession){if(state.open)close(false);history=[];skipHistory=false;selectedItem="";detailSignature="";}
   if(!next.open){close(false);state={...next,open:false};return;}
   const nextRoot=$(next.view==="map"?"region-view":`${next.view}-view`);if(!nextRoot)return;
   const changed=state.view!==next.view||!state.open||changingSession;
   if(changed){
    if(state.open&&!skipHistory)history.push(state.view);skipHistory=false;
    if(!state.open)returnFocus=doc.activeElement;
    release();remember(nextRoot);activeRoot=nextRoot;content.append(nextRoot);nextRoot.classList.add("journal-active-view");
    chips.dataset.signature="";context.dataset.view=next.view;
    const index=MENUS.findIndex(([id])=>id===next.view);
    for(const [i,button]of bookmarks.entries()){button.toggleAttribute("data-current",i===index);if(i===index)button.setAttribute("aria-current","page");else button.removeAttribute("aria-current");(i<index?left:right).append(button);}
   }
   if(nextRoot.parentNode!==content)content.append(nextRoot);
   state={...next,open:true};root.hidden=false;activeRoot.hidden=false;doc.body.classList.add("journal-visible");caption.textContent=MENUS.find(([id])=>id===next.view)?.[1]||"Journal";refresh();
   if(changed)closeButton.focus({preventScroll:true});
  }
  doc.addEventListener("keydown",event=>{
   if(!state.open||doc.querySelector("dialog[open]"))return;
   if(event.key==="Escape"){event.preventDefault();event.stopImmediatePropagation();close();return;}
   if(event.key!=="Tab")return;
   const focusable=[...root.querySelectorAll('button:not(:disabled),input:not(:disabled),select:not(:disabled),summary,a[href],[tabindex="0"]')].filter(node=>{
    if(node.closest("[hidden],.journal-native-select"))return false;
    const closed=node.closest("details:not([open])");if(closed&&node!==closed.querySelector(":scope > summary"))return false;
    for(let parent=node;parent&&parent!==root;parent=parent.parentElement){const style=doc.defaultView.getComputedStyle(parent);if(style.display==="none"||style.visibility==="hidden")return false;}return true;
   });
   const first=focusable[0],last=focusable.at(-1);if(!first)return;
   if(event.shiftKey&&(doc.activeElement===first||!root.contains(doc.activeElement))){event.preventDefault();last.focus();}else if(!event.shiftKey&&(doc.activeElement===last||!root.contains(doc.activeElement))){event.preventDefault();first.focus();}
  },true);
  return {sync,refresh,back,close,reset:()=>{close(false);history=[];doc.body.classList.remove("hud-menu-open");},isOpen:()=>state.open};
 };
})(globalThis);
