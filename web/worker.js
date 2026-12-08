// worker.js: runs the Python model inside the browser, for the website version (GitHub Pages).
//
// Pyodide is Python compiled for the browser. This worker loads it with numpy and scipy, copies the sim/
// files in and runs the exact same sim/session.py as the local server, so the physics and the random
// numbers are identical. It talks to the page like the websocket does: text messages in, a "setup" text,
// picture bytes and "stats" texts out. Running it in a worker keeps the page smooth while Python steps.
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
const FILES = ["__init__.py", "params.py", "mycelium.py", "organism.py", "forms.py", "interactions.py", "session.py"];

let session = null, inbox = [];
const say = text => postMessage({ text });

async function start(model, base) {
  say(JSON.stringify({ type: "loading", text: "loading Python (only slow the first time)…" }));
  const { loadPyodide } = await import(PYODIDE + "pyodide.mjs");
  const py = await loadPyodide({ indexURL: PYODIDE });
  await py.loadPackage(["numpy", "scipy"]);
  say(JSON.stringify({ type: "loading", text: "loading the model…" }));
  py.FS.mkdirTree("/home/pyodide/sim");
  for (const f of FILES) {
    const src = await (await fetch(base + "sim/" + f, { cache: "no-cache" })).text();
    py.FS.writeFile("/home/pyodide/sim/" + f, src);
  }
  const Session = py.pyimport("sim.session").Session;
  session = Session(model);
  say(session.setup());
  loop();
}

function loop() {
  const dt = 1 / 30, t0 = performance.now();
  for (const m of inbox) session.handle(m);
  inbox = [];
  const out = session.tick(dt);
  const frame = out.get(0), stats = out.get(1);
  if (frame !== undefined && frame !== null) {
    const bytes = frame.toJs(); frame.destroy();
    const buf = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
    postMessage({ bytes: buf }, [buf]);
  }
  if (stats !== undefined && stats !== null) say(stats);
  out.destroy();
  setTimeout(loop, Math.max(0, dt * 1000 - (performance.now() - t0)));
}

onmessage = e => {
  if (e.data.start) start(e.data.start, e.data.base);
  else inbox.push(e.data.text);
};
