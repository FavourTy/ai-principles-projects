import argparse
import json

from .assess import assess
from .kb import load_kb
from .planner import domain_pddl


def main():
    ap = argparse.ArgumentParser(description="Fever Check from the command line")
    ap.add_argument("--age", type=float)
    ap.add_argument("--days", type=float, required=True)
    ap.add_argument("--temp", type=float, required=True)
    ap.add_argument("--rdt", choices=["not_done", "positive", "negative"], default="not_done")
    ap.add_argument("--antimalarial", choices=["not_given", "no", "yes"], default="not_given")
    ap.add_argument("symptoms", nargs="*")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--pddl", action="store_true", help="print the planning domain and stop")
    a = ap.parse_args()
    kb = load_kb()
    if a.pddl:
        print(domain_pddl(kb.data["actions"]))
        return
    r = assess({"age": a.age, "days": a.days, "temp": a.temp, "rdt": a.rdt,
                "antimalarial": a.antimalarial, "symptoms": a.symptoms}, kb)
    if a.json:
        print(json.dumps(r, indent=2))
        return
    d = kb.decisions[r["decision"]]
    print(f"{d['status'].upper()}: {d['title']}")
    print("Because:", ", ".join(kb.label(f) for f in r["why"]) or "-")
    print("Rules:", ", ".join(r["rules_used"]) or "-")
    for i, t in enumerate(r["plan_text"], 1):
        print(f"  {i}. {t}")


if __name__ == "__main__":
    main()
