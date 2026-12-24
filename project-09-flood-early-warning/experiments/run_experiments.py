import csv
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from floodwatch.bn import load_network
from floodwatch.kalman import kalman_1d
from floodwatch.model import assess_city, drains_likelihood, places, rain_state, risk

OUT = os.path.join(os.path.dirname(__file__), "results")
os.makedirs(OUT, exist_ok=True)
INK, BLUE, GREY = "#272833", "#0b5fff", "#6b6c7e"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GREY, "axes.labelcolor": INK, "xtick.color": GREY, "ytick.color": GREY})

SCENARIOS = [
    {"name": "Oyan Dam release, Oct 2024", "city": "lagos",
     "cond": {"rain_mm": 20, "wet_days": 3, "tide": "normal", "gauges": {"isheri": "above", "kara": "above", "majidun": "above", "falomo": "normal"}},
     "hit": ["isheri", "kara", "majidun", "agboyi"]},
    {"name": "10-hour downpour, Jul 2025", "city": "lagos",
     "cond": {"rain_mm": 120, "wet_days": 2, "tide": "high", "gauges": {"isheri": "near", "kara": "near", "majidun": "near", "falomo": "normal"}},
     "hit": ["lekki", "vi", "ikoyi", "ajah", "surulere", "mushin", "ikeja"]},
    {"name": "Lagos floods, 1 Jul 2026", "city": "lagos",
     "cond": {"rain_mm": 110, "wet_days": 2, "tide": "high", "gauges": {"isheri": "near", "kara": "near", "majidun": "near", "falomo": "normal"}},
     "hit": ["lekki", "vi", "ikoyi", "ikeja", "majidun", "ajah"]},
    {"name": "Akure downpour, Jun 2023", "city": "akure",
     "cond": {"rain_mm": 130, "wet_days": 3, "river_report": "above"},
     "hit": ["ala", "ayedun", "araromi"]},
    {"name": "Dry day, Lagos", "city": "lagos",
     "cond": {"rain_mm": 0, "wet_days": 0, "tide": "normal", "gauges": {"isheri": "normal", "kara": "normal", "majidun": "normal", "falomo": "normal"}},
     "hit": []},
]


def write(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def scenarios():
    rows, summary = [], []
    for sc in SCENARIOS:
        res = assess_city(sc["city"], sc["cond"])
        hit = [r["risk"] for r in res if r["id"] in sc["hit"]]
        miss = [r["risk"] for r in res if r["id"] not in sc["hit"]]
        for r in res:
            rows.append([sc["name"], r["name"], r["type"], "yes" if r["id"] in sc["hit"] else "no",
                         round(r["risk"] * 100, 1), r["level"]])
        pairs = [(a, b) for a in hit for b in miss]
        order = sum(1.0 if a > b else 0.5 if a == b else 0 for a, b in pairs) / len(pairs) if pairs else None
        top = sorted(res, key=lambda r: -r["risk"])[:len(sc["hit"])]
        caught = sum(1 for r in top if r["id"] in sc["hit"])
        summary.append([sc["name"], len(sc["hit"]), len(miss),
                        round(sum(hit) / len(hit) * 100, 1) if hit else "",
                        round(sum(miss) / len(miss) * 100, 1),
                        round(order, 2) if order is not None else "",
                        f"{caught}/{len(sc['hit'])}" if sc["hit"] else "",
                        sum(1 for r in res if r["level"] in ("High", "Severe"))])
    write("scenario_wards.csv", ["scenario", "ward", "type", "reported_flooded", "risk_pct", "level"], rows)
    write("scenario_summary.csv", ["scenario", "n_reported", "n_others", "mean_risk_reported", "mean_risk_others",
                                   "pair_order", "top_k_caught", "wards_high_or_severe"], summary)

    fig, axes = plt.subplots(1, 4, figsize=(13, 4.2))
    for ax, sc in zip(axes, SCENARIOS[:4]):
        res = assess_city(sc["city"], sc["cond"])
        names = [r["name"].replace(" (Majidun)", "").replace("Victoria Island", "VI") for r in res]
        cols = [BLUE if r["id"] in sc["hit"] else "#c9cbd4" for r in res]
        ax.barh(names[::-1], [r["risk"] * 100 for r in res][::-1], color=cols[::-1])
        ax.axvline(50, color="#a50e0e", ls="--", lw=1)
        ax.set_title(sc["name"], fontsize=10, color=INK)
        ax.set_xlim(0, 100)
        ax.set_xlabel("Flood risk (%)")
        ax.tick_params(axis="y", labelsize=8)
    fig.suptitle("Blue: wards reported flooded in news and agency reports. Grey: others.", fontsize=10, color=GREY)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_scenarios.png"), dpi=200)
    plt.close(fig)
    return summary


def rain_curve():
    rows = []
    fig, ax = plt.subplots(figsize=(6.4, 4))
    for pct, col in [(0, "#287d3c"), (30, "#8a5a00"), (60, "#b03600"), (90, "#a50e0e")]:
        xs, ys = list(range(0, 151, 5)), []
        for mm in xs:
            e = {"rain": rain_state(mm), "soil": "wet", "low": "yes", "tide": "normal", "river": "normal"}
            p = risk(e, {"drains": drains_likelihood(pct)})
            ys.append(p * 100)
            rows.append([mm, pct, round(p * 100, 2)])
        ax.step(xs, ys, where="post", color=col, lw=2, label=f"{pct}% drains blocked")
    ax.set_xlabel("Rainfall in 24 hours (mm)")
    ax.set_ylabel("Flood risk (%)")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, fontsize=9)
    ax.set_title("Low-lying flash ward, wet soil, normal tide and river", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_rain_drains.png"), dpi=200)
    plt.close(fig)
    write("rain_vs_drains.csv", ["rain_mm", "drains_blocked_pct", "risk_pct"], rows)


def inference():
    n = load_network()
    cases = [({"rain": "heavy", "soil": "wet", "low": "yes", "tide": "high", "river": "above"}, {"drains": drains_likelihood(60)}),
             ({"rain": "moderate", "soil": "damp", "low": "no", "tide": "normal", "river": "normal"}, {"drains": drains_likelihood(30)}),
             ({"rain": "extreme", "low": "yes"}, {}),
             ({"river": "near", "low": "yes"}, {"drains": drains_likelihood(80)})]
    rows = []
    for name, fn in [("enumeration", n.enumerate_ask), ("variable elimination", n.elimination_ask)]:
        t = time.perf_counter()
        for _ in range(20):
            for e, s in cases:
                fn("flood", e, s)
        rows.append([name, "", 0.0, round((time.perf_counter() - t) / (20 * len(cases)) * 1000, 3)])
    errs = {}
    for samples in [100, 500, 1000, 5000, 20000]:
        t = time.perf_counter()
        err = []
        for seed in range(10):
            for e, s in cases:
                exact = n.enumerate_ask("flood", e, s)[1]
                err.append(abs(n.likelihood_weighting("flood", e, n=samples, seed=seed, soft=s)[1] - exact))
        ms = (time.perf_counter() - t) / (10 * len(cases)) * 1000
        errs[samples] = sum(err) / len(err)
        rows.append(["likelihood weighting", samples, round(errs[samples] * 100, 3), round(ms, 2)])
    write("inference.csv", ["method", "samples", "mean_abs_error_points", "ms_per_query"], rows)
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.plot(list(errs), [v * 100 for v in errs.values()], "o-", color=BLUE, lw=2)
    ax.set_xscale("log")
    ax.set_xlabel("Samples (log scale)")
    ax.set_ylabel("Mean error (percentage points)")
    ax.set_title("Likelihood weighting against exact enumeration", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_sampling.png"), dpi=200)
    plt.close(fig)
    return rows


def kalman():
    g = places()["lagos"]["gauges"]["isheri"]
    track = kalman_1d(g["readings"])
    write("kalman_isheri.csv", ["day", "reading_m", "smoothed_m", "gain", "variance"],
          [[i + 1, t["reading"], round(t["level"], 3), round(t["gain"], 3), round(t["var"], 4)] for i, t in enumerate(track)])
    days = list(range(1, len(track) + 1))
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.plot(days, [t["reading"] for t in track], "o", color=GREY, label="Raw reading")
    ax.plot(days, [t["level"] for t in track], "-", color=BLUE, lw=2.2, label="Kalman level")
    ax.axhline(g["threshold"], color="#a50e0e", ls="--", lw=1, label="Flood level (assumed)")
    ax.set_xlabel("Day")
    ax.set_ylabel("Level (m)")
    ax.legend(frameon=False, fontsize=9)
    ax.set_title("Isheri-North GRA gauge", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_kalman.png"), dpi=200)
    plt.close(fig)
    raw_cross = [i + 1 for i, t in enumerate(track) if t["reading"] > g["threshold"]]
    kal_cross = [i + 1 for i, t in enumerate(track) if t["level"] > g["threshold"]]
    return raw_cross, kal_cross


def sensitivity():
    base = {"rain": "heavy", "soil": "damp", "low": "yes", "tide": "normal", "river": "normal"}
    soft = {"drains": drains_likelihood(50)}
    p0 = risk(base, soft)
    rows = [["baseline", "", round(p0 * 100, 1), 0]]
    for var, states in [("rain", ["none", "moderate", "extreme"]), ("soil", ["dry", "wet"]), ("low", ["no"]),
                        ("tide", ["high"]), ("river", ["near", "above"])]:
        for s in states:
            e = dict(base)
            e[var] = s
            p = risk(e, soft)
            rows.append([var, s, round(p * 100, 1), round((p - p0) * 100, 1)])
    for pct in [0, 100]:
        p = risk(base, {"drains": drains_likelihood(pct)})
        rows.append(["drains", f"{pct}% blocked", round(p * 100, 1), round((p - p0) * 100, 1)])
    write("sensitivity.csv", ["variable", "changed_to", "risk_pct", "change_points"], rows)
    return rows


if __name__ == "__main__":
    for row in scenarios():
        print(row)
    rain_curve()
    for row in inference():
        print(row)
    print("Kalman crossings, raw then smoothed:", kalman())
    for row in sensitivity():
        print(row)
