"use strict";
const fs=require("node:fs/promises"),path=require("node:path"),{randomUUID}=require("node:crypto");
const LIMIT=32*1024*1024;
const FILES=Object.freeze({game:"game.sqlite3",previous:"previous.sqlite3",damaged:"damaged.sqlite3"});
function createSaveStore(directory){
  function filename(key){
    if(!Object.hasOwn(FILES,key))throw new Error("Clé de sauvegarde invalide.");
    return path.join(directory,FILES[key]);
  }
  const resetPath = path.join(directory, "reset.sqlite3");
  let pending = Promise.resolve();
  function serial(operation) {
    const result = pending.then(operation);
    pending = result.catch(() => {});
    return result;
  }
  async function readFile(filePath){
    try{
      const file=await fs.open(filePath,"r");
      try{
        const stat=await file.stat();
        if(stat.size>LIMIT||!stat.isFile())throw new Error("Sauvegarde locale invalide.");
        return await file.readFile();
      }finally{await file.close();}
    }catch(error){if(error.code==="ENOENT")return null;throw error;}
  }
  async function writeFile(target,bytes){
    if(!bytes.byteLength||bytes.byteLength>LIMIT)throw new Error("Sauvegarde locale invalide.");
    await fs.mkdir(directory,{recursive:true});
    const temporary=target+"."+randomUUID()+".tmp";
    try{
      const file=await fs.open(temporary,"wx",0o600);
      try{await file.writeFile(Buffer.from(bytes));await file.sync();}finally{await file.close();}
      await fs.rename(temporary,target);
    }finally{await fs.rm(temporary,{force:true});}
  }
  async function finishReset() {
    await fs.rm(filename("previous"), {force: true});
    await fs.rm(filename("damaged"), {force: true});
    await fs.rename(resetPath, filename("game"));
  }
  return {
    read: key => serial(async () => {
      const target = filename(key);
      const reset = await readFile(resetPath);
      if (reset) {
        await finishReset().catch(() => {});
        return key === "game" ? reset : null;
      }
      return readFile(target);
    }),
    write: (key, bytes) => serial(async () => {
      if (await readFile(resetPath)) await finishReset();
      await writeFile(filename(key), bytes);
    }),
    reset: bytes => serial(async () => {
      await writeFile(resetPath, bytes);
      await finishReset().catch(() => {});
    }),
  };
}
module.exports={createSaveStore,LIMIT};
