"""v4: natural growth forms. Every stone grows one kind of colony, the way real fungi grow in a dish.

This builds on the natural model in mycelium.py and doesn't change it (v1, v2 and v3 keep running as before).
The four stones grow at the same time, side by side, so the forms can be compared. Each colony is round and
stops at its own "Size", so it stays a controlled shape and never fills the floor. No footsteps here.

The forms, all seen in fungi grown on plates:

rhizo    Rhizomorphic: a few thick, rope-like cords that race straight out from the middle and rarely split.
cotton   Tomentose (cottony): a dense, fuzzy, even disc of fine, curly hyphae, with no clear strands.
rings    Rings (zonation): growth comes in waves, so the colony lays down rings of dense, bushy growth
         with straight, thin runners between them (like Neurospora on a day/night rhythm).
fan      Foraging fan: on poor food, sparse feathery branches that keep their distance from each other,
         so the colony is a fractal fan with a lot of empty space in it.
sector   Sectors: the colony is split into wedges that alternate between the cord look and the cottony look,
         like a culture where one part has mutated.

How: each colony takes the tips closest to its stone and, every step, nudges them: how hard they point outward,
how much they wiggle, how often they split, how fast they grow, and whether they stop near other hyphae.
The thickness of each form is set when drawing (cords thick, cotton fine).
"""
import math
import numpy as np

from .mycelium import Mycelium, TAU, OCC_CELL
from .params import PARAMS as BASE_PARAMS, LAYOUT

FORMS = [["rhizo", "Rhizomorphic (thick cords)"], ["cotton", "Tomentose (cottony mat)"],
         ["rings", "Rings"], ["fan", "Foraging fan (sparse, fractal)"], ["sector", "Sectors"]]
DEFAULT_FORM = {"k1": "rhizo", "k2": "cotton", "k3": "rings", "k4": "fan"}

# the natural settings get other starting values here: only the stones grow, nothing else
OVERRIDES = dict(start="stones", start_tips=12, lateral_rate=0.0, max_tips=2400, wiggle=6, self_avoid=0.0,
                 chemotropism=0.0, fuse=False, show_tips=False, branch_angle=40, branch_var=0.3,
                 cost=0.0, dieback=0.0, base_width=0.6, flow_width=1.2, tip_speed=4)

G = "Natural forms"
FORM_PARAMS = []
for k in ["k1", "k2", "k3", "k4"]:
    FORM_PARAMS += [
        dict(id=f"{k}_form", group=G, label=f"{k}: form", type="select", value=DEFAULT_FORM[k], kind="reset", options=FORMS,
             hint="Which natural growth form this stone grows. Press Reset to see a new choice grow from the start."),
        dict(id=f"{k}_size", group=G, label=f"{k}: size", min=0.2, max=1.5, step=0.05, value=0.9, unit="m",
             hint="How far the colony reaches from the stone's rim. It stops there, which gives the round outline."),
        dict(id=f"{k}_speed", group=G, label=f"{k}: speed", min=0.2, max=5, step=0.1, value=1.0, unit="×",
             hint="How fast this colony grows, compared to the others."),
    ]
FORM_PARAMS += [
    dict(id="rhizo_cords", group=G, label="Rhizomorphic: number of cords", min=3, max=40, step=1, value=14,
         hint="How many cords leave the stone. Each one splits now and then into a narrow fork."),
    dict(id="rhizo_split", group=G, label="Rhizomorphic: split every", min=5, max=80, step=1, value=30, unit="cm",
         hint="How far a cord grows before it forks."),
    dict(id="rhizo_thick", group=G, label="Rhizomorphic: thickness", min=0.3, max=5, step=0.1, value=1.3, unit="×"),
    dict(id="cotton_curl", group=G, label="Cottony: curl", min=0, max=8, step=0.1, value=3.5,
         hint="How much the fine hyphae of the mat wander and curl. More gives a fluffier mat."),
    dict(id="cotton_split", group=G, label="Cottony: split every", min=1, max=15, step=0.5, value=3.5, unit="cm"),
    dict(id="cotton_thick", group=G, label="Cottony: thickness", min=0.2, max=2, step=0.05, value=0.45, unit="×"),
    dict(id="rings_spacing", group=G, label="Rings: spacing", min=5, max=50, step=1, value=18, unit="cm",
         hint="The distance from one ring to the next."),
    dict(id="rings_width", group=G, label="Rings: ring width", min=0.1, max=0.9, step=0.05, value=0.35,
         hint="How much of each step from ring to ring is the dense ring. The rest is thin, straight runners."),
    dict(id="fan_spacing", group=G, label="Foraging fan: spacing", min=1, max=10, step=0.25, value=3.5, unit="cm",
         hint="How close a branch may come to another one before it stops. Bigger gives a sparser, airier fan."),
    dict(id="fan_split", group=G, label="Foraging fan: split every", min=2, max=30, step=0.5, value=7, unit="cm"),
    dict(id="sector_count", group=G, label="Sectors: number of wedges", min=2, max=12, step=1, value=6),
]
PARAMS = FORM_PARAMS + [dict(p, value=OVERRIDES.get(p["id"], p["value"])) for p in BASE_PARAMS]
DEFAULTS = {p["id"]: p["value"] for p in PARAMS}
THICK = {"rhizo": "rhizo_thick", "cotton": "cotton_thick"}


class Forms(Mycelium):
    def __init__(self, params=None):
        P = dict(DEFAULTS)
        if params:
            P.update(params)
        super().__init__(P)

    def reset(self):
        super().reset()
        self.carry = {}
        self.extra_tips = 0
        self.seen = set()                             # tips we already know (a new one is a fresh branch)

    def footstep(self, x, y):
        pass                                          # no footsteps in v4

    def _colony_of(self, x, y):
        """Index of the closest stone for every point (numpy arrays)."""
        st = self.L["stones"]
        sx = np.array([s["x"] for s in st]); sy = np.array([s["y"] for s in st])
        d = (x[:, None] - sx[None, :]) ** 2 + (y[:, None] - sy[None, :]) ** 2
        return np.argmin(d, axis=1)

    def _form(self, s, angle):
        f = self.P.get(f"{s['id']}_form", DEFAULT_FORM[s["id"]])
        if f == "sector":                             # alternate wedges: cords, cotton, cords, ...
            n = int(self.P["sector_count"])
            i = int(((angle % TAU) / TAU) * n)
            return "rhizo" if i % 2 == 0 else "cotton"
        return f

    def step(self, dt):
        P = self.P
        dts = dt * P["time_scale"]
        r0 = self.L["stone_r"]
        stones = self.L["stones"]
        rng = self.rng
        # new hyphae ("runners") sprout from under each stone. Cords only at the start: their number is fixed.
        for s in stones:
            f = P.get(f"{s['id']}_form", DEFAULT_FORM[s["id"]])
            first = self.steps < 2
            burst = {"rhizo": int(P["rhizo_cords"]), "cotton": 30, "rings": 24, "fan": 10, "sector": 30}.get(f, 10)
            rate = {"rhizo": 0, "cotton": 3, "rings": 0.5, "fan": 1.0, "sector": 2}.get(f, 1)
            self.carry[s["id"]] = self.carry.get(s["id"], 0.0) + rate * dts * P[f"{s['id']}_speed"]
            k = int(self.carry[s["id"]]); self.carry[s["id"]] -= k
            k += burst if first else 0
            for j in range(k):
                h = (j / k * TAU + rng.uniform(-0.15, 0.15)) if first else rng.uniform(0, TAU)
                x, y = s["x"] + math.cos(h) * (r0 + 0.02), s["y"] + math.sin(h) * (r0 + 0.02)
                node = self._add_node(x, y, -1, -1)
                if node >= 0:
                    self._add_tip(x, y, h, node)
                    self.seen.add(self.tips[-1].id) if len(self.tips) and self.tips[-1].node == node else None
        if self.steps < 2:
            for tp in self.tips:                          # the model's own start tips: runners too
                self.seen.add(tp.id)

        tips = self.tips
        if tips:
            tx = np.fromiter((t.x for t in tips), np.float64, len(tips))
            ty = np.fromiter((t.y for t in tips), np.float64, len(tips))
            col = self._colony_of(tx, ty)
            counts = np.bincount(col, minlength=4)
            by_node = {}
            for tp in tips:
                by_node.setdefault(tp.node, []).append(tp)
            for i, tp in enumerate(tips):
                s = stones[col[i]]
                k = s["id"]
                dx, dy = tp.x - s["x"], tp.y - s["y"]
                d = math.hypot(dx, dy) - r0              # distance from the stone's rim
                if d >= P[f"{k}_size"]:
                    tp.energy = -1                       # the round edge of the colony
                    continue
                out = math.atan2(dy, dx)
                f = self._form(s, out)
                new = tp.id not in self.seen
                if new:                                  # a branch that just split off
                    self.seen.add(tp.id)
                    for sib in by_node.get(tp.node, []):  # its sibling starts counting its distance from here too
                        sib.ox, sib.oy = tp.x, tp.y
                    if tp.goal is None and (f == "cotton" or (f == "rings" and self._in_ring(d))):
                        L = (0.02 + 0.03 * rng.random()) * (2.2 if f == "rings" else 1.0)
                        tp.goal = ("twig", tp.x, tp.y, L)  # a short, curly side hypha: the fuzz
                        tp.h += rng.choice([-1, 1]) * rng.uniform(0.6, 1.4)
                tp.energy = 1.0                          # the colonies are well fed: their shape is set by the form
                tp.fast = P[f"{k}_speed"]
                full = counts[col[i]] > 700              # keep every colony to a fair share of the tips
                g = tp.goal
                if g is not None and g[0] == "twig":
                    if math.hypot(tp.x - g[1], tp.y - g[2]) > g[3]:
                        tp.energy = -1
                        continue
                    tp.h += rng.normal(0, P["cotton_curl"] * math.sqrt(dts))
                    tp.fast *= 0.7
                    tp.to_branch = max(tp.to_branch, 0.015) if not full else 1.0
                    if tp.to_branch > 0.02:
                        tp.to_branch = 0.012 + 0.01 * rng.random()
                    continue
                if f == "rhizo":
                    tp.h += math.sin(out - tp.h) * 0.9 * dts + rng.normal(0, 0.45 * math.sqrt(dts))
                    split = P["rhizo_split"] / 100
                    tp.fast *= 1.5
                elif f == "cotton":
                    tp.h += math.sin(out - tp.h) * 1.0 * dts + rng.normal(0, 0.8 * math.sqrt(dts))
                    split = P["cotton_split"] / 100
                    tp.fast *= 0.8
                elif f == "rings":
                    tp.h += math.sin(out - tp.h) * 3.0 * dts
                    split = 0.02 if self._in_ring(d) else 1.0
                else:                                    # fan
                    tp.h += math.sin(out - tp.h) * 0.6 * dts + rng.normal(0, 0.3 * math.sqrt(dts))
                    split = P["fan_split"] / 100
                    # foraging hyphae keep their distance: a tip that comes close to another hypha stops
                    if d > 0.08 and math.hypot(tp.x - tp.ox, tp.y - tp.oy) > 0.05 and \
                            self._near_node(tp.x, tp.y, P["fan_spacing"] / 100, tp) >= 0:
                        tp.energy = -1
                        continue
                if full:
                    tp.to_branch = max(tp.to_branch, 0.05)
                elif tp.to_branch > split:
                    tp.to_branch = split * (0.6 + 0.8 * rng.random())
            self.tips = [tp for tp in tips if tp.energy > 0]
            if len(self.seen) > 20000:
                self.seen &= {tp.id for tp in self.tips}
        super().step(dt)

    def _in_ring(self, d):
        sp = self.P["rings_spacing"] / 100
        return (d % sp) > sp * (1 - self.P["rings_width"])

    def frame(self):
        # the thickness of each form is set here, when drawing: cords thick, cotton fine
        n = self.n
        keep = self.width[:n].copy()
        if n:
            col = self._colony_of(self.nx[:n].astype(np.float64), self.ny[:n].astype(np.float64))
            stones = self.L["stones"]
            ang = np.arctan2(self.ny[:n] - np.array([s["y"] for s in stones])[col],
                             self.nx[:n] - np.array([s["x"] for s in stones])[col])
            mul = np.ones(n, np.float32)
            for c, s in enumerate(stones):
                f = self.P.get(f"{s['id']}_form", DEFAULT_FORM[s["id"]])
                m = col == c
                if f == "sector":
                    nsec = int(self.P["sector_count"])
                    idx = ((ang % TAU) / TAU * nsec).astype(int) % 2
                    mul[m & (idx == 0)] = self.P["rhizo_thick"]
                    mul[m & (idx == 1)] = self.P["cotton_thick"]
                elif f in THICK:
                    mul[m] = self.P[THICK[f]]
                elif f == "fan":
                    mul[m] = 0.8
                elif f == "rings":
                    mul[m] = 0.55
            self.width[:n] *= mul
        try:
            return super().frame()
        finally:
            self.width[:n] = keep
