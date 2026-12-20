import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from router.delays import BUSWAY, MAIN_ROADS, hotspot_edges
from router.graph import STOPS, load_graph

OUT = os.path.join(os.path.dirname(__file__), "..", "web", "data", "graph.json")


def export(path=OUT):
    g = load_graph()
    ids = list(g.nodes)
    index = {n: i for i, n in enumerate(ids)}
    hot = hotspot_edges(g)

    nodes = [[round(g.nodes[n][0], 6), round(g.nodes[n][1], 6)] for n in ids]
    # [from, to, length_m, base_time_s, is_main_road, is_hotspot, is_busway]
    edges = []
    for u, v, e in g.edges():
        edges.append([index[u], index[v], round(e.length_m, 1), round(e.base_time_s, 2),
                      1 if e.road_type in MAIN_ROADS else 0, 1 if (u, v) in hot else 0,
                      1 if e.road_type == BUSWAY else 0])

    data = {
        "nodes": nodes,
        "edges": edges,
        "maxSpeedKph": g.max_speed_kph,
        "avgEdgeLengthM": round(g.avg_edge_length_m, 2),
        "stops": [{"name": name, "node": index[g.stop_node(name)]} for name in STOPS],
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"{len(nodes)} nodes, {len(edges)} edges -> {os.path.abspath(path)} "
          f"({os.path.getsize(path) / 1e6:.1f} MB)")


if __name__ == "__main__":
    export()
