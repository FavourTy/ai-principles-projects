(function () {
  const TICK = '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5 9-10"/></svg>';
  const ICONS = {
    refer: '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3 2 20h20L12 3z"/><path d="M12 10v4M12 17v.5"/></svg>',
    test: '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3"/><path d="M7.5 15h9"/></svg>',
    treat: '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5 9-10"/></svg>',
    unclear: '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6V14M12 17v.5"/></svg>'
  };
  const WORDS = ["No signs", "Weak", "Some signs", "Strong"];
  const DISEASES = [["lassa_fever", "Lassa fever", "#B42318"], ["typhoid", "Typhoid", "#D9962E"], ["malaria", "Malaria", "#1D7A3A"]];
  const NAMES = { pcr_test: "PCR test", rdt: "Rapid test (RDT)", microscopy: "Microscopy", blood_culture: "Blood culture", mosquito_bite: "Mosquito bites" };
  const EXAMPLES = [
    ["Lassa fever", { age: 34, days: 6, temp: 38.9, rdt: "negative", antimalarial: "no", symptoms: ["headache", "weakness", "sore_throat", "vomiting", "bleeding", "rats_exposure"] }],
    ["Malaria", { age: 24, days: 3, temp: 38.6, rdt: "positive", antimalarial: "not_given", symptoms: ["chills_sweats", "headache", "muscle_pain"] }],
    ["Typhoid", { age: 27, days: 7, temp: 38.4, rdt: "negative", antimalarial: "not_given", symptoms: ["abdominal_pain", "constipation", "headache"] }],
    ["Severe malaria", { age: 3, days: 2, temp: 39.4, rdt: "positive", antimalarial: "not_given", symptoms: ["vomiting", "fits"] }],
    ["No test yet", { age: 30, days: 2, temp: 38.2, rdt: "not_done", antimalarial: "not_given", symptoms: ["headache"] }]
  ];

  const $ = s => document.querySelector(s);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  let fc, kb, rulesById, emptyHtml, lastResult = null;

  function waves(w, h, n, flip) {
    let d = "";
    for (let i = 0; i < n; i++) {
      const t = i / (n - 1);
      const y0 = h * (0.15 + 0.75 * t), x3 = w * (0.45 + 0.5 * t);
      d += `<path d="M0 ${y0.toFixed(1)} C${(w * 0.35).toFixed(1)} ${(h * (0.05 + 0.9 * t)).toFixed(1)} ${(w * (0.55 + 0.1 * t)).toFixed(1)} ${(h * (0.95 - 0.7 * t)).toFixed(1)} ${x3.toFixed(1)} 0"/>`;
    }
    const tr = flip ? ` transform="rotate(180 ${w / 2} ${h / 2})"` : "";
    return `<svg aria-hidden="true" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" fill="none" stroke="#66BEFF" stroke-width="1.2" opacity="0.85"><g${tr}>${d}</g></svg>`;
  }

  function label(atom) {
    if (NAMES[atom]) return NAMES[atom];
    if (kb.labels[atom]) return kb.labels[atom];
    const input = kb.inputs.find(i => i.id === atom);
    return input ? input.label : atom.replace(/_/g, " ").replace(/^./, c => c.toUpperCase());
  }

  function buildForm() {
    $("#numbers").innerHTML = kb.numbers.map(n =>
      `<label class="field-wrap">${esc(n.label)}${n.unit === "°C" ? " (°C)" : ""}<input class="field" type="number" inputmode="decimal" step="${n.id === "temp" ? "0.1" : "1"}" min="0" max="${n.id === "temp" ? 45 : 120}" name="${n.id}" placeholder="${n.id === "temp" ? "e.g. 38.5" : "0"}"></label>`).join("");
    document.querySelectorAll(".chips[data-group]").forEach(box => {
      box.innerHTML = kb.inputs.filter(i => i.group === box.dataset.group).map(i =>
        `<label class="chip"><input type="checkbox" name="symptoms" value="${i.id}"><span class="box">${TICK}</span>${esc(i.label)}</label>`).join("");
    });
    $("#choices").innerHTML = kb.choices.map(c =>
      `<label class="field-wrap">${esc(c.label)}<select class="field" name="${c.id}">${c.options.map(o => `<option value="${o.value}">${esc(o.label)}</option>`).join("")}</select></label>`).join("");
    $("#examples").insertAdjacentHTML("beforeend", EXAMPLES.map((e, i) => `<button type="button" data-ex="${i}">${esc(e[0])}</button>`).join(""));
    document.querySelectorAll(".chip input").forEach(inp => inp.addEventListener("change", () => inp.closest(".chip").classList.toggle("on", inp.checked)));
  }

  function readForm() {
    const f = $("#form");
    const p = { symptoms: Array.from(f.querySelectorAll('input[name="symptoms"]:checked')).map(i => i.value) };
    kb.numbers.forEach(n => { const v = f.elements[n.id].value; if (v !== "") p[n.id] = Number(v); });
    kb.choices.forEach(c => { p[c.id] = f.elements[c.id].value; });
    return p;
  }

  function fillForm(p) {
    const f = $("#form");
    kb.numbers.forEach(n => { f.elements[n.id].value = p[n.id] !== undefined ? p[n.id] : ""; });
    kb.choices.forEach(c => { f.elements[c.id].value = p[c.id] || c.options[0].value; });
    f.querySelectorAll('input[name="symptoms"]').forEach(i => {
      i.checked = (p.symptoms || []).includes(i.value);
      i.closest(".chip").classList.toggle("on", i.checked);
    });
  }

  function whyList(r) {
    const has = new Set(r.why);
    return r.why.filter(f => !(f === "temp_raised" && has.has("temp_38_plus")) && !(f === "reported_fever" && (has.has("temp_raised") || has.has("temp_38_plus"))));
  }

  function proofHtml(node) {
    if (node.given) return `<li><span class="given">✓ ${esc(label(node.fact))}</span> <span class="note" style="display:inline">(from the form)</span></li>`;
    return `<li><b>${esc(label(node.fact))}</b><span class="r" title="${esc(rulesById[node.rule].text)}">${node.rule}</span><ul>${node.because.map(proofHtml).join("")}</ul></li>`;
  }

  function renderResult(r, p) {
    const d = fc.decisions[r.decision];
    const box = $("#result");
    box.className = `card result ${d.level}`;
    const bars = DISEASES.map(([id, name, colour]) => {
      const lvl = r.likelihood[id];
      const col = lvl === 3 ? colour : lvl === 2 ? "#D9962E" : "#66BEFF";
      const segs = [0, 1, 2].map(i => `<i class="${i < lvl ? "f" : ""}" style="${i < lvl ? `background:${col};animation-delay:${0.3 + i * 0.15}s` : ""}"></i>`).join("");
      return `<span class="name">${name}</span><span class="bars">${segs}</span><span class="word" style="${lvl === 3 ? `color:${colour}` : ""}">${WORDS[lvl]}</span>`;
    }).join("");
    const also = r.also.map(id => fc.decisions[id]).filter(x => x.level !== d.level || x.id !== d.id);
    const alsoHtml = also.length ? `<div class="also"><b>Also:</b> ${also.map(x => `${esc(x.title)}. ${esc(x.status)}.`).join(" ")}</div>` : "";
    const why = whyList(r);
    const whyHtml = why.length ? why.map(f => `<li><span class="dot"></span>${esc(label(f))}${f === "temp_38_plus" && p.temp ? ` (${p.temp} °C)` : ""}${f === "fever_3_to_21_days" || f === "prolonged_fever" ? ` (${p.days} days)` : ""}</li>`).join("") : `<li><span class="dot"></span>None of the rules for the three fevers were met.</li>`;
    const steps = r.plan_text.map((t, i) => `<li><span class="num">${i + 1}</span>${esc(t)}</li>`).join("");
    const whyNot = Object.entries(r.why_not).filter(([, v]) => v).map(([dis, [rule, gap]]) =>
      `<li><b>${esc(label(dis))}:</b> still needs ${gap.map(g => esc(label(g).toLowerCase())).join(" and ")} <span class="note" style="display:inline">(rule ${rule})</span></li>`).join("");
    box.innerHTML = `
      <div class="head"><div class="icon">${ICONS[d.level]}</div><div><div class="status">${esc(d.status)}</div><div class="title">${esc(d.title)}</div></div></div>
      <div class="body">
        <p class="summary">${esc(d.summary)}</p>
        ${alsoHtml}
        <div><h2 style="font-size:15px">How likely is each</h2><div class="meter" style="margin-top:12px">${bars}</div></div>
        <div class="two-col">
          <div><h2 style="font-size:15px">Why</h2><ul class="list">${whyHtml}</ul></div>
          <div><h2 style="font-size:15px">Do next</h2><ol class="list">${steps}</ol></div>
        </div>
        ${whyNot ? `<div class="whynot"><h2 style="font-size:15px">Why not the others</h2><ul class="list">${whyNot}</ul></div>` : ""}
      </div>`;
    const dec = $("#decided");
    dec.hidden = false;
    const ruleTags = r.rules_used.map(id => `<span class="tag rule" title="${esc(rulesById[id].text)}">${id} ${esc(label(rulesById[id].then))}</span>`).join("");
    const mainRule = r.rules_used.find(id => id.startsWith("R")) || r.rules_used[0];
    dec.innerHTML = `
      <h2>How it decided</h2>
      <div class="tagrow"><span>Facts</span><span class="tags">${r.facts.map(f => `<span class="tag">${esc(label(f))}</span>`).join("") || '<span class="tag">None</span>'}</span></div>
      <div class="tagrow"><span>Rules used</span><span class="tags">${ruleTags || '<span class="tag">None fired for an answer</span>'}</span></div>
      ${mainRule ? `<pre class="code">${esc(mainRule)}: ${esc(logicText(rulesById[mainRule]))}</pre>` : ""}
      <a href="#how" style="font-size:14px;font-weight:700">See every step →</a>`;
  }

  function renderHow(r) {
    $("#trace").innerHTML = r.trace.length ? r.trace.map(([rule, prem, concl]) =>
      `<li><span class="rid">${rule}</span><span>${prem.map(x => esc(label(x))).join(" + ")} <span class="arrow">→</span> <b>${esc(label(concl))}</b></span></li>`).join("")
      : '<li><span></span><span class="arrow">No rule fired. The facts were not enough for any conclusion.</span></li>';
    $("#proof").innerHTML = r.proof ? `<ul class="tree">${proofHtml(r.proof)}</ul>` : "No proof: the answer is the default, look for another cause.";
    $("#proof").className = r.proof ? "" : "note";
    const goals = Array.from(new Set([r.decision].concat(r.also).flatMap(id => fc.decisions[id].goals)));
    const init = ["at_clinic"].concat(r.facts.includes("rdt_positive") || r.facts.includes("rdt_negative") ? ["rdt_done"] : []);
    $("#pddl").textContent = `(define (problem patient) (:domain fevercheck)\n  (:init ${init.map(x => `(${x})`).join(" ")})\n  (:goal (and ${goals.map(x => `(${x})`).join(" ")})))\n\n; plan found:\n${r.plan.map((a, i) => `; ${i + 1}. (${a})`).join("\n")}`;
    document.querySelectorAll("#rule-rows tr").forEach(tr => tr.classList.toggle("fired", r.trace.some(t => t[0] === tr.dataset.rule)));
    drawGraph(new Set(r.facts));
  }

  function logicText(rule) {
    const term = t => typeof t === "string" ? t : t.any ? `(${t.any.join(" ∨ ")})` : `(any ${t.any_graph[1].replace("_", " ")} of ${t.any_graph[0]})`;
    return `${rule.if.map(term).join(" ∧ ")} ⇒ ${rule.then}`;
  }

  function buildRules() {
    $("#rule-rows").innerHTML = kb.rules.map(r =>
      `<tr data-rule="${r.id}"><td class="rid">${r.id}</td><td>${esc(r.text)}<div class="logic">${esc(logicText(r))}</div></td><td><span class="src" title="${esc(kb.sources[r.source])}">${r.source}</span></td></tr>`).join("");
    $("#sources").innerHTML = Object.entries(kb.sources).map(([k, v]) => `<li><b>${k}</b>: ${esc(v)}</li>`).join("");
  }

  function drawGraph(ticked) {
    const W = 960, diseases = ["lassa_fever", "malaria", "typhoid"];
    const edges = kb.graph.filter(([s, p]) => diseases.includes(s) && ["has_sign", "spread_by", "confirmed_by"].includes(p));
    const left = Array.from(new Set(edges.filter(e => e[1] !== "confirmed_by").map(e => e[2])));
    const right = Array.from(new Set(edges.filter(e => e[1] === "confirmed_by").map(e => e[2])));
    const H = Math.max(left.length * 34 + 60, 420);
    const pos = {};
    left.forEach((n, i) => (pos[n] = [150, 40 + i * ((H - 80) / (left.length - 1))]));
    diseases.forEach((n, i) => (pos[n] = [520, 90 + i * ((H - 180) / 2)]));
    right.forEach((n, i) => (pos[n] = [830, 110 + i * ((H - 220) / (right.length - 1))]));
    const parents = { lassa_fever: kb.graph.find(t => t[0] === "lassa_fever" && t[1] === "is_a")[2], malaria: "parasitic_disease", typhoid: "bacterial_disease" };
    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Knowledge graph of signs, diseases and tests">`;
    edges.forEach(([s, p, o]) => {
      const [x1, y1] = pos[s], [x2, y2] = pos[o];
      const hot = ticked.has(o);
      const mx = (x1 + x2) / 2;
      svg += `<path d="M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2} ${y2}" fill="none" stroke="${hot ? "#1E323F" : "#CFE6F5"}" stroke-width="${hot ? 1.8 : 1.2}" ${p === "spread_by" ? 'stroke-dasharray="5 5"' : ""}/>`;
    });
    left.forEach(n => {
      const [x, y] = pos[n], hot = ticked.has(n), t = label(n);
      const w = Math.min(230, t.length * 7 + 28);
      svg += `<g><rect x="${x - w / 2}" y="${y - 13}" width="${w}" height="26" rx="13" fill="${hot ? "#1E323F" : "#E8F6FF"}" stroke="${hot ? "#1E323F" : "#CFE6F5"}"/><text x="${x}" y="${y + 4.5}" text-anchor="middle" font-size="12" font-weight="${hot ? 700 : 500}" fill="${hot ? "#FFFFFF" : "#1E323F"}">${esc(t)}</text></g>`;
    });
    diseases.forEach(n => {
      const [x, y] = pos[n];
      svg += `<g><rect x="${x - 80}" y="${y - 30}" width="160" height="60" rx="16" fill="#AAE3FF"/><text x="${x}" y="${y - 2}" text-anchor="middle" font-size="16" font-weight="900" fill="#1E323F">${esc(label(n))}</text><text x="${x}" y="${y + 16}" text-anchor="middle" font-size="11" fill="#4A5C68">is a ${esc(parents[n].replace(/_/g, " "))}</text></g>`;
    });
    right.forEach(n => {
      const [x, y] = pos[n], t = label(n);
      svg += `<g><rect x="${x - 70}" y="${y - 15}" width="140" height="30" rx="10" fill="#FFF0D6"/><text x="${x}" y="${y + 4.5}" text-anchor="middle" font-size="12" font-weight="700" fill="#8A5300">${esc(t)}</text></g>`;
    });
    svg += `<text x="150" y="${H - 4}" text-anchor="middle" font-size="11" fill="#4A5C68">has sign ── · spread by - - -</text><text x="830" y="${H - 4}" text-anchor="middle" font-size="11" fill="#4A5C68">confirmed by</text></svg>`;
    $("#graph").innerHTML = svg;
  }

  function run(scroll) {
    const p = readForm();
    const r = fc.assess(p);
    lastResult = r;
    renderResult(r, p);
    renderHow(r);
    if (scroll && window.matchMedia("(max-width: 960px)").matches) $("#result").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function reveal() {
    const items = document.querySelectorAll(".reveal");
    if (!("IntersectionObserver" in window)) { items.forEach(i => i.classList.add("in")); return; }
    const io = new IntersectionObserver(entries => entries.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { threshold: 0.12 });
    items.forEach(i => io.observe(i));
  }

  function navSpy() {
    const links = Array.from(document.querySelectorAll(".topbar nav a"));
    const secs = links.map(a => document.querySelector(a.getAttribute("href")));
    window.addEventListener("scroll", () => {
      let idx = 0;
      secs.forEach((s, i) => { if (s.getBoundingClientRect().top < 140) idx = i; });
      links.forEach((a, i) => a.classList.toggle("active", i === idx));
    }, { passive: true });
  }

  document.querySelectorAll("[data-waves]").forEach(el => {
    const [w, h, n, flip] = el.dataset.waves.split(",");
    el.innerHTML = waves(+w, +h, +n, flip === "flip");
  });
  reveal();
  navSpy();

  fetch("data/knowledge.json").then(res => res.json()).then(data => {
    kb = data;
    emptyHtml = $("#result").innerHTML;
    fc = FeverCheckEngine.create(kb);
    rulesById = {};
    kb.rules.forEach(r => (rulesById[r.id] = r));
    buildForm();
    buildRules();
    drawGraph(new Set());
    $("#form").addEventListener("submit", e => { e.preventDefault(); run(true); });
    $("#form").addEventListener("change", () => { if (lastResult) run(false); });
    $("#examples").addEventListener("click", e => {
      const b = e.target.closest("button[data-ex]");
      if (!b) return;
      fillForm(EXAMPLES[+b.dataset.ex][1]);
      run(true);
    });
    $("#clear").addEventListener("click", () => {
      fillForm({ symptoms: [] });
      lastResult = null;
      $("#result").className = "card result unclear";
      $("#result").innerHTML = emptyHtml;
      $("#decided").hidden = true;
    });
  }).catch(() => {
    $("#result").innerHTML = '<div class="empty"><b>Could not load the rules.</b><br>Open this site through a web server, not as a file.</div>';
  });
})();
