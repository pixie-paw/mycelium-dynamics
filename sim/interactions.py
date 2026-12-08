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

"Idle cycle" (idle_*)
    For when nobody touches a stone: one stone at a time grows a round bloom of hyphae from underneath it.
    When the bloom has reached "Bloom size" all around, it waits a moment, slowly fades away, and the next
    stone (k1, k2, k3, k4, k1, ...) starts its bloom. While someone touches a stone the cycle waits.

"Footsteps grow toward the stone" (seek_*)
    A footstep in the interaction zone sprouts a few hyphae at the foot that grow toward a stone: a touched
    stone if there is one (the closest), otherwise the stone that is blooming in the idle cycle. A step close
    to the last one (in distance and time) is the same person: the hyphae of their last step then grow into
    the new step (no new hyphae), so one person draws one path. When they stop, the path grows on to the stone.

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


class Idle:
    PARAMS = [
        dict(id="idle_on", group=G, label="Idle cycle", type="toggle", value=True,
             hint="While nobody touches a stone, one stone at a time grows a round bloom from underneath. When it's full it fades slowly and the next stone starts (k1, k2, k3, k4, ...)."),
        dict(id="idle_radius", group=G, label="Bloom size", min=0.3, max=2.5, step=0.05, value=1.2, unit="m",
             hint="How far the bloom reaches from the stone's rim. Hyphae stop at this edge, which gives the round outline."),
        dict(id="idle_speed", group=G, label="Bloom speed", min=0.5, max=10, step=0.1, value=2, unit="×",
             hint="How much faster the bloom grows than the rest of the mycelium."),
        dict(id="idle_time", group=G, label="Bloom time", min=3, max=90, step=1, value=25, unit="s",
             hint="How long a stone blooms before the bloom is shown and fades (it also waits until the bloom has reached its edge all around)."),
        dict(id="idle_branch", group=G, label="Bloom density", min=3, max=40, step=0.5, value=14, unit="cm",
             hint="How far a hypha in the outer part of the bloom grows before it splits. Small gives a dense, fine bloom, big gives a few long rays. The inner part doesn't split, so it stays a few thick veins."),
        dict(id="idle_rate", group=G, label="Bloom tips per second", min=0, max=20, step=0.5, value=5,
             hint="How many new hyphae keep sprouting from under the stone while it blooms. More gives a denser bloom with more thick veins."),
        dict(id="idle_quiet", group=G, label="Quiet floor", type="toggle", value=True,
             hint="During the idle cycle only the bloom (and footstep hyphae) grow. Everything else stops and slowly dies back, so the floor stays dark around the bloom."),
        dict(id="idle_hold", group=G, label="Time to show the full bloom", min=0, max=30, step=0.5, value=4, unit="s"),
        dict(id="idle_fade", group=G, label="Fade time", min=1, max=40, step=0.5, value=8, unit="s",
             hint="How long the full bloom takes to fade away before the next stone starts."),
    ]
    ORDER = ["k1", "k2", "k3", "k4"]
    SECTORS = 36

    def __init__(self):
        self.i, self.phase, self.t0, self.carry = 0, "grow", None, 0.0
        self.quiet, self.burst = 99.0, True             # quiet: seconds since the last touch
        self.n0 = 0                                     # the first node of this bloom (only its own nodes count)

    def stone(self, model):
        return next(s for s in model.L["stones"] if s["id"] == self.ORDER[self.i])

    def _clear_zone(self, model):
        """Take away what grew in the interaction zone on its own (the start points there), so the only
        hyphae in the zone are the ones footsteps make."""
        z, n = model.L["interaction"], model.n
        inz = (model.nx[:n] >= z["x"]) & (model.nx[:n] <= z["x"] + z["w"]) & (model.ny[:n] >= z["y"]) & (model.ny[:n] <= z["y"] + z["h"])
        model.fused[:n][inz] = 0.0
        model.width[:n][inz] = np.minimum(model.width[:n][inz], 0.04)
        model.alive[:n][inz] = False
        for tp in model.tips:
            if tp.goal is None and z["x"] <= tp.x <= z["x"] + z["w"] and z["y"] <= tp.y <= z["y"] + z["h"]:
                tp.energy = -1
        model.tips = [tp for tp in model.tips if tp.energy > 0]

    def _disc(self, model, s, R):
        n = model.n
        return np.hypot(model.nx[:n] - s["x"], model.ny[:n] - s["y"]) <= R

    def _full(self, model, s, R):
        """True when the bloom reaches (nearly) its edge in most directions."""
        if getattr(model, "compactions", 0) != getattr(self, "seen", 0):   # v3 renumbered its nodes
            self.seen = model.compactions
            self.n0 = int((model.last_map[:self.n0] >= 0).sum())
        n, n0 = model.n, min(self.n0, model.n)
        dx, dy = model.nx[n0:n] - s["x"], model.ny[n0:n] - s["y"]
        d = np.hypot(dx, dy)
        edge = model.alive[n0:n] & (d >= R * 0.85) & (d <= R)
        x, y = s["x"] + dx[edge], s["y"] + dy[edge]
        inside = (x >= 0) & (x <= model.W) & (y >= 0) & (y <= model.H)    # sectors off the floor don't count
        sec = ((np.arctan2(dy[edge], dx[edge]) + math.pi) / TAU * self.SECTORS).astype(int) % self.SECTORS
        filled = len(set(sec[inside].tolist()))
        possible = 0
        for k in range(self.SECTORS):
            a = (k + 0.5) / self.SECTORS * TAU - math.pi
            px, py = s["x"] + math.cos(a) * R * 0.9, s["y"] + math.sin(a) * R * 0.9
            possible += 0 <= px <= model.W and 0 <= py <= model.H
        return filled >= 0.8 * max(1, possible)

    def step(self, model, active, dt):
        model.idle_stone, model.idle_phase = None, ""
        model.extra_tips = 0
        if not _p(model, "idle_on", True):
            return []
        # someone touches a stone: the cycle waits until nobody has touched one for 3 s
        if active:
            self.quiet = 0.0
            if self.t0 is not None and self.phase != "fade":
                # the bloom waits too, but keeps its round edge
                s = self.stone(model)
                R = model.L["stone_r"] + _p(model, "idle_radius", 1.2)
                for tp in model.tips:
                    if tp.goal is None and tp.fast <= 1.0 and R <= math.hypot(tp.x - s["x"], tp.y - s["y"]) <= R + 0.1:
                        tp.energy = -1
                model.tips = [tp for tp in model.tips if tp.energy > 0]
            return []
        self.quiet += dt
        if self.quiet < 3.0:
            return []
        now, s = model.t, self.stone(model)
        if self.t0 is None:
            self.t0 = now
            if _p(model, "idle_quiet", True):
                self._clear_zone(model)
        r = model.L["stone_r"]
        R = r + _p(model, "idle_radius", 1.2)
        age = now - self.t0
        model.idle_stone, model.idle_phase = s["id"], self.phase
        model.extra_tips = 300                            # a full bloom needs more tips than the rest
        tips = model.tips
        fan = _p(model, "idle_branch", 14) / 100.0

        if self.phase == "grow":
            k = 18 if self.burst else 0
            if self.burst:
                self.n0 = model.n
            self.burst = False
            self.carry += _p(model, "idle_rate", 5) * dt
            k += int(self.carry); self.carry -= int(self.carry)
            for _ in range(k):
                h = model.rng.uniform(0, TAU)
                x, y = s["x"] + math.cos(h) * (r + 0.02), s["y"] + math.sin(h) * (r + 0.02)
                node = model._add_node(x, y, -1, -1)
                if node >= 0:
                    model._add_tip(x, y, h, node)
            if model.steps % 15 == 0 and ((age >= _p(model, "idle_time", 25) and self._full(model, s, R)) or age > 120):
                self.phase, self.t0 = "show", now
        elif self.phase == "show" and age >= _p(model, "idle_hold", 4):
            self.phase, self.t0 = "fade", now
        elif self.phase == "fade":
            T = _p(model, "idle_fade", 8)
            disc = self._disc(model, s, R + 0.05)
            model.fused[:model.n][disc] = 0.0             # nothing keeps the bloom alive any more
            w = model.width[:model.n]
            w[disc] *= math.exp(-dt * 4.1 / T)             # thick veins (about 3 mm) are gone after T
            if age >= T:
                w[disc] = np.minimum(w[disc], 0.04)        # the next thinning step removes what's left
                self.phase, self.t0 = "grow", now
                self.i = (self.i + 1) % len(self.ORDER)
                self.carry, self.burst = 0.0, True

        # inside the bloom: grow outward and fast. Past its edge: stop (that draws the round outline).
        # While it fades, nothing grows in it.
        if tips:
            for tp in tips:
                d = math.hypot(tp.x - s["x"], tp.y - s["y"])
                if d > R + 0.05 or tp.goal is not None:
                    continue
                if self.phase == "fade":
                    tp.energy = -1
                elif d >= R:
                    tp.energy = -1
                else:
                    out = math.atan2(tp.y - s["y"], tp.x - s["x"])
                    tp.h += math.sin(out - tp.h) * 1.5 * dt
                    tp.fast = max(tp.fast, float(_p(model, "idle_speed", 2)))
                    if d < r + (R - r) * 0.3:
                        tp.to_branch = max(tp.to_branch, 0.03)      # the inner part: veins, no splitting
                    elif tp.to_branch > fan:
                        tp.to_branch = fan * (0.5 + model.rng.random())
                    tp.energy = max(tp.energy, 1.0)
            # quiet floor: outside the bloom only footstep hyphae keep growing
            if _p(model, "idle_quiet", True):
                for tp in tips:
                    if tp.goal is None and math.hypot(tp.x - s["x"], tp.y - s["y"]) > R + 0.05:
                        tp.energy = -1
            model.tips = [tp for tp in tips if tp.energy > 0]
        return []


class Seek:
    PARAMS = [
        dict(id="seek_on", group=G, label="Footsteps grow toward the stone", type="toggle", value=True,
             hint="A footstep in the interaction zone sprouts hyphae at the foot that grow toward a stone: the closest touched stone, or else the stone that is blooming in the idle cycle. They grow like the bloom: 'Bloom speed' and 'Bloom density' set them too."),
        dict(id="seek_tips", group=G, label="Hyphae per footstep", min=0, max=20, step=1, value=4),
        dict(id="seek_pull", group=G, label="Pull toward the stone", min=0, max=8, step=0.1, value=2.5,
             hint="How hard they turn toward the stone. Low lets them wander on the way, high makes straight lines."),
        dict(id="seek_join", group=G, label="Same person within", min=0, max=1.5, step=0.05, value=0.8, unit="m",
             hint="A step this close to the last step (and within 'Steps of one walk') counts as the same person. Then no new hyphae start: the ones from their first step grow on from step to step, so one person draws one path. When they stop walking, the path grows on toward the stone. 0 turns this off."),
        dict(id="seek_gap", group=G, label="Steps of one walk", min=0.3, max=5, step=0.1, value=2, unit="s",
             hint="How much time can pass between two steps of the same person."),
    ]

    def __init__(self):
        self.people = []                                 # the last step of every person walking now
        self.next_pid = 0
        self.leaders = set()                             # the hyphae that draw the path (their side branches only fan out)

    def target(self, model, active, x, y):
        st = [s for s in model.L["stones"] if s["id"] in active]
        if not st and getattr(model, "idle_stone", None):
            st = [s for s in model.L["stones"] if s["id"] == model.idle_stone]
        if not st:
            return None
        return min(st, key=lambda s: (s["x"] - x) ** 2 + (s["y"] - y) ** 2)

    def footstep(self, model, active, x, y):
        if not _p(model, "seek_on", True):
            return
        s = self.target(model, active, x, y)
        if s is None:
            return
        # is this the next step of someone who's already walking?
        join, gap = _p(model, "seek_join", 0.8), _p(model, "seek_gap", 2)
        self._forget(model, gap)
        near = [p for p in self.people if math.hypot(p["x"] - x, p["y"] - y) <= join]
        if near:
            # yes: no new hyphae. The ones this person already has grow on to the new step, making a path.
            person = min(near, key=lambda p: math.hypot(p["x"] - x, p["y"] - y))
            person.update(x=x, y=y, t=model.t)
            for tp in model.tips:
                if tp.goal is not None and tp.goal[0] != "side" and tp.goal[-1] == person["pid"]:
                    tp.goal = ("foot", x, y, person["pid"])
            return
        # a new person: a few hyphae at the foot. While they walk these only follow their steps.
        node = model._add_node(x, y, -1, -1)
        if node < 0:
            return
        self.next_pid += 1
        pid = self.next_pid
        self.people.append(dict(pid=pid, x=x, y=y, t=model.t))
        aim = math.atan2(s["y"] - y, s["x"] - x)
        for _ in range(int(_p(model, "seek_tips", 4))):
            before = len(model.tips)
            model._add_tip(x, y, aim + model.rng.uniform(-0.9, 0.9), node)
            if len(model.tips) > before:
                model.tips[-1].goal = ("stone", s["id"], pid)
                self.leaders.add(model.tips[-1].id)

    def _forget(self, model, gap):
        """People who haven't stepped for a while stopped walking: their path now grows on toward the stone."""
        gone = {p["pid"]: p for p in self.people if model.t - p["t"] > gap}
        if not gone:
            return
        self.people = [p for p in self.people if p["pid"] not in gone]
        for tp in model.tips:
            if tp.goal is not None and tp.goal[0] in ("foot", "wait") and tp.goal[-1] in gone:
                p = gone[tp.goal[-1]]
                s = self.target(model, [], p["x"], p["y"]) or min(model.L["stones"], key=lambda q: (q["x"] - p["x"]) ** 2 + (q["y"] - p["y"]) ** 2)
                tp.goal = ("stone", s["id"], tp.goal[-1])

    def step(self, model, active, dt):
        stones = {s["id"]: s for s in model.L["stones"]}
        r = model.L["stone_r"]
        # footstep hyphae grow like the bloom: same speed and the same branching (the Bloom settings)
        pull, fast = _p(model, "seek_pull", 2.5), float(_p(model, "idle_speed", 2))
        fan = _p(model, "idle_branch", 14) / 100.0
        self._forget(model, _p(model, "seek_gap", 2))
        side_len = 0.3 * _p(model, "idle_radius", 1.2)  # side fans are a small copy of the bloom
        for tp in model.tips:
            g = tp.goal
            if g is None:
                continue
            if g[0] in ("foot", "stone", "wait") and tp.id not in self.leaders:
                g = tp.goal = ("side", tp.x, tp.y, g[-1])  # a new branch off the path: it fans out like the bloom
            if g[0] == "side":
                d = math.hypot(tp.x - g[1], tp.y - g[2])
                if d > side_len:
                    tp.energy = -1                        # the edge of the little fan
                    continue
                if d > 0.01:                              # outward from where it left the path, like the bloom
                    out = math.atan2(tp.y - g[2], tp.x - g[1])
                    tp.h += math.sin(out - tp.h) * 1.5 * dt
                tp.fast = max(tp.fast, fast)
                tp.energy = max(tp.energy, 1.0)
                if d < side_len * 0.3:
                    tp.to_branch = max(tp.to_branch, 0.03)          # a short stem first, then the fan
                elif tp.to_branch > fan:
                    tp.to_branch = fan * (0.5 + model.rng.random())
                continue
            if g[0] == "wait":                            # reached the newest step: waits there for the next one
                tp.fast = 0.0
                tp.energy = max(tp.energy, 1.0)
                continue
            if g[0] == "foot":
                gx, gy = g[1], g[2]
                if math.hypot(gx - tp.x, gy - tp.y) < 0.04:
                    tp.goal = ("wait",) + g[1:]
                    tp.fast = 0.0
                    continue
                turn, boost = pull * 2, 2.0               # a bit faster, to keep up with a walk
            else:
                st = stones[g[1]]
                gx, gy = st["x"], st["y"]
                if math.hypot(gx - tp.x, gy - tp.y) < r + 0.06:
                    tp.goal = None                        # arrived: from here on it's a normal hypha
                    self.leaders.discard(tp.id)
                    continue
                turn, boost = pull, 1.0
            if tp.to_branch > fan * 2:
                tp.to_branch = fan * (1 + 2 * model.rng.random())   # the path sends off side fans now and then
            want = math.atan2(gy - tp.y, gx - tp.x)
            tp.h += math.sin(want - tp.h) * turn * dt
            tp.fast = max(tp.fast, fast * boost)
            tp.energy = max(tp.energy, 1.0)
        model.tips = [tp for tp in model.tips if tp.energy > 0]
        if len(self.leaders) > 200:
            self.leaders &= {tp.id for tp in model.tips}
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


TEMPLATES = [Reach, Bond, Flash, Idle, Seek, Pulse]   # in this order: Bond resets the speed, Flash adds to it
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

    def footstep(self, model, x, y):
        for t in self.templates:
            if hasattr(t, "footstep"):
                t.footstep(model, self.active, x, y)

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
