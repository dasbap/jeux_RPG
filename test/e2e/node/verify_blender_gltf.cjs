"use strict";
// Official Khronos validator, kept in the local art toolchain rather than the game.
const fs = require("node:fs"), path = require("node:path");
const validator = require("../../../.data/blender/validator/node_modules/gltf-validator");
const directory = path.resolve(process.argv[2] || "dist/blender-rpg");
function files(root) {
  return fs.readdirSync(root, {withFileTypes:true}).flatMap(entry => entry.isDirectory() ? files(path.join(root,entry.name)) : entry.name.endsWith(".glb") ? [path.join(root,entry.name)] : []);
}
(async () => {
  const reports = [];
  for (const file of files(directory)) {
    const report = await validator.validateBytes(new Uint8Array(fs.readFileSync(file)), {uri:path.relative(directory,file), maxIssues:50});
    reports.push({file:path.relative(directory,file), ...report.issues});
    if (report.issues.numErrors) console.error(file, JSON.stringify(report.issues.messages));
  }
  const summary = {files:reports.length, errors:reports.reduce((sum,r)=>sum+r.numErrors,0), warnings:reports.reduce((sum,r)=>sum+r.numWarnings,0), reports};
  fs.writeFileSync(path.join(directory,"khronos-validation.json"),JSON.stringify(summary,null,2));
  console.log(JSON.stringify({files:summary.files,errors:summary.errors,warnings:summary.warnings}));
  if (summary.errors) process.exitCode=1;
})().catch(error=>{console.error(error);process.exitCode=1;});
