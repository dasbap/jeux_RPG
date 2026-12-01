"use strict";
// Lessons come from the public character view; no class identifiers are hard-coded.
(()=>{
 function steps(me,keys={}){
  const key=(id,fallback)=>keys[id]||fallback;
  const result=[
   {id:"welcome",title:"Bienvenue",text:"Ce guide accompagne votre personnage. Vous pouvez passer une étape ou reprendre le guide dans Options."},
   {id:"move",title:"Se déplacer",text:"Déplacez-vous avec ZQSD / WASD, le joystick tactile ou un double clic sur un emplacement libre."},
   {id:"target",title:"Choisir une cible",text:`Cliquez sur une créature vivante ou utilisez ${key("target","Tab")}. Un nom sélectionné vous permet de vérifier ses PV et sa distance.`},
   {id:"attack",title:"Votre attaque de base",text:`Approchez une cible à portée (${me.attack_range??1.5} cases), puis utilisez ${key("attack","Espace")} ou le bouton d’attaque. Aucun sort n’est obligatoire pour cette étape.`},
  ];
  if(me.energies?.length)result.push({id:"resources",title:"Vos ressources",text:`Ouvrez Personnage (${key("stats","C")}) : ${me.energies.map(e=>`${e.type} (${e.max} maximum)`).join(", ")}. Les compétences affichent leur coût et leur recharge.`});
  for(const skill of me.skills||[]){
   const target={DAMAGE:"un ennemi vivant",DEBUFF:"un ennemi vivant",HEAL:"soi ou un allié blessé autorisé",BUFF:"soi ou un allié autorisé",RESURRECT:"un allié mort autorisé",INVOCATION:"soi, dans la limite d’invocations"}[skill.type]||"une cible autorisée par cette compétence";
   result.push({id:"skill:"+skill.name,title:skill.name,text:`Utilisez ${skill.name} sur ${target}. ${skill.description||""} Coût : ${skill.cost??0} ${skill.energy||""}. Portée : ${skill.range??"voir la compétence"}. Incantation : ${skill.cast_seconds??0} s.${skill.concentration?" Les dégâts peuvent interrompre la concentration.":""} Choisissez l’icône de la compétence ; attendez sa recharge et une situation adaptée, ou passez cette étape.`});
  }
  result.push(
   {id:"loot",title:"Récupérer les ressources",text:`Après une victoire, approchez un corps dépeçable et utilisez ${key("harvest","G")} · ✂. Les objets reçus apparaissent dans Inventaire (${key("inventory","I")}).`},
   {id:"talk",title:"Rencontrer les habitants",text:`Approchez un PNJ et utilisez ${key("talk","F")} ou son bouton Parler. Les dialogues proposent les contrats et services disponibles.`},
   {id:"quests",title:"Suivre une quête",text:`Ouvrez le Journal (${key("quest","J")}), acceptez un contrat auprès de son donneur et suivez son objectif. Les prérequis et récompenses y sont indiqués.`},
   {id:"craft",title:"Fabriquer à la forge",text:"Après avoir débloqué la forge, rejoignez le forgeron avec les matériaux requis. Les recettes indiquent les classes compatibles ; utilisez une recette compatible avec votre personnage."},
   {id:"equipment",title:"Choisir son équipement",text:`Ouvrez Équipement (${key("equipment","E")}) pour comparer vos objets, les emplacements et les bonus de panoplie. Les pièces incompatibles avec votre classe sont signalées.`},
  );return result;
 }
 globalThis.RPGGuide={steps};
 globalThis.createRpgGuide=({storage,document:doc=globalThis.document,labels=()=>({}),classLabel=id=>id}={})=>{
  let key="",me=null,list=[],completed=new Set(),skipped=new Set(),dismissed=false,context="",position=null,sequence=0,root=null,signature="";
  const save=()=>{if(key)try{storage?.setItem(key,JSON.stringify({completed:[...completed].slice(-500),skipped:[...skipped].slice(-500),dismissed}));}catch{}};
  const state=()=>({steps:list,completed:[...completed],skipped:[...skipped],dismissed,current:list.find(s=>!completed.has(s.id)&&!skipped.has(s.id))});
  function paint(){
   if(!root)return;root.hidden=!key||dismissed;
   const s=state(),done=list.filter(s=>completed.has(s.id)||skipped.has(s.id)).length,value=JSON.stringify([s.current,done,dismissed,me?.class_name,labels()]);
   if(value===signature)return;signature=value;
   root.querySelector("h3").textContent=`Guide · ${classLabel(me?.class_name)||"Votre personnage"} · ${done}/${list.length}`;
   root.querySelector("strong").textContent=s.current?.title||"Les bases sont découvertes";
   root.querySelector("p").textContent=s.current?.text||"Bonne exploration ! Les nouvelles compétences seront ajoutées au guide automatiquement. Vous pouvez le rouvrir dans Options.";
   root.querySelector("[data-guide-next]").hidden=!s.current;
  }
  function finish(id){if(key&&list.some(s=>s.id===id)&&!completed.has(id)){completed.add(id);save();paint();}}
  function update(adventure,id,scope="online"){
   const actor=adventure?.players?.find(p=>p.id===id);if(!actor){key="";me=null;paint();return;}
   const next=`rpg-guide-v1:${scope}:${id}:${actor.class_name}`;
   if(next!==key){key=next;completed=new Set();skipped=new Set();dismissed=false;context="";position=null;sequence=0;
    try{const saved=JSON.parse(storage?.getItem(key)||"null");for(const [name,set] of [["completed",completed],["skipped",skipped]])if(Array.isArray(saved?.[name]))for(const item of saved[name].slice(-500))if(typeof item==="string")set.add(item);dismissed=saved?.dismissed===true;}catch{}
   }
   me=actor;list=steps(me,labels());
   const battle=adventure.battle,ctx=`${adventure.field_map||battle?.map?.id||adventure.position}:${adventure.encounter_number||0}`,pos=battle?.players?.[id]?.position;
   const cues=battle?.visual_events||[];
   if(ctx!==context){context=ctx;position=pos?[...pos]:null;sequence=Math.max(0,...cues.map(e=>e.id));}
   else{
    if(pos&&position&&Math.hypot(pos[0]-position[0],pos[1]-position[1])>.25)finish("move");
    for(const cue of cues){if(cue.id<=sequence)continue;sequence=cue.id;if(cue.actor!==id||cue.kind==="cast")continue;if(cue.kind==="strike")finish("attack");if(cue.name)finish("skill:"+cue.name);}
   }
   paint();
  }
  function record(action,params={}){
   const mapping={strike:"attack",harvest:"loot",talk:"talk",craft:"craft",equip:"equipment",target:"target"};
   if(mapping[action])finish(mapping[action]);
   if(action==="view"){if(params.view==="stats")finish("resources");if(params.view==="quest")finish("quests");if(params.view==="equipment")finish("equipment");}
  }
  function dismiss(){dismissed=true;save();paint();}
  function reopen(){dismissed=false;signature="";save();paint();}
  function mount(parent){if(root||!doc||!parent)return;root=doc.createElement("aside");root.id="adaptive-guide";root.hidden=true;root.setAttribute("aria-label","Guide de découverte");
   root.innerHTML='<h3></h3><strong></strong><p></p><div class="actions"><button type="button" data-guide-next>Compris / passer cette étape</button><button type="button" data-guide-close>Masquer le guide</button></div>';
   root.querySelector("[data-guide-next]").onclick=()=>{const current=state().current;if(current){skipped.add(current.id);save();paint();}};
   root.querySelector("[data-guide-close]").onclick=dismiss;parent.append(root);paint();
  }
  return {update,record,state,dismiss,reopen,mount};
 };
})();
