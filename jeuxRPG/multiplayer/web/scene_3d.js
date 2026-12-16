"use strict";
// Original, local low-poly models. No remote models, textures or camera controls.
(() => {
  const TILT = .72, LIFT = .78;
  const rgb = hex => [1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255);
  function environment(map){
    const cave=map.biome==="cave";
    const marine=["ocean","beach"].includes(map.biome)||/\bport\b/i.test(map.name||""),shore=marine||["river","lake"].includes(map.biome);
    return {cave,ground:cave?"#465260":marine?"#d9ce9d":shore?"#8fae85":"#b9bf72",path:cave?"#6d6861":marine?"#c4b28b":"#d9c292",water:cave?"#285264":marine?"#3c91b3":shore?"#59aeb9":"#6bb9c3",unknown:cave?"#101722":"#152b31",fog:rgb(cave?"#0c1420":"#14262b")};
  }
  function caveLights(map,seen,origin){
    return (map.decorations||[]).filter(item=>["crystal","camp"].includes(item.kind)&&(!seen||seen.has(item.position.join())))
      .sort((a,b)=>Math.hypot(a.position[0]-origin[0],a.position[1]-origin[1])-Math.hypot(b.position[0]-origin[0],b.position[1]-origin[1])).slice(0,8)
      .flatMap(item=>[...item.position,item.kind==="camp"?0:1]);
  }
  class Mesh {
    constructor(){this.data=[];}
    tri(a,b,c,color,light=1){const r=color[0]*light,g=color[1]*light,bv=color[2]*light;this.data.push(a[0],a[1],a[2],r,g,bv,b[0],b[1],b[2],r,g,bv,c[0],c[1],c[2],r,g,bv);}
    quad(a,b,c,d,color,light=1){this.tri(a,b,c,color,light);this.tri(a,c,d,color,light);}
    box(x,y,z,w,h,d,color){
      const a=x-w/2,b=x+w/2,c=z-d/2,e=z+d/2,t=y+h;
      this.quad([a,t,c],[b,t,c],[b,t,e],[a,t,e],color,1.08);
      this.quad([a,y,e],[b,y,e],[b,t,e],[a,t,e],color,.82);
      this.quad([a,y,c],[a,y,e],[a,t,e],[a,t,c],color,.68);
      this.quad([b,y,e],[b,y,c],[b,t,c],[b,t,e],color,.92);
      this.quad([b,y,c],[a,y,c],[a,t,c],[b,t,c],color,.75);
    }
    cone(x,y,z,r,h,color,sides=8){
      for(let i=0;i<sides;i++){
        const a=i*Math.PI*2/sides,b=(i+1)*Math.PI*2/sides;
        this.tri([x+Math.cos(a)*r,y,z+Math.sin(a)*r],[x,y+h,z],[x+Math.cos(b)*r,y,z+Math.sin(b)*r],color,.78+.22*Math.sin(a+.8));
      }
    }
    ball(x,y,z,rx,ry,rz,color){
      const point=(a,b)=>[x+Math.cos(a)*Math.sin(b)*rx,y+Math.cos(b)*ry,z+Math.sin(a)*Math.sin(b)*rz];
      for(let j=0;j<5;j++)for(let i=0;i<8;i++){
        const a=i*Math.PI/4,b=(i+1)*Math.PI/4,c=j*Math.PI/5,d=(j+1)*Math.PI/5;
        this.quad(point(a,c),point(b,c),point(b,d),point(a,d),color,.77+.20*Math.cos(c)+.08*Math.sin(a));
      }
    }
    ring(x,z,r,color,y=.025){
      for(let i=0;i<64;i++){
        const a=i*Math.PI/32,b=(i+1)*Math.PI/32;
        this.quad([x+Math.cos(a)*r,y,z+Math.sin(a)*r],[x+Math.cos(b)*r,y,z+Math.sin(b)*r],
          [x+Math.cos(b)*(r-.035),y,z+Math.sin(b)*(r-.035)],[x+Math.cos(a)*(r-.035),y,z+Math.sin(a)*(r-.035)],color);
      }
    }
  }
  function building(mesh,x,z,w,d){
    if(globalThis.RPGModels3D?.scenery(mesh,"house",x,z,{scale:Math.max(.5,Math.min(w/1.8,d/1.6))}))return;
    mesh.box(x,0,z,w,1.05,d,rgb("#decba3"));
    mesh.box(x,.0,z+d/2+.015,.48,.70,.04,rgb("#785039"));
    for(const offset of [-.30,.30])mesh.box(x+offset*w,.43,z+d/2+.025,.3,.35,.05,rgb("#97ccdd"));
    const a=x-w/2-.15,b=x+w/2+.15,c=z-d/2-.12,e=z+d/2+.12;
    mesh.quad([a,1.05,c],[b,1.05,c],[b,1.7,z],[a,1.7,z],rgb("#b56853"),.8);
    mesh.quad([a,1.7,z],[b,1.7,z],[b,1.05,e],[a,1.05,e],rgb("#db8867"));
    mesh.tri([a,1.05,e],[a,1.7,z],[a,1.05,c],rgb("#ce9c75"));
    mesh.tri([b,1.05,c],[b,1.7,z],[b,1.05,e],rgb("#ce9c75"),.8);
  }
  function mergeVisibility(authoritative,predicted){
    if(!authoritative)return predicted?new Set(predicted):null;
    if(!predicted)return new Set(authoritative);
    const merged=new Set(authoritative);for(const cell of predicted)merged.add(cell);return merged;
  }
  function sameExploration(a,b){
    if(a===b)return true;
    if(!a||!b||a.size!==b.size)return false;
    for(const cell of b)if(!a.has(cell))return false;
    return true;
  }
  function terrainWindow(camera){
    return {
      x:Math.floor(camera.x/2)*2,z:Math.floor(camera.z/2)*2,
      radiusX:Math.ceil(camera.halfW)+5,radiusZ:Math.ceil(camera.halfH/TILT)+5,
    };
  }
  function bridgeTile(mesh,x,z,turned,bridges,posts){
    mesh.box(x,-.13,z,1,.12,1,rgb("#b39365"));
    for(const offset of [-.38,-.13,.13,.38])mesh.box(x+(turned?offset:0),-.012,z+(turned?0:offset),turned?.018:1,.012,turned?1:.018,rgb("#80613f"));
    // Adjacent tiles share their deck. Rails belong only to exposed side edges;
    // the crossing direction stays open at both riverbanks.
    for(const sign of [-1,1]){
      const dx=turned?0:sign,dz=turned?sign:0;
      if(bridges.has(`${x+dx},${z+dz}`))continue;
      const a=x+dx*.5,b=z+dz*.5;
      for(const y of [.15,.32])mesh.box(a,y,b,turned?1:.055,.055,turned?.055:1,rgb("#927044"));
      for(const end of [-.5,.5]){
        const px=a+(turned?end:0),pz=b+(turned?0:end),key=`${px},${pz}`;
        if(posts.has(key))continue;
        posts.add(key);mesh.box(px,-.10,pz,.08,.53,.08,rgb("#80613f"));
      }
    }
  }
  function roofGroups(map){
    const remaining=new Set((map.decorations||[]).filter(d=>d.kind==="roof").map(d=>d.position.join())),groups=[];
    while(remaining.size){
      const first=remaining.values().next().value,queue=[first],cells=[];remaining.delete(first);
      for(let i=0;i<queue.length;i++){
        const p=queue[i].split(",").map(Number);cells.push(p);
        for(const [dx,dz] of [[1,0],[-1,0],[0,1],[0,-1]]){const key=`${p[0]+dx},${p[1]+dz}`;if(remaining.delete(key))queue.push(key);}
      }
      groups.push(cells);
    }
    return groups;
  }
  function roofSeen(cells,seen,walls){
    return !seen||cells.some(([x,z])=>seen.has(`${x},${z}`)||[[1,0],[-1,0],[0,1],[0,-1]].some(([dx,dz])=>{const key=`${x+dx},${z+dz}`;return walls.has(key)&&seen.has(key);}));
  }
  function decorationFootprint(item){
    const [x,z]=item.position;
    if(item.kind.startsWith("asset:")&&Array.isArray(item.footprint)&&item.footprint.length){
      return item.footprint.map(([dx,dz])=>[x+dx,z+dz]);
    }
    return [[x,z]];
  }
  function scenery(mesh,map,seen,camera){
    const theme=environment(map);
    const radiusX=camera.radiusX??camera.span*.65+5,radiusZ=camera.radiusZ??camera.span*.65+5;
    const visible=(x,z)=>Math.abs(x-camera.x)<=radiusX&&Math.abs(z-camera.z)<=radiusZ;
    const sets=Object.fromEntries(["cover","blocked","paths","water","bridges"].map(key=>[key,new Set((map[key]||[]).map(p=>p.join()))]));
    const bridgeRotations=new Map((map.bridge_rotations||[]).map(item=>[item.position.join(),item.rotation])),bridgePosts=new Set();
    for(let z=Math.max(0,Math.floor(camera.z-radiusZ));z<Math.min(map.height,camera.z+radiusZ+1);z++)for(let x=Math.max(0,Math.floor(camera.x-radiusX));x<Math.min(map.width,camera.x+radiusX+1);x++){
      if(!visible(x,z))continue;
      const key=`${x},${z}`, known=!seen||seen.has(key),road=sets.paths.has(key),water=sets.water.has(key)&&!sets.bridges.has(key);
      let color=!known?theme.unknown:water?theme.water:sets.bridges.has(key)?"#bb9464":road?theme.path:map.biome==="mountain"?"#87938a":theme.ground;
      const shade=road?1:1+Math.sin((theme.cave?x:Math.floor(x/4))*7+(theme.cave?z:Math.floor(z/4))*3)*(theme.cave?.055:.009),c=rgb(color).map(v=>v*shade);
      const level=known?(water?-.22:sets.bridges.has(key)?-.13:0):0;
      mesh.quad([x-.5,level,z-.5],[x+.5,level,z-.5],[x+.5,level,z+.5],[x-.5,level,z+.5],c);
      if(known&&water){
        for(const [dx,dz] of [[1,0],[-1,0],[0,1],[0,-1]]){
          const neighbor=`${x+dx},${z+dz}`;
          if(sets.water.has(neighbor))continue;
          const a=[x+dx*.5-dz*.5,0,z+dz*.5-dx*.5],b=[x+dx*.5+dz*.5,0,z+dz*.5+dx*.5];
          mesh.quad(a,b,[b[0],level,b[2]],[a[0],level,a[2]],rgb(theme.cave?"#323d4d":"#71654f"),dx<0?.68:.90);
        }
        mesh.box(x-.12,-.215,z,.48,.006,.025,rgb("#86c8ce"));
        mesh.box(x+.18,-.215,z+.22,.26,.006,.018,rgb("#75bbc6"));
      }
      if(known&&sets.bridges.has(key)){
        const rotation=bridgeRotations.get(key)||0;
        const turned=rotation===90||rotation===270;
        bridgeTile(mesh,x,z,turned,sets.bridges,bridgePosts);
      }
      // Expose the earth along the map edge, giving the landscape thickness.
      for(const [dx,dz] of [[1,0],[-1,0],[0,1],[0,-1]])if(x+dx<0||x+dx>=map.width||z+dz<0||z+dz>=map.height){
        const a=[x+dx*.5-dz*.5,level,z+dz*.5-dx*.5],b=[x+dx*.5+dz*.5,level,z+dz*.5+dx*.5];
        mesh.quad(a,b,[b[0],-.55,b[2]],[a[0],-.55,a[2]],rgb("#655d49"),.8);
      }
    }
    const decorations=new Set((map.decorations||[]).flatMap(item=>decorationFootprint(item).map(([x,z])=>`${x},${z}`)));
    const walls=new Set((map.decorations||[]).filter(d=>d.kind==="wall").map(d=>d.position.join()));
    for(const cells of roofGroups(map)){
      const xs=cells.map(p=>p[0]),zs=cells.map(p=>p[1]),x=(Math.min(...xs)+Math.max(...xs))/2,z=(Math.min(...zs)+Math.max(...zs))/2;
      if(visible(x,z)&&roofSeen(cells,seen,walls))building(mesh,x,z,Math.max(...xs)-Math.min(...xs)+1,Math.max(...zs)-Math.min(...zs)+1);
    }
    for(const item of map.decorations||[]){
      const [x,z]=item.position,cells=decorationFootprint(item);
      if(item.kind==="roof"||!cells.some(([cx,cz])=>visible(cx,cz))||seen&&!cells.some(([cx,cz])=>seen.has(`${cx},${cz}`)))continue;
      if (item.kind.startsWith("asset:")) {
        const rendered = globalThis.RPGModels3D?.scenery(
          mesh, item.kind.slice(6), x, z, {
            scale: item.scale ?? 1,
            yaw: (item.rotation ?? 0) * Math.PI / 180,
            y: item.elevation ?? 0
          }
        );
        if (!rendered) mesh.box(x, 0, z, .6, .6, .6, rgb("#b28a64"));
        continue;
      }
      if(theme.cave&&item.kind==="rock"){
        const exposed=[[1,0],[-1,0],[0,1],[0,-1]].some(([dx,dz])=>!sets.cover.has(`${x+dx},${z+dz}`));
        const cutaway=z>camera.z+.5,fullHeight=exposed?.75+(Math.sin(x*2.3+z*1.7)+1)*.28:1.35,height=cutaway?Math.min(.55,fullHeight):fullHeight;
        mesh.box(x,0,z,1,height,1,rgb("#454858"));
        if(exposed){if(!cutaway)mesh.cone(x-.12,height,z+.06,.42,.25,rgb("#62616f"),5);mesh.box(x,height*.4,z,.99,.06,1.01,rgb("#333d4d"));}
        continue;
      }
      if(["tree","house","rock","camp"].includes(item.kind))mesh.ball(x+.12,.012,z+.12,.48,.012,.34,rgb(theme.cave?"#1b2331":"#53724c"));
      const cliff=map.biome==="mountain"&&/ravin|passerelle/i.test(map.name||"");
      const rockHeight=item.kind==="rock"?(cliff?.65+(Math.sin(z*.7)+1)*.24:!globalThis.RPGModels3D?.12+(Math.sin(x*1.7+z*2.1)+1)*.12:0):0;
      if(rockHeight)mesh.box(x,0,z,.86,rockHeight,.82,rgb("#6f7d6b"));
      const raisedStart=mesh.data.length;
      const blenderKind=item.kind==="tree"?((x*13+z*7)%9===0?"cypress":"tree"):item.kind;
      if(!theme.cave&&["tree","rock","flowers","house","tower"].includes(item.kind)&&globalThis.RPGModels3D?.scenery(mesh,blenderKind,x,z,{scale:item.kind==="house"?.58:item.kind==="tree"?.85:1,y:rockHeight,yaw:((x*7+z*11)%8)*Math.PI/4}))continue;
      if(item.kind==="boat"){
        const wood=rgb("#8e6042"),sail=rgb("#f1e5c4");mesh.box(x,-.12,z,.72,.25,1.1,wood);
        for(const sign of [-1,1])mesh.quad([x-.36,.13,z+sign*.55],[x+.36,.13,z+sign*.55],[x+.08,.07,z+sign*.95],[x-.08,.07,z+sign*.95],wood);
        mesh.box(x,.1,z,.07,1.5,.07,rgb("#67472e"));mesh.tri([x+.04,.45,z],[x+.04,1.55,z],[x+.65,.55,z],sail);mesh.box(x,.14,z,.58,.03,.9,rgb("#c59b67"));
      }else if(item.kind==="lighthouse"){
        const stone=rgb("#eee4cb"),red=rgb("#ae6657");mesh.box(x,0,z,.7,2.15,.7,stone);
        for(const y of [.45,1.25])mesh.box(x,y,z,.72,.22,.72,red);
        mesh.box(x,2.15,z,.85,.1,.85,rgb("#424f58"));mesh.ball(x,2.45,z,.28,.28,.28,rgb("#f4db88"));mesh.cone(x,2.7,z,.55,.32,red,8);
      }else if(item.kind==="torch"){
        mesh.box(x,0,z,.30,.10,.30,rgb("#68665b"));mesh.box(x,.10,z,.09,.96,.09,rgb("#76523d"));mesh.ball(x,1.06,z,.14,.10,.14,rgb("#3e4549"));
      }else if(item.kind==="tree"){
        mesh.box(x,0,z,.18,.75,.18,rgb("#8c684b"));
        mesh.ball(x,1.0,z,.60,.65,.53,rgb("#4e8262"));mesh.ball(x-.18,1.25,z-.1,.42,.42,.4,rgb("#8bbf79"));
      }else if(item.kind==="wall"){
        mesh.box(x,0,z,.98,1.0,.98,rgb("#9ba9b1"));
        mesh.box(x-.28,1,z,.28,.20,.9,rgb("#d0d6c6"));mesh.box(x+.28,1,z,.28,.20,.9,rgb("#d0d6c6"));
      }else if(item.kind==="house")building(mesh,x,z,.94,.86);
      else if(item.kind==="rock")mesh.ball(x,.25,z,.50,.48,.44,rgb("#939f9e"));
      else if(item.kind==="crystal"){
        mesh.cone(x,0,z,.24,.9,rgb("#86dbe0"),5);
        if(theme.cave){mesh.cone(x-.23,0,z+.1,.13,.45,rgb("#8196cc"),5);mesh.cone(x+.2,0,z-.12,.11,.6,rgb("#a1e5e0"),5);}
      }
      else if(item.kind==="camp"){
        if(theme.cave){mesh.ball(x,.06,z,.28,.1,.25,rgb("#313b4b"));mesh.box(x,.08,z,.42,.12,.1,rgb("#967454"));mesh.cone(x,.18,z,.15,.48,rgb("#e68a51"),5);mesh.cone(x,.19,z,.08,.30,rgb("#ffe0a0"),5);}
        else mesh.cone(x,0,z,.48,.8,rgb("#ccab78"),4);
      }
      else if(item.kind==="barricade")mesh.box(x,.0,z,.95,.45,.18,rgb("#b48d59"));
      else if(item.kind==="bed"){mesh.box(x,0,z,.5,.22,.8,rgb("#876045"));mesh.box(x,.22,z,.47,.08,.65,rgb("#83b9af"));}
      else if(item.kind==="rack"){mesh.box(x,.1,z,.6,.8,.08,rgb("#886449"));for(const o of [-.16,.16])mesh.box(x+o,.3,z+.08,.04,.65,.04,rgb("#d6e2de"));}
      else if(item.kind==="flowers"){for(const o of [-.18,.12])mesh.ball(x+o,.12,z,.09,.1,.09,rgb(o<0?"#edb0a9":"#f5dfac"));}
      else if(item.kind==="grass"){for(const o of [-.18,.04,.21])mesh.cone(x+o,0,z+o*.5,.035,.16+o*.2,rgb("#557e48"),3);}
      if(rockHeight)for(let i=raisedStart+1;i<mesh.data.length;i+=6)mesh.data[i]+=rockHeight;
    }
    for(const point of map.cover){
      if(!visible(...point)||seen&&!seen.has(point.join())||decorations.has(point.join()))continue;
      mesh.ball(point[0],.2,point[1],.45,.4,.4,rgb(theme.cave?"#454858":"#748978"));
    }
  }
  function appearance(adventure,keys){
    const catalog=adventure.sprites||{}, target=keys.find(k=>catalog.assets?.[catalog.bindings?.[k]]);
    const id=catalog.bindings?.[target]||"chevalier_original";
    const weapon=catalog.equipment?.[target]||"";
    const color=catalog.colors?.[target]||catalog.assets?.[id]?.palette?.[3]||"#718ea1";
    return {id,weapon,color,target};
  }
  function torchFlame(mesh,position,now,phase=0){
    const [x,y,z]=position,wave=Math.sin(now*11+phase),sway=Math.sin(now*7+phase)*.035;
    mesh.cone(x+sway,y,z,.12,.32+wave*.055,rgb("#ff962f"),5);
    mesh.cone(x-sway*.5,y+.01,z,.065,.22-wave*.025,rgb("#ffe89b"),5);
    const ember=(now*.7+phase)%1;mesh.ball(x+sway,y+.22+ember*.32,z,.018*(1-ember),.025,.018,rgb("#ffd167"));
  }
  function torchLights(battle,items,now){
    return (battle.light_sources||[]).map((source,index)=>{
      const actor=source.carrier&&items.find(a=>a.id===source.carrier),position=actor?.display||source.position;
      return {...source,position,phase:index*1.71,flame:source.kind==="torch"?(actor?(globalThis.RPGModels3D?.torchPosition(actor)||[position[0]+.4,.55,position[1]]).map((v,i)=>v+(i===1?.5:0)):[position[0],1.12,position[1]]):null};
    });
  }
  function predictedVisibility(map,position,radius){
    const [sx,sy]=position.map(Math.round),cover=new Set((map.cover||[]).map(point=>point.join())),cells=new Set();
    for(let dx=-radius;dx<=radius;dx++)for(let dy=-radius;dy<=radius;dy++){
      const tx=sx+dx,ty=sy+dy;
      if(dx*dx+dy*dy>radius*radius||tx<0||ty<0||tx>=map.width||ty>=map.height)continue;
      let x=sx,y=sy,clear=true;
      const ax=Math.abs(tx-sx),ay=Math.abs(ty-sy),stepX=sx<tx?1:-1,stepY=sy<ty?1:-1;
      let error=ax-ay;
      while(x!==tx||y!==ty){
        const twice=error*2;
        if(twice>-ay){error-=ay;x+=stepX;}
        if(twice<ax){error+=ax;y+=stepY;}
        if(cover.has(`${x},${y}`)&&(x!==tx||y!==ty)){clear=false;break;}
      }
      if(clear)cells.add(`${tx},${ty}`);
    }
    return cells;
  }
  function visibilityPixels(map,vision){
    const pixels=new Uint8Array(map.width*map.height),show=(x,y)=>{if(x>=0&&y>=0&&x<map.width&&y<map.height)pixels[y*map.width+x]=255;};
    if(!vision){pixels.fill(255);return pixels;}
    for(const key of vision){const [x,y]=key.split(",").map(Number);show(x,y);}
    const walls=new Set((map.decorations||[]).filter(d=>d.kind==="wall").map(d=>d.position.join()));
    for(const cells of roofGroups(map))if(roofSeen(cells,vision,walls)){
      for(const [x,y] of cells)for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++)show(x+dx,y+dy);
    }
    // Roofs and canopies span several cells. Reveal their visible silhouette;
    // actor selection still uses the original authoritative visibility set.
    for(const item of map.decorations||[])if(["house","roof","tree","lighthouse"].includes(item.kind)&&vision.has(item.position.join())){
      const [x,y]=item.position;for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++)show(x+dx,y+dy);
    }
    for(const item of map.decorations||[])if(item.kind.startsWith("asset:")){
      const cells=decorationFootprint(item);
      if(cells.some(([x,y])=>vision.has(`${x},${y}`)))for(const [x,y] of cells)show(x,y);
    }
    return pixels;
  }
  function effectStyle(cue,look={}){
    if(cue.kind==="cast")return {kind:"cast",color:rgb("#d5c8f3"),duration:Math.max(.15,Math.min(12,cue.duration||.5))};
    const support={HEAL:["heal","#8ae8b5"],RESURRECT:["heal","#fff0bd"],BUFF:["buff","#edd58e"],DEBUFF:["debuff","#c795e4"],INVOCATION:["summon","#bba0ed"]}[cue.type];
    if(support)return {kind:support[0],color:rgb(support[1]),duration:1.0};
    const name=String(cue.name||"").toLowerCase(),color=/fire|feu|flamme/.test(name)?"#f9b074":/ice|glace|frost/.test(name)?"#9de2ed":/poison|venin/.test(name)?"#b5db7a":"#adccf2";
    if(cue.range<=2)return {kind:"slash",color:rgb(cue.kind==="strike"?"#fff1bb":color),duration:.48};
    const kind=look.weapon?.includes("bow")?"arrow":"magic";
    const distance=Math.hypot((cue.destination?.[0]||0)-(cue.source?.[0]||0),(cue.destination?.[1]||0)-(cue.source?.[1]||0));
    const flight=Math.max(.16,Math.min(.75,distance/(kind==="arrow"?14:10.5)));
    return {kind,color:rgb(color),flight,arc:kind==="arrow"?Math.min(.25,distance*.04):.08,duration:flight+.23};
  }
  function effectActor(items,id){return items.find(item=>item.id===id||item.id===`world:${id}`||item.id===`site:${id}`);}
  function effectPosition(actor){
    const valid=p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite);
    return valid(actor?.display)?actor.display:valid(actor?.position)?actor.position:null;
  }
  function arrowGeometry(mesh,head,direction,color){
    const length=Math.hypot(...direction),forward=length>1e-6?direction.map(v=>v/length):[0,0,1];
    const horizontal=Math.hypot(forward[0],forward[2]);
    const side=horizontal>1e-6?[-forward[2]/horizontal,0,forward[0]/horizontal]:[1,0,0];
    const up=[forward[1]*side[2]-forward[2]*side[1],forward[2]*side[0]-forward[0]*side[2],forward[0]*side[1]-forward[1]*side[0]];
    const point=(back,lateral=0,vertical=0)=>head.map((v,i)=>v-forward[i]*back+side[i]*lateral+up[i]*vertical);
    const wood=rgb("#b99867");
    mesh.quad(point(.35,-.012),point(.10,-.012),point(.10,.012),point(.35,.012),wood);
    mesh.quad(point(.35,0,-.012),point(.10,0,-.012),point(.10,0,.012),point(.35,0,.012),wood);
    for(const [x,y,nx,ny] of [[1,0,0,1],[0,1,-1,0],[-1,0,0,-1],[0,-1,1,0]])mesh.tri(head,point(.12,x*.052,y*.052),point(.12,nx*.052,ny*.052),color);
    mesh.quad(point(.28,-.045),point(.36,-.045),point(.32,.045),point(.26,.045),color);
    mesh.quad(point(.28,0,-.045),point(.36,0,-.045),point(.32,0,.045),point(.26,0,.045),color);
  }
  function drawProjectile(mesh,e,now,target){
    const elapsed=Math.max(0,now-e.start),flight=e.flight||e.duration*.65;
    const state=e.projectile||={position:[...e.source],at:e.start,head:[e.source[0],.72,e.source[1]],trail:[]};
    const end=Math.min(now,e.start+flight),remaining=e.start+flight-state.at;
    if(!state.impact&&end>=state.at){
      const mix=remaining>1e-6?Math.max(0,Math.min(1,(end-state.at)/remaining)):1;
      state.position=state.position.map((value,i)=>value+(target[i]-value)*mix);
      state.at=end;
      if(elapsed>=flight)state.impact=[...target];
    }
    if(state.impact){
      const t=Math.min(1,(elapsed-flight)/Math.max(.01,e.duration-flight)),p=state.impact;
      mesh.ring(...p,.12+t*.42,e.color,.03);
      for(let i=0;i<8;i++){const angle=i*Math.PI/4,r=.07+t*.40;mesh.ball(p[0]+Math.cos(angle)*r,.65+t*.18,p[1]+Math.sin(angle)*r,.05*(1-t),.05*(1-t),.05*(1-t),e.color);}
      return;
    }
    const progress=Math.min(1,elapsed/flight),head=[state.position[0],.72+Math.sin(progress*Math.PI)*(e.arc||0),state.position[1]];
    const delta=head.map((value,i)=>value-state.head[i]);
    if(Math.hypot(...delta)>1e-6)state.direction=delta;
    const direction=state.direction||[target[0]-e.source[0],0,target[1]-e.source[1]];
    if(e.kind==="arrow")arrowGeometry(mesh,head,direction,e.color);
    else{const radius=.09+.008*Math.sin(now*15);mesh.ball(...head,radius,radius,radius,e.color);}
    if(!state.trail.length||now-state.trail.at(-1).at>=.025)state.trail.push({point:[...head],at:now});
    state.trail=state.trail.filter(sample=>now-sample.at<.18).slice(-6);
    for(const [i,sample] of state.trail.slice(0,-1).entries()){const radius=.008+.022*(i+1)/state.trail.length;mesh.ball(...sample.point,radius,radius,radius,e.color);}
    state.head=head;
  }
  class CombatEffects {
    constructor(){this.events=[];this.sequence=0;this.context="";}
    ingest(adventure,items,now){
      const battle=adventure.battle,key=`${battle.map.id}:${adventure.encounter_number}`;
      if(key!==this.context){this.events=[];this.sequence=0;this.context=key;}
      for(const cue of battle.visual_events||[]){
        if(cue.id<=this.sequence)continue;this.sequence=cue.id;
        const age=Math.max(0,(battle.visual_now-cue.at)/3);
        const actor=items.find(a=>a.id===cue.actor||a.id===`world:${cue.actor}`);
        const style=effectStyle(cue,actor?.look);
        if(age>style.duration)continue;
        this.events.push({...cue,...style,source:[...cue.source],destination:[...cue.destination],start:now-age});
      }
      this.events=this.events.filter(cue=>now-cue.start<cue.duration).slice(-48);
    }
    pose(id,now){
      const cue=this.events.findLast(e=>(e.actor===id||`world:${e.actor}`===id)&&e.kind!=="cast"&&now-e.start<.45);
      return cue?Math.sin(Math.min(1,(now-cue.start)/.45)*Math.PI):0;
    }
    draw(mesh,now,items){
      this.events=this.events.filter(e=>now-e.start<e.duration);
      for(const e of this.events){
        const t=Math.max(0,Math.min(1,(now-e.start)/e.duration)),a=e.source,c=e.color;
        const actor=effectActor(items,e.actor),target=effectPosition(effectActor(items,e.target));
        if(target)e.lastTarget=[...target];
        const b=e.kind==="summon"?e.destination:e.lastTarget||e.destination;
        if(e.kind==="cast"){
          if(!actor?.unit?.casting&&!actor?.unit?.ability_cast)continue;
          const p=effectPosition(actor)||a;mesh.ring(...p,.42+.12*Math.sin(t*12),c,.04);
          for(let i=0;i<5;i++){const k=now*3+i*Math.PI*2/5;mesh.ball(p[0]+Math.cos(k)*.40,.5+t*.7,p[1]+Math.sin(k)*.40,.04,.07,.04,c);}
        }else if(e.kind==="slash"){
          const origin=effectPosition(actor)||a;
          const angle=Math.atan2(b[1]-origin[1],b[0]-origin[0]),radius=Math.min(1.15,Math.hypot(b[0]-origin[0],b[1]-origin[1]));
          for(let i=0;i<12;i++){
            const k=angle-.9+(t*1.8)-i*.055;
            mesh.ball(origin[0]+Math.cos(k)*radius,.7+Math.sin(i*.2)*.12,origin[1]+Math.sin(k)*radius,.03,.09,.03,c);
          }
        }else if(e.kind==="arrow"||e.kind==="magic"){
          drawProjectile(mesh,e,now,b);
        }else{
          mesh.ring(...b,.35+t*.50,c,.03);
          if(e.kind==="heal"){
            const h=.35+t;mesh.box(b[0],h,b[1],.10,.30,.05,c);mesh.box(b[0],h+.10,b[1],.30,.10,.05,c);
          }else if(e.kind==="buff"){
            for(const side of [-1,1])mesh.cone(b[0]+side*.23,.25+t*.7,b[1],.09,.15,c,4);
          }else if(e.kind==="summon"){
            mesh.ring(...b,.45+t*.1,c,.08);mesh.cone(b[0],.1,b[1],.20*(1-t),.7,c,8);
          }else for(let i=0;i<5;i++){const k=now*4+i*Math.PI*2/5;mesh.ball(b[0]+Math.cos(k)*.35,1.05+Math.sin(t*Math.PI)*.25,b[1]+Math.sin(k)*.35,.07,.09,.07,c);}
        }
      }
    }
  }
  function model(mesh,actor,time){
    if(!actor.site?.coach_stop&&globalThis.RPGModels3D?.draw(mesh,actor,time))return;
    const start=mesh.data.length,[x,z]=actor.display||actor.position,angle=actor.yaw||0,c=Math.cos(angle),s=Math.sin(angle);
    bodyModel(mesh,actor,time);
    for(let i=start;i<mesh.data.length;i+=6){const dx=mesh.data[i]-x,dz=mesh.data[i+2]-z;mesh.data[i]=x+dx*c+dz*s;mesh.data[i+2]=z-dx*s+dz*c;}
  }
  // Species keep their silhouette when the 3D view replaces the pixel sprite.
  function creatureModel(mesh,id,x,z,c,bob,time){
    const dark=rgb("#24363d"),bone=rgb("#e4dcc0");
    const eyes=(y,front,spread=.12)=>{for(const side of [-1,1])mesh.ball(x+side*spread,y,z+front,.04,.055,.035,dark);};
    if(id.includes("objet")){
      if(id.includes("book")){mesh.box(x,.1,z,.48,.08,.34,bone);mesh.box(x,.1,z,.025,.10,.36,c);}
      else if(id.includes("stone")){mesh.box(x,0,z,.48,.14,.38,c);mesh.box(x,.14,z,.34,.62,.18,c);}
      else mesh.box(x,0,z,.48,.40,.40,c);
      return true;
    }
    if(/slime|flame|spirit|ghost/.test(id)){
      if(id.includes("slime")){mesh.ball(x,.24+bob,z,.42,.24-bob,.35,c);eyes(.30+bob,.31);}
      else {mesh.ball(x,.65+bob,z,.25,.42,.22,c);eyes(.78+bob,.21);for(const side of [-1,1])mesh.cone(x+side*.12,.12,z,.10,.33,c,5);
        if(id.includes("flame"))mesh.cone(x,.85+bob,z,.15,.45,c,5);}
      return true;
    }
    if(/mushroom|plant/.test(id)){
      mesh.box(x,0,z,.12,.55,.12,c);
      if(id.includes("mushroom")){mesh.ball(x,.58+bob,z,.48,.22,.40,rgb("#bf6064"));for(const side of [-1,1])mesh.ball(x+side*.19,.72+bob,z+.14,.065,.03,.065,bone);}
      else for(const side of [-1,1]){mesh.ball(x+side*.23,.28+bob,z,.27,.08,.13,c);mesh.cone(x+side*.21,.34,z,.08,.35,c,4);}
      eyes(.43,.10,.04);return true;
    }
    if(/spider|scorpion|beetle/.test(id)){
      const beetle=id.includes("beetle"),scorpion=id.includes("scorpion");
      mesh.ball(x,.25+bob,z,.28,.20,.38,c);mesh.ball(x,.25+bob,z+.35,.17,.14,.16,c);eyes(.29+bob,.48,.07);
      for(const side of [-1,1])for(let i=0;i<(beetle?3:4);i++){
        const legZ=z-.28+i*.18,tip=x+side*(.48+.03*Math.sin(time*8+i));
        mesh.box(x+side*.31,.17,legZ,.24,.06,.05,c);mesh.box(tip,.02,legZ+.06,.055,.18,.055,c);
      }
      if(scorpion){mesh.box(x,.27,z-.44,.09,.38,.09,c);mesh.box(x,.60,z-.36,.09,.09,.26,c);mesh.cone(x,.53,z-.21,.08,.17,bone,4);for(const side of [-1,1])mesh.ball(x+side*.29,.26,z+.48,.14,.08,.18,c);}
      if(beetle){mesh.box(x,.44+bob,z,.025,.025,.42,bone);mesh.ball(x,.40+bob,z-.10,.07,.055,.07,rgb("#f0d269"));}
      return true;
    }
    if(id.includes("golem")){
      mesh.box(x,.25,z,.65,.63,.40,c);mesh.box(x,.88+bob,z,.42,.37,.36,c);
      for(const side of [-1,1]){mesh.box(x+side*.44,.30,z,.21,.55,.24,c);mesh.box(x+side*.19,0,z,.23,.27,.28,c);}
      eyes(1.09+bob,.19);return true;
    }
    const bird=/crow|harpy/.test(id),flying=/crow|harpy|bat|dragon|griffon/.test(id);
    if(bird||id.includes("bat")){
      mesh.ball(x,.59+bob,z,.22,.32,.23,c);mesh.ball(x,.94+bob,z+.07,.20,.20,.19,c);eyes(.99+bob,.24,.07);
      for(const side of [-1,1]){mesh.box(x+side*.10,.07,z,.06,.28,.07,c);mesh.cone(x+side*.34,.53+bob,z,.33,.18+.07*Math.sin(time*7),c,3);}
      if(bird)mesh.cone(x,.85+bob,z+.31,.12,.16,rgb("#d69e45"),4);
      else for(const side of [-1,1])mesh.cone(x+side*.12,1.08+bob,z,.07,.23,c,3);
      return true;
    }
    if(/rat|wolf|boar|lizard|dragon|griffon/.test(id)){
      const rat=id.includes("rat"),lizard=id.includes("lizard"),boar=id.includes("boar");
      mesh.ball(x,.32+bob,z,.30,.23,.48,c);mesh.ball(x,.54+bob,z+.34,.23,.22,.26,c);eyes(.60+bob,.56,.09);
      for(const dx of [-.22,.22])for(const dz of [-.26,.26])mesh.box(x+dx,0,z+dz,.10,.25,.12,c);
      if(rat){for(const side of [-1,1])mesh.ball(x+side*.17,.76+bob,z+.30,.12,.12,.06,rgb("#bf9094"));mesh.box(x,.15,z-.65,.045,.045,.46,rgb("#bf9094"));}
      else if(lizard){mesh.cone(x,.15,z-.43,.18,.36,c,4);for(let i=0;i<4;i++)mesh.cone(x,.51+bob,z-.25+i*.15,.08,.14,bone,4);}
      else for(const side of [-1,1])mesh.cone(x+side*.16,.68+bob,z+.28,.10,.24,c,4);
      if(boar)for(const side of [-1,1])mesh.cone(x+side*.18,.36+bob,z+.53,.05,.21,bone,4);
      if(flying)for(const side of [-1,1])mesh.cone(x+side*.45,.46+bob,z,.36,.25,c,3);
      return true;
    }
    return false;
  }
  function bodyModel(mesh,actor,time){
    const [x,z]=actor.display||actor.position,{id,weapon,color}=actor.look,c=rgb(color),skin=rgb(/gobelin|orc|kobold|troll/.test(id)?"#9ec179":/skeleton|liche|golem/.test(id)?"#d4d5be":"#f0c99f");
    const moving=actor.moving,swing=actor.swing||0,casting=Boolean(actor.unit?.casting||actor.unit?.ability_cast),raise=casting?.26:swing*.22,bob=(moving?Math.sin(time*11+actor.phase)*.035:Math.sin(time*2+actor.phase)*.012)+swing*.06;
    const left=1;
    if(actor.site?.coach_stop){
      const wood=rgb("#89563c"),gold=rgb("#dab879");
      if(!globalThis.RPGModels3D?.scenery(mesh,"sign",x,z,{scale:1.5})){mesh.box(x,0,z,.10,1.65,.10,wood);mesh.box(x,1.25,z,.85,.38,.10,gold);}
      if(actor.site.coach_boarding){
        mesh.box(x+.85,.40,z,.85,.80,1.35,rgb("#6b3b36"));mesh.box(x+.85,1.20,z,1,.14,1.55,wood);
        mesh.box(x+.85,.84,z+.68,.50,.40,.025,rgb("#a7ccd0"));
        for(const dx of [.40,1.30])for(const dz of [-.46,.46])mesh.ball(x+dx,.32,z+dz,.20,.27,.27,wood);
        mesh.ball(x+.85,.64,z+1.65,.26,.35,.58,rgb("#af8760"));mesh.ball(x+.85,1.03,z+2.05,.18,.30,.22,wood);
        for(const dx of [.67,1.03])for(const dz of [1.3,1.95])mesh.box(x+dx,0,z+dz,.10,.55,.10,wood);
      }
      return;
    }
    mesh.ball(x,.025,z,.30,.015,.20,rgb("#426d61"));
    if(creatureModel(mesh,id,x,z,c,bob,time))return;
    const leg=moving?Math.sin(time*12+actor.phase)*.10:0;
    mesh.box(x-.12,0,z+leg,.17,.24,.20,rgb("#604d48"));mesh.box(x+.12,0,z-leg,.17,.24,.20,rgb("#604d48"));
    mesh.ball(x,.49+bob,z,.26,.30,.20,c);
    mesh.ball(x,.99+bob,z,.33,.32,.29,skin);
    if(/skeleton|liche/.test(id)){
      mesh.box(x,.81+bob,z+.27,.24,.08,.055,rgb("#e4dcc0"));
      for(let rib=0;rib<3;rib++)mesh.box(x,.38+rib*.09+bob,z+.18,.30,.035,.035,rgb("#e4dcc0"));
    }else mesh.ball(x,1.17+bob,z-.04,.34,.17,.30,rgb(/knight|chevalier|guard/.test(id)?"#aabfca":"#735242"));
    for(const dx of [-.10,.10])mesh.box(x+dx,.97+bob,z+.273,.052,.072,.035,rgb("#29353c"));
    mesh.ball(x-left*.30,.54+bob+raise,z,.10,.13,.11,skin);mesh.ball(x+left*(.30+swing*.16),.56+bob+raise,z,.10,.13,.11,skin);
    if(/mage|pretre|priest|necromancer|liche/.test(id))mesh.cone(x,1.22+bob,z,.30,.40,c,8);
    if(weapon.includes("bow")){
      mesh.box(x+left*.42,.33+bob,z,.055,.55,.045,rgb("#88623d"));
      mesh.box(x+left*.50,.34+bob,z,.025,.52,.025,rgb("#e5d7b2"));
    }else if(/staff|wand/.test(weapon)){
      mesh.box(x+left*.40,.1,z,.06,.95,.06,rgb("#90734c"));mesh.ball(x+left*.40,1.10,z,.12,.15,.12,rgb("#b7b1ed"));
    }else if(/axe|hammer|pick/.test(weapon)){
      const hand=x+left*(.42+swing*.16),metal=rgb("#d1dfdc");
      mesh.box(hand,.12+bob,z,.06,.70,.06,rgb("#927049"));
      if(weapon.includes("axe"))mesh.ball(hand+.10,.77+bob,z,.18,.20,.055,metal);
      else if(weapon.includes("hammer"))mesh.box(hand,.74+bob,z,.37,.21,.18,metal);
      else {mesh.box(hand,.78+bob,z,.46,.07,.07,metal);mesh.cone(hand-.23,.62+bob,z,.05,.20,metal,4);}
    }else if(weapon.includes("spear")){
      mesh.box(x+left*.42,.05,z,.05,1.12,.05,rgb("#927049"));mesh.cone(x+left*.42,1.17,z,.09,.27,rgb("#d1dfdc"),4);
    }else if(weapon){
      mesh.box(x+left*(.42+swing*.16),.37+bob+swing*.22,z,.075,weapon.includes("dagger")?.28:.62,.05,rgb("#e1e8df"));mesh.box(x+left*(.42+swing*.16),.38+bob+swing*.22,z,.24,.05,.08,rgb("#d2b677"));
      if(weapon.includes("shield"))mesh.ball(x-left*.37,.54+bob,z+.03,.20,.25,.07,rgb("#859eab"));
    }
  }
  function actors(adventure,me){
    const result=[],battle=adventure.battle;
    const add=(id,p,name,keys,extra={})=>result.push({id,position:p,name,look:appearance(adventure,keys),phase:result.length*.7,...extra});
    for(const p of adventure.players){const unit=battle.players[p.id];add(p.id,unit.position,p.id===me.id?"Vous":p.name,[`class:${p.class_name}`],{hp:p.hp,max_hp:p.max_hp,unit,hero:p.id===me.id});const weapon=typeof equippedWeaponSprite==="function"?equippedWeaponSprite(p):"";if(weapon)result.at(-1).look.weapon=weapon;}
    for(const mob of adventure.mobs){add(mob.combat_id,mob.position,mob.name,[`mob:${mob.mob_id}`],{hp:mob.stats.hp.current,max_hp:mob.stats.hp.max,enemy:true,unit:mob});if((battle.light_sources||[]).some(light=>light.carrier===mob.combat_id))result.at(-1).look.weapon=result.at(-1).look.weapon.replace("_shield","");}
    for(const [id,s] of Object.entries({...battle.summons,...battle.companions}))add(id,s.position,s.name,[`mob:${s.mob_id}`,`class:${s.class_name}`],{hp:s.hp,max_hp:s.max_hp,unit:s});
    for(const site of battle.map.sites||[])add(`site:${site.id}`,site.position,site.name,[`npc:${site.id}`,...((site.inn||site.merchant)?["ambient:merchant"]:[])],{site});
    for(const corpse of battle.corpses||[]){
      const dead=result.find(a=>a.id===corpse.id);
      if(dead){dead.corpse=true;dead.hp=0;continue;}
      const matches=(adventure.world?.bestiary||[]).filter(entry=>corpse.name===entry.name||corpse.name?.startsWith(entry.name+" ")&&/^\d+$/.test(corpse.name.slice(entry.name.length+1)));
      const species=corpse.mob_id||(matches.length===1?matches[0].id:null),key=species&&`mob:${species}`;
      add(corpse.id,corpse.position,corpse.name,key?[key]:[],{corpse:true,hp:0});
      if(!key||!adventure.sprites?.assets?.[adventure.sprites?.bindings?.[key]])result.at(-1).look={id:"objet_cargo",weapon:"",color:"#a88861"};
    }
    for(const a of adventure.living_world?.nearby||[])if(a.map===battle.map.id&&!["monsters","raiders"].includes(a.kind)&&!(a.kind==="guards"&&!a.role))add(`world:${a.id}`,a.position,a.name,[`npc:${a.id}`,`ambient:guard_${a.role}`,`ambient:${a.kind}`],{hp:a.hp,max_hp:a.max_hp,unit:a});
    for(const p of typeof presenceState!=="undefined"?presenceState?.nearby||[]:[])if(p.position&&(p.map===adventure.field_map||p.map===battle.map.id)&&!result.some(a=>a.id===p.id))add(p.id,p.position,p.name,["class:Knight"]);
    return result;
  }
  // Interpolate actual steps behind the simulation so late step updates do not
  // produce a stop at every cell. Never extrapolate through a wall or a fight.
  class GuardTrack {
    constructor(position,at,delay=1000){this.samples=[{position:[...position],at}];this.delay=delay;}
    push(position,at){
      const last=this.samples.at(-1),distance=Math.hypot(...position.map((v,i)=>v-last.position[i]));
      // Retain occasional stationary anchors for a smooth restart after a real
      // stop, without inserting identical snapshots between normal steps.
      if(distance<.000001&&at-last.at<800)return;
      if(distance>3){this.samples=[{position:[...position],at}];return;}
      this.samples.push({position:[...position],at});
      if(this.samples.length>32)this.samples.shift();
    }
    sample(at){
      const time=at-this.delay;
      while(this.samples.length>2&&this.samples[1].at<=time)this.samples.shift();
      const [a,b]=this.samples;
      if(!b||time<=a.at)return [...a.position];
      const mix=Math.max(0,Math.min(1,(time-a.at)/Math.max(1,b.at-a.at)));
      return a.position.map((v,i)=>v+(b.position[i]-v)*mix);
    }
  }
  const ROUTE_LEAD_MS=1500;
  class RouteTrack {
    constructor(position,route,at,rules,unit,gameNow,previous){
      this.route=route;
      this.at=at;
      this.speed = (unit.hidden ? rules.stealth_speed : rules.speed)
        * rules.ratio / 1000
        * (unit.carry_speed_factor ?? 1)
        * (unit.fatigue_speed_factor ?? 1);
      this.slowFor=Math.max(0,Math.max(unit.attack_slow_until||0,unit.casting?.ends_at||0)-gameNow)*1000/rules.ratio;
      this.slowFactor=rules.attack_factor;
      this.points=[position,...route];
      this.distances=[0];
      for(let i=1;i<this.points.length;i++){
        const a=this.points[i-1],b=this.points[i];
        this.distances.push(this.distances.at(-1)+Math.hypot(b[0]-a[0],b[1]-a[1]));
      }
      this.length=this.distances.at(-1);
      const offset=previous?previous.route.length-route.length:-1;
      const continues=offset>=0&&route.every(([x,z],i)=>x===previous.route[i+offset][0]&&z===previous.route[i+offset][1]);
      this.lead=continues?Math.max(0,Math.min(this.travel(ROUTE_LEAD_MS),this.length-previous.remaining(at))):0;
    }
    travel(ms){
      const slow=Math.min(ms,this.slowFor);
      return (ms-slow+slow*this.slowFactor)*this.speed;
    }
    remaining(at){
      const budget=this.travel(ROUTE_LEAD_MS);
      return Math.max(0,this.length-Math.min(budget,this.lead+this.travel(Math.max(0,at-this.at))));
    }
    sample(at){
      const distance=this.length-this.remaining(at);
      let i=1;
      while(i<this.points.length-1&&this.distances[i]<=distance)i++;
      const segment=this.distances[i]-this.distances[i-1];
      if(!segment)return [...this.points[i]];
      const fraction=(distance-this.distances[i-1])/segment;
      return this.points[i-1].map((v,axis)=>v+(this.points[i][axis]-v)*fraction);
    }
  }
  class Scene {
    constructor(parent){
      this.parent=parent;this.root=document.createElement("div");this.root.className="rpg-scene3d";
      this.canvas=document.createElement("canvas");this.canvas.className="rpg-canvas3d";this.canvas.tabIndex=0;
      this.canvas.setAttribute("aria-label","Monde en 3D, caméra fixe. Déplacements : ZQSD, WASD ou flèches. Espace : attaquer.");
      this.labels=document.createElement("div");this.labels.className="scene3d-labels";
      this.attack=document.createElement("button");this.attack.className="scene3d-attack";this.attack.type="button";
      this.attack.textContent="⚔ Attaquer";this.attack.onclick=()=>attack();
      this.help=document.createElement("span");this.help.className="scene3d-help";this.help.textContent="ZQSD / WASD · Espace : attaque";
      this.root.append(this.canvas,this.labels,this.help);
      this.gl=this.canvas.getContext("webgl",{alpha:false,antialias:true,preserveDrawingBuffer:false});
      if(!this.gl)throw Error("WebGL unavailable");
      const gl=this.gl;
      const compile=(type,source)=>{const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));return s;};
      this.program=gl.createProgram();
      gl.attachShader(this.program,compile(gl.VERTEX_SHADER,`attribute vec3 p;attribute vec3 c;uniform vec4 camera;varying vec3 color;varying vec3 world;void main(){vec3 v=p-vec3(camera.x,0.0,camera.y);gl_Position=vec4(v.x/camera.z,(-v.z*0.72+v.y*0.78)/camera.w,-(v.z*0.78+v.y*0.72)/128.0,1.0);color=c;world=p;}`));
      gl.attachShader(this.program,compile(gl.FRAGMENT_SHADER,`precision mediump float;varying vec3 color;varying vec3 world;uniform float underground;uniform vec2 observer;uniform vec3 mist;uniform vec3 lightSources[8];uniform float daylight;uniform float hasVisibility;uniform sampler2D visibilityMap;uniform vec2 mapSize;void main(){float visible=hasVisibility>0.5?texture2D(visibilityMap,(floor(world.xz+0.5)+0.5)/mapSize).r:1.0;vec3 result=color;if(underground>0.5){float lantern=1.0-smoothstep(1.5,8.0,distance(world.xz,observer));vec3 illumination=vec3(0.42,0.49,0.58)+lantern*vec3(0.60,0.51,0.36);for(int i=0;i<8;i++){float halo=max(0.0,1.0-distance(world.xz,lightSources[i].xy)/3.6);vec3 glow=mix(vec3(0.85,0.35,0.12),vec3(0.18,0.46,0.65),lightSources[i].z);illumination+=halo*halo*glow;}float haze=smoothstep(4.0,18.0,distance(world.xz,observer))*0.22*visible;result=mix(color*min(illumination,vec3(1.4)),mist,haze);}else{vec3 illumination=mix(vec3(0.28,0.36,0.58),vec3(1.0),daylight);for(int i=0;i<8;i++){float halo=1.0-smoothstep(0.0,max(0.1,lightSources[i].z),distance(world.xz,lightSources[i].xy));illumination+=halo*halo*vec3(1.1,0.72,0.32)*(1.0-daylight);}result=color*min(illumination,vec3(1.35));}if(hasVisibility>0.5)result=mix(result*0.10+mist*0.08,result,visible);gl_FragColor=vec4(result,1.0);}`));
      gl.linkProgram(this.program);if(!gl.getProgramParameter(this.program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(this.program));
      this.visibilityTexture=gl.createTexture();this.staticBuffer=gl.createBuffer();this.dynamicBuffer=gl.createBuffer();this.cameraUniform=gl.getUniformLocation(this.program,"camera");
      this.environmentUniforms=Object.fromEntries(["underground","observer","mist","lightSources[0]","daylight","hasVisibility","visibilityMap","mapSize"].map(key=>[key,gl.getUniformLocation(this.program,key)]));
      this.camera={x:0,z:0,span:22,halfW:11,halfH:7};this.previous=new Map();this.nodes=new Map();this.effects=new CombatEffects();this.last=0;this.stats={cameraLocked:true,azimuth:0,tilt:TILT};
      this.canvas.scene3D=this;
      this.canvas.oncontextmenu=e=>e.preventDefault();
      this.canvas.onwheel=e=>{e.preventDefault();adjustFieldCamera(e.deltaY>0?"out":"in");};
      this.canvas.onclick=e=>{
        this.canvas.focus({preventScroll:true});
        const rect=this.canvas.getBoundingClientRect(),x=(e.clientX-rect.left)/rect.width*2-1,y=1-(e.clientY-rect.top)/rect.height*2;
        const hit=(this.items||[]).filter(a=>!a.hero&&(!this.visibleNow||this.visibleNow.has(a.position.map(Math.round).join()))).map(a=>{const p=this.project(a.display||a.position,.55);return {a,d:Math.hypot((p[0]-(x+1)/2)*rect.width,(p[1]-(1-y)/2)*rect.height)};}).sort((a,b)=>a.d-b.d)[0];
        if(hit?.d<24){if(hit.a.site)moveControlled(this.adventure,this.me,hit.a.position);else selectEntity(hit.a.id);return;}
        const destination=[this.camera.x+x*this.camera.halfW,this.camera.z-y*this.camera.halfH/TILT];
        moveControlled(this.adventure,this.me,destination.map(Math.round));
      };
      this.canvas.addEventListener("webglcontextlost",e=>{e.preventDefault();this.lost=true;});
      this.canvas.addEventListener("webglcontextrestored",()=>{this.root.remove();});
      parent.append(this.root);this.frame=requestAnimationFrame(t=>this.draw(t));
    }
    update(adventure,me){
      const received=performance.now();
      if(globalThis.RPGMotion?.sync(adventure,me,received)===false)return;
      const previousReceived=this.received,previousMap=this.adventure?.battle.map;
      const sameEncounter=previousMap?.id===adventure.battle.map.id&&this.adventure?.encounter_number===adventure.encounter_number;
      this.adventure=adventure;this.me=me;this.received=received;
      const now=this.received/1000;
      this.items=actors(adventure,me).map(a=>{
        const prev=this.previous.get(a.id),delta=prev?Math.hypot(a.position[0]-prev.position[0],a.position[1]-prev.position[1]):0;
        const changed=delta>.000001;
        a.from=changed?(prev?.display||prev?.position||a.position):(prev?.from||a.position);
        a.sampleAt=changed||!prev?this.received:prev.sampleAt;
        a.interpolation=changed?Math.max(80,Math.min(450,this.received-(prev?.sampleAt||previousReceived||this.received-100))):(prev?.interpolation||100);
        if(["guards","resident"].includes(a.unit?.kind)){
          a.track=(sameEncounter&&prev?.track)||new GuardTrack(a.position,this.received,a.unit.kind==="resident"?250:1000);
          a.track.push(a.position,this.received);a.lastDisplay=prev?.display;
        }
        if(a.enemy&&!adventure.battle.continuous_agents)a.interpolation=Math.max(a.interpolation,Math.min(650,Math.max(0,(a.unit.next_move-adventure.battle.visual_now)/3)*1000));
        if(delta>3||!sameEncounter)a.from=a.position;
        const rules=adventure.battle.motion_rules;
        if(a.hero&&me.hp>0&&!me.stunned&&a.unit?.route?.length&&rules){
          a.routeTrack=new RouteTrack(a.position,a.unit.route,received,rules,a.unit,adventure.battle.visual_now,sameEncounter?prev?.routeTrack:null);
        }
        a.moving=delta>.005||(prev?.display&&Math.hypot(...a.position.map((v,i)=>v-prev.display[i]))>.005)||a.unit?.route?.length||(a.unit?.motion_until>adventure.battle.visual_now&&Math.hypot(...(a.unit?.motion_axis||[0,0]))>0);
        const dx=a.position[0]-(prev?.position[0]??a.position[0]),dz=a.position[1]-(prev?.position[1]??a.position[1]);
        a.targetYaw=changed?Math.atan2(dx,dz):(prev?.targetYaw||0);a.yaw=prev?.yaw??a.targetYaw;
        a.animation=prev?.animation;
        if(a.corpse&&prev?.look&&prev.look.id!=="objet_cargo")a.look=prev.look;
        a.received=now;this.previous.set(a.id,a);return a;
      });
      this.effects.ingest(adventure,this.items,now);
      const retained=new Set(this.items.map(a=>a.id));for(const key of this.previous.keys())if(!retained.has(key))this.previous.delete(key);
      const span=typeof fieldCamera!=="undefined"?fieldCamera?.span:22;
      this.camera.span=Math.max(12,Math.min(36,span||22));
      const hero=this.items.find(a=>a.hero);
      if(typeof fieldCamera!=="undefined"&&fieldCamera?.follow===false){this.camera.x=fieldCamera.x;this.camera.z=fieldCamera.y;}
      else if(hero&&previousMap?.id!==adventure.battle.map.id){this.camera.x=hero.position[0];this.camera.z=hero.position[1];}
      const seen=adventure.field_map?new Set((adventure.battle.explored||[]).map(p=>p.join())):null;
      if(!sameExploration(this.seen,seen)){this.seen=seen;this.terrainKey=null;}
      const map=adventure.battle.map,vision=adventure.battle.environment?.enabled&&Array.isArray(adventure.battle.visible_cells)?new Set(adventure.battle.visible_cells.map(p=>p.join())):null;
      if(!sameExploration(this.visibleNow,vision)||this.visionWidth!==map.width||this.visionHeight!==map.height||this.visionTerrain!==map.terrain_version){
        this.visibleNow=vision;this.renderVisibility=vision?new Set(vision):null;this.visionWidth=map.width;this.visionHeight=map.height;
        this.visionTerrain=map.terrain_version;this.predictionCell=null;this.uploadVisibility(this.renderVisibility);
      }
      this.root.dataset.biome=adventure.battle.map.biome||"forest";
      this.attack.textContent=`⚔ Attaquer · portée ${me.attack_range}`;
      this.help.textContent=globalThis.RPGKeybindings?.hint()||`ZQSD / WASD · Espace : attaque · Portée ${me.attack_range}`;
      this.canvas.setAttribute("aria-label", "Monde en 3D. " + this.help.textContent);
      this.attack.disabled=me.hp<=0||me.stunned||me.casting||me.cooldown_real_seconds>0;
    }
    uploadVisibility(vision){
      const map=this.adventure.battle.map,pixels=visibilityPixels(map,vision),gl=this.gl;
      gl.bindTexture(gl.TEXTURE_2D,this.visibilityTexture);gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
      gl.texImage2D(gl.TEXTURE_2D,0,gl.LUMINANCE,map.width,map.height,0,gl.LUMINANCE,gl.UNSIGNED_BYTE,pixels);
    }
    updateTerrain(){
      const map=this.adventure.battle.map,window=terrainWindow(this.camera);
      const key=`${map.id}:${map.biome}:${map.terrain_version}:${map.width}:${map.height}:${window.x}:${window.z}:${window.radiusX}:${window.radiusZ}`;
      if(key===this.terrainKey)return;
      const mesh=new Mesh();scenery(mesh,map,this.seen,window);
      this.upload(this.staticBuffer,mesh);this.staticCount=mesh.data.length/6;this.terrainKey=key;
    }
    upload(buffer,mesh){const gl=this.gl;gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh.data),gl.DYNAMIC_DRAW);}
    buffer(buffer,count){
      const gl=this.gl;gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
      for(const [key,offset] of [["p",0],["c",12]]){const id=gl.getAttribLocation(this.program,key);gl.enableVertexAttribArray(id);gl.vertexAttribPointer(id,3,gl.FLOAT,false,24,offset);}
      gl.drawArrays(gl.TRIANGLES,0,count);
    }
    project(position,height=0){return [(position[0]-this.camera.x)/this.camera.halfW*.5+.5,((position[1]-this.camera.z)*TILT-height*LIFT)/this.camera.halfH*.5+.5];}
    draw(ms){
      if(!this.root.isConnected){this.dispose();return;}
      this.frame=requestAnimationFrame(t=>this.draw(t));
      if(ms-this.last<15||this.lost||document.hidden||!this.items||!this.root.getClientRects().length)return;
      this.last=ms;const gl=this.gl,rect=this.root.getBoundingClientRect(),ratio=Math.min(devicePixelRatio||1,1.75);
      if(!rect.width||!rect.height)return;
      if(this.canvas.width!==Math.round(rect.width*ratio)||this.canvas.height!==Math.round(rect.height*ratio)){this.canvas.width=Math.round(rect.width*ratio);this.canvas.height=Math.round(rect.height*ratio);}
      this.camera.halfW=this.camera.span/2;this.camera.halfH=this.camera.halfW*rect.height/rect.width;
      const t=ms/1000,mesh=new Mesh(),visible=[];
      for(const a of this.items){
        const mix=Math.min(1,(ms-a.sampleAt)/a.interpolation);a.display=a.position.map((v,i)=>a.from[i]+(v-a.from[i])*mix);
        if(a.track){
          const before=a.lastDisplay||a.display;a.display=a.track.sample(ms);
          const dx=a.display[0]-before[0],dz=a.display[1]-before[1];
          a.moving=Math.hypot(dx,dz)>.000001;
          if(a.moving)a.targetYaw=Math.atan2(dx,dz);
          a.lastDisplay=[...a.display];
        }
        if(a.routeTrack)a.display=a.routeTrack.sample(ms);
        if(a.hero&&globalThis.RPGMotion){a.display=RPGMotion.sample(this.adventure,this.me,ms)||a.display;a.moving=RPGMotion.axis.some(Boolean)||Boolean(a.unit?.route?.length);}
        if(a.hero&&globalThis.RPGMotion?.axis.some(Boolean)){const [dx,dz]=RPGMotion.axis;a.targetYaw=Math.atan2(dx,dz);}
        const turn=Math.atan2(Math.sin(a.targetYaw-a.yaw),Math.cos(a.targetYaw-a.yaw));a.yaw+=turn*.35;
      }
      const followed=this.items.find(a=>a.hero);
      if(followed&&(typeof fieldCamera==="undefined"||fieldCamera?.follow!==false)){
        this.camera.x=followed.display[0];this.camera.z=followed.display[1];
      }
      const battleEnvironment=this.adventure.battle.environment,map=this.adventure.battle.map;
      if(this.visibleNow&&battleEnvironment?.enabled&&followed){
        const cell=followed.display.map(Math.round).join();
        if(cell!==this.predictionCell){
          this.predictionCell=cell;
          const base=battleEnvironment.vision_radius??Math.max(1,Math.round(12*(battleEnvironment.vision_factor??1)*(map.biome==="cave"?.5:1)));
          const predicted=predictedVisibility(map,followed.display,base);
          this.renderVisibility=mergeVisibility(this.visibleNow,predicted);
          this.uploadVisibility(this.renderVisibility);
        }
      }
      for(const a of this.items){
        if(a.unit?.in_inn)continue;
        if(Math.abs(a.display[0]-this.camera.x)>this.camera.halfW+2||Math.abs(a.display[1]-this.camera.z)>this.camera.halfH/TILT+3)continue;
        if(this.seen&&!this.seen.has(a.position.map(Math.round).join()))continue;
        if(this.visibleNow&&!this.visibleNow.has(a.position.map(Math.round).join()))continue;
        if(a.hp!==undefined&&a.hp<=0&&!globalThis.RPGModels3D)continue;
        a.swing=this.effects.pose(a.id,t);globalThis.RPGModels3D?.animate(a,t);model(mesh,a,t);visible.push(a);
      }
      const lit=torchLights(this.adventure.battle,this.items,t).filter(light=>!this.renderVisibility||this.renderVisibility.has(light.position.map(Math.round).join()));
      for(const light of lit){
        if(light.carrier){const actor=this.items.find(a=>a.id===light.carrier),grip=actor&&globalThis.RPGModels3D?.torchPosition(actor);if(grip)mesh.box(grip[0],grip[1]-.12,grip[2],.06,.62,.06,rgb("#76523d"));}
        if(light.flame)torchFlame(mesh,light.flame,t,light.phase);
      }
      this.stats.torches=lit.filter(light=>light.flame).length;
      this.effects.draw(mesh,t,this.items);
      this.stats.effects=this.effects.events.length;
      const hero=visible.find(a=>a.hero);
      if(hero){
        mesh.ring(...hero.display,this.me.attack_range,rgb("#e6d6a1"));
        mesh.ring(...hero.display,.38,rgb("#f4e7bd"),.03);
      }
      for(const gate of this.adventure.battle.map.exits||[]){
        if(this.seen&&!this.seen.has(gate.position.join()))continue;
        mesh.ring(...gate.position,.40,rgb("#a6d6c9"));
      }
      const target=visible.find(a=>typeof focusedMob!=="undefined"&&a.id===focusedMob);
      if(target)mesh.ring(...target.display,.42,rgb("#ed9b8a"),.035);
      this.updateTerrain();
      this.upload(this.dynamicBuffer,mesh);
      gl.viewport(0,0,this.canvas.width,this.canvas.height);
      gl.enable(gl.DEPTH_TEST);gl.useProgram(this.program);gl.uniform4f(this.cameraUniform,this.camera.x,this.camera.z,this.camera.halfW,this.camera.halfH);
      const theme=environment(this.adventure.battle.map),observer=hero?.display||[this.camera.x,this.camera.z],lights=theme.cave?(lit.length?lit.slice(0,8).flatMap(light=>[...light.position,light.kind==="crystal"?1:0]):caveLights(this.adventure.battle.map,this.seen,observer)):lit.sort((a,b)=>Math.hypot(a.position[0]-observer[0],a.position[1]-observer[1])-Math.hypot(b.position[0]-observer[0],b.position[1]-observer[1])).slice(0,8).flatMap(light=>[...light.position,light.radius*(.98+.02*Math.sin(t*8+light.phase))]),sources=new Float32Array(24);
      for(let i=0;i<8;i++){sources[i*3]=10000;sources[i*3+1]=10000;}sources.set(lights);
      gl.uniform1f(this.environmentUniforms.underground,theme.cave?1:0);gl.uniform2f(this.environmentUniforms.observer,...observer);gl.uniform3fv(this.environmentUniforms.mist,theme.fog);gl.uniform3fv(this.environmentUniforms["lightSources[0]"],sources);
      const light=this.adventure.battle.environment;gl.uniform1f(this.environmentUniforms.daylight,light?.enabled?light.daylight:1);gl.uniform1f(this.environmentUniforms.hasVisibility,this.visibleNow?1:0);gl.uniform2f(this.environmentUniforms.mapSize,this.visionWidth,this.visionHeight);gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,this.visibilityTexture);gl.uniform1i(this.environmentUniforms.visibilityMap,0);
      if(theme.cave)gl.clearColor(...theme.fog,1);else gl.clearColor(.08,.15,.17,1);
      gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);this.stats.biome=this.root.dataset.biome;this.stats.lights=lights.length/3;
      this.buffer(this.staticBuffer,this.staticCount);this.buffer(this.dynamicBuffer,mesh.data.length/6);
      this.stats.vertices=this.staticCount+mesh.data.length/6;this.stats.models=visible.length;this.stats.blenderModels=visible.filter(a=>a.blenderModel).length;this.stats.blenderAssets=globalThis.RPGModels3D?.assetCount||0;this.stats.frames=(this.stats.frames||0)+1;
      const used=new Set(),occupied=[];
      for(const a of visible){
        used.add(a.id);let node=this.nodes.get(a.id);
        if(!node){node=document.createElement("button");node.type="button";node.className="scene3d-label";node.dataset.entity=a.id;this.labels.append(node);this.nodes.set(a.id,node);}
        const [x,y]=this.project(a.display,a.corpse||a.hp<=0?.85:1.48);
        node.classList.toggle("scene3d-enemy",Boolean(a.enemy));
        const caption=a.unit?.kind==="guards"?(a.unit.role==="archer"?"Archer":"Chevalier"):a.name;
        node.title=a.name;node.textContent=caption+(a.max_hp?` · ${Math.max(0,Math.ceil(a.hp))}/${a.max_hp}`:"");
        const labelWidth=Math.min(220,Math.max(60,node.textContent.length*6+14)),px=x*rect.width;
        let py=y*rect.height;
        for(let row=0;row<5&&occupied.some(box=>Math.abs(box.x-px)<(box.width+labelWidth)/2+4&&Math.abs(box.y-py)<19);row++)py-=20;
        occupied.push({x:px,y:py,width:labelWidth});node.style.left=`${px}px`;node.style.top=`${py}px`;
        node.classList.toggle("selected",typeof focusedMob!=="undefined"&&focusedMob===a.id);
        node.onclick=()=>{if(a.site)moveControlled(this.adventure,this.me,a.position);else selectEntity(a.id);};
        node.ondblclick=()=>{if(a.enemy)attack(a.id);else moveControlled(this.adventure,this.me,a.position);};
      }
      for(const [key,node] of this.nodes)if(!used.has(key)){node.remove();this.nodes.delete(key);}
    }
    dispose(){cancelAnimationFrame(this.frame);for(const buffer of [this.staticBuffer,this.dynamicBuffer])this.gl.deleteBuffer(buffer);this.gl.deleteTexture(this.visibilityTexture);this.gl.deleteProgram(this.program);this.root.remove();}
  }
  function attack(preferred){
    const adventure=typeof session!=="undefined"?session?.tutorial:null;if(!adventure?.battle||busy)return;
    const me=adventure.players.find(p=>p.id===session.me);if(!me||me.hp<=0||me.stunned||me.casting||me.cooldown_real_seconds>0)return;
    const source=globalThis.RPGMotion?.position?.(adventure,me.id)||adventure.battle.players[me.id].position;
    const targets=adventure.mobs.filter(m=>m.stats.hp.current>0&&battleAllowed(adventure,me.id,m.combat_id,me.attack_range)).sort((a,b)=>Math.hypot(...a.position.map((v,i)=>v-source[i]))-Math.hypot(...b.position.map((v,i)=>v-source[i])));
    const target=targets.find(m=>m.combat_id===(preferred||focusedMob))||targets[0];
    if(target)tutorialCommand("strike",{target:target.combat_id});else message("Aucun ennemi à portée.");
  }
  globalThis.renderRpgScene3D=(adventure,me)=>{
    const parent=document.getElementById("world-map");let node=parent.querySelector(".rpg-canvas3d");
    let scene;
    try{
      scene=node?.scene3D?.root.isConnected?node.scene3D:new Scene(parent);
      scene.update(adventure,me);parent.classList.add("has-scene3d");
      for(const child of [...parent.children])if(child!==scene.root)child.remove();
      return true;
    }catch(error){scene?.dispose();parent.classList.remove("has-scene3d");parent.dataset.renderer="svg";return false;}
  };
  function preview(parent,look){
    if(!globalThis.RPGModels3D?.resolve(look))return null;
    const canvas=document.createElement("canvas");canvas.className="bestiary-model3d";canvas.setAttribute("role","img");canvas.setAttribute("aria-label","Modèle 3D animé de la créature");
    const gl=canvas.getContext("webgl",{alpha:false,antialias:true});if(!gl)return null;
    const program=gl.createProgram(),buffer=gl.createBuffer(),shaders=[];
    const shader=(type,source)=>{const value=gl.createShader(type);gl.shaderSource(value,source);gl.compileShader(value);if(!gl.getShaderParameter(value,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(value));gl.attachShader(program,value);shaders.push(value);};
    try{shader(gl.VERTEX_SHADER,"attribute vec3 p;attribute vec3 c;uniform vec2 scale;varying vec3 color;void main(){gl_Position=vec4(p.x/scale.x,((p.y-0.72)*0.78-p.z*0.72)/scale.y,-(p.z*0.78+p.y*0.72)/128.0,1.0);color=c;}");shader(gl.FRAGMENT_SHADER,"precision mediump float;varying vec3 color;void main(){gl_FragColor=vec4(color,1.0);}");gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));}catch(_error){gl.deleteProgram(program);gl.deleteBuffer(buffer);return null;}
    const stats={frames:0,model:RPGModels3D.resolve(look).key},actor={look,position:[0,0],yaw:0,animation:{clip:"Idle",time:0}},scale=gl.getUniformLocation(program,"scale");let frame=0,last=-100,disposed=false;
    const dispose=()=>{if(disposed)return;disposed=true;cancelAnimationFrame(frame);gl.deleteBuffer(buffer);gl.deleteProgram(program);for(const value of shaders)gl.deleteShader(value);gl.getExtension("WEBGL_lose_context")?.loseContext();};
    const draw=ms=>{
      if(!canvas.isConnected){dispose();return;}frame=requestAnimationFrame(draw);if(ms-last<40||document.hidden)return;last=ms;
      const box=canvas.getBoundingClientRect();if(!box.width||!box.height)return;const ratio=Math.min(devicePixelRatio||1,1.75),width=Math.round(box.width*ratio),height=Math.round(box.height*ratio);if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height;}
      actor.animation.time=ms/1000;actor.yaw=Math.sin(ms/5000)*.3;const mesh=new Mesh();RPGModels3D.draw(mesh,actor,ms/1000);
      gl.viewport(0,0,width,height);gl.clearColor(.07,.14,.18,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.useProgram(program);gl.uniform2f(scale,Math.max(1.1,1.05*width/height),Math.max(1.05,1.1*height/width));gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh.data),gl.DYNAMIC_DRAW);
      for(const [key,offset] of [["p",0],["c",12]]){const id=gl.getAttribLocation(program,key);gl.enableVertexAttribArray(id);gl.vertexAttribPointer(id,3,gl.FLOAT,false,24,offset);}gl.drawArrays(gl.TRIANGLES,0,mesh.data.length/6);stats.frames++;
    };
    canvas.preview3D={stats,dispose};parent.append(canvas);frame=requestAnimationFrame(draw);return canvas;
  }
  globalThis.RPGScene3D={Mesh,scenery,visibilityPixels,predictedVisibility,mergeVisibility,terrainWindow,sameExploration,environment,caveLights,torchFlame,torchLights,preview,CombatEffects,GuardTrack,RouteTrack,effectStyle,model,actors,project:(position,camera,height=0)=>[(position[0]-camera.x)/camera.halfW*.5+.5,((position[1]-camera.z)*TILT-height*LIFT)/camera.halfH*.5+.5],cameraAngle:Object.freeze({azimuth:0,tilt:TILT}),attack};
})();
