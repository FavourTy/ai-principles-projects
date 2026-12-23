import itertools
import json
import os
from dataclasses import dataclass, field

KB_PATH = os.path.join(os.path.dirname(__file__), "..", "kb", "knowledge.json")


@dataclass(frozen=True)
class Clause:
    rule: str
    premises: tuple
    conclusion: str


@dataclass
class KnowledgeBase:
    data: dict
    clauses: list = field(default_factory=list)

    @property
    def rules(self):
        return {r["id"]: r for r in self.data["rules"]}

    @property
    def decisions(self):
        return {d["id"]: d for d in self.data["decisions"]}

    def objects(self, subject, predicate):
        return [o for s, p, o in self.data["graph"] if s == subject and p == predicate]

    def subjects(self, predicate, obj):
        return [s for s, p, o in self.data["graph"] if p == predicate and o == obj]

    def ancestors(self, node):
        out, todo = [], [node]
        while todo:
            for parent in self.objects(todo.pop(), "is_a"):
                if parent not in out:
                    out.append(parent)
                    todo.append(parent)
        return out

    def label(self, atom):
        labels = self.data["labels"]
        if atom in labels:
            return labels[atom]
        for item in self.data["inputs"]:
            if item["id"] == atom:
                return item["label"]
        return atom.replace("_", " ").capitalize()


def _options(kb, term):
    if isinstance(term, str):
        return [term]
    if "any" in term:
        return list(term["any"])
    if "any_graph" in term:
        subject, predicate = term["any_graph"]
        return kb.objects(subject, predicate)
    raise ValueError(f"unknown premise {term}")


def to_horn(kb):
    clauses = []
    for rule in kb.data["rules"]:
        choices = [_options(kb, t) for t in rule["if"]]
        for combo in itertools.product(*choices):
            premises = tuple(dict.fromkeys(combo))
            clauses.append(Clause(rule["id"], premises, rule["then"]))
    return clauses


def load_kb(path=KB_PATH):
    with open(path, encoding="utf-8") as f:
        kb = KnowledgeBase(json.load(f))
    kb.clauses = to_horn(kb)
    return kb
