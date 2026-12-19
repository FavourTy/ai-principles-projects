import heapq
import math
from dataclasses import dataclass
from itertools import count


@dataclass
class SearchResult:
    path: list
    cost: float
    nodes_expanded: int


def heuristic(graph, node, goal):
    # straight-line distance at top speed, never overestimates
    return graph.straight_line_m(node, goal) / (graph.max_speed_kph / 3.6)


def _rebuild_path(came_from, goal):
    path = []
    node = goal
    while node is not None:
        path.append(node)
        node = came_from[node]
    return path[::-1]


def _best_first(graph, costs, start, goal, priority, reopen=True):
    tie = count()
    best_g = {start: 0.0}
    came_from = {start: None}
    depth = {start: 0}
    closed = set()
    expanded = 0
    frontier = [(priority(start, 0.0, 0), next(tie), 0.0, start)]

    while frontier:
        _, _, g, node = heapq.heappop(frontier)
        if g > best_g[node]:
            continue  # stale entry
        if not reopen:
            if node in closed:
                continue
            closed.add(node)

        expanded += 1
        if node == goal:
            return SearchResult(_rebuild_path(came_from, goal), g, expanded)

        for nxt, _ in graph.neighbours(node):
            step = costs[(node, nxt)]
            if step == math.inf or (not reopen and nxt in closed):
                continue
            new_g = g + step
            if nxt not in best_g or new_g < best_g[nxt]:
                best_g[nxt] = new_g
                came_from[nxt] = node
                depth[nxt] = depth[node] + 1
                heapq.heappush(frontier, (priority(nxt, new_g, depth[nxt]), next(tie), new_g, nxt))

    return SearchResult([], math.inf, expanded)


def uniform_cost_search(graph, costs, start, goal):
    return _best_first(graph, costs, start, goal, lambda n, g, d: g)


def astar(graph, costs, start, goal):
    return _best_first(graph, costs, start, goal,
                       lambda n, g, d: g + heuristic(graph, n, goal))


def weighted_astar(graph, costs, start, goal, epsilon=0.5, expected_depth=None):
    """
    Dynamic weighting (Pohl, 1973):
        f(n) = g(n) + (1 + eps * max(0, 1 - depth(n)/N)) * h(n)
    Cost is within (1 + eps) of optimal.
    """
    if expected_depth is None:
        expected_depth = graph.straight_line_m(start, goal) / graph.avg_edge_length_m
    N = max(1.0, expected_depth)

    def f(n, g, d):
        w = max(0.0, 1.0 - d / N)
        return g + (1.0 + epsilon * w) * heuristic(graph, n, goal)

    # no reopening, otherwise larger eps can end up expanding more nodes
    return _best_first(graph, costs, start, goal, f, reopen=False)
