import csv
import json
import os
import random
import statistics
import sys
import time
from collections import Counter

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))

from fevercheck.assess import assess, facts_from
from fevercheck.kb import load_kb, to_horn
from fevercheck.logic import backward_chain, forward_chain


def random_patient(rng, ids):
    return {
        "age": rng.choice([1, 3, 8, 15, 25, 40, 65]),
        "days": rng.randint(0, 21),
        "temp": round(rng.uniform(36.5, 40.0), 1),
        "rdt": rng.choice(["not_done", "positive", "negative"]),
        "antimalarial": rng.choice(["not_given", "no", "yes"]),
        "symptoms": rng.sample(ids, rng.randint(0, 6)),
    }


def main(n=1000, seed=2026):
    kb = load_kb()
    rng = random.Random(seed)
    ids = [i["id"] for i in kb.data["inputs"]]
    patients = [random_patient(rng, ids) for _ in range(n)]

    outcomes, levels, fired, derived, plans, times = Counter(), Counter(), [], [], [], []
    agree = 0
    goals = sorted({c.conclusion for c in kb.clauses})
    for p in patients:
        t0 = time.perf_counter()
        r = assess(p, kb)
        times.append((time.perf_counter() - t0) * 1000)
        outcomes[r["decision"]] += 1
        levels[r["level"]] += 1
        fired.append(len(r["trace"]))
        derived.append(len(r["known"]) - len(r["facts"]))
        plans.append(len(r["plan"]))
        facts = facts_from(p, kb)
        known, _, _ = forward_chain(kb.clauses, facts)
        agree += all((g in known) == (backward_chain(kb.clauses, facts, g) is not None) for g in goals)

    fevers = [p for p in patients if "fever" in forward_chain(kb.clauses, facts_from(p, kb))[0]]
    untested = sum(1 for p in fevers if p["rdt"] == "not_done")

    no_exposure = json.loads(json.dumps(kb.data))
    for r in no_exposure["rules"]:
        if r["id"] == "R5":
            r["if"] = ["lassa_definition_met"]
    clauses_b = to_horn(type(kb)(no_exposure))
    lassa_a = lassa_b = 0
    for p in fevers:
        f = facts_from(p, kb)
        lassa_a += "suspected_lassa" in forward_chain(kb.clauses, f)[0]
        lassa_b += "suspected_lassa" in forward_chain(clauses_b, f)[0]

    summary = {
        "patients": n,
        "with_fever": len(fevers),
        "outcomes": dict(outcomes),
        "levels": dict(levels),
        "rules_fired_mean": round(statistics.mean(fired), 2),
        "rules_fired_max": max(fired),
        "new_facts_mean": round(statistics.mean(derived), 2),
        "plan_steps_mean": round(statistics.mean(plans), 2),
        "plan_steps_max": max(plans),
        "ms_mean": round(statistics.mean(times), 3),
        "ms_max": round(max(times), 3),
        "fc_bc_agree": agree,
        "horn_clauses": len(kb.clauses),
        "rules": len(kb.data["rules"]),
        "graph_triples": len(kb.data["graph"]),
        "fevers_untested": untested,
        "lassa_flagged_with_exposure": lassa_a,
        "lassa_flagged_definition_only": lassa_b,
    }
    with open(os.path.join(HERE, "synthetic_summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
