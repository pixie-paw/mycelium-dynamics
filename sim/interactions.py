"""Stone interaction templates: what the mycelium does when one or more of the 4 stones (k1 to k4) are active.

For now the stones are switched on and off in the page (no hand on a real lid yet). Every template is a
small class with a step() that nudges the mycelium around the active stones. Several templates can be on
at the same time, so they mix: each one has its own on/off switch and settings in the page.

Templates
---------
"Reach for each other" (reach_*)
    New hyphae sprout from the rim of every active stone. Inside an area around each active stone, the
    local growth lines up:
      1 stone   it grows out all around the stone, in every direction,
      2 stones  the growth near each stone points toward the other one, so the two reach for each other,
      3 or 4    the growth near each stone points toward the others (the sum of the directions to them),
                so you get 3 or 4 bundles of vectors aiming into the middle.
    Outside those areas the mycelium carries on as before.

"Pulse and feed" (pulse_on)
    The stone behaviour from before: an active stone feeds the floor around it and sends a signal pulse
    through the hyphae every few seconds (see Stones in the settings). Off by default.

To add a template: write a class with step(model, active, dt) and a list of PARAMS, and add it to TEMPLATES.
"""
import math

TAU = 2 * math.pi
G = "Stone interaction"


def _p(model, key, default):
    return model.P.get(key, default)


class Reach:
    PARAMS = [
        dict(id="reach_on", group=G, label="Reach for each other", type="toggle", value=True,
             hint="Template 1. New hyphae grow from the rim of every active stone. With 1 stone they grow out all around it. With 2 or more, the growth near each stone lines up toward the other active stones."),
        dict(id="reach_area", group=G, label="Area of influence", min=0.2, max=2.5, step=0.05, value=1.3, unit="m",
             hint="How far from a stone's rim its pull on the local growth reaches. Further out, the mycelium grows as usual."),
        dict(id="reach_strength", group=G, label="Alignment strength", min=0, max=6, step=0.1, value=2.5,
             hint="How strongly tips in the area turn toward the other active stones. It fades toward the edge of the area."),
        dict(id="reach_spread", group=G, label="Spread", min=0, max=90, step=1, value=25, unit="°",
             hint="How wide the fan of new hyphae is around the direction to the other stones."),
        dict(id="reach_burst", group=G, label="Tips when a stone turns on", min=0, max=40, step=1, value=12,
             hint="How many new tips sprout from the rim at once when a stone becomes active."),
        dict(id="reach_rate", group=G, label="New tips per second", min=0, max=10, step=0.1, value=1.5,
             hint="How many more tips keep sprouting from the rim while a stone stays active."),
    ]

    def __init__(self):
        self.was = set()
        self.carry = {}

    def _direction(self, s, active, L):
        """Where growth near stone s should point: the sum of the directions to the other active stones."""
        others = [o for o in L["stones"] if o["id"] in active and o["id"] != s["id"]]
        if not others:
            return None                                   # 1 stone: all around it
        dx = dy = 0.0
        for o in others:
            d = math.hypot(o["x"] - s["x"], o["y"] - s["y"]) or 1.0
            dx += (o["x"] - s["x"]) / d
            dy += (o["y"] - s["y"]) / d
        if math.hypot(dx, dy) < 1e-3:                    # perfectly balanced: aim at the middle of the others
            dx = sum(o["x"] for o in others) / len(others) - s["x"]
            dy = sum(o["y"] for o in others) / len(others) - s["y"]
        return math.atan2(dy, dx)

    def _sprout(self, model, s, aim, k):
        P, rng, r0 = model.P, model.rng, model.L["stone_r"] + 0.02
        spread = math.radians(_p(model, "reach_spread", 25))
        for _ in range(k):
            h = rng.uniform(0, TAU) if aim is None else aim + rng.uniform(-spread, spread)
            x, y = s["x"] + math.cos(h) * r0, s["y"] + math.sin(h) * r0
            node = model._add_node(x, y, -1, -1)
            if node >= 0:
                model._add_tip(x, y, h, node)

    def step(self, model, active, dt):
        L = model.L
        if not _p(model, "reach_on", True) or not active:
            self.was = set(active)
            return []
        area = _p(model, "reach_area", 1.3)
        strength = _p(model, "reach_strength", 2.5)
        zones, aims = [], {}
        for s in L["stones"]:
            if s["id"] not in active:
                continue
            aim = self._direction(s, active, L)
            aims[s["id"]] = aim
            zones.append((s["x"], s["y"], L["stone_r"] + area))
            # sprout: a burst when the stone (or the set of stones) changes, then a steady trickle
            k = int(_p(model, "reach_burst", 12)) if s["id"] not in self.was or set(active) != self.was else 0
            self.carry[s["id"]] = self.carry.get(s["id"], 0.0) + _p(model, "reach_rate", 1.5) * dt
            k += int(self.carry[s["id"]])
            self.carry[s["id"]] -= int(self.carry[s["id"]])
            if k:
                self._sprout(model, s, aim, k)
        self.was = set(active)

        # line up the local growth: tips inside a stone's area turn toward its aim (or straight out, for 1 stone)
        rim = L["stone_r"]
        for tip in model.tips:
            for s in L["stones"]:
                if s["id"] not in aims:
                    continue
                d = math.hypot(tip.x - s["x"], tip.y - s["y"]) - rim
                if d > area:
                    continue
                aim = aims[s["id"]]
                want = math.atan2(tip.y - s["y"], tip.x - s["x"]) if aim is None else aim
                w = strength * (1 - max(0.0, d) / area)
                tip.h += math.sin(want - tip.h) * w * dt
                break
        return zones


class Pulse:
    PARAMS = [
        dict(id="pulse_on", group=G, label="Pulse and feed", type="toggle", value=False,
             hint="Template 2, the stone behaviour from before: an active stone feeds the floor around it and sends a signal pulse every few seconds (settings under Stones)."),
    ]

    def step(self, model, active, dt):
        want = set(active) if _p(model, "pulse_on", False) else set()
        for k in want - model.touched:
            model.touch(k, True)
        for k in model.touched - want:
            model.touch(k, False)
        return []


TEMPLATES = [Reach, Pulse]
PARAMS = [p for t in TEMPLATES for p in t.PARAMS]


class StoneInteractions:
    """Holds which stones are active and runs every template on the model after each step."""

    def __init__(self):
        self.active = []
        self.templates = [t() for t in TEMPLATES]

    def set_active(self, ids):
        self.active = [i for i in ids if i in ("k1", "k2", "k3", "k4")]

    def reset(self):
        self.templates = [t() for t in TEMPLATES]       # so the stones sprout again after a Reset

    def step(self, model, dt):
        dts = dt * model.P["time_scale"]
        zones = []
        for t in self.templates:
            zones += t.step(model, self.active, dts) or []
        # v3 lets tips grow past its edges and gaps inside these areas
        model.stone_zones = zones
