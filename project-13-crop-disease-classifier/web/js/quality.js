(function (root) {
  function check(data, w, h) {
    let sum = 0, green = 0;
    const g = new Float32Array(w * h);
    for (let i = 0, p = 0; i < data.length; i += 4, p++) {
      const r = data[i], gr = data[i + 1], b = data[i + 2];
      const y = 0.299 * r + 0.587 * gr + 0.114 * b;
      g[p] = y;
      sum += y;
      if (gr > r * 0.95 && gr > b * 1.05 && gr > 40) green++;
    }
    let lsum = 0, lsq = 0, n = 0;
    for (let y = 1; y < h - 1; y++) {
      for (let x = 1; x < w - 1; x++) {
        const k = y * w + x;
        const l = g[k - 1] + g[k + 1] + g[k - w] + g[k + w] - 4 * g[k];
        lsum += l; lsq += l * l; n++;
      }
    }
    const mean = lsum / n;
    return { brightness: sum / (w * h), sharpness: lsq / n - mean * mean, green: green / (w * h) };
  }

  function warnings(q) {
    const out = [];
    if (q.brightness < 55) out.push("warnDark");
    else if (q.brightness > 215) out.push("warnBright");
    if (q.sharpness < 40) out.push("warnBlur");
    if (q.green < 0.12) out.push("warnLeaf");
    return out;
  }

  const api = { check, warnings };
  if (typeof module !== "undefined") module.exports = api;
  else root.Quality = api;
})(this);
