import itertools
import json
import os
import random
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))

from floodwatch.bn import load_network
from floodwatch.kalman import kalman_1d, river_state
from floodwatch.model import (assess_city, assess_ward, drains_likelihood, places, rain_state, risk,
                              soil_state, ward_evidence)

NET = load_network()
EVIDENCE_VARS = ["rain", "soil", "low", "drains", "tide", "river"]


def random_evidence(rng):
    e = {}
    for v in EVIDENCE_VARS:
        if rng.random() < 0.7:
            e[v] = rng.choice(NET.states[v])
    return e


def test_every_cpt_row_sums_to_one_and_is_complete():
    for v in NET.order:
        combos = list(itertools.product(*(NET.states[p] for p in NET.parents[v])))
        assert len(NET.table[v]) == len(combos)
        for row in NET.table[v].values():
            assert abs(sum(row) - 1) < 1e-9


def test_joint_sums_to_one():
    total = sum(NET.joint(dict(zip(NET.order, combo)))
                for combo in itertools.product(*(NET.states[v] for v in NET.order)))
    assert abs(total - 1) < 1e-9


def test_enumeration_matches_variable_elimination():
    rng = random.Random(1)
    for _ in range(200):
        e = random_evidence(rng)
        for q in ("flood", "runoff", "overwhelmed", "overflow"):
            if q in e:
                continue
            a, b = NET.enumerate_ask(q, e), NET.elimination_ask(q, e)
            assert max(abs(x - y) for x, y in zip(a, b)) < 1e-9


def test_soft_evidence_matches_in_both_methods():
    rng = random.Random(2)
    for _ in range(100):
        e = random_evidence(rng)
        e.pop("drains", None)
        soft = {"drains": drains_likelihood(rng.randint(0, 100))}
        a, b = NET.enumerate_ask("flood", e, soft), NET.elimination_ask("flood", e, soft)
        assert abs(a[1] - b[1]) < 1e-9


def test_likelihood_weighting_is_close_to_exact():
    e = {"rain": "heavy", "soil": "wet", "low": "yes", "tide": "high"}
    exact = NET.enumerate_ask("flood", e)[1]
    approx = NET.likelihood_weighting("flood", e, n=40000, seed=3)[1]
    assert abs(exact - approx) < 0.02


def test_matches_pgmpy():
    pgm = pytest.importorskip("pgmpy")
    from pgmpy.factors.discrete import TabularCPD
    from pgmpy.inference import VariableElimination
    try:
        from pgmpy.models import DiscreteBayesianNetwork as BN
    except ImportError:
        from pgmpy.models import BayesianNetwork as BN
    edges = [(p, v) for v in NET.order for p in NET.parents[v]]
    model = BN(edges)
    for v in NET.order:
        parents = NET.parents[v]
        combos = list(itertools.product(*(NET.states[p] for p in parents)))
        values = [[NET.table[v][c][i] for c in combos] for i in range(len(NET.states[v]))]
        model.add_cpds(TabularCPD(v, len(NET.states[v]), values, evidence=parents or None,
                                  evidence_card=[len(NET.states[p]) for p in parents] or None,
                                  state_names={x: NET.states[x] for x in [v] + parents}))
    infer = VariableElimination(model)
    rng = random.Random(4)
    for _ in range(40):
        e = random_evidence(rng)
        ours = NET.enumerate_ask("flood", e)[1]
        theirs = infer.query(["flood"], evidence=e, show_progress=False).get_value(flood="yes")
        assert abs(ours - theirs) < 1e-6


@pytest.mark.parametrize("var", ["rain", "soil", "drains", "tide", "river"])
def test_worse_conditions_never_lower_the_risk(var):
    rng = random.Random(5)
    for _ in range(50):
        e = random_evidence(rng)
        risks = []
        for s in NET.states[var]:
            e[var] = s
            risks.append(NET.enumerate_ask("flood", e)[1])
        assert all(a <= b + 1e-12 for a, b in zip(risks, risks[1:]))


def test_soft_drains_at_the_ends_equal_hard_evidence():
    e = {"rain": "heavy", "soil": "wet", "low": "yes", "tide": "normal", "river": "normal"}
    assert abs(risk(e, {"drains": drains_likelihood(0)}) - risk({**e, "drains": "clear"})) < 1e-9
    assert abs(risk(e, {"drains": drains_likelihood(100)}) - risk({**e, "drains": "blocked"})) < 1e-9


def test_more_blocked_drains_raise_risk_smoothly():
    e = {"rain": "heavy", "soil": "wet", "low": "yes", "tide": "normal", "river": "normal"}
    rs = [risk(e, {"drains": drains_likelihood(p)}) for p in range(0, 101, 10)]
    assert all(a < b for a, b in zip(rs, rs[1:]))


@pytest.mark.parametrize("mm,state", [(0, "none"), (9.9, "none"), (10, "moderate"), (49.9, "moderate"), (50, "heavy"), (100, "extreme")])
def test_rain_bands(mm, state):
    assert rain_state(mm) == state


def test_soil_from_wet_days():
    assert [soil_state(d) for d in range(4)] == ["dry", "damp", "wet", "wet"]


def test_kalman_smooths_a_spike_and_settles():
    readings = places()["lagos"]["gauges"]["isheri"]["readings"]
    track = kalman_1d(readings)
    spike = readings.index(max(readings))
    assert abs(track[spike]["level"] - readings[spike]) > 0.3
    assert track[-1]["var"] < track[0]["var"]
    flat = kalman_1d([5.0] * 30)
    assert abs(flat[-1]["level"] - 5.0) < 1e-9


def test_a_single_spike_alone_does_not_raise_the_alarm():
    readings = [19.30, 19.32, 19.31, 20.40, 19.33, 19.31]
    track = kalman_1d(readings)
    assert river_state(track[3]["level"], 19.90, 0.30) != "above"


def test_every_ward_is_valid():
    for city, data in places().items():
        ids = [w["id"] for w in data["wards"]]
        assert len(ids) == len(set(ids))
        for w in data["wards"]:
            assert w["low"] in NET.states["low"]
            assert w["gauge"] is None or w["gauge"] in data["gauges"]
            assert 0 <= w["drains"] <= 100


def test_missing_river_report_is_left_unobserved():
    ward = next(w for w in places()["akure"]["wards"] if w["id"] == "ala")
    e, _ = ward_evidence("akure", ward, {"rain_mm": 60, "wet_days": 1})
    assert "river" not in e
    e2, _ = ward_evidence("akure", ward, {"rain_mm": 60, "wet_days": 1, "river_report": "above"})
    assert e2["river"] == "above"


def test_explanations_and_cleared_drains():
    for r in assess_city("lagos", {"rain_mm": 85, "wet_days": 2, "tide": "high"}):
        assert all(c["points"] > 0 for c in r["causes"])
        assert r["if_cleared"] <= r["risk"] + 1e-9


def test_dry_day_is_low_risk_away_from_the_river():
    rs = {r["id"]: r for r in assess_city("lagos", {"rain_mm": 0, "wet_days": 0, "tide": "normal"})}
    assert all(r["level"] == "Low" for k, r in rs.items() if r["evidence"]["river"] == "normal")


def test_website_engine_matches_python():
    import shutil
    import subprocess
    import tempfile

    if not shutil.which("node"):
        pytest.skip("node not installed")
    for name in ("network.json", "places.json"):
        a = json.load(open(os.path.join(HERE, "..", "kb", name)))
        b = json.load(open(os.path.join(HERE, "..", "web", "data", name)))
        assert a == b, "run python -m floodwatch.export_web"
    rng = random.Random(9)
    cases = []
    for _ in range(60):
        city = rng.choice(["lagos", "akure"])
        cond = {"rain_mm": rng.choice([0, 5, 25, 60, 120]), "wet_days": rng.randint(0, 3),
                "tide": rng.choice(["normal", "high"]), "river_report": rng.choice(["unknown", "normal", "near", "above"]),
                "drains": {w["id"]: rng.randint(0, 100) for w in places()[city]["wards"] if rng.random() < 0.5}}
        cases.append([city, cond])
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cases, f)
    js = json.loads(subprocess.run(["node", os.path.join(HERE, "parity.js"), f.name],
                                   capture_output=True, text=True, check=True).stdout)
    for (city, cond), rows in zip(cases, js):
        py = assess_city(city, cond)
        assert [r["id"] for r in py] == [r[0] for r in rows]
        for p, j in zip(py, rows):
            assert abs(p["risk"] - j[1]) < 2e-4 and abs(p["if_cleared"] - j[2]) < 2e-4
            assert [(c["var"], c["points"]) for c in p["causes"]] == [tuple(x) for x in j[3]]
            assert all(abs(p["hidden"][k] - j[4][k]) < 2e-3 for k in p["hidden"])
