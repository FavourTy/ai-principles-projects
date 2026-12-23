from collections import deque


def applicable(action, state):
    return set(action["pre"]) <= state


def apply(action, state):
    return frozenset((state - set(action["del"])) | set(action["add"]))


def plan(actions, init, goals, max_depth=10):
    start = frozenset(init)
    goals = set(goals)
    if goals <= start:
        return []
    frontier = deque([(start, [])])
    seen = {start}
    while frontier:
        state, steps = frontier.popleft()
        if len(steps) >= max_depth:
            continue
        for a in actions:
            if not applicable(a, state):
                continue
            nxt = apply(a, state)
            if nxt in seen:
                continue
            path = steps + [a]
            if goals <= nxt:
                return path
            seen.add(nxt)
            frontier.append((nxt, path))
    return None


def valid(actions_in_order, init, goals):
    state = frozenset(init)
    for a in actions_in_order:
        if not applicable(a, state):
            return False
        state = apply(a, state)
    return set(goals) <= state


def _atoms(xs):
    return " ".join(f"({x})" for x in xs)


def domain_pddl(actions, name="fevercheck"):
    preds = sorted({p for a in actions for p in a["pre"] + a["add"] + a["del"]})
    lines = [f"(define (domain {name})", "  (:requirements :strips)",
             "  (:predicates " + " ".join(f"({p})" for p in preds) + ")"]
    for a in actions:
        eff = _atoms(a["add"]) + "".join(f" (not ({d}))" for d in a["del"])
        lines += [f"  (:action {a['name']}",
                  f"    :precondition (and {_atoms(a['pre'])})",
                  f"    :effect (and {eff}))"]
    lines.append(")")
    return "\n".join(lines) + "\n"


def problem_pddl(init, goals, name="patient", domain="fevercheck"):
    return (f"(define (problem {name}) (:domain {domain})\n"
            f"  (:init {_atoms(sorted(init))})\n"
            f"  (:goal (and {_atoms(goals)})))\n")
