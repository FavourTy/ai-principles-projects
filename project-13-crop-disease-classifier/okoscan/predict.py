import argparse
import json
import os

import numpy as np
from PIL import Image, ImageOps

ROOT = os.path.join(os.path.dirname(__file__), "..")
MODEL = os.path.join(ROOT, "app", "assets", "okoscan.tflite")
SIZE = 224
UNSURE = 0.5


def load_image(path):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    return np.asarray(im.resize((SIZE, SIZE), Image.BILINEAR), dtype=np.float32)


def quality(x):
    g = x @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    lap = g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4 * g[1:-1, 1:-1]
    r, gr, b = x[..., 0], x[..., 1], x[..., 2]
    green = ((gr > r * 0.95) & (gr > b * 1.05) & (gr > 40)).mean()
    return {"brightness": float(g.mean()), "sharpness": float(lap.var()), "green": float(green)}


def warnings(q):
    out = []
    if q["brightness"] < 55:
        out.append("dark")
    elif q["brightness"] > 215:
        out.append("too bright")
    if q["sharpness"] < 40:
        out.append("blurry")
    if q["green"] < 0.12:
        out.append("not much leaf")
    return out


class Model:
    def __init__(self, path=MODEL):
        try:
            from ai_edge_litert.interpreter import Interpreter
        except ImportError:
            import tensorflow as tf
            Interpreter = tf.lite.Interpreter
        self.it = Interpreter(model_path=path)
        self.it.allocate_tensors()
        self.inp = self.it.get_input_details()[0]["index"]
        self.out = self.it.get_output_details()[0]["index"]
        with open(os.path.join(os.path.dirname(path), "labels.txt")) as f:
            self.labels = [l.strip() for l in f if l.strip()]

    def probs(self, x):
        self.it.set_tensor(self.inp, x[None].astype(np.float32))
        self.it.invoke()
        return self.it.get_tensor(self.out)[0]


def restrict(p, labels, crop):
    if crop == "any":
        return p
    q = np.array([v if l.startswith(crop) else 0 for v, l in zip(p, labels)])
    return q / q.sum() if q.sum() > 0 else p


def main():
    ap = argparse.ArgumentParser(description="Check a cassava or maize leaf photo")
    ap.add_argument("images", nargs="+")
    ap.add_argument("--crop", choices=["any", "cassava", "maize"], default="any")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    with open(os.path.join(ROOT, "shared", "advice.json")) as f:
        advice = json.load(f)["advice"]
    m = Model()
    for path in a.images:
        x = load_image(path)
        p = restrict(m.probs(x), m.labels, a.crop)
        order = np.argsort(-p)
        top = m.labels[order[0]]
        w = warnings(quality(x))
        if a.json:
            print(json.dumps({"image": path, "top": top, "p": round(float(p[order[0]]), 4), "warnings": w,
                              "top3": [[m.labels[i], round(float(p[i]), 4)] for i in order[:3]]}))
            continue
        name = "Not sure" if p[order[0]] < UNSURE else advice[top]["en"]["name"]
        print(f"{path}: {name} ({p[order[0]] * 100:.0f}%)")
        for i in order[1:3]:
            print(f"   also {advice[m.labels[i]]['en']['name']}: {p[i] * 100:.0f}%")
        if w:
            print("   photo is", ", ".join(w))


if __name__ == "__main__":
    main()
