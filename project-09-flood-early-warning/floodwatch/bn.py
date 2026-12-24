import itertools
import json
import os
import random

KB = os.path.join(os.path.dirname(__file__), "..", "kb")


class Network:
    def __init__(self, data):
        self.data = data
        self.order = data["order"]
        self.states = data["states"]
        self.parents = {v: data["parents"].get(v, []) for v in self.order}
        self.table = {}
        for v in self.order:
            if v in data["priors"]:
                self.table[v] = {(): data["priors"][v]}
            else:
                self.table[v] = {tuple(r["given"]): r["p"] for r in data["cpts"][v]}

    def p(self, var, value, assignment):
        key = tuple(assignment[q] for q in self.parents[var])
        return self.table[var][key][self.states[var].index(value)]

    def joint(self, assignment):
        prob = 1.0
        for v in self.order:
            prob *= self.p(v, assignment[v], assignment)
        return prob

    def enumerate_ask(self, query, evidence, soft=None):
        soft = soft or {}
        dist = []
        for value in self.states[query]:
            e = dict(evidence)
            e[query] = value
            dist.append(self._enumerate_all(list(self.order), e, soft))
        total = sum(dist)
        return [x / total for x in dist]

    def _lam(self, soft, var, value):
        return soft[var][self.states[var].index(value)] if var in soft else 1.0

    def _enumerate_all(self, variables, e, soft):
        if not variables:
            return 1.0
        y, rest = variables[0], variables[1:]
        if y in e:
            return self.p(y, e[y], e) * self._lam(soft, y, e[y]) * self._enumerate_all(rest, e, soft)
        total = 0.0
        for value in self.states[y]:
            e2 = dict(e)
            e2[y] = value
            total += self.p(y, value, e2) * self._lam(soft, y, value) * self._enumerate_all(rest, e2, soft)
        return total

    def factor(self, var, evidence):
        scope = [v for v in self.parents[var] + [var] if v not in evidence]
        values = {}
        for combo in itertools.product(*(self.states[v] for v in scope)):
            a = dict(evidence)
            a.update(zip(scope, combo))
            values[combo] = self.p(var, a[var], a)
        return scope, values

    def elimination_ask(self, query, evidence, soft=None):
        factors = [self.factor(v, evidence) for v in self.order]
        for var, lam in (soft or {}).items():
            if var not in evidence:
                factors.append(([var], {(s,): l for s, l in zip(self.states[var], lam)}))
        for var in reversed(self.order):
            if var == query or var in evidence:
                continue
            related = [f for f in factors if var in f[0]]
            factors = [f for f in factors if var not in f[0]]
            factors.append(self._sum_out(var, self._product(related)))
        scope, values = self._product(factors)
        dist = [sum(val for combo, val in values.items() if combo[scope.index(query)] == value)
                for value in self.states[query]]
        total = sum(dist)
        return [x / total for x in dist]

    def _product(self, factors):
        scope = []
        for s, _ in factors:
            for v in s:
                if v not in scope:
                    scope.append(v)
        values = {}
        for combo in itertools.product(*(self.states[v] for v in scope)):
            a = dict(zip(scope, combo))
            val = 1.0
            for s, table in factors:
                val *= table[tuple(a[v] for v in s)]
            values[combo] = val
        return scope, values

    def _sum_out(self, var, f):
        scope, values = f
        i = scope.index(var)
        new_scope = scope[:i] + scope[i + 1:]
        out = {}
        for combo, val in values.items():
            key = combo[:i] + combo[i + 1:]
            out[key] = out.get(key, 0.0) + val
        return new_scope, out

    def likelihood_weighting(self, query, evidence, n=20000, seed=0, soft=None):
        soft = soft or {}
        rng = random.Random(seed)
        w = [0.0] * len(self.states[query])
        for _ in range(n):
            a, weight = {}, 1.0
            for v in self.order:
                if v in evidence:
                    a[v] = evidence[v]
                    weight *= self.p(v, evidence[v], a)
                else:
                    r, acc = rng.random(), 0.0
                    for value in self.states[v]:
                        acc += self.p(v, value, a)
                        if r <= acc:
                            break
                    a[v] = value
                    weight *= self._lam(soft, v, value)
            w[self.states[query].index(a[query])] += weight
        total = sum(w)
        return [x / total for x in w]


def load_network(path=os.path.join(KB, "network.json")):
    with open(path) as f:
        return Network(json.load(f))
