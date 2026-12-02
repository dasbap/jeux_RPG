const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("jeuxRPG/multiplayer/web/app_modes.js", "utf8");
const start = source.slice(source.indexOf("function startWebAnalytics()"), source.indexOf("restoreGameMode().then(startWebAnalytics)"));

function run(hostname, gameMode, protocol = "https:", online = true) {
  const scripts = [];
  const context = vm.createContext({
    gameMode,
    location: { hostname, protocol },
    navigator: { onLine: online },
    document: {
      getElementById: id => scripts.find(script => script.id === id),
      createElement: () => ({}),
      head: { append: script => scripts.push(script) }
    }
  });
  vm.runInContext(start + "\nstartWebAnalytics(); startWebAnalytics();", context);
  return scripts;
}

test("analytics loads once on the public production domains", () => {
  for (const host of ["jeux-rpg.vercel.app", "mmo.dasbap.fr"]) {
    const scripts = run(host, "online");
    assert.equal(scripts.length, 1);
    assert.equal(scripts[0].src, "/_vercel/insights/script.js");
  }
});

test("analytics does not load in solo, local, preview or offline contexts", () => {
  assert.equal(run("mmo.dasbap.fr", "solo").length, 0);
  assert.equal(run("localhost", "online", "http:").length, 0);
  assert.equal(run("preview.vercel.app", "online").length, 0);
  assert.equal(run("mmo.dasbap.fr", "online", "https:", false).length, 0);
});


test("analytics tolerates a non-browser script context", () => {
  const context = vm.createContext({gameMode: "online"});
  vm.runInContext(start + "\nstartWebAnalytics();", context);
});
