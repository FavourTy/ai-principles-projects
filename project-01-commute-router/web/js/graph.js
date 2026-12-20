export function haversineM(lat1, lon1, lat2, lon2) {
  const r = 6371000;
  const toRad = (d) => (d * Math.PI) / 180;
  const p1 = toRad(lat1), p2 = toRad(lat2);
  const dp = p2 - p1, dl = toRad(lon2 - lon1);
  const a = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
  return 2 * r * Math.asin(Math.sqrt(a));
}

export class RoadGraph {
  constructor(data) {
    this.nodes = data.nodes;              // [lat, lon] per node
    this.maxSpeedKph = data.maxSpeedKph;
    this.avgEdgeLengthM = data.avgEdgeLengthM;
    this.stops = data.stops;

    const n = this.nodes.length;
    const m = data.edges.length;
    this.from = new Int32Array(m);
    this.to = new Int32Array(m);
    this.length = new Float64Array(m);
    this.baseTime = new Float64Array(m);
    this.isMain = new Uint8Array(m);
    this.isHotspot = new Uint8Array(m);
    this.isBusway = new Uint8Array(m);

    data.edges.forEach(([u, v, len, t, main, hot, bus = 0], i) => {
      this.from[i] = u; this.to[i] = v; this.length[i] = len;
      this.baseTime[i] = t; this.isMain[i] = main; this.isHotspot[i] = hot; this.isBusway[i] = bus;
    });

    // compressed adjacency: edges leaving node u are outEdges[start[u] .. start[u+1])
    this.start = new Int32Array(n + 1);
    for (let i = 0; i < m; i++) this.start[this.from[i] + 1]++;
    for (let u = 0; u < n; u++) this.start[u + 1] += this.start[u];
    this.outEdges = new Int32Array(m);
    const fill = this.start.slice(0, n);
    for (let i = 0; i < m; i++) this.outEdges[fill[this.from[i]]++] = i;
  }

  get size() {
    return this.nodes.length;
  }

  straightLineM(a, b) {
    const [lat1, lon1] = this.nodes[a];
    const [lat2, lon2] = this.nodes[b];
    return haversineM(lat1, lon1, lat2, lon2);
  }

  nearestNode(lat, lon) {
    let best = 0, bestD = Infinity;
    for (let i = 0; i < this.nodes.length; i++) {
      const d = haversineM(lat, lon, this.nodes[i][0], this.nodes[i][1]);
      if (d < bestD) { bestD = d; best = i; }
    }
    return best;
  }

  stopNode(name) {
    return this.stops.find((s) => s.name === name).node;
  }
}

export async function loadGraph(url = "data/graph.json") {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Could not load ${url} (${res.status})`);
  return new RoadGraph(await res.json());
}
