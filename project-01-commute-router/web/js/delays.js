// same model as router/delays.py
// relative congestion by hour (0 = empty roads, 1 = worst peak)
export const HOURLY_LEVEL = [
  0, 0, 0, 0, 0.05, 0.35, 0.8, 1, 0.95, 0.75, 0.55, 0.55,
  0.6, 0.6, 0.6, 0.7, 0.85, 1, 1, 0.85, 0.6, 0.35, 0.2, 0.1,
];
const MAIN_FACTOR = [1.2, 2.2];
const MINOR_FACTOR = [0.8, 1.5];
const HOTSPOT_FACTOR = [1.0, 2.2];
// BRT lane: closed to cars and danfos, BRT buses only slowed by stations and crossings
const BRT_FACTOR = [0.2, 0.5];

const FUEL_L_PER_KM = 0.12;
const IDLE_L_PER_HOUR = 1.0;

function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const uniform = (rnd, lo, hi) => lo + (hi - lo) * rnd();

export function costsAtHour(graph, hour, seed = 0, mode = "car") {
  const level = HOURLY_LEVEL[((hour % 24) + 24) % 24];
  const rnd = mulberry32(seed * 100 + hour + 1);
  const m = graph.baseTime.length;
  const costs = new Float64Array(m);
  for (let e = 0; e < m; e++) {
    const [lo, hi] = graph.isBusway[e] ? BRT_FACTOR : graph.isMain[e] ? MAIN_FACTOR : MINOR_FACTOR;
    costs[e] = graph.baseTime[e] * (1 + level * uniform(rnd, lo, hi));
  }
  for (let e = 0; e < m; e++) {
    if (graph.isHotspot[e] && !graph.isBusway[e]) costs[e] *= 1 + level * uniform(rnd, ...HOTSPOT_FACTOR);
  }
  if (mode === "car") {
    for (let e = 0; e < m; e++) if (graph.isBusway[e]) costs[e] = Infinity;
  }
  return costs;
}

function pointAlong(graph, path, fraction) {
  return path[Math.min(path.length - 1, Math.max(0, Math.round(path.length * fraction)))];
}

// 20-minute hold-up on the road at ~40% of the way along `path`, both directions
export function addRoadblock(graph, costs, path, waitS = 1200) {
  const i = Math.min(path.length - 2, Math.max(0, Math.round(path.length * 0.4)));
  const a = path[i], b = path[i + 1];
  const hit = [];
  for (let e = 0; e < costs.length; e++) {
    const u = graph.from[e], v = graph.to[e];
    if ((u === a && v === b) || (u === b && v === a)) {
      costs[e] += waitS;
      hit.push(e);
    }
  }
  return { node: a, edges: hit };
}

// close every road within radiusM of a point a fraction of the way along `path`
export function addFlood(graph, costs, path, fraction = 0.6, radiusM = 250) {
  const centre = pointAlong(graph, path, fraction);
  const closed = [];
  for (let e = 0; e < costs.length; e++) {
    if (graph.straightLineM(graph.from[e], centre) <= radiusM) {
      costs[e] = Infinity;
      closed.push(e);
    }
  }
  return { node: centre, radiusM, edges: closed };
}

export function routeLengthKm(graph, edges) {
  return edges.reduce((s, e) => s + graph.length[e], 0) / 1000;
}

export function routeFuelLitres(graph, edges, costs) {
  let litres = 0;
  for (const e of edges) {
    litres += (graph.length[e] / 1000) * FUEL_L_PER_KM;
    litres += (Math.max(0, costs[e] - graph.baseTime[e]) / 3600) * IDLE_L_PER_HOUR;
  }
  return litres;
}
