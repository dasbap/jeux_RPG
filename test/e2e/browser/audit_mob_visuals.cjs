"use strict";
// Audit the shipped renderers, rather than a second implementation of their assets.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("../../../.ui-test/node_modules/playwright");
const root=path.resolve(__dirname,"../../.."),output=path.resolve(process.argv[2]||path.join(root,".data/mob-visual-audit"));
(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const content=JSON.parse(fs.readFileSync(path.join(root,"projects/authored/content.json"),"utf8")).content;
 const mobs=JSON.parse(fs.readFileSync(path.join(root,"projects/authored/mobs.json"),"utf8")).maps;
 assert.deepEqual(content.sprites,JSON.parse(fs.readFileSync(path.join(root,"jeuxRPG/maps/content.json"),"utf8")).content.sprites,"Authored/shipped sprites differ");
 const browser=await chromium.launch({headless:true,...(process.env.RPG_BROWSER_EXECUTABLE?{executablePath:process.env.RPG_BROWSER_EXECUTABLE}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1320,height:1000}}),errors=[];
  page.on("pageerror",e=>errors.push(e.message));await page.route("**/*",route=>route.abort());
  await page.setContent('<meta charset="utf-8"><title>Audit des créatures 2D / Blender</title><style>body{background:#182730;color:#f1ead7;font:14px system-ui;margin:20px}h1{font-size:23px}section{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:20px}article{background:#293f43;border:1px solid #62746a;border-radius:8px;padding:12px;min-height:225px}h2{font-size:16px;margin:0 0 6px}.pictures{display:flex;align-items:center;justify-content:space-around;height:165px}.pixel{width:96px;height:96px;image-rendering:pixelated}.model{width:130px;height:160px}small{display:block;overflow-wrap:anywhere;color:#c9d3be}</style><h1>Chaque espèce : sprite 2D, Blender de face et de trois quarts</h1><main></main>');
  for(const file of ["sprites.js","models_3d_data.js","models_3d.js","scene_3d.js"])await page.addScriptTag({content:fs.readFileSync(path.join(root,"jeuxRPG/multiplayer/web",file),"utf8")});
  const rows=await page.evaluate(({catalog,mobs})=>{
   const canvas=document.createElement("canvas");canvas.width=260;canvas.height=320;
   const gl=canvas.getContext("webgl",{alpha:true,antialias:true,preserveDrawingBuffer:true});if(!gl)throw Error("WebGL unavailable");
   const shader=(type,source)=>{const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));return s;};
   const program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,"attribute vec3 p;attribute vec3 c;varying vec3 color;void main(){gl_Position=vec4(p.x*.75,(p.y*.8-p.z*.30)*.8-.68,-(p.z+p.y*.3)*.12,1.0);color=c;}"));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,"precision mediump float;varying vec3 color;void main(){gl_FragColor=vec4(color,1.0);}"));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));gl.useProgram(program);gl.enable(gl.DEPTH_TEST);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
   for(const [name,offset] of [["p",0],["c",12]]){const index=gl.getAttribLocation(program,name);gl.enableVertexAttribArray(index);gl.vertexAttribPointer(index,3,gl.FLOAT,false,24,offset);}
   const resolve=(id,seen=[])=>{if(seen.includes(id)||!mobs[id])throw Error("Invalid parent "+id);const item=mobs[id];return item.parent?{...resolve(item.parent,[...seen,id]),...item}:item;};
   let section;const rows=[];
   for(const [i,id] of Object.keys(mobs).entries()){
    if(i%9===0){section=document.createElement("section");document.querySelector("main").append(section);}
    const mob=resolve(id),target="mob:"+id,body=catalog.bindings[target],sprite=catalog.assets[body];if(!sprite)throw Error("Missing sprite "+target);
    const look={target,id:body,weapon:catalog.equipment?.[target]||"",color:catalog.colors?.[target]||sprite.palette[3]},model=RPGModels3D.resolve(look),entity=RPGModelData.entities[target];if(!model||!entity)throw Error("Missing Blender entity "+target);
    if(entity.body!==body||entity.weapon!==look.weapon||entity.color!==look.color)throw Error("Stale Blender binding "+target);
    for(const clip of ["Idle","Walk","Attack","Hit","Death"]){
     if(!model.clips[clip])throw Error("Missing clip "+target+" "+clip);
     for(const time of [0,model.clips[clip].duration/2,model.clips[clip].duration]){const mesh=new RPGScene3D.Mesh();RPGModels3D.draw(mesh,{position:[0,0],look,animation:{clip,time}},time);if(!mesh.data.length||!mesh.data.every(Number.isFinite))throw Error("Invalid pose "+target+" "+clip);}
    }
    const card=document.createElement("article"),title=document.createElement("h2"),pictures=document.createElement("div"),pixel=document.createElement("img");pictures.className="pictures";title.textContent=`${i+1}. ${mob.name}`;pixel.className="pixel";pixel.src=spriteDataUri(sprite,catalog.assets[look.weapon]||null,look.color);pictures.append(pixel);
    for(const yaw of [0,-.65]){const mesh=new RPGScene3D.Mesh(),actor={position:[0,0],look,unit:{},yaw,animation:{clip:"Idle",time:0}};if(!RPGModels3D.draw(mesh,actor,0)||!mesh.data.length||!mesh.data.every(Number.isFinite))throw Error("Invalid geometry "+target);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh.data),gl.STATIC_DRAW);gl.drawArrays(gl.TRIANGLES,0,mesh.data.length/6);if(gl.getError()!==gl.NO_ERROR)throw Error("WebGL error "+target);const img=document.createElement("img");img.className="model";img.src=canvas.toDataURL();pictures.append(img);}
    const note=document.createElement("small");note.textContent=`${id} · ${mob.race} · ${body} · ${look.weapon||"sans arme"} · ${look.color}`;card.append(title,pictures,note);section.append(card);
    rows.push({id,name:mob.name,race:mob.race,parent:mob.parent||null,body,sprite_name:sprite.name,weapon:look.weapon,color:look.color,model:model.key,clips:Object.keys(model.clips),page:Math.floor(i/9)+1});
   }
   return rows;
  },{catalog:content.sprites,mobs});
  for(const row of rows){row.same_2d_as=rows.filter(other=>other.id!==row.id&&other.body===row.body&&other.weapon===row.weapon&&other.color===row.color).map(other=>other.id);row.same_3d_as=rows.filter(other=>other.id!==row.id&&other.model===row.model).map(other=>other.id);}
  await page.locator("img").evaluateAll(images=>Promise.all(images.map(img=>img.decode())));
  assert.equal(rows.length,Object.keys(mobs).length);assert.deepEqual(errors,[]);
  for(const [i,section] of (await page.locator("section").all()).entries())await section.screenshot({path:path.join(output,`mobs-${i+1}.png`)});
  // The gallery is standalone: images are embedded, no local server is required.
  await page.locator("script").evaluateAll(scripts=>scripts.forEach(script=>script.remove()));
  fs.writeFileSync(path.join(output,"index.html"),await page.content());fs.writeFileSync(path.join(output,"inventory.json"),JSON.stringify(rows,null,2)+"\n");
  console.log(JSON.stringify({passed:true,species:rows.length,pages:Math.ceil(rows.length/9),output}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
