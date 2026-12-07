"""Runs the mycelium model and serves the web page.

    .venv/bin/python app.py        then open http://localhost:8765

The model runs here in Python. The page only draws what it gets and sends back what you do:
slider changes, footsteps (mouse in the interaction zone), which stones are active, Reset and Pause.
For now the stones are switched on in the page. Later they can come from the ESP32s: anything that sends
{"type": "touch", "id": "k1", "on": true} (one stone) or {"type": "stones", "ids": ["k1", "k2"]} (all of
them) over the websocket works. What an active stone does is set by the templates in sim/interactions.py.
"""
import asyncio
import json
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from sim.mycelium import Mycelium
from sim.organism import Organism, PARAMS as ORGANISM_PARAMS
from sim.params import PARAMS, LAYOUT
from sim.interactions import StoneInteractions, PARAMS as INTERACTION_PARAMS
from sim.forms import Forms, PARAMS as FORMS_PARAMS

# which model a page gets: v1 and v2 draw the natural model, v3 the organisms
# both get the stone interaction templates
MODELS = {"natural": (Mycelium, PARAMS + INTERACTION_PARAMS),
          "organism": (Organism, ORGANISM_PARAMS + INTERACTION_PARAMS),
          "forms": (Forms, FORMS_PARAMS)}        # v4: natural growth forms, no stone templates and no footsteps

HERE = Path(__file__).parent
FPS = 30
app = FastAPI()
app.mount("/web", StaticFiles(directory=HERE / "web"), name="web")


# the browser must always ask for the newest page and scripts, so new code shows up after a restart and a refresh
@app.middleware("http")
async def no_cache(request, call_next):
    resp = await call_next(request)
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/")
def index():
    return FileResponse(HERE / "web" / "index.html")


@app.websocket("/ws")
async def ws(sock: WebSocket, model: str = "natural"):
    await sock.accept()
    kind, params = MODELS.get(model, MODELS["natural"])
    model = kind()
    interactive = not isinstance(model, Forms)
    for p in INTERACTION_PARAMS:
        model.P.setdefault(p["id"], p["value"])
    stones = StoneInteractions()
    await sock.send_text(json.dumps(dict(type="setup", params=params, layout=LAYOUT)))
    paused = False

    def snapshot():
        """The page's current settings, saved to settings-live.json, so they can be looked at (or turned into a preset)."""
        try:
            (HERE / "settings-live.json").write_text(json.dumps(dict(model=sockModel, values=model.P), indent=1, default=str))
        except OSError:
            pass
    sockModel = "forms" if isinstance(model, Forms) else "organism" if isinstance(model, Organism) else "natural"

    async def receive():
        nonlocal paused
        while True:
            msg = json.loads(await sock.receive_text())
            kind = msg.get("type")
            if kind == "param":
                model.P[msg["id"]] = msg["value"]
                snapshot()
            elif kind == "params":                      # a whole set at once (after a page reload)
                model.P.update(msg["values"])
                snapshot()
            elif kind == "step":
                model.footstep(msg["x"], msg["y"])
                z = LAYOUT["interaction"]
                if interactive and z["x"] <= msg["x"] <= z["x"] + z["w"] and z["y"] <= msg["y"] <= z["y"] + z["h"]:
                    stones.footstep(model, msg["x"], msg["y"])
            elif kind == "stones":                     # which stones are active: {"type":"stones","ids":["k1","k3"]}
                stones.set_active(msg.get("ids", []))
            elif kind == "touch":                      # one stone on or off (the ESP32 hook)
                ids = [i for i in stones.active if i != msg["id"]]
                stones.set_active(ids + ([msg["id"]] if msg["on"] else []))
            elif kind == "reset":
                model.reset()
                stones.reset()
            elif kind == "pause":
                paused = bool(msg["on"])

    rx = asyncio.create_task(receive())
    try:
        dt = 1 / FPS
        while not rx.done():
            t0 = time.perf_counter()
            if not paused:
                model.step(dt)
                if interactive:
                    stones.step(model, dt)
            if model.n < 40000 or model.steps % 2 == 0 or paused:   # big pictures: every other step is enough
                await sock.send_bytes(model.frame())
            if model.steps % 15 == 0 or paused:
                st = model.stats()
                st["ms"] = round((time.perf_counter() - t0) * 1000, 1)
                st["zone"] = getattr(model, "bond_zone", [])
                st["idle"] = [getattr(model, "idle_stone", None), getattr(model, "idle_phase", "")]   # the bond zone outline, if "Show the zone" is on
                await sock.send_text(json.dumps(dict(type="stats", **st)))
            await asyncio.sleep(max(0.0, dt - (time.perf_counter() - t0)))
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        rx.cancel()


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")
