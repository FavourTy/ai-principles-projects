import math
import os
import random
import sys

import networkx as nx
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from router.delays import SCENARIOS, costs_at_hour, make_costs
from router.graph import grid_graph, toy_graph
from router.search import astar, heuristic, uniform_cost_search, weighted_astar


def reference_cost(costs, start, goal):
    G = nx.DiGraph()
    for (u, v), c in costs.items():
        if c != math.inf:
            G.add_edge(u, v, weight=c)
    try:
        return nx.dijkstra_path_length(G, start, goal, weight="weight")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return math.inf


def path_cost(path, costs):
    return sum(costs[(u, v)] for u, v in zip(path, path[1:]))


def check_path(result, costs, start, goal):
    if result.cost == math.inf:
        assert result.path == []
        return
    assert result.path[0] == start and result.path[-1] == goal
    for u, v in zip(result.path, result.path[1:]):
        assert (u, v) in costs
    assert result.cost == pytest.approx(path_cost(result.path, costs))


def test_toy_graph():
    g = toy_graph()
    costs = make_costs(g, "free_flow")
    for algo in (uniform_cost_search, astar):
        r = algo(g, costs, "A", "F")
        check_path(r, costs, "A", "F")
        assert r.cost == pytest.approx(reference_cost(costs, "A", "F"))


def test_start_equals_goal():
    g = toy_graph()
    r = astar(g, make_costs(g, "free_flow"), "A", "A")
    assert r.path == ["A"] and r.cost == 0


def test_no_route():
    g = toy_graph()
    costs = make_costs(g, "free_flow")
    for k in costs:
        if "F" in k:
            costs[k] = math.inf
    for algo in (uniform_cost_search, astar, weighted_astar):
        r = algo(g, costs, "A", "F")
        assert r.path == [] and r.cost == math.inf


def test_heuristic_admissible():
    g = grid_graph(15, 15, seed=1)
    costs = make_costs(g, "free_flow")
    goal = (14, 14)
    for node in list(g.nodes)[::7]:
        assert heuristic(g, node, goal) <= reference_cost(costs, node, goal) + 1e-6


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_optimal(scenario):
    g = grid_graph(25, 25, seed=2)
    rnd = random.Random(3)
    nodes = list(g.nodes)
    for trial in range(15):
        costs = make_costs(g, scenario, seed=trial)
        s, t = rnd.sample(nodes, 2)
        best = reference_cost(costs, s, t)
        ucs = uniform_cost_search(g, costs, s, t)
        ast = astar(g, costs, s, t)
        check_path(ucs, costs, s, t)
        check_path(ast, costs, s, t)
        assert ucs.cost == pytest.approx(best)
        assert ast.cost == pytest.approx(best)
        assert ast.nodes_expanded <= ucs.nodes_expanded * 1.05 + 5


@pytest.mark.parametrize("epsilon", [0.2, 0.5, 1.0])
def test_weighted_bound(epsilon):
    g = grid_graph(25, 25, seed=4)
    rnd = random.Random(5)
    nodes = list(g.nodes)
    for trial in range(15):
        costs = make_costs(g, "morning_rush", seed=trial)
        s, t = rnd.sample(nodes, 2)
        best = reference_cost(costs, s, t)
        r = weighted_astar(g, costs, s, t, epsilon=epsilon)
        check_path(r, costs, s, t)
        assert r.cost <= (1 + epsilon) * best + 1e-6


@pytest.mark.parametrize("hour", [3, 7, 13, 18])
def test_costs_at_hour(hour):
    g = grid_graph(25, 25, seed=6)
    costs = costs_at_hour(g, hour)
    for u, v, e in g.edges():
        assert costs[(u, v)] >= e.base_time_s
    s, t = (0, 0), (24, 24)
    assert astar(g, costs, s, t).cost == pytest.approx(reference_cost(costs, s, t))


def test_stops_snap_to_nodes():
    g = grid_graph(40, 40, seed=0)
    assert g.stop_node("Ojota") in g.nodes


def test_cars_stay_off_busway():
    g = grid_graph(10, 10, seed=4)
    lane = [((0, c), (0, c + 1)) for c in range(9)]
    for u, v in lane:
        g.adj[u][v].road_type = "busway"
        g.adj[v][u].road_type = "busway"
    used = set(lane) | {(v, u) for u, v in lane}
    for hour in (3, 7):
        car = costs_at_hour(g, hour, mode="car")
        assert all(car[k] == math.inf for k in used)
        r = astar(g, car, (0, 0), (0, 9))
        assert not (set(zip(r.path, r.path[1:])) & used)
        brt = costs_at_hour(g, hour, mode="brt")
        assert all(brt[k] < math.inf for k in used)
