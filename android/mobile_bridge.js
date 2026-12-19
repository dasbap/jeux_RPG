"use strict";
(() => {
  const bridge=globalThis.rpgNativeApi;
  if(!bridge) return;
  const originalFetch=globalThis.fetch.bind(globalThis),pending=new Map();
  let sequence=0,exiting=false;
  bridge.onmessage=event=>{
    const result=JSON.parse(event.data),task=pending.get(result.id);
    if(!task)return;
    pending.delete(result.id);task.cleanup();task.resolve(result);
  };
  function saveRequest(type, fields={}) {
    const id=++sequence;
    return new Promise((resolve,reject)=>{
      const deadline=setTimeout(()=>{pending.delete(id);reject(new Error("Sélection de sauvegarde interrompue."));},120000);
      pending.set(id,{resolve:result=>result.error?reject(new Error(result.error)):resolve(result),cleanup:()=>clearTimeout(deadline)});
      try { bridge.postMessage(JSON.stringify({type,id,...fields})); }
      catch(error){pending.delete(id);clearTimeout(deadline);reject(error);}
    });
  }
  globalThis.rpgSaveFiles={
    async exportSave(bytes) {
      if(bytes.byteLength>32*1024*1024)throw new Error("Sauvegarde trop volumineuse (maximum 32 Mo).");
      const chunks=[];
      for(let offset=0;offset<bytes.length;offset+=32766)chunks.push(btoa(String.fromCharCode(...bytes.subarray(offset,offset+32766))));
      const result=await saveRequest("save_export",{data:chunks.join("")});
      return !result.cancelled;
    },
    async importSave() {
      const result=await saveRequest("save_import");
      return result.cancelled?null:Uint8Array.from(atob(result.data),character=>character.charCodeAt(0));
    },
  };
  globalThis.fetch=async(input,options={})=>{
    const request=new Request(input,options),url=new URL(request.url);
    if(url.origin!==location.origin||!url.pathname.startsWith("/api/")||url.pathname==="/api/classes")return originalFetch(input,options);
    if(request.signal.aborted)throw new DOMException("Requête annulée","AbortError");
    const id=++sequence,body=request.method==="GET"?null:await request.text();
    const result=await new Promise((resolve,reject)=>{
      const abort=()=>{pending.delete(id);reject(new DOMException("Requête annulée","AbortError"));};
      pending.set(id,{resolve,cleanup:()=>request.signal.removeEventListener("abort",abort)});
      request.signal.addEventListener("abort",abort,{once:true});
      bridge.postMessage(JSON.stringify({type:"api",id,path:url.pathname+url.search,method:request.method,headers:Object.fromEntries(request.headers),body}));
    });
    return new Response(result.body,{status:result.status,headers:result.headers});
  };
  const flush=async()=>{if(typeof soloTransport!=="undefined"&&soloTransport)await soloTransport.flush();};
  globalThis.rpgMobile={flush,exit:async()=>{
    if(exiting)return;
    const dialog=document.querySelector("dialog[open]");
    if(dialog){const event=new Event("cancel",{cancelable:true});if(dialog.dispatchEvent(event))dialog.close();return;}
    if(document.body.classList.contains("hud-menu-open")){document.getElementById("back-view").click();return;}
    exiting=true;
    try{await flush();bridge.postMessage(JSON.stringify({type:"finish"}));}
    catch{message("Sauvegarde non confirmée. Le jeu reste ouvert ; réessayez de quitter après la sauvegarde.",true);}
    finally{exiting=false;}
  }};
  document.addEventListener("visibilitychange",()=>{if(document.hidden)flush().catch(()=>{});});
})();
