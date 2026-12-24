(function (root) {
  function Network(data) {
    this.data = data;
    this.order = data.order;
    this.states = data.states;
    this.parents = {};
    this.table = {};
    for (const v of this.order) {
      this.parents[v] = data.parents[v] || [];
      this.table[v] = {};
      if (data.priors[v]) this.table[v][""] = data.priors[v];
      else for (const r of data.cpts[v]) this.table[v][r.given.join("|")] = r.p;
    }
  }

  Network.prototype.p = function (v, value, a) {
    const key = this.parents[v].map((q) => a[q]).join("|");
    return this.table[v][key][this.states[v].indexOf(value)];
  };

  Network.prototype.lam = function (soft, v, value) {
    return soft && soft[v] ? soft[v][this.states[v].indexOf(value)] : 1;
  };

  Network.prototype.enumerateAll = function (i, e, soft) {
    if (i === this.order.length) return 1;
    const y = this.order[i];
    if (y in e) return this.p(y, e[y], e) * this.lam(soft, y, e[y]) * this.enumerateAll(i + 1, e, soft);
    let total = 0;
    for (const value of this.states[y]) {
      const e2 = Object.assign({}, e);
      e2[y] = value;
      total += this.p(y, value, e2) * this.lam(soft, y, value) * this.enumerateAll(i + 1, e2, soft);
    }
    return total;
  };

  Network.prototype.ask = function (query, evidence, soft) {
    const dist = this.states[query].map((value) => {
      const e = Object.assign({}, evidence);
      e[query] = value;
      return this.enumerateAll(0, e, soft);
    });
    const total = dist.reduce((a, b) => a + b, 0);
    return dist.map((x) => x / total);
  };

  function kalman(readings, q, r) {
    q = q === undefined ? 0.004 : q;
    r = r === undefined ? 0.04 : r;
    let x = readings[0], p = 1.0;
    return readings.map((z) => {
      p = p + q;
      const k = p / (p + r);
      x = x + k * (z - x);
      p = (1 - k) * p;
      return { reading: z, level: Math.round(x * 1000) / 1000, gain: Math.round(k * 1000) / 1000, v: Math.round(p * 10000) / 10000 };
    });
  }

  function riverState(level, threshold, margin) {
    if (level >= threshold) return "above";
    if (level >= threshold - margin) return "near";
    return "normal";
  }

  const rainState = (mm) => (mm < 10 ? "none" : mm < 50 ? "moderate" : mm < 100 ? "heavy" : "extreme");
  const soilState = (d) => ["dry", "damp", "wet", "wet"][Math.min(d, 3)];
  const r4 = (x) => Math.round(x * 10000) / 10000;
  const drainsLikelihood = (pct) => {
    const f = Math.max(0, Math.min(1, pct / 100));
    return [r4((1 - f) ** 2), r4(2 * f * (1 - f)), r4(f ** 2)];
  };
  const level = (p) => (p < 0.25 ? "Low" : p < 0.5 ? "Moderate" : p < 0.75 ? "High" : "Severe");

  function create(network, places) {
    const net = new Network(network);

    function gauge(city, id) {
      const g = places[city].gauges[id];
      const track = kalman(g.readings);
      const lvl = track[track.length - 1].level;
      return { id, name: g.name, river: g.river, threshold: g.threshold, margin: g.near_margin, raw: g.readings[g.readings.length - 1],
        level: lvl, state: riverState(lvl, g.threshold, g.near_margin), track };
    }

    function evidence(city, ward, cond) {
      const e = { low: ward.low };
      if (cond.rain_mm !== undefined && cond.rain_mm !== null) e.rain = rainState(cond.rain_mm);
      if (cond.wet_days !== undefined && cond.wet_days !== null) e.soil = soilState(cond.wet_days);
      const drains = cond.drains && cond.drains[ward.id] !== undefined ? cond.drains[ward.id] : ward.drains;
      e.tide = ward.coastal ? cond.tide || "normal" : "normal";
      if (ward.gauge) e.river = gauge(city, ward.gauge).state;
      else if (ward.river_side) {
        const rep = cond.river_report || "unknown";
        if (rep !== "unknown") e.river = rep;
      } else e.river = "normal";
      const soft = drains !== null && drains !== undefined ? { drains: drainsLikelihood(drains) } : {};
      return { e, soft, drains };
    }

    const risk = (e, soft) => net.ask("flood", e, soft)[1];

    function explain(e, soft) {
      const base = risk(e, soft);
      const out = [];
      for (const [v, safe] of Object.entries(network.safest)) {
        if (v in e && e[v] !== safe) {
          const e2 = Object.assign({}, e, { [v]: safe });
          out.push({ v, state: e[v], points: Math.round((base - risk(e2, soft)) * 1000) / 10 });
        } else if (soft[v]) {
          const s2 = Object.assign({}, soft);
          delete s2[v];
          const e2 = Object.assign({}, e, { [v]: safe });
          const pts = Math.round((base - risk(e2, s2)) * 1000) / 10;
          if (pts > 0) out.push({ v, state: "reported", points: pts });
        }
      }
      return out.sort((a, b) => b.points - a.points);
    }

    function assessWard(city, ward, cond) {
      const { e, soft, drains } = evidence(city, ward, cond);
      const p = risk(e, soft);
      const hidden = {};
      for (const v of ["runoff", "overwhelmed", "overflow"]) hidden[v] = Math.round(net.ask(v, e, soft)[1] * 1000) / 1000;
      const cleared = risk(Object.assign({}, e, { drains: "clear" }), {});
      return { id: ward.id, name: ward.name, type: ward.type, row: ward.row, col: ward.col, drains, evidence: e, soft,
        risk: r4(p), level: level(p), hidden, causes: explain(e, soft), if_cleared: r4(cleared),
        unknown: ["rain", "soil", "river"].filter((v) => !(v in e)) };
    }

    function assessCity(city, cond) {
      return places[city].wards.map((w) => assessWard(city, w, cond)).sort((a, b) => b.risk - a.risk);
    }

    return { net, network, places, gauge, assessWard, assessCity, kalman, drainsLikelihood, level };
  }

  const api = { create, Network, kalman, riverState };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.FloodEngine = api;
})(this);
