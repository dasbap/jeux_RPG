"use strict";
const assert=require("node:assert/strict"),{test}=require("node:test"),fs=require("node:fs/promises"),os=require("node:os"),path=require("node:path");
const {createSaveStore}=require("../save_store.cjs");
const {createHandler}=require("../runtime.cjs");
test("native saves remain separate, atomic and restricted to fixed keys",async()=>{
  const directory=await fs.mkdtemp(path.join(os.tmpdir(),"rpg-save-"));
  try{
    const store=createSaveStore(directory);
    const handler=createHandler({root:directory,manifest:{server:"https://example.com",web_assets:{}},saveStore:store,fetchOnline:()=>{throw Error("No network");}});
    const url="rpg://client/local-save/";
    assert.equal((await handler(new Request(url+"game"))).status,404);
    const put=(key,body,headers={})=>handler(new Request(url+key,{method:"POST",headers:{"Content-Type":"application/octet-stream",...headers},body}));
    assert.equal((await put("game",Buffer.from("one"))).status,200);
    assert.equal((await put("previous",Buffer.from("one"))).status,200);
    assert.equal((await put("game",Buffer.from("two"))).status,200);
    assert.equal(await fs.readFile(path.join(directory,"game.sqlite3"),"utf8"),"two");
    assert.equal(await fs.readFile(path.join(directory,"previous.sqlite3"),"utf8"),"one");
    assert.equal((await handler(new Request(url+"game"))).status,200);
    assert.equal((await put("other",Buffer.from("bad"))).status,404);
    assert.equal((await put("game",Buffer.from("bad"),{Origin:"https://other.example"})).status,403);
    assert.equal((await put("game",Buffer.alloc(0))).status,400);
    assert.equal(await fs.readFile(path.join(directory,"game.sqlite3"),"utf8"),"two");
    assert.deepEqual((await fs.readdir(directory)).sort(),["game.sqlite3","previous.sqlite3"]);
    const resetHeaders = {"X-RPG-Local-Reset": "1"};
    assert.equal((await put("damaged", Buffer.from("damaged"))).status, 200);
    assert.equal((await put("reset", Buffer.from("empty"))).status, 403);
    assert.equal((await put("reset", Buffer.from("empty"), {...resetHeaders, Origin: "https://other.example"})).status, 403);
    assert.equal((await put("reset", Buffer.from("empty"), resetHeaders)).status, 200);
    assert.deepEqual(await fs.readdir(directory), ["game.sqlite3"]);
    assert.equal(await fs.readFile(path.join(directory, "game.sqlite3"), "utf8"), "empty");

  }finally{await fs.rm(directory,{recursive:true,force:true});}
});

test("an interrupted desktop reset is authoritative until cleanup can finish", async () => {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), "rpg-reset-"));
  try {
    const store = createSaveStore(directory);
    await store.write("game", Buffer.from("old"));
    const blockedBackup = path.join(directory, "previous.sqlite3");
    await fs.mkdir(blockedBackup);
    await store.reset(Buffer.from("empty"));

    const reopened = createSaveStore(directory);
    assert.equal((await reopened.read("game")).toString(), "empty");
    assert.equal(await reopened.read("previous"), null);
    await assert.rejects(reopened.write("game", Buffer.from("new")));
    await fs.rmdir(blockedBackup);
    assert.equal((await reopened.read("game")).toString(), "empty");
    assert.deepEqual(await fs.readdir(directory), ["game.sqlite3"]);
  } finally {
    await fs.rm(directory, {recursive: true, force: true});
  }
});
