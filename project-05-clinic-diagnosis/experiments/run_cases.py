import csv
import json
import os
import sys

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))

from fevercheck.assess import assess
from fevercheck.kb import load_kb
from fevercheck.planner import domain_pddl


def presumptive(patient):
    if patient.get("temp", 0) >= 37.5 or patient.get("days", 0) >= 1:
        return "treat_malaria"
    return "none"


def main():
    kb = load_kb()
    cases = json.load(open(os.path.join(HERE, "cases.json")))
    rows = []
    for c in cases:
        r = assess(c["patient"], kb)
        rows.append({
            "case": c["id"], "note": c["note"], "expected": c["expect"],
            "fever_check": r["decision"], "presumptive": presumptive(c["patient"]),
            "rules_used": " ".join(r["rules_used"]), "steps": len(r["plan"]),
            "facts_given": len(r["facts"]), "facts_known": len(r["known"]),
        })
    with open(os.path.join(HERE, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    n = len(rows)
    fc = sum(r["fever_check"] == r["expected"] for r in rows)
    pt = sum(r["presumptive"] == r["expected"] for r in rows)
    refer = [r for r in rows if r["expected"].startswith("refer")]
    print(f"cases: {n}")
    print(f"fever check matches expected: {fc}/{n}")
    print(f"treat-every-fever-as-malaria matches: {pt}/{n}")
    print(f"refer cases caught: fever check {sum(r['fever_check'].startswith('refer') for r in refer)}/{len(refer)}, presumptive 0/{len(refer)}")
    with open(os.path.join(HERE, "..", "kb", "domain.pddl"), "w") as f:
        f.write(domain_pddl(kb.data["actions"]))


if __name__ == "__main__":
    main()
