const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'../../..');
const fixtures=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const fixture=fixtures.combat;
const controlledPlayer=fixture.players.find(player=>player.id==='p0');
assert(controlledPlayer,'Le fixture HUD doit contenir le personnage contrôlé p0');
controlledPlayer.in_combat=true;
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.RPG_BROWSER_EXECUTABLE});
 try{
  for(let [width,height] of [[1440,900],[390,844],[844,390]]){
   const mobile=width<751||height<500;
   const page=await browser.newPage({viewport:{width,height},isMobile:mobile,hasTouch:mobile,reducedMotion:'reduce'});
   const errors=[];page.on('pageerror',e=>errors.push(e.message));
   const html=fs.readFileSync(path.join(root,'jeuxRPG/multiplayer/web/index.html'),'utf8').replace(/<script[^>]*>.*?<\/script>/gs,'');
   await page.route('http://hud.test/**',route=>route.fulfill({contentType:route.request().url().endsWith('.css')?'text/css':'text/html',body:route.request().url().endsWith('.css')?fs.readFileSync(path.join(root,'jeuxRPG/multiplayer/web/style.css'),'utf8'):html}));
   await page.goto('http://hud.test/');
   await page.addStyleTag({content:fs.readFileSync(path.join(root,'jeuxRPG/multiplayer/web/style.css'),'utf8')});
   await page.evaluate(()=>{window.fetch=()=>new Promise(()=>{});window.setInterval=()=>0;});
   for(const file of ['map_artwork.js','mobile_controls.js',...require('../support/client_source.cjs').files]) await page.addScriptTag({content:fs.readFileSync(path.join(root,'jeuxRPG/multiplayer/web',file),'utf8')});
   if(mobile&&height>width){
    await page.locator('#landscape-required').waitFor({state:'visible'});
    await page.keyboard.press('Escape');
    assert(await page.locator('#landscape-required').isVisible(),'Le portrait ne peut pas être débloqué par Échap');
    assert(await page.evaluate(()=>RPGLandscape.blocked),'Téléphone portrait bloqué');
    fs.mkdirSync(path.join(root,'hud-captures'),{recursive:true});
    await page.screenshot({path:path.join(root,'hud-captures','portrait-required.png')});
    [width,height]=[height,width];
    await page.setViewportSize({width,height});
    await page.locator('#landscape-required').waitFor({state:'hidden'});
    assert(!await page.evaluate(()=>RPGLandscape.blocked),'Le paysage réactive le jeu');
   }
   await page.evaluate(adventure=>{
    adventure.interface={...adventure.interface,hud:{zone_banner_seconds:15}};
    window.eval(`token='fixture';session={id:'layout',me:'p0',tutorial:${JSON.stringify(adventure)},events:[]};document.getElementById('battle').hidden=false;document.getElementById('tutorial-panel').hidden=false;renderGame(session.tutorial);`);
   },fixture);
   await page.locator('#zone-banner').evaluate(async element=>{await Promise.all(element.getAnimations().map(animation=>animation.finished));});
   await page.addScriptTag({content:require('axe-core').source});
   const accessibility=await page.evaluate(async()=>{
    const result=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}});
    return {violations:result.violations.map(item=>({id:item.id,impact:item.impact,targets:item.nodes.map(node=>node.target)})),incomplete:result.incomplete.map(item=>item.id)};
   });
   console.log(JSON.stringify({accessibility,viewport:{width,height}}));
   assert.equal(accessibility.violations.filter(item=>['critical','serious'].includes(item.impact)).length,0,'Accessibilité WCAG : aucune violation grave automatisée');
   const rect=async id=>page.locator('#'+id).boundingBox();
   await page.evaluate(() => {
    document.getElementById('recovery-menu').hidden = false;
   });
   const recovery = await rect('recovery-menu-toggle');
   const monsters = await rect('mob-list-toggle');
   const settings = await rect('game-menu-toggle');
   assert(recovery && monsters && settings, 'Les trois commandes sont visibles');
   for (const control of [recovery, monsters, settings]) {
    assert(Math.abs(control.y - settings.y) <= 1, 'Commandes alignées verticalement');
    assert(Math.abs(control.height - settings.height) <= 1, 'Hauteurs identiques');
    assert(control.x >= 0 && control.x + control.width <= width, 'Commande dans le viewport');
   }
   const firstGap = monsters.x - recovery.x - recovery.width;
   const secondGap = settings.x - monsters.x - monsters.width;
   assert(firstGap > 0 && Math.abs(firstGap - secondGap) <= 1, 'Espacement régulier Actions / Monstres / Paramètres');
   await page.evaluate(() => {
    document.getElementById('recovery-menu').open = false;
   });
   const menu=await rect('character-menu'),vitals=await rect('combat-player-panel'),enemies=await rect('combat-enemy-panel'),zone=await rect('zone-banner'),actions=await rect('skill-hud'),map=await rect('world-map'),mini=await rect('hud-navigation');
   assert(menu&&vitals&&enemies&&zone&&actions&&map&&mini,'HUD visible');
   assert(await page.locator('#hud-minimap [data-mini-point]').count()>0,'Minicarte alimentée par les points connus');
   assert((await page.locator('#hud-objective').textContent()).trim().length>0,'Objectif de quête visible dans le HUD');
   assert(await page.locator('#combat-enemy-panel').isVisible(),'Raccourcis des monstres visibles sur ordinateur et mobile');
   assert(!(await page.locator('#chat-panel').isVisible()),'Chat replié par défaut');
   await page.locator('#chat-toggle').click();
   assert(await page.locator('#chat-panel').isVisible(),'Icône de chat utilisable sur tous les écrans');
   await page.locator('#chat-toggle').click();
   await page.evaluate(()=>window.eval("renderVitals('character-vitals',[{id:'energy-test',name:'Couleurs',hp:5,max_hp:10,energies:[{type:'Mana',current:5,max:10},{type:'Aura',current:5,max:10},{type:'Foie',current:5,max:10}]}]);"));
   const energyColors=await page.locator('#character-vitals .vitals-energy').evaluateAll(nodes=>nodes.map(node=>getComputedStyle(node).accentColor));
   assert.deepEqual(energyColors,['rgb(52, 120, 246)','rgb(115, 207, 245)','rgb(247, 211, 95)'],'Mana bleu, aura bleu ciel et foi jaune');

   assert((await rect('game-menu-toggle')).x>width/2&&vitals.x<width/2&&enemies.x>width/2,'Paramètres et ennemis à droite, ressources du joueur à gauche');
   assert(actions.x+actions.width<=width+1&&actions.y+actions.height<=height+1,'Actions dans l’écran : '+JSON.stringify({width,height,actions}));
   assert(map.width>=width-20&&map.height>=height-20,'Carte plein écran');
   const overlaps=(a,b)=>a.x<b.x+b.width&&a.x+a.width>b.x&&a.y<b.y+b.height&&a.y+a.height>b.y;
   assert(!overlaps(zone,menu)&&!overlaps(zone,vitals),'Zone lisible sans chevauchement');
   assert(!overlaps(menu,vitals),'Les réglages ne masquent pas les statistiques');
   assert(vitals.y>=0&&enemies.y>=0,'Les panneaux du haut ne sont pas coupés');
   await page.locator('#battle').evaluate(element=>{element.scrollTop=1000;});
   assert.equal(await page.locator('#battle').evaluate(element=>element.scrollTop),0,'Le viewport du jeu ne défile pas sous les panneaux');
   const afterScroll=await rect('combat-enemy-panel');
   assert.equal(afterScroll.y,enemies.y,'Le panneau ennemi reste ancré après une tentative de défilement');
   const chatToggle=await rect('chat-toggle');
   assert(chatToggle.y<70&&!overlaps(chatToggle,menu),'Le chat reste accessible près des réglages');
   await page.locator('#game-menu-toggle').click();
   await page.locator('#show-stats').click();
   assert(!await page.locator('#combat-player-panel').isVisible(),'Le grand menu masque le HUD');
   const back=await rect('back-view');
   assert(back.y>=0&&back.x+back.width<=width,'Le retour de menu reste dans la barre du haut');
   await page.locator('#back-view').click();
   await page.locator('#game-menu-toggle').click();
   await page.locator('#show-map').click();
   // L'atlas expose son propre sélecteur de zone ; l'ancien #map-place est dans des détails repliés.
   const zonePicker=page.locator('#region-map [data-atlas-zone]');
   const places=await zonePicker.locator('option').evaluateAll(nodes=>nodes.map(node=>node.value));
   if(places.length>1){
    const current=await zonePicker.inputValue();
    const other=places.find(value=>value!==current);
    await zonePicker.selectOption(other);
    assert(await page.locator('#region-view').isVisible(),'Changer de lieu actualise la carte sans fermer le menu');
    assert.equal(await zonePicker.inputValue(),other,'Le sélecteur de zone conserve le lieu consulté');
    await zonePicker.selectOption(current);
   }
   await page.locator('#back-view').click();
   if(mobile){
    assert(!overlaps(mini,actions),'Minicarte hors des actions : '+JSON.stringify({width,height,mini,actions}));
    assert(mini.x+mini.width<=enemies.x+2||mini.y+mini.height<=enemies.y+2||mini.y>=enemies.y+enemies.height-2,'Minicarte hors du panneau ennemi : '+JSON.stringify({width,height,mini,enemies}));
   }else{
    assert(mini.x<width/3&&mini.y>height/2,'Minicarte dans le quart bas-gauche : '+JSON.stringify({width,height,mini}));
   }
   assert.equal(await page.locator('#field-left,#field-up,#field-down,#field-right').count(),0,'Flèches de caméra retirées');
   await page.locator('#mob-list-toggle').click();
   assert(!(await page.locator('#combat-enemy-panel').isVisible()),'Liste entièrement repliable');
   await page.evaluate(()=>window.eval('renderGame(session.tutorial);'));
   assert(!(await page.locator('#combat-enemy-panel').isVisible()),'Liste reste repliée après mise à jour');
   await page.locator('#mob-list-toggle').click();
   assert(await page.locator('#combat-enemy-panel').isVisible(),'Liste réouvrable hors menu');
   await page.evaluate(()=>window.eval('window.cameraRequests=0;window.savedTutorialCommand=tutorialCommand;tutorialCommand=()=>{window.cameraRequests++;};'));
   // Le guide de découverte et les commandes peuvent recouvrir le centre de l'écran en paysage mobile :
   // le glissement part d'un point où la carte est réellement la cible du toucher.
   const dragPoint=await page.evaluate(({width,height})=>{
    const map=document.getElementById('world-map');
    for(const fy of [.5,.6,.4,.7,.3,.8])for(const fx of [.45,.55,.35,.65,.25,.75]){
     const x=width*fx,y=height*fy,target=document.elementFromPoint(x,y);
     if(target&&map.contains(target)&&!target.closest('.rpg-scene3d')&&document.elementFromPoint(x-60,y+30)&&map.contains(document.elementFromPoint(x-60,y+30)))return {x,y};
    }
    return null;
   },{width,height});
   assert(dragPoint,'Zone de carte libre pour le glissement');
   const dragX=dragPoint.x,dragY=dragPoint.y;
   if(mobile){
    const cdp=await page.context().newCDPSession(page);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:dragX,y:dragY}]});
    await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:dragX-60,y:dragY+30}]});
    assert.equal(await page.evaluate(()=>window.eval('fieldCamera.follow')),false,'Caméra tactile libre pendant le glissement');
    await page.evaluate(()=>window.eval('renderGame(session.tutorial);'));
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    await cdp.detach();
   }else{
    await page.mouse.move(dragX,dragY);await page.mouse.down();
    await page.mouse.move(dragX-60,dragY+30,{steps:4});
    assert.equal(await page.evaluate(()=>window.eval('fieldCamera.follow')),false,'Caméra libre pendant le clic maintenu');
    await page.evaluate(()=>window.eval('renderGame(session.tutorial);'));
    await page.mouse.up();
   }
   await page.waitForTimeout(1000);
   assert.equal(await page.evaluate(()=>window.eval('fieldCamera.follow')),false,'Attente avant retour au suivi');
   await page.dispatchEvent('#world-map','pointerdown',{pointerId:42,isPrimary:true,button:0,clientX:dragX,clientY:dragY});
   await page.dispatchEvent('#world-map','pointerup',{pointerId:42,isPrimary:true,button:0,clientX:dragX,clientY:dragY});
   await page.waitForTimeout(1150);
   assert.equal(await page.evaluate(()=>window.eval('fieldCamera.follow')),true,'Suivi repris après deux secondes');
   assert.equal(await page.evaluate(()=>window.cameraRequests),0,'Glissement sans déplacement ni requête serveur');
   await page.evaluate(()=>window.eval('tutorialCommand=window.savedTutorialCommand;'));
   const button=page.locator('#skill-main-attack button');
   await button.focus();
   assert(await button.evaluate(node=>node===document.activeElement),'Attaque accessible au clavier');
   await page.mouse.move(1,1);
   assert(await page.locator('#skill-offense').isVisible(),'Compétence rapide visible sans maintien');
   await button.hover();
   await page.waitForTimeout(200);
   const attackBefore=await button.boundingBox();
   await page.evaluate(()=>{
    document.getElementById('message').textContent='Aucune cible à portée pour l’attaque. Message sur plusieurs lignes pour vérifier la stabilité.';
    for(const id of ['corpse-actions','tactical-actions']){
     const extra=document.createElement('button');extra.dataset.layoutFixture='true';extra.textContent=id==='corpse-actions'?'Dépecer':'Se cacher';document.getElementById(id).append(extra);
    }
   });
   assert.deepEqual(await button.boundingBox(),attackBefore,'Messages et actions contextuelles ne déplacent pas l’attaque');
   const favorite=page.locator('#skill-offense button');
   if(await favorite.count()){
    await favorite.evaluate(node=>{node.hudShortAction=()=>{window.slideSkillUsed=(window.slideSkillUsed||0)+1;};});
    const target=await favorite.boundingBox();
    await page.mouse.move(attackBefore.x+attackBefore.width/2,attackBefore.y+attackBefore.height/2);
    await page.mouse.down();
    await page.waitForTimeout(450);
    await page.mouse.move(target.x+target.width/2,target.y+target.height/2);
    await page.mouse.up();
    assert.equal(await page.evaluate(()=>window.slideSkillUsed),1,'Maintenir l’attaque puis glisser active la compétence au relâchement');
    assert.equal(await page.evaluate(()=>Boolean(document.getElementById('skill-hud').hudGesture)),false,'Geste terminé');
   }
   await page.evaluate(()=>{document.getElementById('message').textContent='';document.querySelectorAll('[data-layout-fixture]').forEach(node=>node.remove());});
   await page.evaluate(()=>{
    window.eval("const arcActor=session.tutorial.players.find(p=>p.id===session.me);const arcSkill=arcActor.skills.find(s=>skillCategory(s)==='offense');if(arcSkill){arcActor.skills.push({...arcSkill,name:'Arc test 2'},{...arcSkill,name:'Arc test 3'});}renderGame(session.tutorial);");
   });
   await page.mouse.move(1,1);
   await page.locator('#skill-offense button').evaluate(node=>node.hudLongAction());
   const arc=await page.locator('#skill-popover button').evaluateAll(nodes=>nodes.map(node=>{const r=node.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};}));
   const anchor=await page.locator('#skill-offense button').boundingBox();
   assert(arc.length>=3,'Sous-compétences disponibles en arc');
   for(const point of arc){assert(Math.abs(Math.hypot(point.x-anchor.x-anchor.width/2,point.y-anchor.y-anchor.height/2)-(width<751?126:156))<2,'Arc centré sur la compétence correspondante');assert(point.x>=0&&point.x<=width&&point.y>=0&&point.y<=height,'Sous-compétence dans l’écran');}
   const quickNames=await page.locator('.mob-quick-actions button').evaluateAll(nodes=>nodes.map(node=>node.dataset.quickSkill));
   const favorites=await page.locator('.skill-favorite').evaluateAll(nodes=>nodes.map(node=>node.dataset.skill));
   assert(quickNames.every(name=>favorites.includes(name)),'Les monstres proposent uniquement les compétences rapides désignées');
   assert.equal(await page.locator('.battle-map').getAttribute('clip-path'),'inset(0)','Découpe sur le viewport entier sans couper une partie du terrain');
   await page.mouse.move(1,1);
   await page.evaluate(()=>window.eval("session.tutorial.battle.corpses=[{id:'layout-corpse',name:'Corps test',position:[...session.tutorial.battle.players[session.me].position],harvested:[],loot:{peau:1}}];renderGame(session.tutorial);"));
   const harvest=page.locator('#corpse-actions').getByRole('button',{name:/Dépecer Corps test/});
   assert.equal(await harvest.count(),1,'Le bouton de dépeçage possède un nom accessible explicite');
   const harvestBox=await harvest.boundingBox();
   assert(harvestBox&&harvestBox.y>height/2&&!overlaps(harvestBox,menu)&&!overlaps(harvestBox,await button.boundingBox()),'Dépeçage près du combat sans collision avec les paramètres ou l’attaque');

   if(mobile){
    const stick=await rect('touch-stick');
    assert(stick&&stick.x<width/2&&stick.y>height/2,'Joystick à gauche');
    assert(!overlaps(stick,await rect('chat-toggle')),'Joystick sans collision avec le chat');
    assert(!overlaps(stick,await rect('hud-navigation')),'Joystick sans collision avec la minicarte');
    assert((await rect('combat-enemy-panel')).height<=Math.min(360,height*.43)+2,'Liste compacte avec ressources et intentions lisibles');
    await page.locator('#chat-toggle').click();
    assert(await page.locator('#chat-panel').isVisible(),'Chat ouvrable');
    await page.locator('#chat-toggle').click();
   }
   await page.locator('#game-menu-toggle').click();
   await page.locator('#show-social').click();
   const socialDiagnostic=await page.locator('#social-view').evaluate(node=>({hidden:node.hidden,style:getComputedStyle(node).display,parent:node.parentElement?.outerHTML.slice(0,180),parentDisplay:getComputedStyle(node.parentElement).display,ancestor:[...function*(element){while(element){yield {tag:element.tagName,id:element.id,classes:element.className,display:getComputedStyle(element).display};element=element.parentElement}}(node)].slice(0,9),body:document.body.className}));
    assert(await page.locator('#social-view').isVisible(),'Social consultable dans le HUD : '+JSON.stringify(socialDiagnostic));
   await page.locator('#back-view').click();
   await page.locator('#game-menu-toggle').click();
   await page.locator('#show-inventory').click();
   assert(await page.locator('#inventory-view').isVisible(),'Inventaire consultable en combat');
   await page.locator('#back-view').click();
   assert(!(await page.locator('#inventory-view').isVisible()),'Retour au jeu');
   // Allocation/listener regression on an isolated fixture, after warmup and forced GC.
   const cdp = await page.context().newCDPSession(page);
   const renderMany = count => page.evaluate(count => {
    window.eval(`for(let i=0;i<${count};i++){session.tutorial.players[0].cooldown_real_seconds=i%2?0.7:0;renderGame(session.tutorial);}`);
   }, count);
   await renderMany(100);
   await cdp.send('HeapProfiler.collectGarbage');
   const before = {dom: await cdp.send('Memory.getDOMCounters'), heap: await cdp.send('Runtime.getHeapUsage')};
   await renderMany(500);
   await cdp.send('HeapProfiler.collectGarbage');
   const after = {dom: await cdp.send('Memory.getDOMCounters'), heap: await cdp.send('Runtime.getHeapUsage')};
   const memoryReport = {scope:'Chromium fixture, 100 warmup + 500 updates, forced GC; not physical mobile INP', viewport:{width,height}, before, after};
   assert(after.dom.nodes <= before.dom.nodes + 20, 'No accumulated DOM nodes on repeated updates');
   assert(after.dom.jsEventListeners <= before.dom.jsEventListeners + 8, 'No accumulated listeners on repeated updates');
   assert(after.heap.usedSize <= before.heap.usedSize * 1.5 + 1024 * 1024, 'Retained JS heap budget after updates');
   fs.mkdirSync(path.join(root,'hud-captures'),{recursive:true});
   fs.writeFileSync(path.join(root,`hud-captures/memory-${width}x${height}.json`),JSON.stringify(memoryReport,null,2));
   console.log(JSON.stringify(memoryReport));
   await cdp.detach();
   assert.deepEqual(errors,[]);
   fs.mkdirSync(path.join(root,'hud-captures'),{recursive:true});
   await page.screenshot({path:path.join(root,`hud-captures/${width}x${height}.png`)});
   const outingFixture={...fixtures.field_village,battle:null,field_mode:false,field_map:null};
   for(const [name,adventure] of [['exploration',outingFixture],['forge',{...outingFixture,position:'forge'}]]){
    await page.evaluate(adventure=>window.eval(`session.tutorial=${JSON.stringify(adventure)};renderGame(session.tutorial);`),adventure);
    const explorationMenu=await rect('character-menu'),outing=await rect('outing-vitals'),camera=await rect('field-camera'),navigation=await rect('hud-navigation');
    assert(explorationMenu&&outing&&navigation,'Menu, PV et minicarte visibles hors combat');
    assert.equal(camera,null,'La barre de caméra reste masquée hors combat');
    for(const [first,second] of [[explorationMenu,outing],[outing,navigation]]) assert(!overlaps(first,second),'Commandes et ressources sans chevauchement hors combat');
    for(const box of [explorationMenu,outing]) assert(box.x>=0&&box.y>=0&&box.x+box.width<=width&&box.y+box.height<=height,'HUD hors combat dans les limites de l’écran');
    for(const card of await page.locator('#outing-vitals .vitals-card').all()){
     const nameBox=await card.locator('.vitals-name').boundingBox(),resourceBox=await card.locator('.vitals-resources').boundingBox(),statusBox=await card.locator('.vitals-statuses').boundingBox();
     assert(nameBox&&resourceBox,'Nom et ressources visibles');
     assert(!overlaps(nameBox,resourceBox),'Nom et ressources lisibles sans collision');
     if(statusBox) assert(!overlaps(resourceBox,statusBox),'Statuts actifs lisibles sans collision');
     else assert.equal(await card.locator('.vitals-statuses').evaluate(node=>node.childElementCount),0,'Statuts vides masqués');
     for(const row of await card.locator('.vitals-row').all()) assert(!overlaps(await row.locator('progress').boundingBox(),await row.locator('span').boundingBox()),'Valeurs et jauges sans chevauchement');
    }
    await page.screenshot({path:path.join(root,`hud-captures/${name}-${width}x${height}.png`)});
   }
   await page.close();
  }
  console.log('HUD vérifié dans Chromium : ordinateur, mobile portrait et paysage.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
