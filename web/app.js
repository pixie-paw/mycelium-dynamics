// The page: draws what the Python model sends, and sends back sliders, footsteps and which stones are active.
// No glow anywhere: plain lines, the signal only changes their colour.

const cv = document.getElementById("floor"), ctx = cv.getContext("2d");
const statusEl = document.getElementById("status"), panel = document.getElementById("panel");
let KEY = "mycelium-dynamics-params";        // v3 keeps its own settings under "-v3" (see connect)
const GROUP_NOTES = {
  Growth: "How a single tip moves. Only the tips grow, the rest of a hypha stays where it was laid down.",
  Branching: "How often and how far apart the mycelium splits.",
  Thickness: "Busy hyphae carry more food and get thicker. Unused ones die back.",
  Food: "The substrate in the floor. Tips eat it, spend it on growing, and get some from the network behind them.",
  Network: "Fusing turns the branching tree into a connected network.",
  Signal: "An excitation sends a signal along the hyphae (not through the air).",
  Response: "What a tip does while the signal is on it.",
  Footsteps: "People are only tracked in the interaction zone.",
  Stones: "Used by the \"Pulse and feed\" stone template (in Stone interaction at the top).",
  Start: "Only used when you press Reset.",
  View: "Only changes the drawing.",
  "Natural forms": "v4 only: every stone grows one natural growth form, all four at the same time. Pick a form per stone, then press Reset.",
  Organism: "v3 only: every start point grows as one organism with an edge, and the floor never gets fuller than Max coverage.",
};
const OPEN = new Set(["Natural forms"]);
// the 7 settings to reach for first, in the order you'd usually try them, with what each one does to the picture
const KEY_SETTINGS_V1 = [
  ["branch_len", "The size of the branches: short makes it bushy, long makes long runners."],
  ["branch_angle", "How wide the mycelium fans out at every split."],
  ["wiggle", "Straight lines or curly, searching ones."],
  ["self_avoid", "Spread out over the floor or clump together."],
  ["tip_speed", "How fast the whole thing grows."],
  ["signal_reach", "How far a footstep or a touch travels through the network."],
  ["resp_growth", "How strongly the mycelium reacts where the signal arrives."],
];
// in v3 the shape of the organisms matters most
const KEY_SETTINGS_V3 = [
  ["coverage_limit", "The most of the floor it may ever cover."],
  ["lobes", "How many petals the edge of each organism has. 0 is a round disc."],
  ["lobe_depth", "How deep the dips between the petals are."],
  ["front_speed", "How fast the organisms get bigger."],
  ["vein_memory", "Short leaves a few thick veins inside, long keeps a dense web."],
  ["branch_len", "Short makes dense fans at the edge, long makes open, airy ones."],
  ["resp_growth", "How strongly it reacts (and breaks out of its edge) where the signal arrives."],
];
// in v4 you pick a form per stone and its size
const KEY_SETTINGS_V4 = [
  ["k1_form", "The growth form of k1."],
  ["k2_form", "The growth form of k2."],
  ["k3_form", "The growth form of k3."],
  ["k4_form", "The growth form of k4."],
  ["k1_size", "How big k1's colony gets (each stone has its own size further down)."],
  ["time_scale", "How fast everything grows."],
  ["base_width", "The thickness of all the hyphae."],
];
let KEY_SETTINGS = KEY_SETTINGS_V1, KEY_IDS = new Set(KEY_SETTINGS.map(k => k[0]));
const PRESET_KEY = "mycelium-dynamics-preset";
const SOURCES = "https://github.com/pixie-paw/mycelium-dynamics/blob/main/PRESETS.md";
let PRESETS = [], preset = localStorage.getItem(PRESET_KEY) || "", edited = false;
fetch("web/presets.json").then(r => r.json()).then(d => { PRESETS = d.presets; if (PARAMS.length) buildPanel(); });
const sync = {};                      // id -> functions that update every copy of that control

let sock, PARAMS = [], LAYOUT = null, values = {}, pendingReset = new Set();
let frame = null, paused = false, steps = [], zone = [], idle = [null, ""];   // zone: the bond zone outline (when shown)

// ---------------- active stones (switched on in the panel, later by the ESP32s) ----------------
const STONES_KEY = "mycelium-dynamics-stones", STONE_IDS = ["k1", "k2", "k3", "k4"];
const SG = "Stone interaction";
let active = JSON.parse(localStorage.getItem(STONES_KEY) || "[]").filter(i => STONE_IDS.includes(i));   // oldest first
let picked = active.length ? active : ["k1", "k2"];   // the last stones you picked, used by the Touch buttons
function setActive(ids) {
  active = ids;
  if (ids.length) picked = ids;
  localStorage.setItem(STONES_KEY, JSON.stringify(active));
  send({ type: "stones", ids: active });
  markStones();
}
// how many stones: keep the newest ones, or add the next free stones in order
function setCount(n) {
  const base = active.length ? active : picked;
  let ids = base.slice(Math.max(0, base.length - n));
  for (const id of STONE_IDS) if (ids.length < n && !ids.includes(id)) ids.push(id);
  setActive(ids);
}
// picking a stone keeps the count the same: it replaces the stone that was picked longest ago
function pickStone(id) {
  if (!active.length) {                           // all off: only change which stones the Touch buttons use
    if (!picked.includes(id)) { picked = [...picked.slice(1), id]; markStones(); }
    return;
  }
  if (active.includes(id)) return;
  setActive([...active.slice(1), id]);
}
// a visitor's touch: the picked stones go on for a few seconds, then off again
let touchTimer = null, touchTick = null;
function touchFor(sec) {
  clearTimeout(touchTimer); clearInterval(touchTick);
  const ids = picked, wasOn = active.length > 0;
  if (wasOn) setActive([]);                       // let go first, so the touch starts fresh
  setTimeout(() => {
    setActive(ids);
    const end = performance.now() + sec * 1000;
    const show = () => {
      const left = Math.max(0, (end - performance.now()) / 1000);
      for (const b of panel.querySelectorAll(".stone-touch button"))
        b.textContent = +b.dataset.s === sec ? `${left.toFixed(1)} s…` : `${b.dataset.s} s`;
    };
    show(); touchTick = setInterval(show, 100);
    touchTimer = setTimeout(() => {
      clearInterval(touchTick); setActive([]);
      for (const b of panel.querySelectorAll(".stone-touch button")) b.textContent = `${b.dataset.s} s`;
    }, sec * 1000);
  }, wasOn ? 300 : 0);
}
function markStones() {
  for (const b of panel.querySelectorAll(".stone-count button")) b.classList.toggle("on", +b.dataset.n === active.length);
  for (const b of panel.querySelectorAll(".stone-chips button")) {
    // while all stones are off, the chips show (dimmer) which stones a Touch button will use
    b.classList.toggle("on", active.includes(b.dataset.id));
    b.classList.toggle("picked", !active.length && picked.includes(b.dataset.id));
  }
}
function stoneBox() {
  const box = document.createElement("section"); box.className = "key stones-box";
  box.innerHTML = `<h2>Stone interaction <button class="mini" title="Put only the stone settings back to their defaults (the rest stays)">Defaults</button></h2>
    <div class="group-note">Pick how many stones and which ones: they stay on. Or press a <b>Touch</b> button to put a hand on the picked stones for 1, 3 or 10 seconds, like a visitor would. The templates below say what a stone does, and they can be on together.</div>
    <div class="stone-count">${["Off", 1, 2, 3, 4].map((t, n) => `<button data-n="${n}">${t}</button>`).join("")}</div>
    <div class="stone-chips">${STONE_IDS.map(id => `<button data-id="${id}" title="Make ${id} one of the active stones">${id}</button>`).join("")}</div>
    <div class="idle-state"></div>
    <div class="stone-touch"><span>Touch</span>${[1, 3, 10].map(t => `<button data-s="${t}" title="Switch the picked stones on for ${t} s, then off">${t} s</button>`).join("")}</div>`;
  box.querySelectorAll(".stone-count button").forEach(b => b.onclick = () => setCount(+b.dataset.n));
  box.querySelectorAll(".stone-chips button").forEach(b => b.onclick = () => pickStone(b.dataset.id));
  box.querySelector("h2 .mini").onclick = () => {
    const vals = {};
    for (const p of PARAMS.filter(q => q.group === SG)) values[p.id] = vals[p.id] = p.value;
    localStorage.setItem(KEY, JSON.stringify(values));
    send({ type: "params", values: vals }); buildPanel();
  };
  box.querySelectorAll(".stone-touch button").forEach(b => b.onclick = () => touchFor(+b.dataset.s));
  for (const p of PARAMS.filter(q => q.group === SG)) box.appendChild(row(p));
  return box;
}

// ---------------- half floats (the segments come as float16 to keep frames small) ----------------
const F16 = new Float32Array(65536);
for (let h = 0; h < 65536; h++) {
  const s = h & 0x8000 ? -1 : 1, e = (h >> 10) & 0x1f, f = h & 0x3ff;
  F16[h] = e === 0 ? s * Math.pow(2, -14) * (f / 1024) : e === 31 ? (f ? NaN : s * Infinity) : s * Math.pow(2, e - 15) * (1 + f / 1024);
}

function parse(buf) {
  const head = new Int32Array(buf, 0, 5), [ns, nt, fc, fr, nw] = head;
  let o = 20;
  const raw = new Uint16Array(buf, o, ns * 6); o += ns * 12;
  const seg = new Float32Array(ns * 6);
  for (let i = 0; i < raw.length; i++) seg[i] = F16[raw[i]];
  const tips = new Float32Array(buf, o, nt * 3); o += nt * 12;
  const walk = new Float32Array(buf, o, nw * 2); o += nw * 8;
  const food = fc ? new Uint8Array(buf, o, fc * fr) : null;
  return { ns, seg, nt, tips, nw, walk, fc, fr, food };
}

// ---------------- connection ----------------
// Locally the model runs in Python behind a websocket (app.py). On the website there's no server, so the same
// Python runs in the browser (web/worker.js, with Pyodide). BrowserModel looks like a websocket to the rest of the page.
const IN_BROWSER = !["localhost", "127.0.0.1"].includes(location.hostname) || new URLSearchParams(location.search).has("browser");
class BrowserModel {
  constructor(model) {
    this.readyState = 0;
    this.worker = new Worker("web/worker.js?" + Date.now(), { type: "module" })   // ?time: always the newest worker;
    this.worker.onmessage = e => {
      if (e.data.text && this.readyState === 0 && e.data.text.includes('"setup"')) this.readyState = 1;
      this.onmessage && this.onmessage({ data: e.data.bytes || e.data.text });
    };
    this.worker.postMessage({ start: model, base: new URL(".", location.href).href });
  }
  send(text) { this.worker.postMessage({ text }); }
  close() { this.readyState = 3; this.worker.terminate(); }
}
const modelOf = v => v === "organism" ? "organism" : v === "forms" ? "forms" : "natural";
let sockModel = null;
function connect() {
  sockModel = modelOf(view);
  KEY = "mycelium-dynamics-params" + ({ organism: "-v3", forms: "-v4" }[sockModel] || "");
  KEY_SETTINGS = { organism: KEY_SETTINGS_V3, forms: KEY_SETTINGS_V4 }[sockModel] || KEY_SETTINGS_V1;
  KEY_IDS = new Set(KEY_SETTINGS.map(k => k[0]));
  frame = null;
  const me = sock = IN_BROWSER ? new BrowserModel(sockModel) : new WebSocket(`ws://${location.host}/ws?model=${sockModel}`);
  sock.binaryType = "arraybuffer";
  sock.onmessage = e => {
    if (typeof e.data !== "string") { frame = parse(e.data); return; }
    const m = JSON.parse(e.data);
    if (m.type === "loading") { statusEl.textContent = m.text; return; }
    if (m.type === "setup") {
      PARAMS = m.params; LAYOUT = m.layout; values = {};
      const saved = JSON.parse(localStorage.getItem(KEY) || "{}");
      for (const p of PARAMS) values[p.id] = p.id in saved ? saved[p.id] : p.value;
      buildPanel(); resize();
      send({ type: "params", values });
      send({ type: "reset" });
      send({ type: "stones", ids: active });
      if (paused) send({ type: "pause", on: true });
    } else if (m.type === "stats") {
      zone = m.zone || [];
      idle = m.idle || [null, ""];
      const ie = panel.querySelector(".idle-state");
      if (ie) ie.textContent = idle[0] ? `Idle cycle: ${idle[0]} is ${{ grow: "blooming", show: "showing its bloom", fade: "fading" }[idle[1]] || idle[1]}`
        : values.idle_on ? (active.length ? "Idle cycle: waiting, a stone is touched" : "Idle cycle: starting…") : "Idle cycle is off";
      // while paused the model doesn't step, so "ms/step" would only measure packing the picture: say "paused" instead
      const end = paused ? "paused" : `${m.ms} ms/step`;
      statusEl.textContent = `${m.t.toFixed(1)} s · ${m.tips} tips · ${m.nodes} nodes · ${m.fused} fusions · ${end}`;
    }
  };
  // retry only if this is still the socket we want (switching to or from v3 closes it on purpose)
  me.onclose = () => { if (sock !== me) return; statusEl.textContent = "disconnected, retrying…"; setTimeout(connect, 1000); };
}
const send = m => sock && sock.readyState === 1 && sock.send(JSON.stringify(m));

// ---------------- the slider panel, built from PARAMS ----------------
function fmt(p, v) {
  if (p.type === "select") return "";
  const d = p.step < 0.1 ? 2 : p.step < 1 ? 1 : 0;
  return Number(v).toFixed(d) + (p.unit ? " " + p.unit : "");
}
function setValue(p, v) {
  values[p.id] = v;
  if (preset && !edited && p.id !== "time_scale") { edited = true; markPreset(); }
  for (const f of sync[p.id] || []) f(v);
  localStorage.setItem(KEY, JSON.stringify(values));
  send({ type: "param", id: p.id, value: v });
  if (p.kind === "reset") { pendingReset.add(p.id); markPending(); }
}
function markPending() {
  for (const el of panel.querySelectorAll(".tag")) el.classList.toggle("pending", pendingReset.has(el.dataset.id));
}
function buildPanel() {
  panel.innerHTML = "";
  for (const k in sync) delete sync[k];
  hookSpeed();
  const key = document.createElement("section"); key.className = "key";
  key.innerHTML = `<h2>Start here</h2><div class="group-note">The 7 settings that change the most. They're the same sliders as further down (marked ★), so moving one here moves that one too.</div>`;
  for (const [id, why] of KEY_SETTINGS) {
    const p = PARAMS.find(q => q.id === id);
    if (p) key.appendChild(row(p, why));
  }
  if (modelOf(view) === "natural") panel.prepend(presetBox());   // the 4 presets are for the natural model
  if (view === "pointcloud" && window.PointCloud) panel.prepend(PointCloud.panel(row));
  if (view !== "pointcloud" && look === "filament" && window.Filament) panel.prepend(Filament.panel(row));
  if (modelOf(view) !== "forms") panel.prepend(stoneBox());        // the stone switches sit on top (not in v4)
  panel.appendChild(key);
  const groups = {};
  for (const p of PARAMS) if (p.group !== SG) (groups[p.group] = groups[p.group] || []).push(p);
  for (const [g, list] of Object.entries(groups)) {
    const det = document.createElement("details");
    if (OPEN.has(g)) det.open = true;
    det.innerHTML = `<summary>${g}</summary>` + (GROUP_NOTES[g] ? `<div class="group-note">${GROUP_NOTES[g]}</div>` : "");
    for (const p of list) det.appendChild(row(p));
    panel.appendChild(det);
  }
  markStones();
}
// a slider, toggle or dropdown for one setting. onSet and store are for settings that only live
// in the browser (the point cloud look): they're not sent to the model.
function row(p, why, onSet, store) {
  const own = !!onSet, set = own ? onSet : setValue, vals = store || values;
  const r = document.createElement("div"); r.className = "row" + (!own && KEY_IDS.has(p.id) && !why ? " starred" : "");
  const star = !own && KEY_IDS.has(p.id) && !why ? `<span class="star" title="One of the 7 key settings">★</span>` : "";
  const tag = p.kind === "reset" ? `<span class="tag" data-id="${p.id}" title="Press Reset to use this">on reset</span>` : "";
  const v = vals[p.id];
  if (p.type === "toggle") {
    r.innerHTML = `<label class="toggle"><input type="checkbox" ${v ? "checked" : ""}> ${p.label}${tag}</label><div class="hint">${p.hint}</div>`;
    r.querySelector("input").onchange = e => set(p, e.target.checked);
  } else if (p.type === "select") {
    r.innerHTML = `<div class="top"><label>${p.label}${tag}</label></div><select>${p.options.map(([k, l]) => `<option value="${k}" ${k === v ? "selected" : ""}>${l}</option>`).join("")}</select><div class="hint">${p.hint}</div>`;
    r.querySelector("select").onchange = e => set(p, e.target.value);
  } else {
    r.innerHTML = `<div class="top"><label>${star}${p.label}${tag}</label><span class="val">${fmt(p, v)}</span></div>
      <input type="range" min="${p.min}" max="${p.max}" step="${p.step}" value="${v}"><div class="hint">${why || p.hint}</div>`;
    const inp = r.querySelector("input"), out = r.querySelector(".val");
    if (!own) (sync[p.id] = sync[p.id] || []).push(x => { if (parseFloat(inp.value) !== x) inp.value = x; out.textContent = fmt(p, x); });
    inp.oninput = () => { const x = parseFloat(inp.value); out.textContent = fmt(p, x); set(p, x); };
    inp.ondblclick = () => { inp.value = p.value; inp.oninput(); };   // double-click: back to default
  }
  return r;
}

document.getElementById("reset").onclick = () => { send({ type: "reset" }); steps = []; pendingReset.clear(); markPending(); };
document.getElementById("pause").onclick = e => {
  paused = !paused; e.target.classList.toggle("on", paused); e.target.textContent = paused ? "Play" : "Pause";
  send({ type: "pause", on: paused });
  statusEl.textContent = statusEl.textContent.replace(/[\d.]+ ms\/step$|paused$/, paused ? "paused" : "…");
};
// the website has no server to write settings-live.json, so this copies the same thing as text
document.getElementById("copy-settings").onclick = async e => {
  const text = JSON.stringify({ model: sockModel, values, look, filament: window.Filament ? Filament.values : null }, null, 1);
  try { await navigator.clipboard.writeText(text); e.target.textContent = "Copied"; }
  catch { prompt("Copy your settings:", text); }
  setTimeout(() => e.target.textContent = "Copy settings", 1500);
};
document.getElementById("defaults").onclick = () => {
  preset = ""; edited = false; localStorage.removeItem(PRESET_KEY);
  for (const p of PARAMS) values[p.id] = p.value;
  localStorage.setItem(KEY, JSON.stringify(values));
  send({ type: "params", values }); send({ type: "reset" });
  pendingReset.clear(); buildPanel();
};

// ---------------- the growth speed slider in the top bar (the "Time speed" setting) ----------------
const speedIn = document.getElementById("speed"), speedOut = document.getElementById("speed-val");
function hookSpeed() {
  const p = PARAMS.find(q => q.id === "time_scale");
  if (!p) return;
  const show = x => { speedIn.value = x; speedOut.textContent = Number(x).toFixed(1) + "×"; };
  show(values.time_scale);
  (sync.time_scale = sync.time_scale || []).push(show);
  speedIn.oninput = () => setValue(p, parseFloat(speedIn.value));
  speedIn.ondblclick = () => setValue(p, p.value);
}

// ---------------- presets: whole sets of settings for one kind of look (web/presets.json) ----------------
// pr = null means no preset: just the default settings. The growth speed is left as it is either way.
function applyPreset(pr) {
  const speed = values.time_scale;
  for (const p of PARAMS) values[p.id] = p.value;          // every preset starts from the defaults
  if (pr) Object.assign(values, pr.values);
  values.time_scale = speed;
  preset = pr ? pr.id : ""; edited = false;
  localStorage.setItem(KEY, JSON.stringify(values));
  pr ? localStorage.setItem(PRESET_KEY, preset) : localStorage.removeItem(PRESET_KEY);
  send({ type: "params", values }); send({ type: "reset" });
  steps = []; pendingReset.clear(); buildPanel();
}
function presetBox() {
  const box = document.createElement("section"); box.className = "presets";
  box.innerHTML = `<h2>Presets</h2><div class="group-note">Four very different kinds of mycelium. Picking one sets all the sliders and starts again. It keeps your growth speed.
    <a href="${SOURCES}" target="_blank" rel="noopener">Where they come from</a></div><div class="cards"></div>`;
  const cards = box.querySelector(".cards");
  for (const pr of PRESETS) {
    // a div, not a button, so the source links inside it can be clicked on their own
    const b = document.createElement("div"); b.className = "card"; b.dataset.id = pr.id; b.tabIndex = 0; b.setAttribute("role", "button");
    const links = (pr.sources || []).map(s => `<a href="${s.url}" target="_blank" rel="noopener">${s.label}</a>`).join(" · ");
    b.innerHTML = `<b>${pr.name}</b><span>${pr.short}</span>` + (links ? `<small>Based on: ${links}</small>` : "");
    b.onclick = e => { if (!e.target.closest("a")) applyPreset(pr); };
    b.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); applyPreset(pr); } };
    cards.appendChild(b);
  }
  const none = document.createElement("button"); none.className = "card none"; none.dataset.id = "";
  none.innerHTML = `<b>No preset</b><span>Turns the presets off and goes back to the default settings.</span>`;
  none.onclick = () => applyPreset(null);
  cards.appendChild(none);
  setTimeout(markPreset);
  return box;
}
function markPreset() {
  for (const c of panel.querySelectorAll(".card")) {
    const on = c.dataset.id === preset;
    c.classList.toggle("on", on);
    c.classList.toggle("edited", on && edited && c.dataset.id !== "");
    c.title = on && edited ? "You changed some sliders since picking this preset. Click to go back to it." : "";
  }
}

// ---------------- three views: v1 lines and v2 point cloud of the natural model, v3 organisms ----------------
// The view is in the address (#lines, #pointcloud or #organism), so each one can be bookmarked and reloads where you were.
const VIEWS = ["lines", "pointcloud", "organism", "forms"];
const viewFromHash = () => VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "lines";
let view = viewFromHash();
function setView(v) {
  view = v;
  if (sock && sockModel !== modelOf(v)) {             // v3 runs a different model: start a new connection
    const old = sock; sock = null; old.close(); steps = []; connect();
  }
  if (location.hash !== "#" + v) history.replaceState(null, "", "#" + v);
  for (const t of document.querySelectorAll(".views a")) t.classList.toggle("on", t.dataset.view === v);
  if (PARAMS.length) buildPanel();
}
window.addEventListener("hashchange", () => setView(viewFromHash()));
setView(view);

// ---------------- the floor: metres to pixels ----------------
let S = 100, DPR = 1;                 // pixels per metre (CSS px)
function resize() {
  if (!LAYOUT) return;
  const box = document.getElementById("stage").getBoundingClientRect();
  S = Math.min(box.width / LAYOUT.width, box.height / LAYOUT.depth);
  DPR = window.devicePixelRatio || 1;
  cv.style.width = LAYOUT.width * S + "px"; cv.style.height = LAYOUT.depth * S + "px";
  cv.width = Math.round(LAYOUT.width * S * DPR); cv.height = Math.round(LAYOUT.depth * S * DPR);
}
window.addEventListener("resize", resize);

function toWorld(e) {
  const r = cv.getBoundingClientRect();
  return [(e.clientX - r.left) / S, (e.clientY - r.top) / S];
}
const inZone = ([x, y]) => { const z = LAYOUT.interaction; return x >= z.x && x <= z.x + z.w && y >= z.y && y <= z.y + z.h; };

// ---------------- the "Look" switch in the top bar: plain lines or the filament drawing ----------------
const LOOK_KEY = "mycelium-dynamics-look", lookSel = document.getElementById("look");
let look = localStorage.getItem(LOOK_KEY) || "lines";
lookSel.value = look;
lookSel.onchange = () => { look = lookSel.value; localStorage.setItem(LOOK_KEY, look); if (PARAMS.length) buildPanel(); };

// ---------------- footsteps from the mouse ----------------
// the "Footsteps" switch in the top bar: off means the mouse makes no footsteps at all (remembered in the browser)
const STEPS_KEY = "mycelium-dynamics-steps-on", stepsBox = document.getElementById("steps-on");
let stepsOn = localStorage.getItem(STEPS_KEY) !== "off";
stepsBox.checked = stepsOn;
stepsBox.onchange = () => { stepsOn = stepsBox.checked; localStorage.setItem(STEPS_KEY, stepsOn ? "on" : "off"); };
const STRIDE = 0.35;                  // metres of mouse travel per footstep
let last = null, walked = 0, side = 1;
function step(x, y, hx, hy) {
  // feet land a little left and right of the walking line
  const off = 0.09 * side; side = -side;
  const px = x - hy * off, py = y + hx * off;
  send({ type: "step", x: px, y: py });
  steps.push({ x: px, y: py, t: performance.now() });
}
cv.addEventListener("mousemove", e => {
  if (!LAYOUT) return;
  const p = toWorld(e);
  cv.style.cursor = inZone(p) && !stepsOn ? "default" : "crosshair";
  if (!stepsOn || !inZone(p) || e.shiftKey) { last = null; return; }
  if (last) {
    const dx = p[0] - last[0], dy = p[1] - last[1], d = Math.hypot(dx, dy);
    walked += d;
    if (walked >= STRIDE && d > 0) { walked = 0; step(p[0], p[1], dx / d, dy / d); }
  }
  last = p;
});
cv.addEventListener("mouseleave", () => { last = null; });
cv.addEventListener("click", e => {
  if (!LAYOUT) return;
  const p = toWorld(e);
  if (stepsOn && inZone(p)) {
    send({ type: "step", x: p[0], y: p[1] });
    steps.push({ x: p[0], y: p[1], t: performance.now() });
  }
});

// ---------------- drawing ----------------
const LINE = [232, 224, 208], SIG = [240, 140, 70];   // warm white hyphae, orange where a signal passes
const foodCanvas = document.createElement("canvas"), fctx = foodCanvas.getContext("2d");
const MM = 0.9;                       // how many CSS px one millimetre of hypha thickness is drawn as

function draw() {
  requestAnimationFrame(draw);
  if (!LAYOUT) return;
  const f = frame, pc = view === "pointcloud" && window.PointCloud;
  if (pc) PointCloud.render(ctx, f, S, DPR, LAYOUT, performance.now());   // v2 draws the floor and the dots itself
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  if (!pc) { ctx.fillStyle = "#0b0b0b"; ctx.fillRect(0, 0, LAYOUT.width * S, LAYOUT.depth * S); }

  // the food, as grey (lines view only)
  if (!pc && f && f.food) {
    if (foodCanvas.width !== f.fc || foodCanvas.height !== f.fr) { foodCanvas.width = f.fc; foodCanvas.height = f.fr; }
    const img = fctx.createImageData(f.fc, f.fr), d = img.data;
    for (let k = 0; k < f.food.length; k++) { const v = f.food[k]; d[k * 4] = d[k * 4 + 1] = d[k * 4 + 2] = 255; d[k * 4 + 3] = v * 0.22; }
    fctx.putImageData(img, 0, 0);
    ctx.imageSmoothingEnabled = true;
    ctx.drawImage(foodCanvas, 0, 0, f.fc * 0.05 * S, f.fr * 0.05 * S);
  }

  // zones
  const z = LAYOUT.interaction;
  ctx.fillStyle = "rgba(255,255,255,0.025)"; ctx.fillRect(z.x * S, z.y * S, z.w * S, z.h * S);
  ctx.strokeStyle = "#333"; ctx.lineWidth = 1; ctx.setLineDash([4, 4]);
  ctx.beginPath(); ctx.moveTo((z.x + z.w) * S, 0); ctx.lineTo((z.x + z.w) * S, LAYOUT.depth * S); ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = "#555"; ctx.font = "11px system-ui";
  ctx.fillText("interaction zone", 8, 16); ctx.fillText("main canvas", (z.x + z.w) * S + 8, 16);

  // hyphae in the filament look: hairlines, bundles and beads (filament.js)
  const fil = !pc && look === "filament" && window.Filament;
  if (f && fil) Filament.render(ctx, f, S);
  // hyphae: grouped by thickness and signal so we only stroke a few paths
  if (f && !pc && !fil) {
    const seg = f.seg, buckets = new Map();
    for (let i = 0; i < f.ns; i++) {
      const o = i * 6, w = Math.max(0.5, Math.round(seg[o + 4] * MM * 2) / 2), s = Math.min(4, Math.round(seg[o + 5] * 4));
      const k = w * 10 + s;
      let p = buckets.get(k);
      if (!p) { p = { w, s, path: new Path2D() }; buckets.set(k, p); }
      p.path.moveTo(seg[o] * S, seg[o + 1] * S); p.path.lineTo(seg[o + 2] * S, seg[o + 3] * S);
    }
    ctx.lineCap = "round";
    for (const b of [...buckets.values()].sort((a, c) => a.s - c.s)) {
      const t = b.s / 4, c = LINE.map((v, i) => Math.round(v + (SIG[i] - v) * t));
      ctx.strokeStyle = `rgba(${c[0]},${c[1]},${c[2]},${0.55 + 0.45 * Math.min(1, b.w / 2)})`;
      ctx.lineWidth = b.w; ctx.stroke(b.path);
    }
    // tips: small dots, orange while a signal affects them
    for (let i = 0; i < f.nt; i++) {
      const x = f.tips[i * 3] * S, y = f.tips[i * 3 + 1] * S, b = Math.min(1, f.tips[i * 3 + 2]);
      const c = LINE.map((v, k) => Math.round(v + (SIG[k] - v) * b));
      ctx.fillStyle = `rgb(${c[0]},${c[1]},${c[2]})`; ctx.fillRect(x - 1.5, y - 1.5, 3, 3);
    }
  }
  if (f) {
    // simulated visitors
    ctx.fillStyle = "#777";
    for (let i = 0; i < f.nw; i++) { ctx.beginPath(); ctx.arc(f.walk[i * 2] * S, f.walk[i * 2 + 1] * S, 4, 0, 7); ctx.fill(); }
  }

  // footsteps you made: a thin ring that fades
  const now = performance.now();
  steps = steps.filter(s => now - s.t < 1200);
  for (const s of steps) {
    const a = 1 - (now - s.t) / 1200;
    ctx.strokeStyle = `rgba(200,200,200,${0.5 * a})`; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.arc(s.x * S, s.y * S, values.contact * S * (0.5 + 0.5 * (1 - a)), 0, 7); ctx.stroke();
  }

  // the fast bond zone between the active stones: one faint thin line, only with "Show the zone" on
  if (zone.length && active.length) {
    ctx.strokeStyle = "rgba(220,214,200,0.28)"; ctx.lineWidth = 1;
    for (const poly of zone) {
      ctx.beginPath();
      poly.forEach(([x, y], i) => i ? ctx.lineTo(x * S, y * S) : ctx.moveTo(x * S, y * S));
      ctx.closePath(); ctx.stroke();
    }
  }

  // stones, drawn on top so the hyphae start at their edge
  for (const s of LAYOUT.stones) {
    // an active stone only gets a lighter outline and label, nothing around it
    const on = active.includes(s.id) || idle[0] === s.id;
    ctx.fillStyle = "#202020"; ctx.strokeStyle = on ? "#bdb5a6" : "#555"; ctx.lineWidth = on ? 1.5 : 1;
    ctx.beginPath(); ctx.arc(s.x * S, s.y * S, LAYOUT.stone_r * S, 0, 7); ctx.fill(); ctx.stroke();
    ctx.fillStyle = on ? "#e8e0d0" : "#888"; ctx.font = "11px system-ui"; ctx.textAlign = "center";
    ctx.fillText(s.id, s.x * S, s.y * S + 4); ctx.textAlign = "left";
  }
}

// the complexity and coverage readouts, once a second (readouts.js)
setInterval(() => { if (window.Readouts && LAYOUT) Readouts.show(Readouts.measure(frame, LAYOUT)); }, 1000);

connect();
requestAnimationFrame(draw);
