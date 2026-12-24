(function () {
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const SIZE = 224, UNSURE = 0.5;
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* storage off */ } },
  };

  let lang = store.get("oko-lang", "en"), crop = "any", model = null, ADV = null, METRICS = null, last = null, lastMs = null;
  let history = store.get("oko-history", []);
  const t = (k) => (I18N[lang] && I18N[lang][k]) || I18N.en[k] || k;

  function applyLang() {
    document.documentElement.lang = lang === "pcm" ? "pcm" : "en";
    document.querySelectorAll("[data-t]").forEach((el) => { el.textContent = t(el.dataset.t); });
    document.querySelectorAll("[data-lang]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
    setNet();
    renderStats();
    if (last) renderResult(last);
    renderHistory();
  }

  function setNet() {
    const el = $("#net");
    el.textContent = navigator.onLine ? t("offlineReady") : t("offline");
    el.classList.toggle("off", !navigator.onLine);
  }

  function square(src) {
    const w = src.width, h = src.height;
    const c = document.createElement("canvas");
    c.width = SIZE; c.height = SIZE;
    const ctx = c.getContext("2d", { willReadFrequently: true });
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(src, 0, 0, w, h, 0, 0, SIZE, SIZE);
    const v = $("#view"), vctx = v.getContext("2d"), k = Math.min(v.width / w, v.height / h);
    vctx.fillStyle = "#eceee9";
    vctx.fillRect(0, 0, v.width, v.height);
    vctx.imageSmoothingQuality = "high";
    vctx.drawImage(src, (v.width - w * k) / 2, (v.height - h * k) / 2, w * k, h * k);
    return { canvas: c, pixels: ctx.getImageData(0, 0, SIZE, SIZE) };
  }

  function thumb() {
    const c = document.createElement("canvas");
    c.width = c.height = 72;
    c.getContext("2d").drawImage($("#view"), 0, 0, 72, 72);
    return c.toDataURL("image/jpeg", 0.7);
  }

  function restrict(probs) {
    if (crop === "any") return probs;
    const p = probs.map((v, i) => (ADV.advice[ADV.classes[i]].crop === crop ? v : 0));
    const s = p.reduce((a, b) => a + b, 0) || 1;
    return p.map((v) => v / s);
  }

  async function run(source) {
    $("#empty").hidden = true;
    $("#out").hidden = false;
    $("#verdict").innerHTML = `<span class="chip wait">${esc(t("checking"))}</span>`;
    $("#scanline").classList.add("on");
    const { canvas, pixels } = square(source);
    const q = Quality.check(pixels.data, SIZE, SIZE);
    await new Promise((r) => setTimeout(r, 30));
    if (!model) {
      model = await tf.loadGraphModel("model/model.json");
      tf.tidy(() => model.predict(tf.zeros([1, SIZE, SIZE, 3])));
    }
    const t0 = performance.now();
    const raw = tf.tidy(() => {
      const x = tf.browser.fromPixels(canvas).toFloat().expandDims(0);
      const y = model.predict(x);
      return (Array.isArray(y) ? y[0] : y).dataSync();
    });
    lastMs = performance.now() - t0;
    const probs = restrict(Array.from(raw));
    const order = probs.map((p, i) => [p, i]).sort((a, b) => b[0] - a[0]);
    last = { top: ADV.classes[order[0][1]], p: order[0][0], order: order.slice(0, 3).map(([p, i]) => [ADV.classes[i], p]), warn: Quality.warnings(q), q };
    $("#scanline").classList.remove("on");
    renderResult(last);
    renderStats();
    history.unshift({ top: last.top, p: last.p, img: thumb(), when: Date.now(), unsure: last.p < UNSURE });
    history = history.slice(0, 8);
    store.set("oko-history", history);
    renderHistory();
    if (window.innerWidth < 900) $("#result").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function renderResult(r) {
    const unsure = r.p < UNSURE;
    const a = ADV.advice[r.top], L = a[lang] || a.en;
    $("#warn").hidden = !r.warn.length;
    $("#warn").innerHTML = r.warn.map((w) => `<div>${esc(t(w))}</div>`).join("");
    const kind = unsure ? "unsure" : a.kind;
    const chip = { healthy: t("healthy"), disease: t("disease"), pest: t("pest"), alert: t("alert"), unsure: t("unsure") }[kind];
    $("#verdict").innerHTML = `<span class="chip ${kind}">${esc(chip)}</span><h2>${esc(unsure ? t("unsure") : L.name)}</h2>${unsure ? `<p>${esc(t("unsureText"))}</p>` : ""}`;
    $("#confv").textContent = `${Math.round(r.p * 100)}%`;
    const bar = $("#confbar");
    bar.style.width = `${Math.round(r.p * 100)}%`;
    bar.className = kind;
    $("#others").innerHTML = `<div class="lbl">${esc(t("others"))}</div>` + r.order.slice(unsure ? 0 : 1).map(([c, p]) => {
      const o = ADV.advice[c][lang] || ADV.advice[c].en;
      return `<div class="opt"><span>${esc(o.name)}</span><span class="mini"><i style="width:${Math.max(2, Math.round(p * 100))}%"></i></span><b>${Math.round(p * 100)}%</b></div>`;
    }).join("");
    $("#advice").innerHTML = unsure ? "" : `
      <div class="blk"><h3>${esc(t("what"))}</h3><p>${esc(L.what)}</p></div>
      <div class="blk now"><h3>${esc(t("now"))}</h3><ol>${L.now.map((s) => `<li>${esc(s)}</li>`).join("")}</ol></div>
      <div class="blk"><h3>${esc(t("prevent"))}</h3><ul>${L.prevent.map((s) => `<li>${esc(s)}</li>`).join("")}</ul></div>`;
  }

  function renderHistory() {
    $("#history-box").hidden = !history.length;
    $("#history").innerHTML = history.map((h) => {
      const a = ADV && ADV.advice[h.top];
      const name = h.unsure ? t("unsure") : a ? (a[lang] || a.en).name : h.top;
      const kind = h.unsure ? "unsure" : a ? a.kind : "";
      return `<div class="h"><img src="${h.img}" alt=""><div><b>${esc(name)}</b><span class="chip ${kind}">${Math.round(h.p * 100)}%</span></div></div>`;
    }).join("");
  }

  function renderStats() {
    if (!METRICS) return;
    const m = METRICS[METRICS.main], tl = (METRICS.tflite || {}).int8 || {};
    const items = [
      [`${(m.accuracy * 100).toFixed(1)}%`, t("acc")],
      [`${(m.cassava_mosaic.recall * 100).toFixed(0)}%`, t("cmd")],
      [`${(m.maize_fall_armyworm.recall * 100).toFixed(0)}%`, t("faw")],
      [tl.size_kb ? `${(tl.size_kb / 1024).toFixed(1)} MB` : "", t("size")],
    ];
    if (lastMs) items.push([`${Math.round(lastMs)} ms`, t("speed")]);
    $("#stats").innerHTML = items.filter((i) => i[0]).map(([v, k]) => `<div class="stat"><b>${esc(v)}</b><span>${esc(k)}</span></div>`).join("");
  }

  function fromFile(file) {
    if (!file) return;
    const done = (src) => run(src).catch((e) => { console.error(e); $("#verdict").innerHTML = `<p>${esc(String(e.message || e))}</p>`; });
    if (window.createImageBitmap) createImageBitmap(file, { imageOrientation: "from-image" }).then(done, () => viaImg(file, done));
    else viaImg(file, done);
  }
  function viaImg(file, done) {
    const img = new Image();
    img.onload = () => done(img);
    img.src = URL.createObjectURL(file);
  }

  async function init() {
    applyLang();
    ADV = await (await fetch("data/advice.json")).json();
    try { METRICS = await (await fetch("data/metrics.json")).json(); } catch (e) { METRICS = null; }
    renderStats();
    renderHistory();
    const ex = ADV.classes.filter((c) => c !== "cassava_green_mottle").map((c) => `${c}_1`);
    $("#examples").innerHTML = ex.map((f) => `<button type="button" data-ex="${f}" aria-label="Example"><img src="samples/${f}.jpg" alt="" loading="lazy"></button>`).join("");
    $("#examples").addEventListener("click", (e) => {
      const b = e.target.closest("[data-ex]");
      if (!b) return;
      const img = new Image();
      img.onload = () => run(img);
      img.src = `samples/${b.dataset.ex}.jpg`;
    });
    ["#camera", "#gallery"].forEach((id) => $(id).addEventListener("change", (e) => { fromFile(e.target.files[0]); e.target.value = ""; }));
    $("#crop").addEventListener("click", (e) => {
      const b = e.target.closest("[data-crop]");
      if (!b) return;
      crop = b.dataset.crop;
      document.querySelectorAll("[data-crop]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    });
    document.querySelectorAll("[data-lang]").forEach((b) => b.addEventListener("click", () => { lang = b.dataset.lang; store.set("oko-lang", lang); applyLang(); }));
    $("#clear").addEventListener("click", () => { history = []; store.set("oko-history", history); renderHistory(); });
    window.addEventListener("online", setNet);
    window.addEventListener("offline", setNet);
    tf.ready().then(() => tf.loadGraphModel("model/model.json")).then((m) => { model = m; tf.tidy(() => m.predict(tf.zeros([1, SIZE, SIZE, 3]))); }).catch(() => {});
    if ("serviceWorker" in navigator && location.protocol !== "file:") navigator.serviceWorker.register("sw.js").catch(() => {});
  }
  init();
})();
