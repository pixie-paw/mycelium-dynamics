// pointcloud.js: the second view. Same mycelium, same physics, drawn like a LiDAR scan.
//
// Every hypha becomes a trail of fine dots instead of a line. Thick cords get more dots, thin hyphae
// only a sparse dust, and every dot sits a little off the hypha (like the noise in a real scan).
// A scan line sweeps across the floor: dots light up when it passes and slowly fade back to a dim
// level until it comes round again. Plain square dots, no glow.
//
// The dots don't flicker: each segment of hypha always gets the same dots, because their random
// positions come from a seed made of the segment's coordinates.
//
// These settings only change the drawing, so they stay in the browser and never go to Python.
// For TouchDesigner: dots = a POP that samples points along the hyphae with noise, scan = a ramp
// that drives their brightness.

(function () {
  const KEY = "mycelium-dynamics-pointcloud";
  const G = "Point cloud look";
  const PARAMS = [
    { id: "density", label: "Dots per cm", min: 0.5, max: 10, step: 0.5, value: 2, hint: "How many dots one centimetre of thin hypha gets." },
    { id: "cords", label: "Denser cords", min: 0, max: 4, step: 0.1, value: 1.5, hint: "How many extra dots the thick, busy hyphae get. 0 gives every hypha the same density." },
    { id: "spread", label: "Scan noise", min: 0, max: 30, step: 1, value: 8, unit: "mm", hint: "How far a dot can sit off its hypha. 0 gives clean dotted lines, more gives a fuzzy, scanned look." },
    { id: "size", label: "Dot size", min: 1, max: 4, step: 1, value: 1, unit: "px", hint: "The size of one dot on screen." },
    { id: "scan", label: "Scan line", type: "toggle", value: true, hint: "A line that sweeps across the floor and lights up the dots it passes." },
    { id: "scan_speed", label: "Scan speed", min: 0.1, max: 4, step: 0.1, value: 0.8, unit: "m/s", hint: "How fast the scan line moves across the 7 m floor." },
    { id: "fade", label: "Scan fade time", min: 0.3, max: 20, step: 0.1, value: 4, unit: "s", hint: "How long dots stay lit after the scan line passed them." },
    { id: "dim", label: "Brightness between scans", min: 0, max: 1, step: 0.05, value: 0.25, hint: "How bright the dots are when the scan line is far away. 1 switches the fading off." },
    { id: "signal", label: "Show the signal", type: "toggle", value: true, hint: "Dots turn orange and fully bright where a signal runs through the hyphae." },
  ];
  const values = {};
  const saved = JSON.parse(localStorage.getItem(KEY) || "{}");
  for (const p of PARAMS) values[p.id] = p.id in saved ? saved[p.id] : p.value;

  const BG = [11, 11, 11], DOT = [236, 230, 216], SIG = [240, 140, 70];
  let img = null, px = null, lum = null, hot = null;

  function render(ctx, f, S, DPR, L, now) {
    const W = ctx.canvas.width, H = ctx.canvas.height;
    if (!img || img.width !== W || img.height !== H) {
      img = ctx.createImageData(W, H);
      px = new Uint32Array(img.data.buffer);
      lum = new Uint8Array(W * H); hot = new Uint8Array(W * H);
    }
    lum.fill(0); hot.fill(0);
    const k = S * DPR;                                   // metres to device pixels
    const v = values, size = v.size, period = L.width + 0.6;
    const t = now / 1000, scanX = v.scan ? (t * v.scan_speed) % period : 0;
    const spread = v.spread / 1000;

    // brightness of a dot at x: full when the scan line just passed, fading to "dim"
    const lit = x => {
      if (!v.scan) return 1;
      const since = (((scanX - x) % period) + period) % period / v.scan_speed;
      return v.dim + (1 - v.dim) * Math.exp(-since / v.fade);
    };
    const put = (x, y, b, s) => {
      const X = (x * k) | 0, Y = (y * k) | 0;
      const B = (b * 255) | 0, Hs = (s * 255) | 0;
      for (let j = 0; j < size; j++) {
        const yy = Y + j; if (yy < 0 || yy >= H) continue;
        for (let i = 0; i < size; i++) {
          const xx = X + i; if (xx < 0 || xx >= W) continue;
          const o = yy * W + xx;
          if (B > lum[o]) lum[o] = B;
          if (Hs > hot[o]) hot[o] = Hs;
        }
      }
    };

    if (f) {
      const seg = f.seg;
      for (let i = 0; i < f.ns; i++) {
        const o = i * 6, x1 = seg[o], y1 = seg[o + 1], x2 = seg[o + 2], y2 = seg[o + 3], w = seg[o + 4];
        const sg = v.signal ? Math.min(1, seg[o + 5]) : 0;
        const len = Math.hypot(x2 - x1, y2 - y1) * 100;  // cm
        // a seed from the segment's position, so it always gets the same dots
        let r = ((Math.round(x1 * 4000) * 73856093) ^ (Math.round(y1 * 4000) * 19349663)) >>> 0;
        const rnd = () => { r = (Math.imul(r, 1664525) + 1013904223) >>> 0; return r / 4294967296; };
        const want = len * v.density * (1 + v.cords * Math.max(0, w - 1));
        const n = Math.floor(want) + (rnd() < want % 1 ? 1 : 0);
        for (let d = 0; d < n; d++) {
          const u = rnd();
          const x = x1 + (x2 - x1) * u + (rnd() + rnd() - 1) * spread;
          const y = y1 + (y2 - y1) * u + (rnd() + rnd() - 1) * spread;
          const b = Math.max(lit(x), sg);
          put(x, y, b * (0.75 + 0.25 * rnd()), sg);
        }
      }
      // growing tips: one clean dot each, always fully lit
      for (let i = 0; i < f.nt; i++) put(f.tips[i * 3], f.tips[i * 3 + 1], 1, v.signal ? Math.min(1, f.tips[i * 3 + 2]) : 0);
    }

    // mix the colours: floor -> warm white by brightness, -> orange by signal
    for (let o = 0; o < px.length; o++) {
      const b = lum[o] / 255;
      if (b === 0) { px[o] = 0xff000000 | (BG[2] << 16) | (BG[1] << 8) | BG[0]; continue; }
      const s = hot[o] / 255;
      const r = BG[0] + ((DOT[0] + (SIG[0] - DOT[0]) * s) - BG[0]) * b;
      const g = BG[1] + ((DOT[1] + (SIG[1] - DOT[1]) * s) - BG[1]) * b;
      const bl = BG[2] + ((DOT[2] + (SIG[2] - DOT[2]) * s) - BG[2]) * b;
      px[o] = 0xff000000 | ((bl | 0) << 16) | ((g | 0) << 8) | (r | 0);
    }
    ctx.putImageData(img, 0, 0);

    // the scan line itself: one thin, faint line
    if (v.scan && scanX <= L.width) {
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      ctx.strokeStyle = "rgba(236,230,216,0.18)"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(scanX * S, 0); ctx.lineTo(scanX * S, L.depth * S); ctx.stroke();
    }
  }

  // the settings, in the same style as the other groups (built by app.js's row())
  function panel(row) {
    const box = document.createElement("section"); box.className = "key look";
    box.innerHTML = `<h2>Point cloud look</h2><div class="group-note">Only changes how it's drawn. The growth settings below still work the same.</div>`;
    for (const p of PARAMS) box.appendChild(row(p, null, (pp, x) => { values[pp.id] = x; localStorage.setItem(KEY, JSON.stringify(values)); }, values));
    return box;
  }

  window.PointCloud = { render, panel, values, PARAMS, group: G };
})();
