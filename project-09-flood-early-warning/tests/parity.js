const fs = require("fs");
const path = require("path");
const engine = require("../web/js/engine.js");
const data = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, "..", "web", "data", f), "utf8"));
const fw = engine.create(data("network.json"), data("places.json"));
const cases = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const out = cases.map(([city, cond]) => fw.assessCity(city, cond).map((r) => [r.id, r.risk, r.if_cleared, r.causes.map((c) => [c.v, c.points]), r.hidden]));
process.stdout.write(JSON.stringify(out));
