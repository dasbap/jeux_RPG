"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url"),{execFileSync}=require("node:child_process");
const root=path.resolve(__dirname,"../../.."),runtime=path.join(root,"desktop/assets/vendor/pyodide");
(async()=>{
 const {loadPyodide}=await import(pathToFileURL(path.join(runtime,"pyodide.mjs")).href),py=await loadPyodide({indexURL:runtime+path.sep});
 const archive=execFileSync(process.env.PYTHON||"python",["-c","import sys; from jeuxRPG.multiplayer.browser_solo_assets import engine_archive; sys.stdout.buffer.write(engine_archive())"],{cwd:root,maxBuffer:32*1024*1024});
 py.unpackArchive(new Uint8Array(archive),"zip",{extractDir:"/engine"});py.FS.mkdirTree("/engine/scripts");py.FS.writeFile("/engine/scripts/verify_economy.py",fs.readFileSync(path.join(root,"test/checks/verify_economy.py")));
 console.log(py.runPython("import sys,runpy,json;sys.path.insert(0,'/engine');result=runpy.run_path('/engine/scripts/verify_economy.py',run_name='economy_check')['verify']();json.dumps({**result,'runtime':'Pyodide','build':False})"));
})().catch(error=>{console.error(error);process.exitCode=1;});
