"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),{execFileSync}=require("node:child_process");
const {_electron}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),profile=fs.mkdtempSync(path.join(root,".data/day-night-desktop-")),executablePath=process.env.RPG_DESKTOP_EXECUTABLE||path.join(root,"dist/client/win-unpacked/Jeux-RPG.exe");
const env={...process.env,RPG_DESKTOP_TEST:"1",RPG_DESKTOP_DATA_DIR:profile};delete env.ELECTRON_RUN_AS_NODE;
async function launch(){const app=await _electron.launch({executablePath,env,timeout:60000});await app.evaluate(({BrowserWindow,session})=>{BrowserWindow.getAllWindows()[0].webContents.setBackgroundThrottling(false);session.fromPartition("persist:jeux-rpg").webRequest.onBeforeRequest({urls:["https://*/*","http://*/*","wss://*/*","ws://*/*"]},(_d,callback)=>callback({cancel:true}));});const page=await app.firstWindow();await page.waitForLoadState("domcontentloaded");return{app,page};}
async function read(page){await page.evaluate(()=>soloTransport.flush());return page.evaluate(async()=>{const db=await new Promise((resolve,reject)=>{const r=indexedDB.open("jeux-rpg-solo",1);r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});try{return await new Promise((resolve,reject)=>{const tx=db.transaction("saves","readonly"),r=tx.objectStore("saves").get("game");tx.oncomplete=()=>resolve(btoa(Array.from(new Uint8Array(r.result),b=>String.fromCharCode(b)).join("")));tx.onerror=()=>reject(tx.error);});}finally{db.close();}});}
async function seed(page,night,near=false){
 const saved=await read(page),code=[
  "import os,json,sqlite3,sys,time",
  "os.environ['RPG_MAPS_FILE']=str(__import__('pathlib').Path('jeuxRPG/maps').resolve())",
  "from jeuxRPG.multiplayer import fields,progression,spawn_cycles",
  "db=sqlite3.connect(':memory:');db.deserialize(sys.stdin.buffer.read())",
  "row=db.execute('SELECT session_id,data FROM tutorials').fetchone();p=json.loads(row[1]);player=next(iter(p['characters']))",
  "p.update(field_mode=True,step='complete',combat_step='complete');fields.enter(p,'clearing',[1,10],0)",
  "p['mobs']=p['mobs'][:1];m=p['mobs'][0];m.update(position=["+(near?4:7)+",10],home=[7,10],route=[],next_move=1e12,next_attack=1e12)",
  "p['battle']['next_brain']=1e12;p['ready']={player:0};p['skill_ready']={player:{}}",
  "p['spawn_timers']={'clearing':{k:{'next_at':1e12,'interval':v['interval']} for k,v in spawn_cycles.groups('clearing',fields.MAPS['clearing']).items()}}",
  "at="+(night?600:0)+"*progression.RATIO",
  "db.execute('UPDATE tutorials SET data=? WHERE session_id=?',(json.dumps(p),row[0]))",
  "values={'epoch_wall':str(time.time()),'epoch_game':str(at),'last_game':str(at),'clock_ratio':str(progression.RATIO)}",
  "db.executemany('INSERT OR REPLACE INTO meta(key,value) VALUES (?,?)',values.items());db.commit();sys.stdout.buffer.write(db.serialize())"
 ].join("\n");
 const bytes=execFileSync(process.env.PYTHON||"python",["-c",code],{cwd:root,input:Buffer.from(saved,"base64")});
 await page.evaluate(()=>soloTransport.close());await page.evaluate(async value=>{const db=await new Promise((resolve,reject)=>{const r=indexedDB.open("jeux-rpg-solo",1);r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});try{await new Promise((resolve,reject)=>{const tx=db.transaction("saves","readwrite");tx.objectStore("saves").put(Uint8Array.from(atob(value),c=>c.charCodeAt(0)),"game");tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});}finally{db.close();}},bytes.toString("base64"));
 await page.reload();await page.waitForFunction(phase=>session?.tutorial?.battle?.environment?.phase===phase,night?"night":"day",{timeout:60000});await page.evaluate(()=>RPGTutorialGuide.dismiss());
}
async function strike(page,target){return page.evaluate(async target=>{await refresh();const response=await soloTransport.request("/api/commands",{headers:{Authorization:"Bearer "+token},body:JSON.stringify({request_id:crypto.randomUUID(),action:"strike",params:{session_id:session.id,revision:session.revision,encounter:session.tutorial.encounter_number,target}})});return{status:response.status,body:await response.json()};},target);}
(async()=>{let current;try{
 current=await launch();let page=current.page;await page.click("#solo-entry");await page.locator("#characters:not([hidden])").waitFor({timeout:60000});await page.fill("#new-character-name","Veilleur nocturne");await page.selectOption("#new-character-class","Archer");await page.click("#character-create button");await page.click("#tutorial");await page.waitForFunction(()=>Boolean(session?.tutorial?.field_map),null,{timeout:60000});
 await seed(page,false);assert.equal(await page.evaluate(()=>session.tutorial.battle.environment.vision_radius),12);const target=await page.evaluate(()=>session.tutorial.mobs[0].combat_id);assert(target);
 await seed(page,true);assert.equal(await page.evaluate(()=>session.tutorial.battle.environment.vision_radius),5);assert(!await page.evaluate(id=>session.tutorial.mobs.some(m=>m.combat_id===id),target));
 const refused=await strike(page,target);assert.equal(refused.status,409,JSON.stringify(refused));assert(JSON.stringify(refused.body).includes("out_of_range"),JSON.stringify(refused));
 await seed(page,true,true);const near=await page.evaluate(()=>session.tutorial.mobs[0].combat_id),accepted=await strike(page,near);assert.equal(accepted.status,200,JSON.stringify(accepted));
 await page.evaluate(()=>soloTransport.flush());await current.app.close();current=null;current=await launch();page=current.page;await page.waitForFunction(()=>session?.tutorial?.battle?.environment?.phase==="night",null,{timeout:60000});assert.equal(await page.evaluate(()=>session.tutorial.battle.environment.vision_radius),5);
 console.log(JSON.stringify({passed:true,checks:["offline Pyodide day/night","12 to 5 cell vision","hidden target rejected by engine","near target accepted","night preserved after native restart"]}));
 }finally{if(current)await current.app.close();}})().catch(e=>{console.error(e);process.exitCode=1;});
