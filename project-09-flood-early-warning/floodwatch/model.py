import json
import os

from .bn import KB, load_network
from .kalman import kalman_1d, river_state

_NET = None
_PLACES = None


def net():
    global _NET
    if _NET is None:
        _NET = load_network()
    return _NET


def places():
    global _PLACES
    if _PLACES is None:
        with open(os.path.join(KB, "places.json")) as f:
            _PLACES = json.load(f)
    return _PLACES


def rain_state(mm):
    if mm < 10:
        return "none"
    if mm < 50:
        return "moderate"
    if mm < 100:
        return "heavy"
    return "extreme"


def soil_state(wet_days):
    return ["dry", "damp", "wet", "wet"][min(int(wet_days), 3)]


def drains_state(pct):
    if pct < 30:
        return "clear"
    if pct <= 70:
        return "partly"
    return "blocked"


def drains_likelihood(pct):
    f = max(0.0, min(1.0, pct / 100))
    return [round((1 - f) ** 2, 4), round(2 * f * (1 - f), 4), round(f ** 2, 4)]


def gauge_status(city, gauge_id):
    g = places()[city]["gauges"][gauge_id]
    track = kalman_1d(g["readings"])
    level = track[-1]["level"]
    return {"id": gauge_id, "name": g["name"], "river": g["river"], "threshold": g["threshold"],
            "raw": g["readings"][-1], "level": level, "state": river_state(level, g["threshold"], g["near_margin"]),
            "track": track}


def ward_evidence(city, ward, cond):
    e = {"low": ward["low"]}
    if cond.get("rain_mm") is not None:
        e["rain"] = rain_state(cond["rain_mm"])
    if cond.get("wet_days") is not None:
        e["soil"] = soil_state(cond["wet_days"])
    drains = cond.get("drains", {}).get(ward["id"], ward["drains"])
    e["tide"] = cond.get("tide", "normal") if ward["coastal"] else "normal"
    if ward.get("gauge"):
        e["river"] = cond.get("gauges", {}).get(ward["gauge"]) or gauge_status(city, ward["gauge"])["state"]
    elif ward.get("river_side"):
        report = cond.get("river_report", "unknown")
        if report != "unknown":
            e["river"] = report
    else:
        e["river"] = "normal"
    soft = {"drains": drains_likelihood(drains)} if drains is not None else {}
    return e, soft


def risk(evidence, soft=None, method="enumeration"):
    n = net()
    fn = n.enumerate_ask if method == "enumeration" else n.elimination_ask
    return fn("flood", evidence, soft)[1]


def level(p):
    if p < 0.25:
        return "Low"
    if p < 0.50:
        return "Moderate"
    if p < 0.75:
        return "High"
    return "Severe"


def explain(evidence, soft):
    n = net()
    base = risk(evidence, soft)
    causes = []
    for var, safe in n.data["safest"].items():
        if var in evidence and evidence[var] != safe:
            e2 = dict(evidence)
            e2[var] = safe
            causes.append({"var": var, "state": evidence[var], "points": round((base - risk(e2, soft)) * 100, 1)})
        elif var in soft:
            s2 = dict(soft)
            del s2[var]
            e2 = dict(evidence)
            e2[var] = safe
            pts = round((base - risk(e2, s2)) * 100, 1)
            if pts > 0:
                causes.append({"var": var, "state": "reported", "points": pts})
    causes.sort(key=lambda c: -c["points"])
    return causes


def assess_ward(city, ward, cond):
    e, soft = ward_evidence(city, ward, cond)
    n = net()
    p = risk(e, soft)
    hidden = {v: round(n.enumerate_ask(v, e, soft)[1], 3) for v in ("runoff", "overwhelmed", "overflow")}
    cleared = dict(e)
    cleared["drains"] = "clear"
    missing = [v for v in ("rain", "soil", "river") if v not in e]
    return {"id": ward["id"], "name": ward["name"], "type": ward["type"], "evidence": e, "soft": soft,
            "risk": round(p, 4), "level": level(p), "hidden": hidden, "causes": explain(e, soft),
            "if_cleared": round(risk(cleared), 4), "unknown": missing}


def assess_city(city, cond):
    out = [assess_ward(city, w, cond) for w in places()[city]["wards"]]
    return sorted(out, key=lambda r: -r["risk"])
