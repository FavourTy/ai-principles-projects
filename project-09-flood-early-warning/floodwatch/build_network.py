import itertools
import json
import os

OUT = os.path.join(os.path.dirname(__file__), "..", "kb", "network.json")

STATES = {
    "rain": ["none", "moderate", "heavy", "extreme"],
    "soil": ["dry", "damp", "wet"],
    "low": ["no", "yes"],
    "drains": ["clear", "partly", "blocked"],
    "tide": ["normal", "high"],
    "river": ["normal", "near", "above"],
    "runoff": ["low", "high"],
    "overwhelmed": ["no", "yes"],
    "overflow": ["no", "yes"],
    "flood": ["no", "yes"],
}

PRIORS = {
    "rain": [0.55, 0.30, 0.11, 0.04],
    "soil": [0.40, 0.35, 0.25],
    "low": [0.60, 0.40],
    "drains": [0.30, 0.45, 0.25],
    "tide": [0.70, 0.30],
    "river": [0.75, 0.18, 0.07],
}

PARENTS = {
    "runoff": ["rain", "soil", "low"],
    "overwhelmed": ["runoff", "drains", "tide"],
    "overflow": ["river", "low"],
    "flood": ["overwhelmed", "overflow"],
}

RAIN = {"none": 0.02, "moderate": 0.25, "heavy": 0.60, "extreme": 0.85}
RAIN_SCALE = {"none": 0.1, "moderate": 0.6, "heavy": 1.0, "extreme": 1.0}
SOIL = {"dry": 0.0, "damp": 0.10, "wet": 0.30}
LOW_RUNOFF = {"no": 0.0, "yes": 0.15}
DRAINS = {"clear": 0.0, "partly": 0.25, "blocked": 0.50}
TIDE = {"normal": 0.0, "high": 0.35}
OVERFLOW = {("normal", "no"): 0.01, ("normal", "yes"): 0.03, ("near", "no"): 0.10,
            ("near", "yes"): 0.30, ("above", "no"): 0.45, ("above", "yes"): 0.80}


def noisy_or(*ps, leak=0.0):
    q = 1 - leak
    for p in ps:
        q *= 1 - p
    return 1 - q


def p_yes(node, a):
    if node == "runoff":
        k = RAIN_SCALE[a["rain"]]
        return noisy_or(RAIN[a["rain"]], k * SOIL[a["soil"]], k * LOW_RUNOFF[a["low"]])
    if node == "overwhelmed":
        high = a["runoff"] == "high"
        drains = DRAINS[a["drains"]] * (1.0 if high else 0.15)
        return noisy_or(0.65 if high else 0.0, drains, TIDE[a["tide"]], leak=0.02)
    if node == "overflow":
        return OVERFLOW[(a["river"], a["low"])]
    if node == "flood":
        return noisy_or(0.80 if a["overwhelmed"] == "yes" else 0.0,
                        0.85 if a["overflow"] == "yes" else 0.0, leak=0.01)
    raise KeyError(node)


def build():
    cpts = {}
    for node, parents in PARENTS.items():
        rows = []
        for combo in itertools.product(*(STATES[p] for p in parents)):
            p = round(p_yes(node, dict(zip(parents, combo))), 4)
            rows.append({"given": list(combo), "p": [round(1 - p, 4), p]})
        cpts[node] = rows
    return {
        "order": ["rain", "soil", "low", "drains", "tide", "river", "runoff", "overwhelmed", "overflow", "flood"],
        "states": STATES,
        "parents": PARENTS,
        "priors": PRIORS,
        "cpts": cpts,
        "safest": {"rain": "none", "soil": "dry", "drains": "clear", "tide": "normal", "river": "normal"},
        "labels": {"rain": "Rainfall", "soil": "Soil before today", "low": "Low-lying ward", "drains": "Blocked drains",
                   "tide": "Tide", "river": "River level", "runoff": "Surface runoff", "overwhelmed": "Drains overwhelmed",
                   "overflow": "River overflow", "flood": "Flood in the ward"},
    }


if __name__ == "__main__":
    with open(OUT, "w") as f:
        json.dump(build(), f, indent=1)
    print("wrote kb/network.json")
