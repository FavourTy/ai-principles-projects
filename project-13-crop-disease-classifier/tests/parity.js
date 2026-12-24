const fs = require("fs");
const path = require("path");
const tf = require("../web/vendor/tf.min.js");
const Quality = require("../web/js/quality.js");

async function main() {
  const dir = path.join(__dirname, "..", "web", "model");
  const json = JSON.parse(fs.readFileSync(path.join(dir, "model.json")));
  const specs = json.weightsManifest.flatMap((g) => g.weights);
  const buffers = json.weightsManifest.flatMap((g) => g.paths.map((p) => fs.readFileSync(path.join(dir, p))));
  const all = Buffer.concat(buffers);
  const weightData = all.buffer.slice(all.byteOffset, all.byteOffset + all.byteLength);
  await tf.setBackend("cpu");
  const model = await tf.loadGraphModel(tf.io.fromMemory({ modelTopology: json.modelTopology, weightSpecs: specs, weightData }));
  const cases = JSON.parse(fs.readFileSync(process.argv[2]));
  const out = cases.map((c) => {
    const x = tf.tensor(c.pixels, [1, 224, 224, 3], "float32");
    const p = Array.from(model.predict(x).dataSync());
    const rgba = new Uint8ClampedArray(224 * 224 * 4);
    for (let i = 0, j = 0; i < c.pixels.length; i += 3, j += 4) {
      rgba[j] = c.pixels[i]; rgba[j + 1] = c.pixels[i + 1]; rgba[j + 2] = c.pixels[i + 2]; rgba[j + 3] = 255;
    }
    return { probs: p, quality: Quality.check(rgba, 224, 224) };
  });
  process.stdout.write(JSON.stringify(out));
}
main().catch((e) => { console.error(String(e && e.message || e).slice(0, 500)); process.exit(1); });
