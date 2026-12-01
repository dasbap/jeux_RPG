"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm"),{test}=require("node:test");
function render(bridges,rotation=0,seen=null,camera={x:4,z:4,span:12}){
 const context=vm.createContext({});
 for(const name of ["sprites.js","scene_3d.js"])vm.runInContext(fs.readFileSync("jeuxRPG/multiplayer/web/"+name,"utf8"),context);
 const boxes=[],quads=[],fullBridges=[];
 context.RPGModels3D={scenery(_mesh,kind,x,z){if(kind==="bridge"){fullBridges.push([x,z]);return true;}return false;}};
 const mesh=new context.RPGScene3D.Mesh(),box=mesh.box.bind(mesh);
 const quad=mesh.quad.bind(mesh);mesh.quad=(...args)=>{quads.push(args);quad(...args);};
 mesh.box=(...args)=>{boxes.push(args);box(...args);};
 const map={width:12,height:12,cover:[],blocked:[],paths:[],bridges,bridge_rotations:bridges.map(position=>({position,rotation})),water:[],decorations:[]};
 context.RPGScene3D.scenery(mesh,map,seen,camera);
 return {mesh,boxes,quads,fullBridges,rails:boxes.filter(b=>b[1]===.32),posts:boxes.filter(b=>b[1]===-.10)};
}
const rectangle=(w,h)=>Array.from({length:w*h},(_,i)=>[2+i%w,2+Math.floor(i/w)]);
test("a wide bridge has no complete tile models or railings between adjacent lanes",()=>{
 const r=render(rectangle(3,5));
 assert.equal(r.fullBridges.length,0,"A complete bridge model repeats its railings on every tile");
 assert.equal(r.rails.length,10);
 assert(r.rails.every(b=>b[0]===1.5||b[0]===4.5));
 assert.equal(r.posts.length,12);
 assert.equal(new Set(r.posts.map(b=>[b[0],b[2]].join())).size,r.posts.length);
 assert(r.mesh.data.every(Number.isFinite));
 const floor=r.quads.find(q=>q.slice(0,4).every(p=>Math.abs(p[0]-3)===.5&&Math.abs(p[2]-4)===.5));
 assert(floor.slice(0,4).every(p=>p[1]<-.01),"The ground must stay below the wooden deck and plank grooves");
});
test("rotated bridges leave their east and west entrances open",()=>{
 for(const rotation of [90,270]){
  const r=render(rectangle(5,2),rotation);
  assert.equal(r.rails.length,10);
  assert(r.rails.every(b=>b[2]===1.5||b[2]===3.5));
  assert.equal(r.posts.length,12);
 }
});
test("reversed, isolated and irregular bridge tiles keep only external side rails",()=>{
 for(const rotation of [0,180])assert.equal(render([[3,3]],rotation).rails.length,2);
 const r=render([[2,2],[3,2],[2,3],[2,4],[3,4]]);
 assert.equal(r.rails.length,6);
 assert(!r.rails.some(b=>b[0]===2.5&&(b[2]===2||b[2]===4)));
});
test("unseen bridge cells stay hidden and viewport edges never create internal railings",()=>{
 assert.equal(render(rectangle(3,5),0,new Set()).rails.length,0);
 const r=render(rectangle(3,5),0,new Set(["3,4"]));
 assert.equal(r.rails.length,0);
 assert.equal(r.posts.length,0);
 const clipped=render(rectangle(3,5),0,null,{x:3,z:4,radiusX:0,radiusZ:0});
 assert.equal(clipped.rails.length,0);
 assert.equal(clipped.posts.length,0);
});
