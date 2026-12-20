import math
import os
import random
from dataclasses import dataclass, field
from functools import cached_property

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
DEFAULT_GRAPHML = os.path.join(DATA_DIR, "ikorodu_maryland.graphml")

# (west, south, east, north): Ikorodu to Maryland along Ikorodu Road
CORRIDOR_BBOX = (3.34, 6.555, 3.535, 6.645)

# approximate (lat, lon); snapped to the nearest road node when used
STOPS = {
    "Ikorodu Garage": (6.6180, 3.5090),
    "Mile 12": (6.6074, 3.3977),
    "Ketu": (6.5975, 3.3907),
    "Ojota": (6.5862, 3.3810),
    "Maryland": (6.5733, 3.3672),
}


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


@dataclass
class Edge:
    length_m: float
    speed_kph: float
    base_time_s: float
    road_type: str
    name: str = ""


@dataclass
class RoadGraph:
    nodes: dict = field(default_factory=dict)  # node -> (lat, lon)
    adj: dict = field(default_factory=dict)    # node -> {neighbour: Edge}

    def neighbours(self, node):
        return self.adj.get(node, {}).items()

    def edges(self):
        for u, outs in self.adj.items():
            for v, e in outs.items():
                yield u, v, e

    def straight_line_m(self, a, b):
        (lat1, lon1), (lat2, lon2) = self.nodes[a], self.nodes[b]
        return haversine_m(lat1, lon1, lat2, lon2)

    @cached_property
    def max_speed_kph(self):
        return max(e.speed_kph for _, _, e in self.edges())

    @cached_property
    def avg_edge_length_m(self):
        lengths = [e.length_m for _, _, e in self.edges()]
        return sum(lengths) / len(lengths)

    def stop_node(self, name):
        return self.nearest_node(*STOPS[name])

    def nearest_node(self, lat, lon):
        return min(self.nodes, key=lambda n: haversine_m(lat, lon, *self.nodes[n]))

    def __len__(self):
        return len(self.nodes)


def download_corridor(bbox=CORRIDOR_BBOX, path=DEFAULT_GRAPHML):
    import osmnx as ox

    os.makedirs(os.path.dirname(path), exist_ok=True)
    G = ox.graph_from_bbox(bbox, network_type="drive")
    G = ox.add_edge_speeds(G)
    G = ox.add_edge_travel_times(G)
    ox.save_graphml(G, path)
    return path


def from_osmnx(G):
    rg = RoadGraph()
    for n, d in G.nodes(data=True):
        rg.nodes[n] = (float(d["y"]), float(d["x"]))
        rg.adj.setdefault(n, {})

    for u, v, d in G.edges(data=True):
        length = float(d.get("length", 0.0))
        speed = float(d.get("speed_kph", 30.0))
        time_s = float(d.get("travel_time", length / (speed / 3.6)))
        road_type = d.get("highway", "unclassified")
        if isinstance(road_type, list):
            road_type = road_type[0]
        name = d.get("name", "")
        if isinstance(name, list):
            name = name[0]
        edge = Edge(length, speed, time_s, str(road_type), str(name))
        # keep the faster of any parallel edges
        old = rg.adj[u].get(v)
        if old is None or edge.base_time_s < old.base_time_s:
            rg.adj[u][v] = edge
    return rg


def load_graph(path=DEFAULT_GRAPHML):
    import osmnx as ox

    if not os.path.exists(path):
        print("Map file not found, downloading from OpenStreetMap...")
        download_corridor(path=path)
    return from_osmnx(ox.load_graphml(path))


def toy_graph():
    """
    Small synthetic graph for tests:

        A ---- B ---- C
        |      |      |
        D ---- E ---- F
    """
    rg = RoadGraph()
    pos = {
        "A": (7.000, 5.000), "B": (7.000, 5.009), "C": (7.000, 5.018),
        "D": (6.9911, 5.000), "E": (6.9911, 5.009), "F": (6.9911, 5.018),
    }
    rg.nodes = dict(pos)
    rg.adj = {n: {} for n in pos}

    def road(a, b, length_m, speed_kph, kind="primary"):
        t = length_m / (speed_kph / 3.6)
        rg.adj[a][b] = Edge(length_m, speed_kph, t, kind)
        rg.adj[b][a] = Edge(length_m, speed_kph, t, kind)

    road("A", "B", 1000, 50)
    road("B", "C", 1000, 50)
    road("A", "D", 1000, 50)
    road("D", "E", 1000, 50)
    road("E", "F", 1000, 50)
    road("C", "F", 1000, 50)
    road("B", "E", 3000, 30, "residential")
    return rg


def grid_graph(rows=30, cols=30, seed=0, origin=(6.575, 3.365)):
    """Synthetic street grid (~200 m blocks) for offline runs, placed around Maryland-Mile 12."""
    rnd = random.Random(seed)
    rg = RoadGraph()
    step = 0.0018
    for r in range(rows):
        for c in range(cols):
            rg.nodes[(r, c)] = (origin[0] + r * step, origin[1] + c * step)
            rg.adj[(r, c)] = {}
    for r in range(rows):
        for c in range(cols):
            for dr, dc in ((0, 1), (1, 0)):
                r2, c2 = r + dr, c + dc
                if r2 < rows and c2 < cols:
                    a, b = (r, c), (r2, c2)
                    main = r % 10 == 0 or c % 10 == 0
                    speed = 60 if main else rnd.choice([20, 30, 40])
                    kind = "primary" if main else "residential"
                    length = rg.straight_line_m(a, b) * rnd.uniform(1.0, 1.3)
                    t = length / (speed / 3.6)
                    rg.adj[a][b] = Edge(length, speed, t, kind)
                    rg.adj[b][a] = Edge(length, speed, t, kind)
    return rg
