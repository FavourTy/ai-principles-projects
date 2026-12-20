import { loadGraph } from "./graph.js";
import { astar, uniformCostSearch, weightedAstar, pathCost } from "./search.js";
import { HOURLY_LEVEL, costsAtHour, addRoadblock, addFlood, routeLengthKm, routeFuelLitres } from "./delays.js";

const HOTSPOTS = ["Mile 12", "Ketu", "Ojota", "Ikorodu Garage"];
const EPSILON = 0.5;
const $ = (id) => document.getElementById(id);

const ui = {
  from: $("from"), to: $("to"), swap: $("swap"), hour: $("hour"), hourOut: $("hour-out"), hourHint: $("hour-hint"),
  roadblock: $("roadblock"), flood: $("flood"), method: $("method"), modeGroup: $("mode"), go: $("go"),
  caption: $("r-caption"), time: $("r-time"), meta: $("r-meta"), badge: $("r-badge"), note: $("r-note"),
  stops: $("r-stops"), compare: $("compare-body"),
};

let graph = null;
let method = "astar";
let mode = "car";

const map = L.map("map", { zoomControl: false, scrollWheelZoom: false }).setView([6.595, 3.43], 12);
L.control.zoom({ position: "topright" }).addTo(map);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
}).addTo(map);
const layer = L.layerGroup().addTo(map);

const pad = (n) => String(n).padStart(2, "0");
const clock = (hour, plusMin = 0) => {
  const total = hour * 60 + Math.round(plusMin);
  const h24 = Math.floor(total / 60) % 24;
  const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
  return `${h12}:${pad(total % 60)} ${h24 < 12 ? "AM" : "PM"}`;
};
const minutes = (s) => {
  if (s === Infinity) return "Blocked";
  const m = Math.round(s / 60);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${pad(m % 60)} min`;
};
const MODE_HELP = {
  car: "Uses the normal roads. The BRT lane is for BRT buses only.",
  brt: "Uses the BRT lane where it can. Time on the lane only, not waiting at the station.",
};
const METHOD_HELP = {
  astar: "Searches towards your destination first. Always finds the fastest route.",
  ucs: "Searches in every direction. Always finds the fastest route, but checks far more roads.",
  weighted: "Rushes towards your destination. Checks the fewest roads, but the route can be a little slower.",
};

function hourHint(h) {
  const level = HOURLY_LEVEL[h];
  if (level >= 0.8) return h < 12 ? "Morning rush" : "Evening rush";
  if (level >= 0.5) return "Busy";
  return "Lighter traffic";
}

function latlngs(path) {
  return path.map((n) => graph.nodes[n]);
}

function stopsPassed(result, costs, hour, start, goal) {
  // named stops the route goes through, with arrival times
  const rows = [{ name: graph.stops.find((s) => s.node === start)?.name ?? "Start", at: clock(hour), end: true }];
  const seen = new Set([start, goal]);
  let elapsed = 0;
  const pos = new Map();
  result.path.forEach((node, i) => {
    if (i > 0) elapsed += costs[result.edges[i - 1]];
    pos.set(node, elapsed);
  });
  for (const s of graph.stops) {
    if (seen.has(s.node)) continue;
    let best = null;
    for (const node of result.path) {
      const d = graph.straightLineM(node, s.node);
      if (d < 250 && (!best || d < best.d)) best = { d, node };
    }
    if (best) rows.push({ name: s.name, t: pos.get(best.node) });
  }
  rows.splice(1, rows.length - 1, ...rows.slice(1).sort((a, b) => a.t - b.t).map((r) => ({ ...r, at: clock(hour, r.t / 60) })));
  rows.push({ name: graph.stops.find((s) => s.node === goal)?.name ?? "Destination", at: clock(hour, result.cost / 60), end: true });
  return rows;
}

function run() {
  const start = graph.stopNode(ui.from.value);
  const goal = graph.stopNode(ui.to.value);
  const hour = Number(ui.hour.value);
  ui.hourOut.textContent = clock(hour);
  $("method-help").textContent = METHOD_HELP[method];
  $("mode-help").textContent = MODE_HELP[mode];
  ui.hourHint.textContent = hourHint(hour);

  if (start === goal) {
    ui.caption.textContent = "Pick two different stops";
    ui.time.textContent = "–";
    ui.meta.textContent = ui.note.textContent = "";
    ui.badge.hidden = true;
    ui.stops.innerHTML = ui.compare.innerHTML = "";
    layer.clearLayers();
    return;
  }

  const night = costsAtHour(graph, 3, 0, mode);
  const usual = astar(graph, night, start, goal);
  const costs = costsAtHour(graph, hour, 0, mode);

  const incidents = [];
  if (ui.roadblock.getAttribute("aria-pressed") === "true") incidents.push(["roadblock", addRoadblock(graph, costs, usual.path)]);
  if (ui.flood.getAttribute("aria-pressed") === "true") {
    // flood somewhere on the usual route, but leave at least one way through
    for (const f of [0.6, 0.5, 0.7, 0.4, 0.3]) {
      const trial = costs.slice();
      const info = addFlood(graph, trial, usual.path, f);
      if (astar(graph, trial, start, goal).cost !== Infinity) {
        costs.set(trial);
        incidents.push(["flood", info]);
        break;
      }
    }
  }

  const timed = (fn) => {
    const t0 = performance.now();
    const r = fn();
    return { ...r, ms: performance.now() - t0 };
  };
  const results = {
    astar: timed(() => astar(graph, costs, start, goal)),
    ucs: timed(() => uniformCostSearch(graph, costs, start, goal)),
    weighted: timed(() => weightedAstar(graph, costs, start, goal, EPSILON)),
  };
  const usualCost = pathCost(usual.edges, costs);
  const chosen = results[method];

  // map
  layer.clearLayers();
  const level = HOURLY_LEVEL[hour];
  if (level >= 0.5) {
    for (const name of HOTSPOTS) {
      const [lat, lon] = graph.nodes[graph.stopNode(name)];
      L.circle([lat, lon], { radius: 700, color: "#b3261e", weight: 0, fillOpacity: 0.12 + 0.1 * level }).addTo(layer);
    }
  }
  for (const [kind, info] of incidents) {
    const at = graph.nodes[info.node];
    if (kind === "flood") {
      L.circle(at, { radius: info.radiusM, color: "#b3261e", weight: 2, fillOpacity: 0.25 }).bindTooltip("Flooded").addTo(layer);
    } else {
      L.circleMarker(at, { radius: 9, color: "#ffffff", weight: 3, fillColor: "#b3261e", fillOpacity: 1 }).bindTooltip("Roadblock").addTo(layer);
    }
  }
  if (usual.path.length) {
    L.polyline(latlngs(usual.path), { color: "#8a7fa6", weight: 4, dashArray: "2 10", lineCap: "round" }).addTo(layer);
  }
  if (chosen.path.length) {
    const pts = latlngs(chosen.path);
    L.polyline(pts, { color: "#ffffff", weight: 10, opacity: 0.9 }).addTo(layer);
    L.polyline(pts, { color: "#6a3cd4", weight: 6 }).addTo(layer);
    map.fitBounds(L.latLngBounds(pts), { padding: [40, 40], animate: false });
  }
  for (const s of graph.stops) {
    const end = s.node === start || s.node === goal;
    L.circleMarker(graph.nodes[s.node], {
      radius: end ? 8 : 6, color: "#6a3cd4", weight: 3, fillColor: end ? "#6a3cd4" : "#ffffff", fillOpacity: 1,
    }).bindTooltip(s.name, { permanent: true, direction: "right", offset: [8, 0], className: "stop-label" }).addTo(layer);
  }

  // result card
  if (chosen.cost === Infinity) {
    ui.caption.textContent = "No open route";
    ui.time.textContent = "–";
    ui.meta.textContent = "";
    ui.badge.hidden = true;
    ui.note.textContent = "Every road between these stops is closed in this scenario.";
    ui.stops.innerHTML = "";
  } else {
    const km = routeLengthKm(graph, chosen.edges);
    const litres = routeFuelLitres(graph, chosen.edges, costs);
    ui.caption.textContent = `${mode === "brt" ? "BRT bus" : "Fastest route"} · leaving ${clock(hour)}`;
    ui.time.textContent = minutes(chosen.cost);
    ui.meta.textContent = `${km.toFixed(1)} km · ${litres.toFixed(1)} L fuel`;

    const saved = Math.round((usualCost - chosen.cost) / 60);
    ui.badge.hidden = false;
    ui.badge.classList.toggle("badge--warn", usualCost === Infinity);
    if (usualCost === Infinity) {
      ui.badge.textContent = "Your usual route is blocked";
    } else if (saved >= 1) {
      ui.badge.textContent = `${saved} min faster than your usual route`;
    } else {
      ui.badge.textContent = "Your usual route is the fastest right now";
    }

    const notes = [];
    if (incidents.some(([k]) => k === "flood")) notes.push("Goes around the flooded roads.");
    if (incidents.some(([k]) => k === "roadblock")) notes.push("Avoids the roadblock if a detour is quicker than waiting.");
    if (level >= 0.8 && saved >= 1) notes.push("Uses side roads to skip the worst of the jams.");
    if (mode === "brt") notes.push("BRT time is on the lane only. Add time for walking to the station and waiting for a bus.");
    if (method === "weighted") notes.push(`Weighted A* may be up to ${Math.round(EPSILON * 100)}% slower than the best route, but searches less.`);
    ui.note.textContent = notes.join(" ");

    ui.stops.innerHTML = stopsPassed(chosen, costs, hour, start, goal)
      .map((r) => `<li class="${r.end ? "end" : ""}"><span class="stop">${r.name}</span><span class="at">${r.at}</span></li>`)
      .join("");
  }

  // compare table
  const rows = [
    ["astar", "A*", results.astar],
    ["ucs", "Dijkstra", results.ucs],
    ["weighted", "Weighted A*", results.weighted],
  ];
  ui.compare.innerHTML =
    rows.map(([key, label, r]) =>
      `<tr class="${key === method ? "on" : ""}"><td>${label}</td><td class="r">${minutes(r.cost)}</td>` +
      `<td class="r dim">${r.expanded.toLocaleString("en-NG")}</td><td class="r dim">${r.ms.toFixed(1)} ms</td></tr>`
    ).join("") +
    `<tr><td>Usual route</td><td class="r">${minutes(usualCost)}</td><td class="r dim">–</td><td class="r dim">–</td></tr>`;
}

function fillStops() {
  const options = graph.stops.map((s) => `<option>${s.name}</option>`).join("");
  ui.from.innerHTML = ui.to.innerHTML = options;
  ui.from.value = graph.stops[0].name;
  ui.to.value = graph.stops[graph.stops.length - 1].name;
}

function toggle(btn) {
  btn.setAttribute("aria-pressed", btn.getAttribute("aria-pressed") === "true" ? "false" : "true");
  run();
}

ui.swap.addEventListener("click", () => {
  [ui.from.value, ui.to.value] = [ui.to.value, ui.from.value];
  run();
});
ui.from.addEventListener("change", run);
ui.to.addEventListener("change", run);
ui.hour.addEventListener("input", run);
ui.roadblock.addEventListener("click", () => toggle(ui.roadblock));
ui.flood.addEventListener("click", () => toggle(ui.flood));
ui.go.addEventListener("click", () => {
  run();
  const card = $("result");
  const label = ui.go.querySelector("span");
  card.classList.remove("flash");
  void card.offsetWidth;
  card.classList.add("flash");
  label.textContent = "Updated";
  clearTimeout(ui.go.timer);
  ui.go.timer = setTimeout(() => { label.textContent = "Find fastest route"; }, 1500);
  const box = card.getBoundingClientRect();
  if (box.top < 0 || box.bottom > window.innerHeight) {
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    card.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "start" });
  }
});
ui.modeGroup.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-mode]");
  if (!btn) return;
  mode = btn.dataset.mode;
  for (const b of ui.modeGroup.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b === btn));
  run();
});
ui.method.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-method]");
  if (!btn) return;
  method = btn.dataset.method;
  for (const b of ui.method.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b === btn));
  run();
});

try {
  ui.go.disabled = true;
  graph = await loadGraph();
  fillStops();
  ui.go.disabled = false;
  run();
} catch (err) {
  ui.caption.textContent = "Could not load the road map";
  ui.note.textContent = location.protocol === "file:"
    ? "Open this page through a local web server, for example: python3 -m http.server"
    : err.message;
}
