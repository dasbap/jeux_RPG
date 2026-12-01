"use strict";
// Uses the existing local runtime and overlays only changed Python sources in RAM.
// Does not prepare assets, rebuild the application, or write to a user profile.
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const root=path.resolve(__dirname,"../../.."),runtime=path.join(root,"desktop/assets/vendor/pyodide");
(async()=>{
 const {loadPyodide}=await import(pathToFileURL(path.join(runtime,"pyodide.mjs")).href);
 const py=await loadPyodide({indexURL:runtime+path.sep});
 py.unpackArchive(new Uint8Array(fs.readFileSync(path.join(root,"desktop/assets/solo-engine.zip"))),"zip",{extractDir:"/engine"});
 for(const file of ["browser_solo.py","command_journal.py","service.py"])py.FS.writeFile("/engine/jeuxRPG/multiplayer/"+file,fs.readFileSync(path.join(root,"jeuxRPG/multiplayer",file)));
 py.FS.writeFile("/input.sqlite3",fs.readFileSync(process.argv[2]||path.join(root,".data/solo-save-investigation/game.sqlite3")));
 const result=py.runPython(`
import sys,json,sqlite3
sys.path.insert(0,'/engine')
from jeuxRPG.multiplayer.browser_solo import SoloGame
from jeuxRPG.multiplayer.command_journal import decode_receipt
raw=open('/input.sqlite3','rb').read()
original=sqlite3.connect(':memory:');original.deserialize(raw)
tables=('players','browser_characters','browser_settings','tutorials')
before={t:[tuple(row) for row in original.execute('SELECT * FROM '+t+' ORDER BY 1')] for t in tables}
game=SoloGame(raw)
assert {t:[tuple(row) for row in game.db.execute('SELECT * FROM '+t+' ORDER BY 1')] for t in tables}==before
small=game.save();assert len(small)<3*1024*1024
account=game.characters();token=account['token']
if not token:token=game.choose({'action':'select','player_id':account['characters'][0]['id']})['token']
for index in range(3):
 state=game.dispatch('/api/state',token=token)['session']
 assert state and state['tutorial']['battle']
 body={'request_id':'pyodide-cache-check-'+str(index),'action':'stop_move','params':{'session_id':state['id'],'revision':state['revision'],'encounter':state['tutorial']['encounter_number']}}
 answer=game.dispatch('/api/commands',body,token)
 assert answer['session']['tutorial']
 stored=game.db.execute('SELECT response FROM receipts WHERE request_id=?',(body['request_id'],)).fetchone()[0]
 assert len(stored)<4096 and decode_receipt(stored)['session']['acknowledged']
 assert game.dispatch('/api/commands',body,token)['session']['tutorial']
saved=game.save();assert len(saved)<3*1024*1024
game.close();restored=SoloGame(saved)
assert len(restored.characters()['characters'])==len(account['characters'])
restored.close()
json.dumps({'passed':True,'input_bytes':len(raw),'initial_compact_bytes':len(small),'after_commands_bytes':len(saved),'characters':len(account['characters']),'progress_preserved':True,'build':False})
`);
 console.log(result);
})().catch(e=>{console.error(e);process.exitCode=1;});
