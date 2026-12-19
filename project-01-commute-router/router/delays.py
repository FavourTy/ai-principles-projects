import math
import random

from router.graph import STOPS

SCENARIOS = ["free_flow", "morning_rush", "evening_rush", "roadblock", "flood"]

MAIN_ROADS = {"motorway", "trunk", "primary", "secondary",
              "motorway_link", "trunk_link", "primary_link", "secondary_link"}

# junctions that jam up at peak hours; edges within HOTSPOT_RADIUS_M get an extra slowdown
HOTSPOTS = ["Mile 12", "Ketu", "Ojota", "Ikorodu Garage"]
HOTSPOT_RADIUS_M = 700

# slowdown ranges at the worst peak (level 1), scaled down by HOURLY_LEVEL.
# Tuned so Ikorodu Garage -> Maryland on the usual route takes about 1 h 30 min
# at 07:00, about 1 h at midday and about 25 min with empty roads.
MAIN_FACTOR = (1.7, 2.8)
MINOR_FACTOR = (0.8, 1.5)
HOTSPOT_FACTOR = (1.4, 2.8)

# relative congestion by hour of day (0 = empty roads, 1 = worst peak)
HOURLY_LEVEL = {
    0: 0.0, 1: 0.0, 2: 0.0, 3: 0.0, 4: 0.05, 5: 0.35, 6: 0.8, 7: 1.0, 8: 0.95,
    9: 0.75, 10: 0.55, 11: 0.55, 12: 0.6, 13: 0.6, 14: 0.6, 15: 0.7, 16: 0.85,
    17: 1.0, 18: 1.0, 19: 0.85, 20: 0.6, 21: 0.35, 22: 0.2, 23: 0.1,
}

RUSH_HOUR = {"morning_rush": 7, "evening_rush": 18}

# rough figures for a petrol Toyota Hiace
FUEL_L_PER_KM = 0.12
IDLE_L_PER_HOUR = 1.0


def hotspot_edges(graph):
    cached = getattr(graph, "_hotspot_edges", None)
    if cached is not None:
        return cached
    from router.graph import haversine_m
    centres = [STOPS[name] for name in HOTSPOTS]
    found = set()
    for u, v, _ in graph.edges():
        lat, lon = graph.nodes[u]
        if any(haversine_m(lat, lon, c[0], c[1]) <= HOTSPOT_RADIUS_M for c in centres):
            found.add((u, v))
    graph._hotspot_edges = found
    return found


def make_costs(graph, scenario="free_flow", seed=0, n_incidents=5, flood_radius_m=400):
    """Edge costs in seconds for a scenario. Flooded edges are math.inf."""
    if scenario not in SCENARIOS:
        raise ValueError(f"scenario must be one of {SCENARIOS}")

    if scenario in RUSH_HOUR:
        return costs_at_hour(graph, RUSH_HOUR[scenario], seed)

    rnd = random.Random(seed)
    costs = {(u, v): e.base_time_s for u, v, e in graph.edges()}

    if scenario == "roadblock":
        edges = [(u, v) for u, v, e in graph.edges() if e.road_type in MAIN_ROADS]
        for u, v in rnd.sample(edges, min(n_incidents, len(edges))):
            wait = rnd.uniform(600, 1800)
            costs[(u, v)] += wait
            if (v, u) in costs:
                costs[(v, u)] += wait

    elif scenario == "flood":
        nodes = list(graph.nodes)
        for centre in rnd.sample(nodes, min(n_incidents, len(nodes))):
            for (u, v) in costs:
                if graph.straight_line_m(u, centre) <= flood_radius_m:
                    costs[(u, v)] = math.inf

    return costs


def costs_at_hour(graph, hour, seed=0):
    """Edge costs for a departure hour, scaled by HOURLY_LEVEL."""
    level = HOURLY_LEVEL[hour % 24]
    rnd = random.Random(seed * 100 + hour)
    costs = {}
    for u, v, e in graph.edges():
        lo, hi = MAIN_FACTOR if e.road_type in MAIN_ROADS else MINOR_FACTOR
        costs[(u, v)] = e.base_time_s * (1 + level * rnd.uniform(lo, hi))
    for k in hotspot_edges(graph):
        costs[k] *= 1 + level * rnd.uniform(*HOTSPOT_FACTOR)
    return costs


def route_fuel_litres(graph, path, costs):
    litres = 0.0
    for u, v in zip(path, path[1:]):
        e = graph.adj[u][v]
        litres += (e.length_m / 1000) * FUEL_L_PER_KM
        extra_s = max(0.0, costs[(u, v)] - e.base_time_s)
        litres += (extra_s / 3600) * IDLE_L_PER_HOUR
    return litres


def route_length_km(graph, path):
    return sum(graph.adj[u][v].length_m for u, v in zip(path, path[1:])) / 1000
