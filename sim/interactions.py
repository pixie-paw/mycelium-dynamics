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

"Fast bond zone" (bond_*)
    A zone that depends on which stones are active, where the tips grow faster, so the bond between the
    stones shows up before the rest:
      1 stone   a ring around the stone,
      2 stones  a band from one stone to the other,
      3 or 4    the whole area between them (or, with the "Lines" shape, a band along every pair).
    "Zone width" sets how far the zone reaches past the stones, "Speed in the zone" how much faster it is.

"Touch flash" (flash_*)
    Made so a visitor sees a touch right away, even a 1 second one: the moment a stone turns on, the tips
    around it shoot out "Flash speed" times faster, fading back over "Flash time", and one signal runs
    through the hyphae from the stone. The longer the touch, the further the reach and bond growth gets.

"Pulse and feed" (pulse_on)
    The stone behaviour from before: an active stone feeds the floor around it and sends a signal pulse
    through the hyphae every few seconds (see Stones in the settings). Off by default.

To add a template: write a class with step(model, active, dt) and a list of PARAMS, and add it to TEMPLATES.
"""
import math

import numpy as np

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
        dict(id="reach_strength", group=G, label="Alignment strength", min=0, max=6, step=0.1, value=3.0,
             hint="How strongly tips in the area turn toward the other active stones. It fades toward the edge of the area."),
        dict(id="reach_spread", group=G, label="Spread", min=0, max=90, step=1, value=25, unit="°",
             hint="How wide the fan of new hyphae is around the direction to the other stones."),
        dict(id="reach_burst", group=G, label="Tips when a stone turns on", min=0, max=60, step=1, value=30,
             hint="How many new tips sprout from the rim at once when a stone becomes active."),
        dict(id="reach_rate", group=G, label="New tips per second", min=0, max=15, step=0.5, value=4,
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
        strength = _p(model, "reach_strength", 3.0)
        zones, aims = [], {}
        for s in L["stones"]:
            if s["id"] not in active:
                continue
            aim = self._direction(s, active, L)
            aims[s["id"]] = aim
            zones.append((s["x"], s["y"], L["stone_r"] + area))
            # sprout: a burst when the stone (or the set of stones) changes, then a steady trickle
            k = int(_p(model, "reach_burst", 30)) if s["id"] not in self.was or set(active) != self.was else 0
            self.carry[s["id"]] = self.carry.get(s["id"], 0.0) + _p(model, "reach_rate", 4) * dt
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


def _hull(pts):
    """Convex hull of a few points (monotone chain), counter-clockwise."""
    pts = sorted(set(pts))
    if len(pts) <= 2:
        return pts
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def _seg_dist(px, py, a, b):
    """Distance from points (numpy arrays) to the segment a-b."""
    ax, ay = a; bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / L2, 0, 1) if L2 > 0 else 0.0
    return np.hypot(px - (ax + t * dx), py - (ay + t * dy))


class Bond:
    PARAMS = [
        dict(id="bond_on", group=G, label="Fast bond zone", type="toggle", value=True,
             hint="Template 2. Tips grow faster in a zone between the active stones, so the bond between them shows up first. With 1 stone the zone is a ring around it."),
        dict(id="bond_speed", group=G, label="Speed in the zone", min=1, max=10, step=0.1, value=4, unit="×",
             hint="How much faster tips grow inside the zone than everywhere else."),
        dict(id="bond_width", group=G, label="Zone width", min=0.1, max=1.5, step=0.05, value=0.45, unit="m",
             hint="How far the zone reaches past the stones (and past the line between them)."),
        dict(id="bond_shape", group=G, label="Zone shape", type="select", value="area",
             options=[["area", "Area between the stones"], ["lines", "Lines between every pair"]],
             hint="With 3 or 4 stones: the whole area between them, or only bands along the lines from each stone to each other one. With 1 or 2 stones both are the same."),
        dict(id="bond_show", group=G, label="Show the zone", type="toggle", value=False,
             hint="Draws the zone as a faint thin outline, so you can see where it is."),
    ]

    def _pieces(self, model, active):
        """The zone as convex pieces: each is (points, width). A point counts when it's within width of a piece."""
        pts = [(s["x"], s["y"]) for s in model.L["stones"] if s["id"] in active]
        w = _p(model, "bond_width", 0.45) + model.L["stone_r"]
        if len(pts) <= 2 or _p(model, "bond_shape", "area") == "area":
            return [(_hull(pts), w)]
        return [([a, b], w) for i, a in enumerate(pts) for b in pts[i + 1:]]

    @staticmethod
    def _inside(px, py, hull, w):
        if len(hull) == 1:
            return np.hypot(px - hull[0][0], py - hull[0][1]) <= w
        d = np.full(px.shape, np.inf)
        for i in range(len(hull)):
            d = np.minimum(d, _seg_dist(px, py, hull[i], hull[(i + 1) % len(hull)]))
        inn = d <= w
        if len(hull) >= 3:                            # inside the polygon itself (counter-clockwise)
            poly = np.ones(px.shape, bool)
            for i in range(len(hull)):
                (ax, ay), (bx, by) = hull[i], hull[(i + 1) % len(hull)]
                poly &= (bx - ax) * (py - ay) - (by - ay) * (px - ax) >= 0
            inn |= poly
        return inn

    @staticmethod
    def outline(hull, w, k=20):
        """The outline of one piece, for drawing: the hull of circles of radius w around its corners."""
        ring = [(x + w * math.cos(a), y + w * math.sin(a)) for (x, y) in hull
                for a in np.linspace(0, TAU, k, endpoint=False)]
        return [[round(x, 3), round(y, 3)] for (x, y) in _hull(ring)]

    def step(self, model, active, dt):
        tips = model.tips
        for tp in tips:
            tp.fast = 1.0
        model.bond_zone = []
        if not _p(model, "bond_on", True) or not active:
            return []
        pieces = self._pieces(model, active)
        if _p(model, "bond_show", False):
            model.bond_zone = [self.outline(h, w) for (h, w) in pieces]
        if not tips:
            return []
        px = np.fromiter((tp.x for tp in tips), np.float64, len(tips))
        py = np.fromiter((tp.y for tp in tips), np.float64, len(tips))
        inn = np.zeros(len(tips), bool)
        for (h, w) in pieces:
            inn |= self._inside(px, py, h, w)
        fast = float(_p(model, "bond_speed", 4))
        for i in np.nonzero(inn)[0]:
            tips[i].fast = fast
            tips[i].energy = max(tips[i].energy, 1.0)     # the stone feeds them, so fast tips don't starve
        return []


class Flash:
    PARAMS = [
        dict(id="flash_on", group=G, label="Touch flash", type="toggle", value=True,
             hint="Template 3. The moment a stone turns on, the tips around it shoot out very fast for a short time, and a signal runs through the hyphae from the stone (the orange tint). So even a 1 second touch shows."),
        dict(id="flash_speed", group=G, label="Flash speed", min=1, max=25, step=0.5, value=12, unit="×",
             hint="How much faster the tips around the stone grow right after the touch. It fades back to normal over the flash time."),
        dict(id="flash_time", group=G, label="Flash time", min=0.3, max=6, step=0.1, value=2, unit="s",
             hint="How long the flash lasts after the stone turns on."),
        dict(id="flash_radius", group=G, label="Flash reach", min=0.2, max=2, step=0.05, value=0.8, unit="m",
             hint="How far from the stone's rim the tips get the flash."),
        dict(id="flash_signal", group=G, label="Signal on touch", type="toggle", value=True,
             hint="Sends one signal through the hyphae from the stone when it turns on. You see it as orange running along the lines, and the tips it reaches react (see Response)."),
    ]

    def __init__(self):
        self.was = set()

    def step(self, model, active, dt):
        L, now = model.L, model.t
        since = model.stone_since
        new = set(active) - self.was
        self.was = set(active)
        if not _p(model, "flash_on", True) or not active:
            return []
        r = L["stone_r"]
        if _p(model, "flash_signal", True):
            for s in L["stones"]:
                if s["id"] in new:
                    model.excite(s["x"], s["y"], _p(model, "stone_signal", 1.2), r + _p(model, "stone_reach", 0.5))
        T, k, reach = _p(model, "flash_time", 2), _p(model, "flash_speed", 12), _p(model, "flash_radius", 0.8)
        fresh = [(s, 1 - (now - since[s["id"]]) / T) for s in L["stones"]
                 if s["id"] in active and now - since.get(s["id"], -1e9) < T]
        if not fresh or not model.tips:
            return []
        tips = model.tips
        px = np.fromiter((tp.x for tp in tips), np.float64, len(tips))
        py = np.fromiter((tp.y for tp in tips), np.float64, len(tips))
        mul = np.ones(len(tips))
        for s, left in fresh:
            near = np.hypot(px - s["x"], py - s["y"]) - r <= reach
            mul = np.where(near, np.maximum(mul, 1 + (k - 1) * left), mul)
        for i in np.nonzero(mul > 1)[0]:
            tp = tips[i]
            tp.fast = max(tp.fast, float(mul[i]))
            tp.energy = max(tp.energy, 1.0)
        return []


class Pulse:
    PARAMS = [
        dict(id="pulse_on", group=G, label="Pulse and feed", type="toggle", value=False,
             hint="Template 4, the stone behaviour from before: an active stone feeds the floor around it and sends a signal pulse every few seconds (settings under Stones)."),
    ]

    def step(self, model, active, dt):
        want = set(active) if _p(model, "pulse_on", False) else set()
        for k in want - model.touched:
            model.touch(k, True)
        for k in model.touched - want:
            model.touch(k, False)
        return []


TEMPLATES = [Reach, Bond, Flash, Pulse]   # in this order: Bond resets the speed, Flash adds to it
PARAMS = [p for t in TEMPLATES for p in t.PARAMS]


class StoneInteractions:
    """Holds which stones are active and runs every template on the model after each step."""

    def __init__(self):
        self.active = []
        self.templates = [t() for t in TEMPLATES]

        self.since = {}                                 # when each stone turned on (model time)

    def set_active(self, ids):
        self.active = [i for i in ids if i in ("k1", "k2", "k3", "k4")]

    def reset(self):
        self.templates = [t() for t in TEMPLATES]       # so the stones sprout and flash again after a Reset
        self.since = {}

    def step(self, model, dt):
        dts = dt * model.P["time_scale"]
        for k in self.active:
            if k not in self.since or self.since[k] > model.t:   # (model time restarts at a Reset)
                self.since[k] = model.t
        for k in list(self.since):
            if k not in self.active:
                del self.since[k]
        model.stone_since = self.since
        zones = []
        for t in self.templates:
            zones += t.step(model, self.active, dts) or []
        # v3 lets tips grow past its edges and gaps inside these areas
        model.stone_zones = zones
