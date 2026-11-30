"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{chromium}=require("../../../.ui-test/node_modules/playwright");
(async()=>{
 const config=JSON.parse(fs.readFileSync(0,"utf8")),out=path.resolve(".data/banks-integration");fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({headless:true,executablePath:process.env.RPG_BROWSER_EXECUTABLE}),errors=[];
 try{
  for(const current of config.cases){
   const page=await browser.newPage({viewport:{width:1440,height:960}});page.on("pageerror",error=>errors.push(error.message));
   await page.route("**/*",route=>new URL(route.request().url()).origin===config.url?route.continue():route.abort());
   await page.addInitScript(token=>sessionStorage.setItem("rpg-token",token),current.token);await page.goto(config.url);
   await page.waitForFunction(()=>typeof session!=="undefined"&&session?.tutorial&&!busy);
   await page.evaluate(()=>{RPGTutorialGuide.dismiss();RPGAudio.set("enabled",false);});
   if(current.kind==="bank"){
    if(!await page.getByRole("button",{name:"Consulter mes dépôts",exact:true}).count()){console.log(JSON.stringify(await page.evaluate(()=>({bank:session.tutorial.bank,field:session.tutorial.field_map,interactions:session.tutorial.field_interactions,npcHidden:document.getElementById("npc-view").hidden,actions:document.getElementById("npc-actions").textContent}))));await page.screenshot({path:path.join(out,"bank-missing.png")});}
    await page.getByRole("button",{name:"Consulter mes dépôts",exact:true}).click();assert(await page.locator("#bank-view").isVisible());
    await page.locator("#bank-quantity").fill("20");await page.getByRole("button",{name:"Déposer la monnaie",exact:true}).click();
    await page.waitForFunction(()=>!busy&&session.tutorial.bank.funds===5020);
    await page.locator("#bank-quantity").fill("10");await page.getByRole("button",{name:"Retirer la monnaie",exact:true}).click();
    await page.waitForFunction(()=>!busy&&session.tutorial.bank.funds===5010);
    await page.locator("#bank-quantity").fill("2");await page.getByRole("button",{name:"Déposer",exact:true}).click();
    await page.waitForFunction(()=>!busy&&session.tutorial.players.find(p=>p.id===session.me).inventory.peau===1);
    const remote=page.locator('[data-bank-branch="bank_brume"][data-bank-item="peau"] button');await page.waitForFunction(()=>{const button=document.querySelector('[data-bank-branch="bank_brume"][data-bank-item="peau"] button');return button&&!button.disabled;});
    const fee=await page.evaluate(()=>{const bank=session.tutorial.bank;return bank.transfer_base_bronze+2*bank.branches.find(branch=>branch.id==="bank_brume").transfer_unit_bronze;});
    await remote.click();await page.waitForFunction(()=>!busy&&session.tutorial.bank.branches.find(branch=>branch.id==="bank_rosee").materials.peau===4);
    assert.equal(await page.evaluate(()=>session.tutorial.players.find(p=>p.id===session.me).gold),990-fee);
    await page.locator('[data-bank-branch="bank_rosee"][data-bank-item="peau"] button').click();
    await page.waitForFunction(()=>!busy&&session.tutorial.players.find(p=>p.id===session.me).inventory.peau===3);
    await page.waitForFunction(()=>{const row=document.querySelector('[data-bank-branch="bank_rosee"][data-bank-item="peau"]');return row?.querySelector("span").textContent.endsWith("×2")&&!row.querySelector("button").disabled;});
    await page.screenshot({path:path.join(out,"bank-1440.png"),animations:"disabled"});
    await page.keyboard.press("Escape");assert(await page.locator("#bank-view").isHidden());
    await page.evaluate(()=>showView("inventory",{toggle:false}));assert.match(await page.locator("#gold-balance").getAttribute("title"),/Fonds en banque/);
   }else if(current.kind==="merchant"){
    await page.getByRole("button",{name:"Commercer",exact:true}).click();assert(await page.locator("#bag-upgrade").isDisabled());
    await page.getByRole("button",{name:/Autoriser un paiement bancaire unique/}).first().click();
    await page.waitForFunction(()=>!busy&&session.tutorial.bank_permission?.item==="bag_upgrade");assert.equal(await page.evaluate(()=>session.tutorial.bank.funds),5000);
    await page.getByRole("button",{name:/Confirmer le paiement bancaire/}).click();
    await page.waitForFunction(()=>!busy&&session.tutorial.players.find(p=>p.id===session.me).bag.capacity===50);
    assert.equal(await page.evaluate(()=>session.tutorial.bank.funds),4800);assert.equal(await page.evaluate(()=>session.tutorial.bank_permission),null);
    await page.getByRole("button",{name:/Confirmer le paiement bancaire/}).waitFor({state:"hidden"});assert.equal(await page.getByRole("button",{name:/Confirmer le paiement bancaire/}).count(),0);
    await page.screenshot({path:path.join(out,"bank-payment-1440.png"),animations:"disabled"});
   }else if(current.kind==="guild"){
    await page.evaluate(()=>showView("bestiary",{toggle:false}));await page.waitForSelector(".bestiary-selected");
    assert.match(await page.locator(".bestiary-selected").innerText(),/Inconnu/);assert.match(await page.locator(".bestiary-knowledge").innerText(),/0 élimination/);
    await page.getByRole("button",{name:"Modèle 3D",exact:true}).click();assert(await page.locator(".bestiary-model3d").count());
    await page.keyboard.press("Escape");await page.getByRole("button",{name:"Consulter les relevés de la guilde",exact:true}).click();
    await page.locator("#guild-lore-search").fill("gobelin");
    const before=await page.evaluate(()=>{const me=session.tutorial.players.find(p=>p.id===session.me);return {gold:me.gold,price:session.tutorial.guild_lore.offers.find(offer=>offer.id==="goblin").price};});
    await page.locator('[data-lore-species="goblin"] button').click();
    await page.waitForFunction(()=>!busy&&session.tutorial.guild_lore.offers.find(offer=>offer.id==="goblin").purchased);
    await page.waitForFunction(()=>document.querySelector('[data-lore-species="goblin"] button')?.textContent==="Relevés déjà acquis");
    assert.equal(await page.evaluate(()=>session.tutorial.players.find(p=>p.id===session.me).gold),before.gold-before.price);
    await page.screenshot({path:path.join(out,"guild-1440.png"),animations:"disabled"});await page.keyboard.press("Escape");
    await page.evaluate(()=>showView("bestiary",{toggle:false}));await page.waitForFunction(()=>document.querySelector(".bestiary-knowledge")?.textContent.includes("Relevés de guilde acquis"));
    const note=await page.locator(".bestiary-selected").innerText();assert.match(note,/0 élimination/);assert(!/null|undefined|NaN/.test(note));
    assert(!(await page.locator(".bestiary-stat-grid dd").allTextContents()).includes("Inconnu"));
    await page.screenshot({path:path.join(out,"bestiary-purchased-1440.png"),animations:"disabled"});
   }else{
    assert.equal(await page.getByRole("button",{name:"Consulter mes dépôts",exact:true}).count(),0);assert.equal(await page.evaluate(()=>session.tutorial.bank.funds),0);
   }
   await page.close();
  }
  assert.deepEqual(errors,[]);const report={passed:true,realHTTP:true,deposits:true,withdrawals:true,transport:true,permissionOnce:true,privateAccounts:true,guildLore:true,bestiary3D:true,errors,build:false};fs.writeFileSync(path.join(out,"checks.json"),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
