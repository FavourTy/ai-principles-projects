from collections import deque


def forward_chain(clauses, facts):
    count = {i: len(c.premises) for i, c in enumerate(clauses)}
    uses = {}
    for i, c in enumerate(clauses):
        for p in c.premises:
            uses.setdefault(p, []).append(i)
    inferred = set()
    derived_by = {}
    trace = []
    agenda = deque(sorted(facts))
    while agenda:
        p = agenda.popleft()
        if p in inferred:
            continue
        inferred.add(p)
        for i in uses.get(p, []):
            count[i] -= 1
            if count[i] == 0:
                c = clauses[i]
                if c.conclusion not in inferred and c.conclusion not in derived_by:
                    derived_by[c.conclusion] = c
                    trace.append(c)
                agenda.append(c.conclusion)
    return inferred, derived_by, trace


def backward_chain(clauses, facts, goal, seen=None):
    seen = set() if seen is None else seen
    if goal in facts:
        return {"fact": goal, "given": True}
    if goal in seen:
        return None
    seen = seen | {goal}
    for c in clauses:
        if c.conclusion != goal:
            continue
        parts = []
        for p in c.premises:
            proof = backward_chain(clauses, facts, p, seen)
            if proof is None:
                break
            parts.append(proof)
        else:
            return {"fact": goal, "rule": c.rule, "because": parts}
    return None


def leaves(proof):
    if proof.get("given"):
        return [proof["fact"]]
    out = []
    for part in proof["because"]:
        for leaf in leaves(part):
            if leaf not in out:
                out.append(leaf)
    return out


def rules_used(proof):
    if proof.get("given"):
        return []
    out = [proof["rule"]]
    for part in proof["because"]:
        for r in rules_used(part):
            if r not in out:
                out.append(r)
    return out


def missing_for(clauses, known, goal):
    best = None
    for c in clauses:
        if c.conclusion != goal:
            continue
        gap = [p for p in c.premises if p not in known]
        if best is None or len(gap) < len(best[1]):
            best = (c.rule, gap)
    return best
