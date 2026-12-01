"use strict";
const assert = require("node:assert/strict");
const {test} = require("node:test");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
function loadAtlas() {
  const context = vm.createContext({});
  vm.runInContext(fs.readFileSync(path.resolve(__dirname, "../../jeuxRPG/multiplayer/web/app_world.js"), "utf8"), context);
  return context;
}
function rosee() {
  const points = [
    ...["rosee", "forest", "rosee_prairies", "rosee_verger", "rosee_bois", "rosee_carriere"].map(id => ({id, x: 170, y: 175})),
    {id: "mira", x: 170, y: 110}, {id: "forge", x: 430, y: 55},
    {id: "training", x: 560, y: 55}, {id: "rosee_habitations", x: 300, y: 165},
  ];
  const links = points.slice(1).map(point => ({from: "rosee", to: point.id, bidirectional: true}));
  links.push({from: "forest", to: "rosee_habitations", bidirectional: false});
  return {points: [{id: "zone_rosee"}, ...points], links: [{from: "zone_rosee", to: "rosee", bidirectional: true}, ...links]};
}
test("le plan de Rosée sépare les repères superposés sans modifier les données du Builder", () => {
  const context = loadAtlas(), fixture = rosee(), before = JSON.stringify(fixture);
  const {positions, references} = context.atlasBranchLayout(fixture.points, fixture.links, "zone_rosee");
  assert.equal(positions.size, fixture.points.length + references.length);
  assert.equal(new Set([...positions.values()].map(point => `${point.x},${point.y}`)).size, positions.size);
  for (const point of fixture.points) assert(positions.has(point.id));
  assert.equal(JSON.stringify(fixture), before);
  for (const point of positions.values()) {
    for (const other of positions.values()) {
      if (point !== other) assert(Math.abs(point.x - other.x) >= 80 || Math.abs(point.y - other.y) >= 42);
    }
  }
});
test("les boucles restent représentées par des renvois sans croisement entre branches", () => {
  const context = loadAtlas(), fixture = rosee();
  const {positions, branches, references} = context.atlasBranchLayout(fixture.points, fixture.links, "zone_rosee");
  assert.equal(branches.length, fixture.links.length, "Chaque liaison connue doit être représentée");
  assert.equal(references.length, 1, "La boucle doit produire un renvoi vers un repère existant");
  assert(fixture.points.some(point => point.id === references[0].target));
  assert(positions.has(references[0].id));
  const paths = branches.map(branch => ({parent: branch.from, points: context.atlasBranchSegments(branch, positions)}));
  for (let i = 0; i < paths.length; i++) for (let j = i + 1; j < paths.length; j++) {
    if (paths[i].parent === paths[j].parent) continue; // Une jonction commune est volontaire.
    for (let a = 1; a < paths[i].points.length; a++) for (let b = 1; b < paths[j].points.length; b++) {
      const [p, q] = [paths[i].points[a - 1], paths[i].points[a]], [r, s] = [paths[j].points[b - 1], paths[j].points[b]];
      if (p[0] === q[0] && p[1] === q[1] || r[0] === s[0] && r[1] === s[1]) continue;
      const horizontal = p[1] === q[1], otherHorizontal = r[1] === s[1];
      const overlaps = (start, end, otherStart, otherEnd) => Math.max(Math.min(start, end), Math.min(otherStart, otherEnd)) <= Math.min(Math.max(start, end), Math.max(otherStart, otherEnd));
      if (horizontal === otherHorizontal) {
        if (horizontal ? p[1] === r[1] : p[0] === r[0]) {
          const axis = horizontal ? 0 : 1;
          assert(!overlaps(p[axis], q[axis], r[axis], s[axis]), "Deux branches distinctes se superposent");
        }
      } else {
        const [h1, h2, v1, v2] = horizontal ? [p, q, r, s] : [r, s, p, q];
        assert(!(overlaps(h1[0], h2[0], v1[0], v1[0]) && overlaps(v1[1], v2[1], h1[1], h1[1])), "Deux branches distinctes se croisent");
      }
    }
  }
});
test("les sens uniques sont conservés même lorsque la branche part de la destination", () => {
  const context = loadAtlas(), nodes = [{id: "rosee"}, {id: "forest"}];
  const links = [{from: "rosee", to: "forest", bidirectional: false}];
  const outward = context.atlasBranchLayout(nodes, links, "forest").branches[0];
  assert.equal(outward.forward, false);
  assert.equal(outward.backward, true);
  links.push({from: "forest", to: "rosee", bidirectional: false});
  const reciprocal = context.atlasBranchLayout(nodes, links, "forest").branches;
  assert.equal(reciprocal.length, 1);
  assert(reciprocal[0].forward && reciprocal[0].backward);
});
