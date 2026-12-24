(function () {
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = (x) => Math.round(x * 100);
  const DEFAULTS = { lagos: { rain: 85, soil: 2, tide: "high", river: "unknown", sel: "isheri" }, akure: { rain: 85, soil: 2, tide: "normal", river: "unknown", sel: "ala" } };
  const CAUSE = {
    rain: (s, st) => `Rain (${st.rain} mm, ${s})`,
    soil: (s) => `Soil already ${s}`,
    drains: (s, st, w) => `Blocked drains (${w.drains}%)`,
    tide: () => "High tide holds water back",
    river: (s, st, w) => (s === "above" ? "River over its flood level" : "River close to its flood level"),
  };
  const OBS = [
    ["rain", "Rainfall", "mm in 24 hours"], ["soil", "Soil wetness", "rain in the last 3 days"], ["low", "Low-lying ward", "height above sea level"],
    ["drains", "Blocked drains", "residents' reports"], ["tide", "Tide", "high or normal"], ["river", "River level", "gauge, Kalman-smoothed"],
  ];
  const HID = [["runoff", "Surface runoff", "from rain, wet soil and low ground"], ["overwhelmed", "Drains overwhelmed", "from runoff, blocked drains and tide"], ["overflow", "River overflow", "from the river and low ground"]];

  let fw, st, rows, reports = {}, gaugeSel = null;
  try { reports = JSON.parse(localStorage.getItem("fw-reports") || "{}"); } catch (e) { reports = {}; }

  const cond = () => {
    const drains = {};
    fw.places[st.city].wards.forEach((w) => {
      const extra = reports[w.id] || 0;
      const base = st.drains[w.id] !== undefined ? st.drains[w.id] : w.drains;
      drains[w.id] = Math.max(0, Math.min(100, base + extra));
    });
    return { rain_mm: st.rain, wet_days: st.soil, tide: st.tide, river_report: st.river, drains };
  };

  function setCity(city) {
    st = Object.assign({ city, drains: {} }, DEFAULTS[city]);
    document.querySelectorAll(".cities button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.city === city)));
    const P = fw.places[city];
    $("#brand-city").textContent = P.name;
    $("#map-title").textContent = `${P.name} wards`;
    $("#agency").textContent = P.agency;
    $("#tide-box").hidden = city !== "lagos";
    $("#coastal-key").hidden = city !== "lagos";
    $("#river-box").hidden = city !== "akure";
    $("#gauges-box").hidden = !Object.keys(P.gauges).length;
    $("#kalman-card").hidden = !Object.keys(P.gauges).length;
    $("#rain").value = st.rain;
    $("#soil").value = String(st.soil);
    $("#tide").value = st.tide;
    $("#river").value = st.river;
    $("#report-ward").innerHTML = P.wards.map((w) => `<option value="${w.id}">${esc(w.name)}</option>`).join("");
    gaugeSel = Object.keys(P.gauges)[0] || null;
    renderGauges();
    renderChips();
    update();
  }

  function renderGauges() {
    const ids = Object.keys(fw.places[st.city].gauges);
    $("#gauges").innerHTML = ids.map((id) => {
      const g = fw.gauge(st.city, id);
      const word = { above: "Above", near: "Near", normal: "Normal" }[g.state];
      return `<div class="gauge"><span>${esc(g.name)} <span class="hint">${g.level.toFixed(2)} m</span></span><b class="${g.state}">${word}</b></div>`;
    }).join("");
  }

  function renderChips() {
    const ids = Object.keys(fw.places[st.city].gauges);
    $("#gauge-chips").innerHTML = ids.map((id) => `<button type="button" data-g="${id}" aria-pressed="${id === gaugeSel}">${esc(fw.places[st.city].gauges[id].name)}</button>`).join("");
    if (gaugeSel) drawKalman();
  }

  function drawKalman() {
    const g = fw.gauge(st.city, gaugeSel);
    const W = 460, H = 200, pad = { l: 44, r: 28, t: 12, b: 28 };
    const vals = g.track.map((t) => t.reading).concat(g.track.map((t) => t.level), [g.threshold]);
    const lo = Math.min(...vals) - 0.05, hi = Math.max(...vals) + 0.05;
    const x = (i) => pad.l + (i / (g.track.length - 1)) * (W - pad.l - pad.r);
    const y = (v) => pad.t + (1 - (v - lo) / (hi - lo)) * (H - pad.t - pad.b);
    const line = g.track.map((t, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(t.level).toFixed(1)}`).join(" ");
    const dots = g.track.map((t, i) => `<circle cx="${x(i).toFixed(1)}" cy="${y(t.reading).toFixed(1)}" r="3.5" fill="#6b6c7e"/>`).join("");
    const ticks = [lo + 0.05, (lo + hi) / 2, hi - 0.05].map((v) => `<text x="${pad.l - 6}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#6b6c7e">${v.toFixed(2)}</text>`).join("");
    const days = g.track.map((t, i) => (i % 3 === 0 || i === g.track.length - 1 ? `<text x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="#6b6c7e">Day ${i + 1}</text>` : "")).join("");
    $("#kalman").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(g.name)} gauge: raw readings and smoothed level against the flood level">
      <line x1="${pad.l}" x2="${W - pad.r}" y1="${y(g.threshold).toFixed(1)}" y2="${y(g.threshold).toFixed(1)}" stroke="#a50e0e" stroke-dasharray="5 4"/>
      ${ticks}${days}<path d="${line}" fill="none" stroke="#0b5fff" stroke-width="2.5"/>${dots}</svg>
      <p class="small">Latest reading ${g.raw.toFixed(2)} m, smoothed ${g.level.toFixed(2)} m, flood level ${g.threshold.toFixed(2)} m (assumed). Units: metres.</p>`;
  }

  function update() {
    $("#rain-out").textContent = `${st.rain} mm`;
    $("#rain-band").textContent = st.rain < 10 ? "Little or no rain" : st.rain < 50 ? "Moderate rain" : st.rain < 100 ? "Heavy rain (over 50 mm)" : "Extreme rain (over 100 mm)";
    rows = fw.assessCity(st.city, cond());
    if (!rows.find((r) => r.id === st.sel)) st.sel = rows[0].id;
    renderTiles();
    renderDetail();
    renderHow();
    renderAlert();
  }

  function renderAlert() {
    const top = rows[0];
    const box = $("#alert");
    if (top.level === "Severe") {
      const why = top.causes[0] ? CAUSE[top.causes[0].v](top.causes[0].state, st, top).toLowerCase() : "today's conditions";
      $("#alert-text").innerHTML = `<b>${esc(top.name)} is at severe risk (${pct(top.risk)}%).</b> Biggest cause: ${esc(why)}.`;
      box.classList.add("show");
    } else box.classList.remove("show");
  }

  function renderTiles() {
    const P = fw.places[st.city];
    const cols = Math.max(...P.wards.map((w) => w.col)) + 1;
    const el = $("#tiles");
    el.style.gridTemplateColumns = `repeat(${cols}, minmax(0, 1fr))`;
    el.innerHTML = rows.map((r) => `<button type="button" class="tile ${r.level}${r.id === st.sel ? " sel" : ""}" style="--r:${r.row + 1};--c:${r.col + 1}" data-w="${r.id}" aria-pressed="${r.id === st.sel}">
      <span class="n">${esc(r.name)}</span><span class="p">${pct(r.risk)}%</span><span class="t">${r.type} · ${r.level}</span></button>`).join("");
  }

  function renderDetail() {
    const r = rows.find((x) => x.id === st.sel);
    $("#drains-ward").textContent = r.name;
    $("#drains").value = r.drains;
    $("#drains-out").textContent = `${r.drains}%`;
    const top = r.causes[0] ? r.causes[0].points : 1;
    const causes = r.causes.map((c) => `<div class="cause"><div class="row"><span>${esc(CAUSE[c.v](c.state, st, r))}</span><b>+${c.points.toFixed(1)} points</b></div><div class="track"><i style="width:${Math.max(4, (c.points / top) * 100)}%"></i></div></div>`).join("");
    const unk = r.unknown.length ? `<p class="small">Not observed: ${r.unknown.map((u) => ({ rain: "rainfall", soil: "soil", river: "river level" }[u])).join(", ")}. The network used its usual chances for ${r.unknown.length > 1 ? "these" : "this"}.</p>` : "";
    const ink = { Low: "#287d3c", Moderate: "#8a5a00", High: "#b03600", Severe: "#a50e0e" }[r.level];
    $("#detail").innerHTML = `<div class="fade"><div class="hint" style="font-weight:600">Selected ward</div><h2 style="font-size:28px;margin-top:4px">${esc(r.name)}</h2></div>
      <div class="big fade"><span style="color:${ink}">${pct(r.risk)}%</span><span class="badge b-${r.level}">${r.level}</span></div>
      <p style="margin:0">chance of flooding in the next 24 hours</p>
      <div style="display:flex;flex-direction:column;gap:12px"><h3 style="font-size:16px">What pushes it up</h3>${causes || '<p class="small">Nothing is pushing it up today.</p>'}</div>
      <div class="note">If the drains here were cleared, the risk would drop to <b>${pct(r.if_cleared)}%</b>.</div>
      <div class="mid"><h3 style="font-size:16px">Inside the network</h3>
        <div class="row"><span>Surface runoff high</span><b>${pct(r.hidden.runoff)}%</b></div>
        <div class="row"><span>Drains overwhelmed</span><b>${pct(r.hidden.overwhelmed)}%</b></div>
        <div class="row"><span>River overflow</span><b>${pct(r.hidden.overflow)}%</b></div></div>
      ${unk}<p class="small">A guide for planning, not a promise.</p>`;
  }

  function renderHow() {
    const r = rows.find((x) => x.id === st.sel);
    const e = r.evidence;
    const show = (v) => {
      if (v === "drains") return `${r.drains}% reported`;
      if (v === "rain") return `${st.rain} mm (${e.rain})`;
      if (!(v in e)) return "not observed";
      return e[v];
    };
    $("#obs").innerHTML = OBS.map(([v, t, s]) => `<div class="node"><b>${t}</b><span>${s}</span><em>${esc(show(v))}</em></div>`).join("");
    $("#hid").innerHTML = HID.map(([v, t, s]) => `<div class="node hid"><b>${t}</b><span>${s}</span><em>${pct(r.hidden[v])}% likely</em></div>`).join("");
    $("#out").innerHTML = `<b>Flood in ${esc(r.name)}</b><span>the chance shown on the map</span><em>${pct(r.risk)}%</em>`;
    const cpt = fw.network.cpts.overwhelmed;
    const runoffLikely = r.hidden.runoff >= 0.5 ? "high" : "low";
    const drainsLikely = ["clear", "partly", "blocked"][fw.drainsLikelihood(r.drains).indexOf(Math.max(...fw.drainsLikelihood(r.drains)))];
    $("#cpt").innerHTML = `<thead><tr><th>Runoff</th><th>Drains</th><th>Tide</th><th>Overwhelmed</th></tr></thead><tbody>${cpt.map((row) => {
      const cur = row.given[0] === runoffLikely && row.given[1] === drainsLikely && row.given[2] === e.tide;
      return `<tr class="${cur ? "cur" : ""}"><td>${row.given[0]}</td><td>${row.given[1]}</td><td>${row.given[2]}</td><td class="hl">${pct(row.p[1])}%</td></tr>`;
    }).join("")}</tbody>`;
  }

  fetch("data/network.json").then((a) => a.json()).then((network) => fetch("data/places.json").then((b) => b.json()).then((places) => {
    fw = FloodEngine.create(network, places);
    document.querySelectorAll(".cities button").forEach((b) => b.addEventListener("click", () => setCity(b.dataset.city)));
    $("#rain").addEventListener("input", (ev) => { st.rain = +ev.target.value; update(); });
    $("#soil").addEventListener("change", (ev) => { st.soil = +ev.target.value; update(); });
    $("#tide").addEventListener("change", (ev) => { st.tide = ev.target.value; update(); });
    $("#river").addEventListener("change", (ev) => { st.river = ev.target.value; update(); });
    $("#drains").addEventListener("input", (ev) => { st.drains[st.sel] = +ev.target.value - (reports[st.sel] || 0); update(); });
    $("#tiles").addEventListener("click", (ev) => { const b = ev.target.closest("[data-w]"); if (b) { st.sel = b.dataset.w; update(); } });
    $("#gauge-chips").addEventListener("click", (ev) => { const b = ev.target.closest("[data-g]"); if (b) { gaugeSel = b.dataset.g; renderChips(); } });
    $("#reset").addEventListener("click", () => { reports = {}; try { localStorage.removeItem("fw-reports"); } catch (e) { /* storage off */ } setCity(st.city); });
    $("#report-form").addEventListener("submit", (ev) => {
      ev.preventDefault();
      const id = $("#report-ward").value, step = +$("#report-kind").value;
      reports[id] = (reports[id] || 0) + step;
      try { localStorage.setItem("fw-reports", JSON.stringify(reports)); } catch (e) { /* storage off */ }
      st.sel = id;
      update();
      const r = rows.find((x) => x.id === id);
      $("#toast").textContent = `Thank you. ${r.name} now shows ${r.drains}% of drains blocked and a ${pct(r.risk)}% chance of flooding.`;
    });
    setCity("lagos");
  })).catch(() => { $("#detail").innerHTML = "<p>Could not load the model. Open the site through a web server.</p>"; });
})();
