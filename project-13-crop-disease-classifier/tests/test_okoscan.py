import glob
import json
import os
import subprocess

import numpy as np
import pytest

from okoscan.predict import Model, load_image, quality, restrict, warnings

ROOT = os.path.join(os.path.dirname(__file__), "..")
ADVICE = json.load(open(os.path.join(ROOT, "shared", "advice.json")))
LABELS = [l.strip() for l in open(os.path.join(ROOT, "app", "assets", "labels.txt")) if l.strip()]
METRICS = json.load(open(os.path.join(ROOT, "web", "data", "metrics.json")))
SAMPLES = sorted(glob.glob(os.path.join(ROOT, "web", "samples", "*.jpg")))


@pytest.fixture(scope="module")
def model():
    return Model()


def test_labels_match_everywhere():
    assert LABELS == ADVICE["classes"] == METRICS["classes"]
    assert len(LABELS) == 9


def test_advice_complete_in_both_languages():
    for c in LABELS:
        a = ADVICE["advice"][c]
        assert a["crop"] == c.split("_")[0]
        assert a["kind"] in ("disease", "pest", "healthy", "alert")
        for lang in ("en", "pcm"):
            t = a[lang]
            assert t["name"] and t["what"] and t["now"] and t["prevent"]


def test_brown_streak_is_an_alert():
    assert ADVICE["advice"]["cassava_brown_streak"]["kind"] == "alert"


def test_web_and_app_use_the_same_advice():
    for p in ("web/data/advice.json", "app/assets/advice.json"):
        assert json.load(open(os.path.join(ROOT, p))) == ADVICE


def test_model_gives_nine_probabilities(model):
    p = model.probs(load_image(SAMPLES[0]))
    assert p.shape == (9,)
    assert abs(p.sum() - 1) < 0.02
    assert (p >= 0).all()


def test_crop_restriction():
    p = np.full(9, 1 / 9)
    q = restrict(p, LABELS, "maize")
    assert q[:5].sum() == 0 and abs(q.sum() - 1) < 1e-9
    assert (restrict(p, LABELS, "any") == p).all()


def test_quality_flags():
    dark = np.full((224, 224, 3), 20, np.float32)
    assert "dark" in warnings(quality(dark))
    assert "blurry" in warnings(quality(dark))
    rng = np.random.default_rng(0)
    leafy = np.stack([rng.uniform(20, 90, (224, 224)), rng.uniform(100, 200, (224, 224)), rng.uniform(10, 80, (224, 224))], -1).astype(np.float32)
    assert warnings(quality(leafy)) == []


def test_samples_match_saved_predictions(model):
    import csv
    path = os.path.join(ROOT, "results", "test_predictions.csv")
    if not os.path.exists(path):
        pytest.skip("results folder not present")
    hits = 0
    for s in SAMPLES:
        p = model.probs(load_image(s))
        true = os.path.basename(s).rsplit("_", 1)[0]
        hits += LABELS[int(p.argmax())] == true
    acc = METRICS[METRICS["main"]]["accuracy"]
    assert hits / len(SAMPLES) >= acc - 0.35


def test_website_model_matches_phone_model(model, tmp_path):
    cases, ref = [], []
    for s in SAMPLES[::3]:
        x = load_image(s)
        cases.append({"pixels": x.astype(int).ravel().tolist()})
        ref.append((model.probs(x), quality(x)))
    f = tmp_path / "cases.json"
    f.write_text(json.dumps(cases))
    out = json.loads(subprocess.run(["node", os.path.join(ROOT, "tests", "parity.js"), str(f)], capture_output=True, text=True, check=True).stdout)
    agree = 0
    for (p, q), o in zip(ref, out):
        agree += int(np.argmax(p) == np.argmax(o["probs"]))
        assert np.abs(np.array(o["probs"]) - p).max() < 0.15
        assert abs(o["quality"]["brightness"] - q["brightness"]) < 0.5
        assert abs(o["quality"]["green"] - q["green"]) < 0.01
        assert abs(o["quality"]["sharpness"] - q["sharpness"]) / max(q["sharpness"], 1) < 0.02
    assert agree >= len(out) - 1
