from .kb import load_kb
from .logic import backward_chain, forward_chain, leaves, missing_for, rules_used
from .planner import plan

_KB = None


def _kb():
    global _KB
    if _KB is None:
        _KB = load_kb()
    return _KB


def _passes(value, op, limit):
    if op == ">=":
        return value >= limit
    if op == "<":
        return value < limit
    if op == "between":
        return limit[0] <= value <= limit[1]
    raise ValueError(op)


def facts_from(patient, kb):
    facts = {s for s in patient.get("symptoms", []) if s in {i["id"] for i in kb.data["inputs"]}}
    for t in kb.data["thresholds"]:
        value = patient.get(t["number"])
        if value is not None and _passes(float(value), t["op"], t["value"]):
            facts.add(t["fact"])
    for choice in kb.data["choices"]:
        picked = patient.get(choice["id"], choice["options"][0]["value"])
        for opt in choice["options"]:
            if opt["value"] == picked and opt["fact"]:
                facts.add(opt["fact"])
    return facts


def likelihood(kb, known):
    out = {}
    for disease, ladder in kb.data["likelihood"].items():
        out[disease] = max([lvl for atom, lvl in ladder if atom in known] or [0])
    return out


def choose(kb, known):
    fired = [d for d in kb.data["decisions"] if d["id"] in known]
    if not fired:
        return [kb.decisions["none"]]
    order = kb.data["level_order"]
    top = min(order.index(d["level"]) for d in fired)
    if order[top] == "refer":
        return [d for d in fired if d["level"] == "refer"]
    return sorted(fired, key=lambda d: order.index(d["level"]))


def assess(patient, kb=None):
    kb = kb or _kb()
    facts = facts_from(patient, kb)
    known, derived_by, trace = forward_chain(kb.clauses, facts)
    chosen = choose(kb, known)
    primary = chosen[0]
    proof = backward_chain(kb.clauses, facts, primary["id"]) if primary["id"] != "none" else None
    goals = list(dict.fromkeys(g for d in chosen for g in d["goals"]))
    init = {"at_clinic"} | ({"rdt_done"} if facts & {"rdt_positive", "rdt_negative"} else set())
    steps = plan(kb.data["actions"], init, goals) or []
    gaps = {}
    for disease, top_atom in (("lassa_fever", "suspected_lassa"), ("malaria", "malaria_confirmed"), ("typhoid", "suspected_typhoid")):
        if top_atom not in known:
            gaps[disease] = missing_for(kb.clauses, known, top_atom)
    return {
        "facts": sorted(facts),
        "known": sorted(known),
        "trace": [(c.rule, list(c.premises), c.conclusion) for c in trace],
        "decision": primary["id"],
        "level": primary["level"],
        "also": [d["id"] for d in chosen[1:]],
        "likelihood": likelihood(kb, known),
        "proof": proof,
        "why": leaves(proof) if proof else [],
        "rules_used": rules_used(proof) if proof else [],
        "plan": [a["name"] for a in steps],
        "plan_text": [a["text"] for a in steps],
        "why_not": gaps,
    }
