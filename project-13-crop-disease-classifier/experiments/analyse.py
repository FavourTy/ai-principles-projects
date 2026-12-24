import csv
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.join(os.path.dirname(__file__), "..")
RES = os.path.join(ROOT, "results")
OUT = os.path.join(os.path.dirname(__file__), "figures")
os.makedirs(OUT, exist_ok=True)
INK, GREEN, GREY, RED = "#1d2620", "#2f7a43", "#5d6b61", "#b3261e"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GREY, "axes.labelcolor": INK, "xtick.color": GREY, "ytick.color": GREY})
SHORT = {"cassava_mosaic": "CMD", "cassava_brown_streak": "CBSD", "cassava_bacterial_blight": "CBB",
         "cassava_green_mottle": "CGM", "cassava_healthy": "Cassava OK", "maize_fall_armyworm": "FAW",
         "maize_blight": "Blight", "maize_gray_spot": "Gray spot", "maize_healthy": "Maize OK"}

M = json.load(open(os.path.join(RES, "metrics.json")))
CLASSES = M["classes"]
MODELS = ["mobilenet_v3_small", "mobilenet_v2", "small_cnn"]
NAMES = {"mobilenet_v3_small": "MobileNetV3-Small", "mobilenet_v2": "MobileNetV2", "small_cnn": "Small CNN"}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name), dpi=200)
    plt.close(fig)


def write(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def compare():
    rows = []
    for k in MODELS:
        m = M[k]
        rows.append([NAMES[k], m["params"], round(m["accuracy"] * 100, 1), round(m["macro_f1"] * 100, 1),
                     round(m["cassava_mosaic"]["recall"] * 100, 1), round(m["maize_fall_armyworm"]["recall"] * 100, 1),
                     round(m["crop_accuracy"] * 100, 1), m["train_minutes"]])
    write("model_comparison.csv", ["model", "params", "accuracy", "macro_f1", "cmd_recall", "faw_recall", "crop_accuracy", "train_minutes"], rows)
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    x = np.arange(len(MODELS))
    for j, (lab, col) in enumerate([("Accuracy", GREEN), ("Macro F1", "#8a5a2b"), ("CMD recall", "#7bc88a"), ("FAW recall", GREY)]):
        vals = [r[2 + j] for r in rows]
        ax.bar(x + (j - 1.5) * 0.2, vals, 0.2, label=lab, color=col)
    ax.set_xticks(x, [NAMES[k] for k in MODELS])
    ax.set_ylabel("%")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, 1.12))
    save(fig, "fig_models.png")
    return rows


def per_class():
    m = M[M["main"]]["per_class"]
    rows = [[SHORT[c], round(m[c]["precision"] * 100, 1), round(m[c]["recall"] * 100, 1), round(m[c]["f1-score"] * 100, 1), int(m[c]["support"])] for c in CLASSES]
    write("per_class.csv", ["class", "precision", "recall", "f1", "support"], rows)
    return rows


def predictions():
    with open(os.path.join(RES, "test_predictions.csv")) as f:
        r = list(csv.DictReader(f))
    y = np.array([CLASSES.index(x["true"]) for x in r])
    p = np.array([[float(x[c]) for c in CLASSES] for x in r])
    return y, p


def calibration(y, p):
    conf, pred = p.max(1), p.argmax(1)
    ok = pred == y
    bins = np.linspace(0, 1, 11)
    rows, ece = [], 0.0
    for a, b in zip(bins[:-1], bins[1:]):
        s = (conf > a) & (conf <= b)
        if s.sum():
            rows.append([f"{a:.1f}-{b:.1f}", int(s.sum()), round(conf[s].mean(), 3), round(ok[s].mean(), 3)])
            ece += s.mean() * abs(conf[s].mean() - ok[s].mean())
    write("calibration.csv", ["confidence_bin", "n", "mean_confidence", "accuracy"], rows)
    fig, ax = plt.subplots(figsize=(4.2, 4))
    ax.plot([0, 1], [0, 1], "--", color=GREY, lw=1)
    ax.plot([r[2] for r in rows], [r[3] for r in rows], "o-", color=GREEN, lw=2)
    ax.set_xlabel("Model confidence")
    ax.set_ylabel("Share actually correct")
    ax.set_title(f"Calibration (ECE {ece:.3f})", fontsize=10, color=INK)
    save(fig, "fig_calibration.png")
    return round(float(ece), 4)


def coverage(y, p):
    conf, pred = p.max(1), p.argmax(1)
    rows = []
    for t in np.round(np.arange(0, 0.95, 0.05), 2):
        keep = conf >= t
        rows.append([float(t), round(float(keep.mean()) * 100, 1), round(float((pred[keep] == y[keep]).mean()) * 100, 2) if keep.any() else ""])
    write("unsure_threshold.csv", ["threshold", "answered_pct", "accuracy_when_answered"], rows)
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    ax.plot([r[0] for r in rows], [r[2] for r in rows], "-", color=GREEN, lw=2, label="Accuracy when it answers")
    ax.plot([r[0] for r in rows], [r[1] for r in rows], "-", color="#8a5a2b", lw=2, label="Photos it answers")
    ax.axvline(0.5, color=RED, ls="--", lw=1)
    ax.set_xlabel("'Not sure' threshold")
    ax.set_ylabel("%")
    ax.legend(frameon=False, fontsize=9)
    save(fig, "fig_threshold.png")
    at = next(r for r in rows if r[0] == 0.5)
    return at


def crop_hint(y, p):
    out = {}
    for name, mask in [("any", None), ("told", True)]:
        q = p.copy()
        if mask:
            crop = np.array([CLASSES[i].split("_")[0] for i in y])
            for i, c in enumerate(CLASSES):
                q[crop != c.split("_")[0], i] = 0
            q = q / q.sum(1, keepdims=True)
        out[name] = round(float((q.argmax(1) == y).mean()) * 100, 2)
    return out


def robustness():
    r = M["robustness"]
    rows = [[k, round(v["accuracy"] * 100, 1), round(v["macro_f1"] * 100, 1)] for k, v in r.items()]
    write("robustness.csv", ["condition", "accuracy", "macro_f1"], rows)
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.bar([x[0] for x in rows], [x[1] for x in rows], color=[GREEN if x[0] == "clean" else "#9aa59d" for x in rows])
    for i, x in enumerate(rows):
        ax.text(i, x[1] + 1, f"{x[1]:.0f}", ha="center", fontsize=9, color=INK)
    ax.set_ylabel("Accuracy (%)")
    ax.set_ylim(0, 105)
    save(fig, "fig_robustness.png")
    return rows


def curves():
    h = json.load(open(os.path.join(RES, "history.json")))[M["main"]]
    acc = sum([ph.get("accuracy", []) for ph in h], [])
    val = sum([ph.get("val_accuracy", []) for ph in h], [])
    fig, ax = plt.subplots(figsize=(5.6, 3.4))
    e = range(1, len(acc) + 1)
    ax.plot(e, [a * 100 for a in acc], color="#8a5a2b", lw=2, label="Training")
    ax.plot(e, [a * 100 for a in val], color=GREEN, lw=2, label="Validation")
    ax.axvline(len(h[0]["accuracy"]) + 0.5, color=GREY, ls="--", lw=1)
    ax.text(len(h[0]["accuracy"]) + 0.7, 5, "fine-tuning starts", fontsize=8, color=GREY)
    ax.set_xlabel("Epoch")
    ax.set_ylabel("Accuracy (%)")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False)
    save(fig, "fig_training.png")


def counts():
    with open(os.path.join(RES, "dataset_counts.csv")) as f:
        rows = list(csv.reader(f))[1:]
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    names = [SHORT[r[0]] for r in rows]
    ax.barh(names[::-1], [int(r[4]) for r in rows][::-1], color=[GREEN if "cassava" in r[0] else "#e6b93a" for r in rows][::-1])
    ax.set_xlabel("Photos")
    save(fig, "fig_counts.png")
    return rows


if __name__ == "__main__":
    print("models", compare())
    print("per class", per_class())
    y, p = predictions()
    print("ECE", calibration(y, p))
    print("threshold 0.5", coverage(y, p))
    print("crop hint", crop_hint(y, p))
    print("robustness", robustness())
    print("tflite", M["tflite"])
    curves()
    print("counts", counts())
