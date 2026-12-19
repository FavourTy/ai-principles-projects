class MinHeap {
  constructor() {
    this.items = [];
  }

  get size() {
    return this.items.length;
  }

  push(item) {
    const a = this.items;
    a.push(item);
    let i = a.length - 1;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (a[p][0] <= a[i][0]) break;
      [a[p], a[i]] = [a[i], a[p]];
      i = p;
    }
  }

  pop() {
    const a = this.items;
    const top = a[0];
    const last = a.pop();
    if (a.length) {
      a[0] = last;
      let i = 0;
      for (;;) {
        const l = 2 * i + 1, r = l + 1;
        let s = i;
        if (l < a.length && a[l][0] < a[s][0]) s = l;
        if (r < a.length && a[r][0] < a[s][0]) s = r;
        if (s === i) break;
        [a[s], a[i]] = [a[i], a[s]];
        i = s;
      }
    }
    return top;
  }
}

export function heuristic(graph, node, goal) {
  // straight-line distance at top speed, never overestimates
  return graph.straightLineM(node, goal) / (graph.maxSpeedKph / 3.6);
}

function bestFirst(graph, costs, start, goal, priority, reopen = true) {
  const n = graph.size;
  const bestG = new Float64Array(n).fill(Infinity);
  const cameFrom = new Int32Array(n).fill(-1);
  const viaEdge = new Int32Array(n).fill(-1);
  const depth = new Int32Array(n);
  const closed = new Uint8Array(n);
  let expanded = 0;

  bestG[start] = 0;
  const frontier = new MinHeap();
  frontier.push([priority(start, 0, 0), 0, start]);

  while (frontier.size) {
    const [, g, node] = frontier.pop();
    if (g > bestG[node]) continue; // stale entry
    if (!reopen) {
      if (closed[node]) continue;
      closed[node] = 1;
    }

    expanded++;
    if (node === goal) {
      const path = [], edges = [];
      for (let x = goal; x !== -1; x = cameFrom[x]) {
        path.push(x);
        if (viaEdge[x] !== -1) edges.push(viaEdge[x]);
      }
      return { path: path.reverse(), edges: edges.reverse(), cost: g, expanded };
    }

    for (let k = graph.start[node]; k < graph.start[node + 1]; k++) {
      const e = graph.outEdges[k];
      const nxt = graph.to[e];
      const step = costs[e];
      if (step === Infinity || (!reopen && closed[nxt])) continue;
      const newG = g + step;
      if (newG < bestG[nxt]) {
        bestG[nxt] = newG;
        cameFrom[nxt] = node;
        viaEdge[nxt] = e;
        depth[nxt] = depth[node] + 1;
        frontier.push([priority(nxt, newG, depth[nxt]), newG, nxt]);
      }
    }
  }
  return { path: [], edges: [], cost: Infinity, expanded };
}

export function uniformCostSearch(graph, costs, start, goal) {
  return bestFirst(graph, costs, start, goal, (n, g) => g);
}

export function astar(graph, costs, start, goal) {
  return bestFirst(graph, costs, start, goal, (n, g) => g + heuristic(graph, n, goal));
}

// Dynamic weighting (Pohl, 1973): f = g + (1 + eps * max(0, 1 - depth/N)) * h
export function weightedAstar(graph, costs, start, goal, epsilon = 0.5, expectedDepth = null) {
  const N = Math.max(1, expectedDepth ?? graph.straightLineM(start, goal) / graph.avgEdgeLengthM);
  const f = (n, g, d) => g + (1 + epsilon * Math.max(0, 1 - d / N)) * heuristic(graph, n, goal);
  return bestFirst(graph, costs, start, goal, f, false);
}

export function pathCost(edges, costs) {
  return edges.reduce((sum, e) => sum + costs[e], 0);
}
