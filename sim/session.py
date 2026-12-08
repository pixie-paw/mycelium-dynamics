"""One running model and what the page sends it: shared by the local server (app.py) and the browser (web/worker.js).

Keeping this in one place means the website and the local server run exactly the same Python code,
so the physics and the random numbers are identical in both.
"""
import json
import time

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
FPS = 30


class Session:
    def __init__(self, name="natural", on_change=None):
        kind, self.params = MODELS.get(name, MODELS["natural"])
        self.name = name if name in MODELS else "natural"
        self.model = kind()
        self.interactive = not isinstance(self.model, Forms)
        for p in INTERACTION_PARAMS:
            self.model.P.setdefault(p["id"], p["value"])
        self.stones = StoneInteractions()
        self.paused = False
        self.on_change = on_change          # called after a settings change (the local server saves them to a file)

    def setup(self):
        return json.dumps(dict(type="setup", params=self.params, layout=LAYOUT))

    def handle(self, text):
        """One message from the page (or later from an ESP32)."""
        msg = json.loads(text)
        kind, model, stones = msg.get("type"), self.model, self.stones
        if kind == "param":
            model.P[msg["id"]] = msg["value"]
            self.changed()
        elif kind == "params":                      # a whole set at once (after a page reload)
            model.P.update(msg["values"])
            self.changed()
        elif kind == "step":
            model.footstep(msg["x"], msg["y"])
            z = LAYOUT["interaction"]
            if self.interactive and z["x"] <= msg["x"] <= z["x"] + z["w"] and z["y"] <= msg["y"] <= z["y"] + z["h"]:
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
            self.paused = bool(msg["on"])

    def changed(self):
        if self.on_change:
            self.on_change(dict(model=self.name, values=self.model.P))

    def tick(self, dt=1 / FPS):
        """One step. Returns (picture bytes or None, stats text or None)."""
        model, t0 = self.model, time.perf_counter()
        if not self.paused:
            model.step(dt)
            if self.interactive:
                self.stones.step(model, dt)
        frame = stats = None
        if model.n < 40000 or model.steps % 2 == 0 or self.paused:   # big pictures: every other step is enough
            frame = model.frame()
        if model.steps % 15 == 0 or self.paused:
            st = model.stats()
            st["ms"] = round((time.perf_counter() - t0) * 1000, 1)
            st["zone"] = getattr(model, "bond_zone", [])                # the bond zone outline, if "Show the zone" is on
            st["idle"] = [getattr(model, "idle_stone", None), getattr(model, "idle_phase", "")]
            stats = json.dumps(dict(type="stats", **st))
        return frame, stats
