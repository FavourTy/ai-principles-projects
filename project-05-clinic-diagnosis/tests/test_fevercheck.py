import json
import os
import random
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))

from fevercheck.assess import assess, facts_from
from fevercheck.kb import load_kb
from fevercheck.logic import backward_chain, forward_chain, missing_for
from fevercheck.planner import domain_pddl, plan, problem_pddl, valid

KB = load_kb()
CASES = json.load(open(os.path.join(HERE, "..", "experiments", "cases.json")))
INPUT_ATOMS = sorted({p for c in KB.clauses for p in c.premises} - {c.conclusion for c in KB.clauses})


def test_every_rule_becomes_horn_clauses():
    ids = {c.rule for c in KB.clauses}
    assert ids == {r["id"] for r in KB.data["rules"]}
    assert all(c.premises for c in KB.clauses)


def test_graph_premise_expands_to_lassa_signs():
    r3 = [c for c in KB.clauses if c.rule == "R3"]
    assert {c.premises[0] for c in r3} == set(KB.objects("lassa_fever", "has_sign"))


def test_is_a_chain():
    assert KB.ancestors("lassa_fever") == ["viral_haemorrhagic_fever", "infectious_disease"]


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_cases(case):
    assert assess(case["patient"], KB)["decision"] == case["expect"]


def test_forward_and_backward_chaining_agree():
    rng = random.Random(7)
    goals = sorted({c.conclusion for c in KB.clauses})
    for _ in range(300):
        facts = set(rng.sample(INPUT_ATOMS, rng.randint(0, 10)))
        known, _, _ = forward_chain(KB.clauses, facts)
        for g in goals:
            assert (g in known) == (backward_chain(KB.clauses, facts, g) is not None)


def test_more_facts_never_remove_conclusions():
    rng = random.Random(11)
    for _ in range(200):
        small = set(rng.sample(INPUT_ATOMS, 4))
        big = small | set(rng.sample(INPUT_ATOMS, 4))
        a, _, _ = forward_chain(KB.clauses, small)
        b, _, _ = forward_chain(KB.clauses, big)
        assert a <= b


def test_proof_leaves_are_patient_facts():
    for case in CASES:
        r = assess(case["patient"], KB)
        assert set(r["why"]) <= set(r["facts"])


@pytest.mark.parametrize("temp,days,expect", [
    (37.4, 0, False), (37.5, 0, True), (36.5, 1, True)])
def test_fever_threshold(temp, days, expect):
    known, _, _ = forward_chain(KB.clauses, facts_from({"temp": temp, "days": days}, KB))
    assert ("fever" in known) == expect


@pytest.mark.parametrize("days,inside", [(2, False), (3, True), (21, True), (22, False)])
def test_lassa_window_edges(days, inside):
    facts = facts_from({"temp": 38.0, "days": days}, KB)
    assert ("fever_3_to_21_days" in facts) == inside


def test_why_not_names_missing_exposure():
    r = assess({"days": 4, "temp": 38.6, "rdt": "negative", "symptoms": ["sore_throat"]}, KB)
    rule, gap = r["why_not"]["lassa_fever"]
    assert rule == "R5" and len(gap) == 1


def test_lassa_plan_order():
    r = assess(CASES[2]["patient"], KB)
    p = r["plan"]
    assert p.index("wear_ppe") < p.index("isolate_patient") < p.index("notify_dsno") < p.index("refer_to_lassa_centre")


def test_prereferral_dose_comes_before_transfer():
    r = assess({"days": 2, "temp": 39.4, "rdt": "positive", "symptoms": ["fits"]}, KB)
    assert r["plan"].index("give_prereferral_dose") < r["plan"].index("refer_to_hospital")


def test_every_plan_is_valid():
    acts = {a["name"]: a for a in KB.data["actions"]}
    for case in CASES:
        r = assess(case["patient"], KB)
        goals = [g for d in [r["decision"]] + r["also"] for g in KB.decisions[d]["goals"]]
        init = {"at_clinic"} | ({"rdt_done"} if r["facts"] and {"rdt_positive", "rdt_negative"} & set(r["facts"]) else set())
        assert valid([acts[n] for n in r["plan"]], init, goals)


def test_planner_gives_none_when_goal_cannot_be_reached():
    assert plan(KB.data["actions"], set(), ["referred"]) is None


def test_pddl_has_every_action():
    text = domain_pddl(KB.data["actions"])
    for a in KB.data["actions"]:
        assert f"(:action {a['name']}" in text
    assert "(:goal (and (referred)))" in problem_pddl({"at_clinic"}, ["referred"])


def test_missing_for_returns_none_for_unknown_goal():
    assert missing_for(KB.clauses, set(), "not_a_goal") is None


def test_website_engine_matches_python():
    import shutil
    import subprocess
    import tempfile

    if not shutil.which("node"):
        pytest.skip("node not installed")
    web_kb = json.load(open(os.path.join(HERE, "..", "web", "data", "knowledge.json")))
    assert web_kb == KB.data, "run python -m fevercheck.export_web"
    rng = random.Random(3)
    ids = [i["id"] for i in KB.data["inputs"]]
    patients = [c["patient"] for c in CASES]
    for _ in range(200):
        patients.append({
            "age": rng.choice([2, 10, 30, 70]), "days": rng.randint(0, 25),
            "temp": round(rng.uniform(36.5, 40.0), 1),
            "rdt": rng.choice(["not_done", "positive", "negative"]),
            "antimalarial": rng.choice(["not_given", "no", "yes"]),
            "symptoms": rng.sample(ids, rng.randint(0, 6)),
        })
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(patients, f)
    js = json.loads(subprocess.run(["node", os.path.join(HERE, "parity.js"), f.name],
                                   capture_output=True, text=True, check=True).stdout)
    for p, j in zip(patients, js):
        r = assess(p, KB)
        assert (r["decision"], r["also"], r["known"], r["plan"], r["likelihood"], r["why"]) == \
               (j["decision"], j["also"], j["known"], j["plan"], j["likelihood"], j["why"])
