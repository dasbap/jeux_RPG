"use strict";
// Run the current engine in the existing Pyodide runtime; no client build or user save.
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url"),{execFileSync}=require("node:child_process");
const root=path.resolve(__dirname,"../../.."),runtime=path.join(root,"desktop/assets/vendor/pyodide");
(async()=>{
 const {loadPyodide}=await import(pathToFileURL(path.join(runtime,"pyodide.mjs")).href);
 const py=await loadPyodide({indexURL:runtime+path.sep});
 const archive=execFileSync(process.env.PYTHON||"python",["-c","import sys; from jeuxRPG.multiplayer.browser_solo_assets import engine_archive; sys.stdout.buffer.write(engine_archive())"],{cwd:root,maxBuffer:32*1024*1024});
 py.unpackArchive(new Uint8Array(archive),"zip",{extractDir:"/engine"});py.FS.mkdirTree("/engine/scripts");py.FS.writeFile("/engine/scripts/verify_torches.py",fs.readFileSync(path.join(root,"test/checks/verify_torches.py")));
 console.log(py.runPython(`
import sys,runpy,json
sys.path.insert(0,'/engine')
scenes=runpy.run_path('/engine/scripts/verify_torches.py',run_name='torch_check')['verify']()
from jeuxRPG.multiplayer.browser_solo import SoloGame
game=SoloGame();saved=game.save();game.close();restored=SoloGame(saved);restored.close()
json.dumps({'passed':True,'runtime':'Pyodide','scenes':list(scenes),'sqlite_save_resume':True,'build':False})
`));
})().catch(error=>{console.error(error);process.exitCode=1;});
