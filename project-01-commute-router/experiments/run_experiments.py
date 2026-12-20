import argparse
import math
import os
import random
import sys
import time

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from router.delays import (SCENARIOS, costs_at_hour, make_costs, route_fuel_litres,  # noqa: E402
                           route_length_km)
from router.graph import grid_graph, load_graph  # noqa: E402
from router.search import astar, uniform_cost_search, weighted_astar  # noqa: E402

OUT_CSV = os.path.join(os.path.dirname(__file__), "results.csv")


def path_cost(path, costs):
    return sum(costs[(u, v)] for u, v in zip(path, path[1:]))


def pick_pairs(graph, n_pairs, min_km, seed):
    rnd = random.Random(seed)
    nodes = list(graph.nodes)
    pairs = []
    while len(pairs) < n_pairs:
        s, t = rnd.sample(nodes, 2)
        if graph.straight_line_m(s, t) >= min_km * 1000:
            pairs.append((s, t))
    return pairs


def timed(fn, *args, **kwargs):
    t0 = time.perf_counter()
    result = fn(*args, **kwargs)
    return result, (time.perf_counter() - t0) * 1000


def run(graph, n_pairs=50, min_km=3.0, epsilon=0.5, seed=0):
    rows = []
    pairs = pick_pairs(graph, n_pairs, min_km, seed)
    free = make_costs(graph, "free_flow")

    for scenario in SCENARIOS:
        for i, (s, t) in enumerate(pairs):
            costs = make_costs(graph, scenario, seed=seed + i)

            ucs, ucs_ms = timed(uniform_cost_search, graph, costs, s, t)
            if ucs.cost == math.inf:
                continue
            best = ucs.cost

            runs = {
                "UCS (Dijkstra)": (ucs, ucs_ms),
                "A*": timed(astar, graph, costs, s, t),
                f"Weighted A* (eps={epsilon})": timed(weighted_astar, graph, costs, s, t,
                                                      epsilon=epsilon),
            }

            # static: plan on free-flow times, then evaluate under the scenario
            static, static_ms = timed(astar, graph, free, s, t)
            static.cost = path_cost(static.path, costs) if static.path else math.inf
            runs["Static A* (no live data)"] = (static, static_ms)

            for name, (r, ms) in runs.items():
                ok = r.cost != math.inf
                rows.append({
                    "scenario": scenario,
                    "pair": i,
                    "algorithm": name,
                    "travel_min": r.cost / 60 if ok else math.inf,
                    "distance_km": route_length_km(graph, r.path) if ok else math.nan,
                    "fuel_litres": route_fuel_litres(graph, r.path, costs) if ok else math.nan,
                    "nodes_expanded": r.nodes_expanded,
                    "runtime_ms": ms,
                    "slower_than_best_pct": 100 * (r.cost - best) / best if ok else math.inf,
                    "route_found": ok,
                })
        print(f"  finished scenario: {scenario}")
    return pd.DataFrame(rows)


def epsilon_sweep(graph, n_pairs=50, min_km=3.0, epsilons=(0, 0.25, 0.5, 1.0, 2.0), seed=0):
    rows = []
    pairs = pick_pairs(graph, n_pairs, min_km, seed)
    for i, (s, t) in enumerate(pairs):
        costs = make_costs(graph, "morning_rush", seed=seed + i)
        best = uniform_cost_search(graph, costs, s, t)
        if best.cost == math.inf:
            continue
        for eps in epsilons:
            r, ms = timed(weighted_astar, graph, costs, s, t, epsilon=eps)
            rows.append({"epsilon": eps, "pair": i, "nodes_expanded": r.nodes_expanded,
                         "runtime_ms": ms,
                         "slower_than_best_pct": 100 * (r.cost - best.cost) / best.cost})
    return pd.DataFrame(rows)


def daily_commute(graph, origin="Ikorodu Garage", destination="Maryland", hours=range(5, 23)):
    s, t = graph.stop_node(origin), graph.stop_node(destination)
    usual = astar(graph, costs_at_hour(graph, 3), s, t).path  # route a driver would take at night
    rows = []
    for h in hours:
        costs = costs_at_hour(graph, h)
        live = astar(graph, costs, s, t)
        ucs = uniform_cost_search(graph, costs, s, t)
        brt = astar(graph, costs_at_hour(graph, h, mode="brt"), s, t)
        rows.append({
            "hour": h,
            "live_route_min": live.cost / 60,
            "usual_route_min": path_cost(usual, costs) / 60,
            "live_route_km": route_length_km(graph, live.path),
            "astar_expanded": live.nodes_expanded,
            "ucs_expanded": ucs.nodes_expanded,
            "brt_route_min": brt.cost / 60,
        })
    return pd.DataFrame(rows)


def summary(df):
    found = df[df["route_found"]]
    table = found.groupby(["scenario", "algorithm"]).agg(
        travel_min=("travel_min", "mean"),
        fuel_litres=("fuel_litres", "mean"),
        nodes_expanded=("nodes_expanded", "mean"),
        runtime_ms=("runtime_ms", "mean"),
        slower_than_best_pct=("slower_than_best_pct", "mean"),
    ).round(2)
    blocked = df.groupby(["scenario", "algorithm"])["route_found"].apply(lambda x: (~x).sum())
    table["routes_blocked"] = blocked
    return table


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid", action="store_true", help="use a synthetic grid instead of the OSM map")
    ap.add_argument("--pairs", type=int, default=50)
    ap.add_argument("--epsilon", type=float, default=0.5)
    args = ap.parse_args()

    if args.grid:
        graph, min_km = grid_graph(40, 40, seed=0), 2.0
    else:
        graph, min_km = load_graph(), 5.0
    print(f"Graph has {len(graph)} nodes. Running experiments...")

    df = run(graph, n_pairs=args.pairs, min_km=min_km, epsilon=args.epsilon)
    df.to_csv(OUT_CSV, index=False)
    table = summary(df)
    table.to_csv(OUT_CSV.replace("results.csv", "summary.csv"))
    print(table.to_string())
    print(f"\nSaved {OUT_CSV}")

    commute = daily_commute(graph)
    commute.to_csv(OUT_CSV.replace("results.csv", "daily_commute.csv"), index=False)
    print("\nIkorodu Garage -> Maryland by departure hour:")
    print(commute.round(1).to_string(index=False))

    sweep = epsilon_sweep(graph, n_pairs=args.pairs, min_km=min_km)
    sweep.to_csv(OUT_CSV.replace("results.csv", "epsilon_sweep.csv"), index=False)
    print(sweep.groupby("epsilon")[["nodes_expanded", "slower_than_best_pct"]].mean().round(2))
