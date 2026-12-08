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

from sim.session import Session, FPS

HERE = Path(__file__).parent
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

    def snapshot(settings):
        """The page's current settings, saved to settings-live.json, so they can be looked at (or turned into a preset)."""
        try:
            (HERE / "settings-live.json").write_text(json.dumps(settings, indent=1, default=str))
        except OSError:
            pass
    s = Session(model, on_change=snapshot)
    await sock.send_text(s.setup())

    async def receive():
        while True:
            s.handle(await sock.receive_text())

    rx = asyncio.create_task(receive())
    try:
        dt = 1 / FPS
        while not rx.done():
            t0 = time.perf_counter()
            frame, stats = s.tick(dt)
            if frame is not None:
                await sock.send_bytes(frame)
            if stats is not None:
                await sock.send_text(stats)
            await asyncio.sleep(max(0.0, dt - (time.perf_counter() - t0)))
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        rx.cancel()


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")
