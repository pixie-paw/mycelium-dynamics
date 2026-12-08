// filament.js: the "Filament" look. Same mycelium, same physics, only drawn differently.
//
// Inspired by fine line drawings of growth: every hypha is a hairline, a thick hypha (a cord or a vein)
// becomes a bundle of parallel hairlines instead of one fat line, and every hypha that ends gets a small
// bead at its end. The lines are see-through, so where many of them run together the bundle gets brighter
// by itself, the way a drawing gets darker where you draw many lines over each other. No glow.
//
// It works in v1, v3 and v4 (the "Look" switch in the top bar). These settings only change the drawing, so
// they stay in the browser and never go to Python.
// For TouchDesigner: the lines are a Line MAT with low alpha (or instanced thin quads), the beads are points
// at the ends of the hyphae (the leaves of the tree) drawn as small sprites.

(function () {
  const KEY = "mycelium-dynamics-filament";
  const PARAMS = [
    { id: "strands", label: "Hairlines per mm", min: 0.5, max: 6, step: 0.5, value: 2.5, hint: "How many hairlines a hypha gets per mm of its thickness. Thick veins become bundles of many fine lines." },
    { id: "spacing", label: "Bundle spread", min: 0.3, max: 3, step: 0.1, value: 1.0, unit: "px", hint: "The space between the hairlines of one bundle." },
    { id: "line", label: "Line width", min: 0.25, max: 2, step: 0.05, value: 0.5, unit: "px", hint: "How thick one hairline is drawn." },
    { id: "alpha", label: "Line opacity", min: 0.05, max: 1, step: 0.05, value: 0.4, hint: "How see-through each line is. Lower makes single lines faint and bundles stand out." },
    { id: "beads", label: "Beads at the ends", type: "toggle", value: true, hint: "A small dot where every hypha ends." },
    { id: "bead", label: "Bead size", min: 0.5, max: 4, step: 0.1, value: 1.4, unit: "px", hint: "How big the dot at the end of a hypha is." },
    { id: "bead_alpha", label: "Bead opacity", min: 0.1, max: 1, step: 0.05, value: 0.9, hint: "How see-through the beads are." },
  ];
  const values = {};
  const saved = JSON.parse(localStorage.getItem(KEY) || "{}");
  for (const p of PARAMS) values[p.id] = p.id in saved ? saved[p.id] : p.value;

  const WHITE = [240, 236, 226], SIG = [240, 140, 70];

  // draws the hyphae (not the floor, stones or zones: app.js does those)
  function render(ctx, f, S) {
    if (!f) return;
    const seg = f.seg, v = values, sp = v.spacing;
    const plain = new Path2D(), hot = new Path2D();
    const parents = new Set(), q = x => Math.round(x * 4000);
    for (let i = 0; i < f.ns; i++) {
      const o = i * 6;
      const x1 = seg[o] * S, y1 = seg[o + 1] * S, x2 = seg[o + 2] * S, y2 = seg[o + 3] * S;
      parents.add(q(seg[o]) * 100003 + q(seg[o + 1]));
      const path = seg[o + 5] > 0.25 ? hot : plain;
      // a thick hypha becomes a bundle of n hairlines next to each other
      const n = Math.max(1, Math.min(9, Math.round(seg[o + 4] * v.strands)));
      if (n === 1) { path.moveTo(x1, y1); path.lineTo(x2, y2); continue; }
      const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy) || 1, nx = -dy / L * sp, ny = dx / L * sp;
      for (let k = 0; k < n; k++) {
        const t = k - (n - 1) / 2;
        path.moveTo(x1 + nx * t, y1 + ny * t); path.lineTo(x2 + nx * t, y2 + ny * t);
      }
    }
    ctx.lineCap = "round"; ctx.lineWidth = v.line;
    ctx.strokeStyle = `rgba(${WHITE},${v.alpha})`; ctx.stroke(plain);
    ctx.strokeStyle = `rgba(${SIG},${Math.min(1, v.alpha * 1.6)})`; ctx.stroke(hot);

    // beads: where a hypha ends (a point that isn't the start of any other piece of hypha)
    if (v.beads) {
      const beads = new Path2D(), r = v.bead;
      for (let i = 0; i < f.ns; i++) {
        const o = i * 6;
        if (parents.has(q(seg[o + 2]) * 100003 + q(seg[o + 3]))) continue;
        const x = seg[o + 2] * S, y = seg[o + 3] * S;
        beads.moveTo(x + r, y); beads.arc(x, y, r, 0, 6.2832);
      }
      ctx.fillStyle = `rgba(${WHITE},${v.bead_alpha})`; ctx.fill(beads);
    }
  }

  // the settings, in the same style as the other groups (built by app.js's row())
  function panel(row) {
    const box = document.createElement("section"); box.className = "key look";
    box.innerHTML = `<h2>Filament look</h2><div class="group-note">Only changes how it's drawn: hairlines, bundles for thick hyphae and beads where hyphae end.</div>`;
    for (const p of PARAMS) box.appendChild(row(p, null, (pp, x) => { values[pp.id] = x; localStorage.setItem(KEY, JSON.stringify(values)); }, values));
    return box;
  }

  window.Filament = { render, panel, values, PARAMS };
})();
