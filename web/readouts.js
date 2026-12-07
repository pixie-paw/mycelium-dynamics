// readouts.js: two numbers that say how pleasant the pattern is likely to be, worked out
// from what the page already gets (the model isn't touched).
//
// Complexity (fractal dimension), by box counting: cover the floor with boxes of 2, 4, 8 ... 64 cm,
// count how many boxes have a hypha in them, and see how fast that count grows as the boxes get
// smaller. A straight line gives 1, a completely filled floor gives 2. Research on "fractal
// fluency" (Richard Taylor and colleagues) finds people like natural patterns around 1.3 to 1.5 best.
//
// Coverage: the share of 4 cm cells of the floor (minus the stones) that have a hypha in them.
// Around a third to a half leaves the empty space that keeps the floor from reading as noise.

(function () {
  const SIZES = [0.02, 0.04, 0.08, 0.16, 0.32, 0.64];   // box sizes in metres
  const D_GOOD = [1.3, 1.5], C_GOOD = [0.3, 0.5];

  function measure(f, L) {
    if (!f || f.ns < 20) return null;
    const sets = SIZES.map(() => new Set());
    const seg = f.seg;
    const add = (x, y) => {
      for (let k = 0; k < SIZES.length; k++) {
        const s = SIZES[k];
        sets[k].add(Math.floor(x / s) * 4096 + Math.floor(y / s));
      }
    };
    for (let i = 0; i < f.ns; i++) {
      const o = i * 6, x1 = seg[o], y1 = seg[o + 1], x2 = seg[o + 2], y2 = seg[o + 3];
      const n = Math.max(1, Math.ceil(Math.hypot(x2 - x1, y2 - y1) / 0.01));   // a sample every cm
      for (let j = 0; j <= n; j++) add(x1 + (x2 - x1) * j / n, y1 + (y2 - y1) * j / n);
    }
    // slope of log(count) against log(1 / box size), a least squares line
    const xs = SIZES.map(s => Math.log(1 / s)), ys = sets.map(s => Math.log(s.size));
    const mx = xs.reduce((a, b) => a + b) / xs.length, my = ys.reduce((a, b) => a + b) / ys.length;
    let num = 0, den = 0;
    for (let k = 0; k < xs.length; k++) { num += (xs[k] - mx) * (ys[k] - my); den += (xs[k] - mx) ** 2; }
    const stoneArea = L.stones.length * Math.PI * L.stone_r ** 2;
    // 4 cm cells: about the size of a gap you can still see as empty floor from standing height
    const cells = (L.width * L.depth - stoneArea) / (SIZES[1] ** 2);
    return { d: num / den, cover: Math.min(1, sets[1].size / cells) };
  }

  const el = document.getElementById("readouts");
  const tag = (v, [lo, hi]) => v < lo ? "low" : v > hi ? "high" : "good";
  const word = { low: "below the sweet spot", high: "above the sweet spot", good: "in the sweet spot" };

  function show(r) {
    if (!el) return;
    if (!r) { el.innerHTML = `<span class="ro">Complexity –</span><span class="ro">Coverage –</span>`; return; }
    const td = tag(r.d, D_GOOD), tc = tag(r.cover, C_GOOD);
    el.innerHTML =
      `<span class="ro ${td}" title="Fractal dimension, by box counting. 1 is a single line, 2 is a filled floor. People tend to like 1.3 to 1.5 best (Richard Taylor's research on fractal fluency). Raise it with shorter branches, more side branches and more wiggle, lower it with longer, straighter branches.">` +
        `Complexity <b>${r.d.toFixed(2)}</b> <small>${word[td]} (1.3–1.5)</small></span>` +
      `<span class="ro ${tc}" title="How much of the floor has hyphae on it (in 4 cm cells, about the smallest gap you still see as empty floor). A third to a half leaves enough empty space. Lower it with more die-back or fewer max tips.">` +
        `Coverage <b>${Math.round(r.cover * 100)}%</b> <small>${word[tc]} (30–50%)</small></span>`;
  }

  window.Readouts = { measure, show };
})();
