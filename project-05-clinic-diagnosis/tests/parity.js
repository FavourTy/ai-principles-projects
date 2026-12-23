const fs = require("fs");
const path = require("path");
const engine = require("../web/js/engine.js");
const kb = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "web", "data", "knowledge.json"), "utf8"));
const cases = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const fc = engine.create(kb);
const out = cases.map(p => {
  const r = fc.assess(p);
  return { decision: r.decision, also: r.also, known: r.known, plan: r.plan, likelihood: r.likelihood, why: r.why };
});
process.stdout.write(JSON.stringify(out));
