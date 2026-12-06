"""Runs the mycelium model and serves the web page.

    .venv/bin/python app.py        then open http://localhost:8765

The model runs here in Python. The page only draws what it gets and sends back what you do:
slider changes, footsteps (mouse in the interaction zone), stone touches, Reset and Pause.
Later the stone touches can come from the ESP32s instead of the mouse: anything that sends
{"type": "touch", "id": "k1", "on": true} over the websocket works.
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

# which model a page gets: v1 and v2 draw the natural model, v3 the organisms
MODELS = {"natural": (Mycelium, PARAMS), "organism": (Organism, ORGANISM_PARAMS)}

HERE = Path(__file__).parent
FPS = 30
app = FastAPI()
app.mount("/web", StaticFiles(directory=HERE / "web"), name="web")


@app.get("/")
def index():
    return FileResponse(HERE / "web" / "index.html")


@app.websocket("/ws")
async def ws(sock: WebSocket, model: str = "natural"):
    await sock.accept()
    kind, params = MODELS.get(model, MODELS["natural"])
    model = kind()
    await sock.send_text(json.dumps(dict(type="setup", params=params, layout=LAYOUT)))
    paused = False

    async def receive():
        nonlocal paused
        while True:
            msg = json.loads(await sock.receive_text())
            kind = msg.get("type")
            if kind == "param":
                model.P[msg["id"]] = msg["value"]
            elif kind == "params":                      # a whole set at once (after a page reload)
                model.P.update(msg["values"])
            elif kind == "step":
                model.footstep(msg["x"], msg["y"])
            elif kind == "touch":
                model.touch(msg["id"], bool(msg["on"]))
            elif kind == "reset":
                touched = set(model.touched)
                model.reset()
                for k in touched:
                    model.touch(k, True)
            elif kind == "pause":
                paused = bool(msg["on"])

    rx = asyncio.create_task(receive())
    try:
        dt = 1 / FPS
        while not rx.done():
            t0 = time.perf_counter()
            if not paused:
                model.step(dt)
            await sock.send_bytes(model.frame())
            if model.steps % 15 == 0 or paused:
                st = model.stats()
                st["ms"] = round((time.perf_counter() - t0) * 1000, 1)
                await sock.send_text(json.dumps(dict(type="stats", **st)))
            await asyncio.sleep(max(0.0, dt - (time.perf_counter() - t0)))
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        rx.cancel()


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")
