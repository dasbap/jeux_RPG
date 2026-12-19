"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{chromium}=require("../../../.ui-test/node_modules/playwright");
(async()=>{
 const config=JSON.parse(fs.readFileSync(0,"utf8")),out=path.resolve(".data/journal-integration");fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({headless:true,executablePath:process.env.RPG_BROWSER_EXECUTABLE});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:960}}),errors=[],assetFailures=[],results=[];
  page.on("pageerror",error=>errors.push(error.message));page.on("response",response=>{if(/journal[_\.]/.test(response.url())&&response.status()>=400)assetFailures.push([response.url(),response.status()]);});
  await page.route("**/*",route=>new URL(route.request().url()).origin===config.url?route.continue():route.abort());
  await page.addInitScript(token=>sessionStorage.setItem("rpg-token",token),config.token);
  await page.goto(config.url);await page.waitForFunction(()=>typeof session!=="undefined"&&session?.tutorial&&!busy);
  await page.evaluate(()=>{RPGTutorialGuide.dismiss();RPGAudio.set("enabled",false);showView("inventory",{toggle:false});});
  await page.waitForSelector("#rpg-journal:not([hidden])");
  const ink=await page.evaluate(()=>{
   const lum=rgb=>rgb.map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
   const paper=lum([237,220,186]);
   return ["gold-balance","market-wallet"].map(id=>{const node=document.getElementById(id),color=getComputedStyle(node).color,foreground=lum(color.match(/[\d.]+/g).slice(0,3).map(Number));return {id,color,contrast:(Math.max(paper,foreground)+.05)/(Math.min(paper,foreground)+.05)};});
  });
  assert(ink.every(item=>item.contrast>=4.5),JSON.stringify(ink));
  await page.locator("#inventory-search").fill("bo");await page.locator("#inventory-search").evaluate(input=>{input.focus();input.setSelectionRange(1,2);});
  await page.evaluate(()=>renderGame(session.tutorial));
  assert.equal(await page.locator("#inventory-search").evaluate(input=>document.activeElement===input&&input.value==="bo"&&input.selectionStart===1),true);
  await page.locator("#inventory-search").fill("");
  const bag=await page.evaluate(()=>({actor:session.tutorial.players.find(p=>p.id===session.me),cards:[...document.querySelectorAll("#inventory-details .material-card")].map(card=>({id:card.dataset.material,quantity:Number(card.dataset.quantity)}))}));
  assert(bag.actor.bag);assert.equal(bag.actor.bag.capacity,40);assert(bag.cards.length>0);
  for(const item of bag.actor.bag.items){const stacks=bag.cards.filter(card=>card.id===item.id);assert.equal(stacks.reduce((sum,card)=>sum+card.quantity,0),item.quantity);assert(stacks.every(card=>card.quantity<=item.stack_limit));}
  assert.match(await page.locator("#bag-status").innerText(),/40 emplacements/);
  await page.evaluate(()=>showView("stats",{toggle:false}));
  assert((await page.locator(".character-class-description").innerText()).length>30);
  assert.match(await page.locator("#character-details").innerText(),/Renommée globale/);
  await page.evaluate(()=>showView("inventory",{toggle:false}));
  async function assertBookAttachments(){
   const geometry=await page.evaluate(()=>{
    const book=document.querySelector(".journal-window").getBoundingClientRect(),context=document.getElementById("journal-context").getBoundingClientRect();
    return {topAttached:context.bottom>=book.top+book.height*.045,sideAttached:[...document.querySelectorAll(".journal-bookmarks")].filter(nav=>nav.children.length).every(nav=>{const r=nav.getBoundingClientRect();return nav.classList.contains("journal-bookmarks-left")?r.right>=book.left+book.width*.03:r.left<=book.right-book.width*.03;})};
   });
   assert(geometry.topAttached&&geometry.sideAttached,`Bookmarks must overlap the paper edges: ${JSON.stringify(geometry)}`);
  }
  async function assertGlobalFit(){
   const geometry=await page.locator('#region-map > svg[data-map="general"]').evaluate(svg=>{const view=svg.viewBox.baseVal;return {view:[view.x,view.y,view.width,view.height],outside:[...svg.querySelectorAll("text,circle,path.known-route")].filter(node=>{const b=node.getBBox();return b.x<view.x-1||b.y<view.y-1||b.x+b.width>view.x+view.width+1||b.y+b.height>view.y+view.height+1;}).map(node=>node.textContent||node.tagName)};});
   assert.deepEqual(geometry.outside,[],`Global map must initially fit the page: ${JSON.stringify(geometry)}`);
  }
  for(const view of ["inventory","equipment","stats","quest","biography","map","bestiary","achievements","social","guide","options"]){
   await page.locator(`[data-journal-view="${view}"]`).click();await page.waitForTimeout(120);
   const result=await page.evaluate(view=>{
    const root=document.getElementById(view==="map"?"region-view":`${view}-view`),context=document.getElementById("journal-context").getBoundingClientRect(),body=document.getElementById("journal-content").getBoundingClientRect();
    const ids=[...document.querySelectorAll("[id]")].map(node=>node.id);
    return {view,visible:!!root&&!root.hidden&&!!root.closest("#rpg-journal"),bookmarkCount:document.querySelectorAll(".journal-bookmark").length,active:document.querySelectorAll('.journal-bookmark[aria-current="page"]').length,contextAbovePages:context.bottom<=body.top,horizontalOverflow:document.documentElement.scrollWidth>innerWidth,duplicateIds:ids.filter((id,index)=>ids.indexOf(id)!==index)};
   },view);
   const colors = await page.evaluate(() => {
    const selectors = [
     "#character-details > p", ".character-stat-grid > div",
     "#social-search", "#guild-create", ".social-row",
     "#options-view > button", ".quest-card", ".atlas-menu th",
     ".equipment-slot", ".atlas-point-button", ".status-badge"
    ];
    const rgb = value => value.match(/[\d.]+/g).slice(0, 3).map(Number);
    const luminance = value => rgb(value).map(v => v / 255)
     .map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
     .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
    return [...document.querySelectorAll(selectors.map(s => "#rpg-journal " + s).join(","))]
     .filter(node => node.getClientRects().length)
     .map(node => {
      const style = getComputedStyle(node);
      const fg = luminance(style.color);
      const bg = luminance(style.backgroundColor);
      const [r, g, blue] = rgb(style.backgroundColor);
      return {
       element: node.id || node.className,
       contrast: (Math.max(fg, bg) + 0.05) / (Math.min(fg, bg) + 0.05),
       warm: r >= g && g >= blue,
       backgroundImage: style.backgroundImage
      };
     });
   });
   assert(colors.every(item => item.warm && item.contrast >= 4.5 && item.backgroundImage === "none"), JSON.stringify(colors));
   assert(result.visible,JSON.stringify(result));assert.equal(result.bookmarkCount,11);assert.equal(result.active,1);assert(result.contextAbovePages,JSON.stringify(result));assert(!result.horizontalOverflow,view);assert.deepEqual(result.duplicateIds,[],view);results.push(result);
   await assertBookAttachments();
   await page.screenshot({path:path.join(out,`${view}-1440.png`),animations:"disabled"});
   if(view==="map"){
    const headingContrast=await page.locator(".atlas-navigation .atlas-eyebrow").evaluate(node=>{const rgb=getComputedStyle(node).color.match(/[\d.]+/g).slice(0,3).map(Number),lum=rgb=>rgb.map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0),a=lum(rgb),b=lum([237,220,186]);return(Math.max(a,b)+.05)/(Math.min(a,b)+.05);});assert(headingContrast>=4.5,`Map heading contrast ${headingContrast}`);
    assert.equal(await page.locator("#region-camera").count(),0,"The recenter toolbar must be removed");
    await page.locator('.journal-map-levels [data-selector="[data-atlas-world]"]').click();await assertGlobalFit();
    const cardinalAudit=await page.locator('#region-map > svg[data-map="general"]').evaluate(svg=>{
     const places=session.tutorial.world.places;
     const nodes=[...svg.querySelectorAll(".map-node[data-destination]")];
     return {
      compass:[...svg.querySelectorAll(".atlas-compass-label")].map(node=>node.textContent),
      directed:[...svg.querySelectorAll(".atlas-branch[data-cardinal-directions]")].map(node=>node.dataset.cardinalDirections).filter(Boolean),
      explored:svg.querySelectorAll(".map-node .visited-node").length,
      known:svg.querySelectorAll(".map-node .known-node").length,
      undiscovered:svg.querySelectorAll(".map-node .unknown-node").length,
      knowledgeMatches:nodes.every(node=>{const place=places.find(item=>item.id===node.dataset.destination),circle=node.querySelector("circle"),expected=place.knowledge==="reported"?"known-node":place.visited?"visited-node":"unknown-node";return place&&circle.classList.contains(expected);}),
      routeCount:svg.querySelectorAll("path.atlas-branch[data-route-id]").length,
      positionsMatch:nodes.length===places.length&&nodes.every(node=>{
       const place=places.find(item=>item.id===node.dataset.destination),circle=node.querySelector("circle");
       return place&&Math.abs(Number(circle.getAttribute("cx"))-place.x)<.01&&Math.abs(Number(circle.getAttribute("cy"))-place.y)<.01;
      })
     };
    });
    assert.deepEqual(cardinalAudit.compass,["N","E","S","O"]);
    assert(cardinalAudit.directed.length>0,JSON.stringify(cardinalAudit));
    assert(cardinalAudit.routeCount>0,JSON.stringify(cardinalAudit));
    assert(cardinalAudit.positionsMatch,JSON.stringify(cardinalAudit));
    assert(
     cardinalAudit.explored > 0 &&
     cardinalAudit.known > 0 &&
     cardinalAudit.undiscovered === 0,
     `The atlas must show explored and reported places without leaking undiscovered regions: ${JSON.stringify(cardinalAudit)}`
    );
    assert(cardinalAudit.knowledgeMatches,JSON.stringify(cardinalAudit));
    const map=page.locator('#region-map > svg[data-map]:not([hidden])');
    const geometry=await map.evaluate(svg=>{const rect=svg.getBoundingClientRect(),page=document.getElementById("journal-content").getBoundingClientRect(),style=getComputedStyle(svg);return {bottom:rect.bottom,pageBottom:page.bottom,top:rect.top,pageTop:page.top,background:style.backgroundColor,backgroundImage:style.backgroundImage,border:style.borderTopWidth};});
    assert(geometry.bottom<=geometry.pageBottom+1&&geometry.top>=geometry.pageTop-1,JSON.stringify(geometry));assert.equal(geometry.background,"rgba(0, 0, 0, 0)");assert.equal(geometry.backgroundImage,"none");assert.equal(geometry.border,"0px");
    const before=await map.getAttribute("viewBox");await map.hover();await page.mouse.wheel(0,-200);await page.waitForTimeout(120);assert.notEqual(await map.getAttribute("viewBox"),before,"Mouse wheel still zooms the existing map");
    const zoomed=await map.getAttribute("viewBox"),box=await map.boundingBox();await page.mouse.move(box.x+box.width*.8,box.y+box.height*.85);await page.mouse.down();await page.mouse.move(box.x+box.width*.65,box.y+box.height*.72,{steps:5});await page.mouse.up();assert.notEqual(await map.getAttribute("viewBox"),zoomed,"Dragging still moves the existing map");
    await page.screenshot({path:path.join(out,"map-1440-zoomed.png"),animations:"disabled"});
    const panned=await map.getAttribute("viewBox");await page.evaluate(()=>renderGame(session.tutorial));assert.equal(await map.getAttribute("viewBox"),panned,"Refreshing must preserve manual camera navigation");
    await page.locator('.journal-map-levels [data-selector="[data-atlas-world]"]').click();await assertGlobalFit();
    await page.screenshot({path:path.join(out,"map-1440.png"),animations:"disabled"});
    await page.locator('.journal-map-levels [data-selector="[data-atlas-detail]"]').click();
    assert.equal(await page.locator('.journal-map-levels [data-selector="[data-atlas-detail]"]').getAttribute("aria-pressed"),"true");
    const detailed=page.locator('#region-map > svg[data-map^="detail:"]:not([hidden])');assert(await detailed.isVisible());
    assert.equal(await detailed.evaluate(svg=>getComputedStyle(svg).backgroundColor),"rgba(0, 0, 0, 0)");assert.equal(await detailed.evaluate(svg=>getComputedStyle(svg).backgroundImage),"none");
    await page.screenshot({path:path.join(out,"map-detail-1440.png"),animations:"disabled"});
   }
   if(view==="bestiary"){
    await page.getByRole("button",{name:"Modèle 3D",exact:true}).click();await page.waitForTimeout(250);assert(await page.locator("#bestiary-details .bestiary-model3d").count());
    await page.getByRole("button",{name:"Créature suivante",exact:true}).click();assert.equal(await page.locator("#rpg-journal .bestiary-selected").count(),1);
   }
  }
  await page.locator("#journal-close").click();
  await page.getByRole("button",{name:"Commercer",exact:true}).click();
  assert(await page.locator("#trade-view").isVisible());assert(await page.locator("#rpg-journal").isHidden());
  assert.equal(await page.locator("#inventory-view #market-panel").count(),0);
  const purchase=page.locator('#trade-view [data-market-action="buy"]:enabled').first(),item=await purchase.evaluate(button=>button.closest("[data-market-item]").dataset.marketItem);
  const beforeBuy=await page.evaluate(item=>{const me=session.tutorial.players.find(p=>p.id===session.me);return {quantity:me.inventory[item]||0,gold:me.gold,price:me.market.find(p=>p.id===item).buy};},item);
  await purchase.click();await page.waitForFunction(({item,before})=>!busy&&session.tutorial.players.find(p=>p.id===session.me).inventory[item]===before+1,{item,before:beforeBuy.quantity});
  assert.equal(await page.evaluate(()=>session.tutorial.players.find(p=>p.id===session.me).gold),beforeBuy.gold-beforeBuy.price);
  await page.screenshot({path:path.join(out,"trade-1440.png"),animations:"disabled"});
  const upgrade=await page.evaluate(()=>{const actor=session.tutorial.players.find(p=>p.id===session.me);return {gold:actor.gold,price:actor.bag.upgrade_price};});
  await page.locator("#bag-upgrade").click();await page.waitForFunction(()=>!busy&&session.tutorial.players.find(p=>p.id===session.me).bag.capacity===50);
  assert.equal(await page.evaluate(()=>session.tutorial.players.find(p=>p.id===session.me).gold),upgrade.gold-upgrade.price);
  await page.keyboard.press("Escape");assert(await page.locator("#trade-view").isHidden());
  await page.evaluate(()=>showView("equipment",{toggle:false}));
  await page.locator('#equipment-view [data-recipe="casque"] [data-equipment-action="equip"]').click();
  await page.waitForFunction(()=>!busy&&session.tutorial.players.find(p=>p.id===session.me).gear.some(p=>p.recipe==="casque"));
  await page.locator('#equipment-view [data-recipe="casque"] [data-equipment-action="unequip"]').click();
  await page.waitForFunction(()=>!busy&&!session.tutorial.players.find(p=>p.id===session.me).gear.some(p=>p.recipe==="casque"));
  await page.locator("#journal-close").click();await page.getByRole("button",{name:"Commercer",exact:true}).click();
  const sale=page.locator('#trade-view [data-gear-sale="casque"]');const beforeSale=await page.evaluate(()=>{const actor=session.tutorial.players.find(p=>p.id===session.me);return {gold:actor.gold,price:actor.gear_market.find(piece=>piece.recipe==="casque").sell};});
  await sale.getByRole("button",{name:"Vendre l’équipement",exact:true}).click();
  await page.waitForFunction(()=>!busy&&!session.tutorial.players.find(p=>p.id===session.me).stored_gear.some(piece=>piece.recipe==="casque"));
  assert.equal(await page.evaluate(()=>session.tutorial.players.find(p=>p.id===session.me).gold),beforeSale.gold+beforeSale.price);
  await page.keyboard.press("Escape");await page.evaluate(()=>showView("equipment",{toggle:false}));
  const soldHelmet = await page.evaluate(() => {
   const actor = session.tutorial.players.find(p => p.id === session.me);
   return actor.forge.find(piece => piece.recipe === "casque");
  });
  assert(soldHelmet && !soldHelmet.owned && !soldHelmet.equipped, "Sold equipment remains known but not owned");
  const soldAction = page.locator('#equipment-view [data-recipe="casque"] .gear-action');
  assert.equal(await soldAction.count(), 1, "Known sold equipment remains in the catalogue");
  assert.equal(await soldAction.innerText(), "Non possédé");
  assert(await soldAction.isDisabled());
  await page.locator('[data-journal-view="inventory"]').click();await page.locator('[data-journal-view="guide"]').click();await page.locator("#journal-back").click();
  assert.equal(await page.evaluate(()=>currentView),"inventory");
  await page.keyboard.press("Escape");assert(await page.locator("#rpg-journal").isHidden());
  await page.evaluate(()=>showView("inventory",{toggle:false}));
  const discarded=await page.locator("#inventory-details .material-card").first().getAttribute("data-material"),beforeDiscard=await page.evaluate(id=>session.tutorial.players.find(p=>p.id===session.me).inventory[id],discarded);
  await page.locator("#inventory-details .material-card").first().click();await page.locator(".journal-discard input").fill("1");await page.getByRole("button",{name:"Jeter",exact:true}).click();
  await page.waitForFunction(({id,before})=>!busy&&(session.tutorial.players.find(p=>p.id===session.me).inventory[id]||0)===before-1,{id:discarded,before:beforeDiscard});
  await page.keyboard.press("Escape");
  await page.keyboard.press("h");assert.equal(await page.evaluate(()=>currentView),"guide");
  for(const viewport of [{width:1920,height:1080},{width:844,height:390}]){
   await page.setViewportSize(viewport);
   for(const view of ["inventory","map"]){
    await page.evaluate(view=>showView(view,{toggle:false}),view);await page.waitForTimeout(150);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await assertBookAttachments();
    if(view==="map"){
     assert.equal(await page.locator("#region-camera").count(),0);
     await page.locator('.journal-map-levels [data-selector="[data-atlas-world]"]').click();await assertGlobalFit();
     const bounds=await page.locator('#region-map > svg[data-map]:not([hidden])').evaluate(svg=>{const rect=svg.getBoundingClientRect(),paper=document.getElementById("journal-content").getBoundingClientRect();return {bottom:rect.bottom,pageBottom:paper.bottom,background:getComputedStyle(svg).backgroundColor,ancestors:[svg,svg.parentElement,document.getElementById("region-view"),document.getElementById("journal-content")].map(node=>{const r=node.getBoundingClientRect(),s=getComputedStyle(node);return {tag:node.id||node.tagName,top:r.top,bottom:r.bottom,height:s.height,minHeight:s.minHeight,padding:s.padding,margin:s.margin,transform:s.transform,gap:s.gap,rows:s.gridTemplateRows};})};});
     assert(bounds.bottom<=bounds.pageBottom+1,JSON.stringify({viewport,...bounds}));assert.equal(bounds.background,"rgba(0, 0, 0, 0)");
    }
    await page.screenshot({path:path.join(out,`${view}-${viewport.width}.png`),animations:"disabled",fullPage:true});
   }
  }
  assert.deepEqual(assetFailures,[]);assert.deepEqual(errors,[]);
  const report={passed:true,menus:results,inkContrast:ink,transparentMap:true,mapToolbarRemoved:true,globalMapFits:true,bookmarksAttached:true,mapWheelAndPan:true,commerceSeparate:true,realPurchase:true,realHTTP:true,realEquipmentTransactions:true,bestiary3D:true,errors,assetFailures,viewports:[1440,1920,844],build:false};
  fs.writeFileSync(path.join(out,"checks.json"),JSON.stringify(report,null,2)+"\n");console.log(JSON.stringify({passed:true,menus:results.length,errors,assetFailures,realEquipmentTransactions:true,build:false}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
