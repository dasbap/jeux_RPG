"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url"),{execFileSync}=require("node:child_process");
const root=path.resolve(__dirname,"../../.."),runtime=path.join(root,"desktop/assets/vendor/pyodide");
(async()=>{
 const {loadPyodide}=await import(pathToFileURL(path.join(runtime,"pyodide.mjs")).href);
 const py=await loadPyodide({indexURL:runtime+path.sep});
 const archive=execFileSync(process.env.PYTHON||"python",["-c","import sys; from jeuxRPG.multiplayer.browser_solo_assets import engine_archive; sys.stdout.buffer.write(engine_archive())"],{cwd:root,maxBuffer:32*1024*1024});
 py.unpackArchive(new Uint8Array(archive),"zip",{extractDir:"/engine"});
 console.log(py.runPython(`
import sys,json,uuid
sys.path.insert(0,'/engine')
from jeuxRPG.multiplayer import fields,inns,tutorial,tactics
from jeuxRPG.multiplayer.browser_solo import SoloGame
game=SoloGame()
account=game.choose({'action':'create','name':'Auberge','class_name':'Knight'})
token=account['token']
session=game.service.command(token,uuid.uuid4().hex,'tutorial')['session']
player=session['me']
party=json.loads(game.db.execute('SELECT data FROM tutorials WHERE session_id=?',(session['id'],)).fetchone()[0])
inn=inns.catalogue()['inn_brume']
party['field_mode']=True
now=game.service.clock.now()
fields.enter(party,inn['map'],inn['position'],now)
party['gold'][player]=20
game.db.execute('UPDATE tutorials SET data=? WHERE session_id=?',(json.dumps(party),session['id']))
params={'session_id':session['id'],'revision':session['revision'],'inn':inn['id'],'operation':'rent','payment':'silver','expected_cost':15}
receipt=uuid.uuid4().hex
result=game.service.command(token,receipt,'inn',**params)
game.service.command(token,receipt,'inn',**params)
party=json.loads(game.db.execute('SELECT data FROM tutorials WHERE session_id=?',(session['id'],)).fetchone()[0])
assert party['gold'][player]==5
fields.enter(party,'clearing',[1,10],now)
characters={key:tutorial.unpack(value) for key,value in party['characters'].items()}
tactics.recover_defeat(party,characters,now+1,[])
assert party['field_map']=='brume'
game.db.execute('UPDATE tutorials SET data=? WHERE session_id=?',(json.dumps(party),session['id']))
saved=game.save();game.close()
restored=SoloGame(saved)
party=json.loads(restored.db.execute('SELECT data FROM tutorials WHERE session_id=?',(session['id'],)).fetchone()[0])
assert party['gold'][player]==5 and party['inns'][player]['respawn']['inn']=='inn_brume'
assert party['field_map']=='brume'
restored.close()
json.dumps({'passed':True,'runtime':'Pyodide','checks':['silver payment','duplicate request does not charge twice','defeat returns to inn','solo save/resume'],'build':False})
`));
})().catch(error=>{console.error(error);process.exitCode=1;});
