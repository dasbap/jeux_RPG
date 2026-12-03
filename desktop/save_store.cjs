"use strict";
const fs=require("node:fs/promises"),path=require("node:path"),{randomUUID}=require("node:crypto");
const LIMIT=32*1024*1024;
const FILES=Object.freeze({game:"game.sqlite3",previous:"previous.sqlite3",damaged:"damaged.sqlite3"});
function createSaveStore(directory){
  function filename(key){
    if(!Object.hasOwn(FILES,key))throw new Error("Clé de sauvegarde invalide.");
    return path.join(directory,FILES[key]);
  }
  async function read(key){
    try{
      const file=await fs.open(filename(key),"r");
      try{
        const stat=await file.stat();
        if(stat.size>LIMIT||!stat.isFile())throw new Error("Sauvegarde locale invalide.");
        return await file.readFile();
      }finally{await file.close();}
    }catch(error){if(error.code==="ENOENT")return null;throw error;}
  }
  async function write(key,bytes){
    const target=filename(key);
    if(!bytes.byteLength||bytes.byteLength>LIMIT)throw new Error("Sauvegarde locale invalide.");
    await fs.mkdir(directory,{recursive:true});
    const temporary=target+"."+randomUUID()+".tmp";
    try{
      const file=await fs.open(temporary,"wx",0o600);
      try{await file.writeFile(Buffer.from(bytes));await file.sync();}finally{await file.close();}
      await fs.rename(temporary,target);
    }finally{await fs.rm(temporary,{force:true});}
  }
  async function removeBackup(key) {
    if (key !== "previous" && key !== "damaged") throw new Error("Clé de sauvegarde invalide.");
    await fs.rm(filename(key), {force: true});
  }
  return {read,write,removeBackup};
}
module.exports={createSaveStore,LIMIT};
