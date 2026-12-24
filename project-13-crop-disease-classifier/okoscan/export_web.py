import base64
import hashlib
import struct
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
RESULTS = os.path.join(ROOT, "results")
WEB = os.path.join(ROOT, "web")
APP = os.path.join(ROOT, "app", "assets")


def convert_model():
    out = os.path.join(WEB, "model")
    shutil.rmtree(out, ignore_errors=True)
    subprocess.run(["tensorflowjs_converter", "--input_format=tf_saved_model", "--output_format=tfjs_graph_model",
                    "--signature_name=serving_default", "--saved_model_tags=serve", "--quantize_float16=*",
                    os.path.join(RESULTS, "models", "saved_model"), out], check=True)


def unfuse_hardswish():
    d = os.path.join(WEB, "model")
    path = os.path.join(d, "model.json")
    with open(path) as f:
        j = json.load(f)
    nodes = j["modelTopology"]["node"]
    hs = base64.b64encode(b"_FusedHardSwish").decode()
    bias = base64.b64encode(b"BiasAdd").decode()
    group = j["weightsManifest"][-1]
    shard = os.path.join(d, group["paths"][-1])
    consts = {"hswish/three": 3.0, "hswish/sixth": 1.0 / 6.0}
    with open(shard, "ab") as f:
        for name, v in consts.items():
            f.write(struct.pack("<f", v))
            group["weights"].append({"name": name, "shape": [], "dtype": "float32"})
            nodes.append({"name": name, "op": "Const", "attr": {"dtype": {"type": "DT_FLOAT"},
                          "value": {"tensor": {"dtype": "DT_FLOAT", "tensorShape": {}}}}})
    flt = {"T": {"type": "DT_FLOAT"}}
    added, n = [], 0
    for node in nodes:
        ops = node.get("attr", {}).get("fused_ops", {}).get("list", {}).get("s", [])
        if node["op"] == "_FusedConv2D" and hs in ops:
            name = node["name"]
            node["name"] = name + "/conv"
            node["attr"]["fused_ops"]["list"]["s"] = [bias]
            added += [
                {"name": name + "/plus3", "op": "AddV2", "input": [name + "/conv", "hswish/three"], "attr": flt},
                {"name": name + "/relu6", "op": "Relu6", "input": [name + "/plus3"], "attr": flt},
                {"name": name + "/gate", "op": "Mul", "input": [name + "/relu6", "hswish/sixth"], "attr": flt},
                {"name": name, "op": "Mul", "input": [name + "/conv", name + "/gate"], "attr": flt},
            ]
            n += 1
    nodes += added
    with open(path, "w") as f:
        json.dump(j, f)
    return n


def copy_assets():
    os.makedirs(os.path.join(WEB, "data"), exist_ok=True)
    shutil.copy(os.path.join(ROOT, "shared", "advice.json"), os.path.join(WEB, "data", "advice.json"))
    shutil.copy(os.path.join(RESULTS, "metrics.json"), os.path.join(WEB, "data", "metrics.json"))
    shutil.copy(os.path.join(RESULTS, "gradcam.png"), os.path.join(WEB, "data", "gradcam.png"))
    shutil.copy(os.path.join(RESULTS, "confusion_mobilenet_v3_small.png"), os.path.join(WEB, "data", "confusion.png"))
    shutil.rmtree(os.path.join(WEB, "samples"), ignore_errors=True)
    shutil.copytree(os.path.join(RESULTS, "samples"), os.path.join(WEB, "samples"))
    os.makedirs(os.path.join(APP, "samples"), exist_ok=True)
    shutil.copy(os.path.join(RESULTS, "models", "okoscan_int8.tflite"), os.path.join(APP, "okoscan.tflite"))
    shutil.copy(os.path.join(RESULTS, "models", "labels.txt"), os.path.join(APP, "labels.txt"))
    shutil.copy(os.path.join(ROOT, "shared", "advice.json"), os.path.join(APP, "advice.json"))
    shutil.copy(os.path.join(RESULTS, "metrics.json"), os.path.join(APP, "metrics.json"))
    for f in sorted(os.listdir(os.path.join(RESULTS, "samples"))):
        if f.endswith("_1.jpg"):
            shutil.copy(os.path.join(RESULTS, "samples", f), os.path.join(APP, "samples", f))


def write_service_worker():
    files, h = [], hashlib.sha256()
    for base, _, names in os.walk(WEB):
        for n in sorted(names):
            rel = os.path.relpath(os.path.join(base, n), WEB).replace(os.sep, "/")
            if rel in ("sw.js", "vercel.json") or n.startswith("."):
                continue
            files.append(rel)
            with open(os.path.join(base, n), "rb") as f:
                h.update(f.read())
    files.sort()
    version = h.hexdigest()[:10]
    with open(os.path.join(WEB, "sw.js"), "w") as f:
        f.write(f"""const CACHE = "okoscan-{version}";
const FILES = ["./", {", ".join(json.dumps(x) for x in files)}];

self.addEventListener("install", (e) => {{
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
}});

self.addEventListener("activate", (e) => {{
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
}});

self.addEventListener("fetch", (e) => {{
  if (e.request.method !== "GET") return;
  e.respondWith(caches.match(e.request, {{ ignoreSearch: true }}).then((hit) => hit || fetch(e.request)));
}});
""")
    return version, len(files)


if __name__ == "__main__":
    if "--skip-model" not in sys.argv:
        convert_model()
        print("unfused hard-swish layers:", unfuse_hardswish())
    copy_assets()
    print("service worker", *write_service_worker())
