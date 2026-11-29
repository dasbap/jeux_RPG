"use strict";
const menus = [
  {id:"character",name:"Personnage",icon:"social",filters:["Aperçu","Compétences","Réputation"]},
  {id:"equipment",name:"Équipement",icon:"torso",filters:["Tout","Armes","Armures","Outils"]},
  {id:"inventory",name:"Inventaire",icon:"quest",filters:["Tout","Consommables","Objets de quête","Butin","Armes et équipements"]},
  {id:"quests",name:"Quêtes",icon:"quest",filters:["En cours","À rendre","Terminées"]},
  {id:"maps",name:"Cartes",icon:"map",filters:["Monde","Région","Détail"]},
  {id:"bestiary",name:"Bestiaire",icon:"beast",filters:["Fiches","Observations","Habitat"]},
  {id:"achievements",name:"Succès",icon:"star",filters:["Exploration","Chasse","Défis"]},
  {id:"social",name:"Social",icon:"social",filters:["PNJ","Aventuriers","Joueurs"]},
  {id:"guide",name:"Guide",icon:"quest",filters:["Se repérer","Commandes","Tutoriels"]},
  {id:"options",name:"Options",icon:"settings",filters:["Affichage","Audio","Commandes"]},
];
const examples = [
  {id:"sword",name:"Épée courte en fer",icon:"sword",kind:"Armes et équipements",quantity:1,text:"Une pièce d’exemple pour vérifier la lecture des fiches d’objet."},
  {id:"potion",name:"Fiole",icon:"coin",kind:"Consommables",quantity:3,text:"Les quantités sont affichées par le code et restent indépendantes du décor."},
  {id:"ore",name:"Minerai",icon:"crafting",kind:"Butin",quantity:2,text:"Le poids et les tailles de pile seront fournis par les données du jeu."},
  {id:"helmet",name:"Casque",icon:"head",kind:"Armes et équipements",quantity:1,text:"L’équipement possédé reste distinct du catalogue des objets connus."},
];
const exempt = [
  {id:"journal",name:"Carnet",icon:"quest",kind:"Objets de quête",quantity:1,text:"Le carnet n’occupe aucun emplacement du sac."},
  {id:"key",name:"Clé de quête",icon:"lock",kind:"Objets de quête",quantity:1,text:"Les objets de quête sont présentés hors capacité."},
];
const state={menu:"inventory",filter:"Tout",query:"",selected:"sword",page:1};
const history=[];
const $=id=>document.getElementById(id);
function node(tag,className,text){const element=document.createElement(tag);if(className)element.className=className;if(text!==undefined)element.textContent=text;return element;}
function icon(kind){const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("class","icon");svg.setAttribute("aria-hidden","true");const path=document.createElementNS(svg.namespaceURI,"path");path.setAttribute("d",window.JOURNAL_ICON_PATHS[kind]||window.JOURNAL_ICON_PATHS.quest);svg.append(path);return svg;}
function menu(){return menus.find(item=>item.id===state.menu);}
function openMenu(id){if(id===state.menu)return;history.push({...state});state.menu=id;state.filter=menu().filters[0];state.query="";state.page=1;render();}
function heading(root,title,subtitle){root.append(node("h1","",title));if(subtitle)root.append(node("p","subtitle",subtitle));}
function note(root,title,text){const box=node("article","note");box.append(node("strong","",title),node("p","",text));root.append(box);}
function divider(root){const image=node("img","divider");image.src="assets/divider.svg";image.alt="";root.append(image);}
function matching(item){return (!state.query||item.name.toLocaleLowerCase().includes(state.query.toLocaleLowerCase()))&&(state.filter==="Tout"||state.filter===item.kind||state.filter==="Armes"&&item.id==="sword"||state.filter==="Armures"&&item.id==="helmet");}
function renderBag(left,right){
  heading(left,menu().name,state.menu==="inventory"?"Capacité : — · Poids total : —":"Pièces possédées et effets");
  if(state.menu==="inventory"){const wallet=node("p","wallet","Monnaie portée : —");wallet.title="Fonds en banque : —";wallet.tabIndex=0;left.append(wallet);}
  const items=examples.filter(item=>(state.menu!=="equipment"||item.kind==="Armes et équipements")&&matching(item));
  if(state.filter!=="Objets de quête"){
    const grid=node("div","inventory-grid");grid.setAttribute("aria-label","Objets portés");
    for(let index=0;index<8;index++){
      const item=items[index];const slot=node(item?"button":"div","slot");
      if(item){slot.type="button";slot.dataset.item=item.id;slot.setAttribute("aria-label",`${item.name}, quantité ${item.quantity}`);slot.setAttribute("aria-pressed",String(state.selected===item.id));slot.append(icon(item.icon),node("span","quantity",String(item.quantity)));slot.onclick=()=>{state.selected=item.id;renderPages();};}
      else slot.setAttribute("aria-hidden","true");grid.append(slot);
    }
    left.append(grid);
  }
  if(state.menu==="inventory"&&(state.filter==="Tout"||state.filter==="Objets de quête")){
    const area=node("div","exempt","Objets de quête et carnets · hors capacité");const list=node("div","exempt-items");
    for(const item of exempt.filter(matching)){const button=node("button","",item.name);button.type="button";button.onclick=()=>{state.selected=item.id;renderPages();};list.append(button);}
    area.append(list);left.append(area);
  }
  const selected=[...examples,...exempt].find(item=>item.id===state.selected)||examples[0];
  right.append(node("h2","",selected.name));const picture=node("div","large-icon");picture.append(icon(selected.icon));right.append(picture,node("span","status","Objet d’exemple"),node("p","",selected.text));divider(right);
  const facts=node("dl");for(const [key,value]of [["Quantité",String(selected.quantity)],["Poids","À définir"],["Effets","Données du jeu"]])facts.append(node("dt","",key),node("dd","",value));right.append(facts);
  if(selected.kind==="Armes et équipements"&&state.menu==="inventory"){const action=node("button","action","Voir dans Équipement");action.type="button";action.onclick=()=>openMenu("equipment");right.append(action);}
}
function renderPages(){
  const left=$("left-page"),right=$("right-page");left.replaceChildren();right.replaceChildren();
  if(state.menu==="inventory"||state.menu==="equipment"){renderBag(left,right);return;}
  heading(left,menu().name,state.filter);heading(right,"Notes du carnet");
  if(state.menu==="bestiary"){
    note(left,"Gobelin des bois","Une seule créature occupe les deux pages de sa fiche.");const picture=node("div","large-icon");picture.append(icon("beast"));left.append(picture);
    note(right,"Observations","Les capacités non observées et les informations non apprises restent inconnues.");note(right,"Connaissance","La progression par espèce et les renseignements obtenus seront fournis par le moteur.");
  }else if(state.menu==="maps"){
    note(left,"Les terres connues","Les filtres Monde, Région et Détail se trouvent au-dessus du journal.");const picture=node("div","large-icon");picture.append(icon("map"));left.append(picture);
    note(right,"Lieux et renseignements","Les réserves des villes se consultent à l’entrepôt. Les informations de gestion municipale se consultent à la mairie.");
  }else if(state.menu==="quests"){
    note(left,"Mes objectifs","Retrouver les indices recueillis et les engagements pris dans les dialogues.");note(right,"Personnes et promesses","Cet aperçu vérifie l’habillage du carnet et ne modifie aucune quête.");
  }else if(state.menu==="social"){
    note(left,"Personnes rencontrées","PNJ connus, aventuriers dont on a entendu parler et autres joueurs.");note(right,"Derniers renseignements","La localisation d’un aventurier reste celle des dernières nouvelles reçues.");
  }else if(state.menu==="guide"){
    note(left,"Se repérer","Les marque-pages ouvrent les rubriques. La rangée supérieure change avec le menu actif.");note(right,"Commandes","La flèche Retour retrouve la rubrique précédente. Les filtres, objets et marque-pages sont accessibles au clavier.");
  }else if(state.menu==="options"){
    note(left,"Préférences","L’habillage peut accueillir les réglages existants du jeu.");note(right,"Aperçu indépendant","Ces commandes de démonstration ne changent ni les préférences ni les sauvegardes du client installé.");
  }else if(state.menu==="character"){
    note(left,"Mon personnage","Nom, classe, statistiques, compétences et progression auront leur propre rubrique.");note(right,"Compétences à venir","L’aperçu devra respecter la limite des cinq prochains niveaux.");
  }else{
    note(left,"Exploits et défis","Le personnage conserve ici la trace de ses accomplissements.");note(right,"Progression","Les récompenses et compteurs proviendront des règles du jeu.");
  }
}
function render(){
  const selected=menus.findIndex(item=>item.id===state.menu);$("left-bookmarks").replaceChildren();$("right-bookmarks").replaceChildren();
  menus.forEach((item,index)=>{const button=node("button","bookmark");button.type="button";button.dataset.menu=item.id;button.append(icon(item.icon),node("span","",item.name));if(item.id===state.menu)button.setAttribute("aria-current","page");button.onclick=()=>openMenu(item.id);$(index<selected?"left-bookmarks":"right-bookmarks").append(button);});
  const filters=$("filters");filters.replaceChildren();
  menu().filters.forEach(label=>{const button=node("button","filter",label);button.type="button";button.setAttribute("role","tab");button.setAttribute("aria-selected",String(label===state.filter));button.onclick=()=>{state.filter=label;state.page=1;render();};filters.append(button);});
  $("search").value=state.query;$("search").setAttribute("aria-label",`Rechercher : ${menu().name}`);
  $("back").disabled=history.length===0;$("previous").disabled=true;$("next").disabled=true;$("page-number").textContent="1 / 1";renderPages();
}
$("search").addEventListener("input",event=>{state.query=event.target.value;renderPages();});
$("back").onclick=()=>{if(history.length){Object.assign(state,history.pop());render();$("back").focus();}};
$("close").onclick=()=>{$("preview").hidden=true;$("closed").hidden=false;$("reopen").focus();};
$("reopen").onclick=()=>{$("preview").hidden=false;$("closed").hidden=true;$("close").focus();};
document.addEventListener("keydown",event=>{if(event.key==="Escape")$("close").click();});
render();
