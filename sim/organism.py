"""v3: the same mycelium, grown as compact organisms with a shape, and never covering more than a set part of the floor.

This builds on the natural model in mycelium.py and doesn't change it. v1 and v2 keep running on that one.

The look comes from a slime mould plasmodium seen from above: a dense core, thick veins that split
into thinner ones, and rounded fan-shaped lobes at the edge. Three things make that happen here:

1. An outline (the "front"). Every start point is one organism with an edge around it. The edge moves
   outward at "Edge speed" and has "Lobes": it bulges out at a few angles, like petals. Tips that reach
   the edge wait there until it moves on, so the tips pile up along the edge and branch into dense fans,
   while the hyphae behind the edge turn into a few thick veins (the transport rule) and the fine ones
   die back. Tips also keep pointing outward from their organism ("Outward pull"), so it grows like a
   disc and not like a tangle.
2. A coverage limit. Every few steps we measure how much of the floor has hyphae on it (4 cm cells,
   the same as the readout). As it gets near "Max coverage", the edges slow down and side branches stop.
   Over the limit, the edges pull back a little and die-back gets stronger, so it settles just under the
   limit instead of filling the floor. A slow "Breathing" of the edge keeps it alive once it's settled.
3. The signal still works the same, and a tip that a signal reaches may cross the edge. So a footstep or
   a touched stone makes hyphae burst out of the outline toward the person, and the edge catches up later.
"""
import math
import numpy as np

from .mycelium import Mycelium, TAU, MAX_NODES
from .params import PARAMS as BASE_PARAMS, LAYOUT

COVER_CELL = 0.04

# the natural settings get different starting values in v3, so it starts out looking like an organism
OVERRIDES = dict(branch_len=7, branch_var=0.4, branch_angle=50, lateral_rate=0.0, max_tips=900,
                 wiggle=25, self_avoid=0.0, chemotropism=0.3, flow_width=1.2, dieback=0.8,
                 base_width=0.5, start_tips=10, tip_speed=5, show_tips=False)

G = "Organism"
ORGANISM_PARAMS = [
    dict(id="coverage_limit", group=G, label="Max coverage", min=20, max=90, step=1, value=68, unit="%",
         hint="The most of the floor the mycelium may cover (in 4 cm cells, like the Coverage readout). Near it, growth slows down. Over it, the edges pull back."),
    dict(id="front_speed", group=G, label="Edge speed", min=0.5, max=10, step=0.1, value=1.5, unit="cm/s",
         hint="How fast the edge of every organism moves outward. Tips wait at the edge, so this sets how fast the organisms get bigger."),
    dict(id="lobes", group=G, label="Lobes", min=0, max=12, step=1, value=7,
         hint="How many rounded bulges (like petals) the edge has. 0 grows a round disc."),
    dict(id="lobe_depth", group=G, label="Lobe depth", min=0, max=0.8, step=0.05, value=0.35,
         hint="How far the lobes stick out compared to the dips between them."),
    dict(id="outward", group=G, label="Outward pull", min=0, max=3, step=0.05, value=1.0,
         hint="How strongly tips keep pointing away from the middle of their organism. 0 lets them wander."),
    dict(id="breathing", group=G, label="Breathing", min=0, max=0.3, step=0.01, value=0.05,
         hint="The edge slowly swells and shrinks by this much (a part of its size), so the organism keeps moving once it's settled."),
    dict(id="vein_memory", group=G, label="Vein memory", min=2, max=120, step=1, value=20, unit="s",
         hint="How long a fused hypha stays alive without leading to a growing tip. Short leaves only a few thick veins behind the edge, long keeps a dense web."),
    dict(id="max_size", group=G, label="Max organism size", min=0.2, max=3, step=0.05, value=0.8, unit="m",
         hint="The furthest an organism's edge gets from its start (or from its stone's rim), so organisms stay separate shapes."),
    dict(id="gap", group=G, label="Gap between organisms", min=0, max=80, step=1, value=25, unit="cm",
         hint="The empty space kept between two organisms. They grow toward each other but stop this far apart, like fungal colonies on a plate. 0 lets them merge."),
    dict(id="fan_zone", group=G, label="Fan zone", min=0, max=0.95, step=0.05, value=0.6,
         hint="Tips only split in the outer part of an organism: beyond this part of its radius. 0.6 keeps the inner 60% as clean veins and makes fans in the outer 40%."),
    dict(id="fan_branch", group=G, label="Fan density", min=1, max=20, step=0.5, value=3, unit="cm",
         hint="How often tips split in the fan zone (the branch length there). Small makes dense, lacy fans."),
    dict(id="edge_band", group=G, label="Edge band", min=0, max=15, step=0.5, value=5, unit="cm",
         hint="Tips that reach the edge may keep growing along it for this far outside it, which draws the rounded rim of each lobe."),
    dict(id="start_size", group=G, label="Start size", min=0.05, max=0.6, step=0.01, value=0.12, unit="m", kind="reset",
         hint="How far the edge is from the start point (or from the stone's rim) when it starts."),
]
PARAMS = ORGANISM_PARAMS + [dict(p, value=OVERRIDES.get(p["id"], p["value"])) for p in BASE_PARAMS]
DEFAULTS = {p["id"]: p["value"] for p in PARAMS}


class Organism(Mycelium):
    def __init__(self, params=None):
        P = dict(DEFAULTS)
        if params:
            P.update(params)
        super().__init__(P)

    def reset(self):
        super().reset()
        self.P = {**DEFAULTS, **self.P}
        # one organism per start point: the start points are the nodes without a parent
        n = self.n
        roots = np.nonzero(self.parent[:n] < 0)[0]
        r_stone = self.L["stone_r"]
        self.orgs = []
        for i in roots:
            x, y = float(self.nx[i]), float(self.ny[i])
            base = r_stone if self._inside_stone(x, y) else 0.0
            self.orgs.append(dict(x=x, y=y, base=base, R=self.P["start_size"],
                                  phase=float(self.rng.uniform(0, TAU)), breath=float(self.rng.uniform(0, TAU))))
        self.cover = 0.0
        self._held = set()
        self.total_cells = (self.W * self.H - len(self.L["stones"]) * math.pi * r_stone ** 2) / COVER_CELL ** 2

    def _measure_cover(self):
        n = self.n
        a = self.alive[:n]
        ix = (self.nx[:n][a] / COVER_CELL).astype(np.int32)
        iy = (self.ny[:n][a] / COVER_CELL).astype(np.int32)
        self.cover = np.unique(ix * 4096 + iy).size / self.total_cells

    def step(self, dt):
        user = self.P
        dts = dt * user["time_scale"]
        if self.steps % 8 == 0:
            self._measure_cover()
            if self.n > MAX_NODES * 0.7:
                self._compact()
        lim = user["coverage_limit"] / 100.0
        # 1 well below the limit, 0 at the limit, below 0 over it
        g = max(-1.0, min(1.0, (lim - self.cover) / max(0.02, lim * 0.15)))

        for o in self.orgs:
            o["R"] += user["front_speed"] / 100.0 * dts * (g if g > 0 else g * 0.3)
            o["R"] = max(0.03, o["R"])

        # which tips wait at the edge this step, and the outward pull on the rest (numpy, for speed)
        held = set()
        tips = self.tips
        if tips and self.orgs:
            tx = np.fromiter((tp.x for tp in tips), np.float64, len(tips))
            ty = np.fromiter((tp.y for tp in tips), np.float64, len(tips))
            th0 = np.fromiter((tp.h for tp in tips), np.float64, len(tips))
            boost = np.fromiter((tp.boost for tp in tips), np.float64, len(tips))
            ox = np.array([o["x"] for o in self.orgs]); oy = np.array([o["y"] for o in self.orgs])
            base = np.array([o["base"] for o in self.orgs]); phase = np.array([o["phase"] for o in self.orgs])
            # distance from each tip to the rim of each organism's start (the stone, or the start point)
            pd = np.hypot(tx[:, None] - ox[None, :], ty[:, None] - oy[None, :]) - base[None, :]
            order = np.argsort(pd, axis=1)
            near = order[:, 0]
            rows = np.arange(len(tips))
            # how much further the second closest organism is: small means the tip is in no man's land
            margin = pd[rows, order[:, 1]] - pd[rows, near] if len(self.orgs) > 1 else np.full(len(tips), 1e9)
            dx, dy = tx - ox[near], ty - oy[near]
            th, r = np.arctan2(dy, dx), np.hypot(dx, dy)
            # the edge of each tip's organism, in the tip's direction, never bigger than "Max organism size"
            R = np.array([o["R"] * (1 + user["breathing"] * math.sin(self.t * TAU / 9 + o["breath"])) for o in self.orgs])
            k = int(user["lobes"])
            lobe = (1 + user["lobe_depth"] * np.cos(k * (th - phase[near]))) if k > 0 else 1.0
            edge = base[near] + np.minimum(R[near] * lobe, user["max_size"] * lobe)
            band = user["edge_band"] / 100.0
            inside = r <= edge
            in_band = (r > edge) & (r <= edge + band)
            free = boost > 0
            # inside: keep pointing outward. In the band: run along the edge (that draws the rim of the fans)
            want = np.where(in_band, th + np.where(np.sin(th0 - th) >= 0, 1, -1) * (math.pi / 2), th)
            turn = np.where(in_band, 3.0, user["outward"])
            th0 = th0 + np.sin(want - th0) * turn * dts
            # branching only happens in the outer part of the organism: thin veins inside, dense fans at the edge
            fan = r > base[near] + (edge - base[near]) * user["fan_zone"]
            fan_len = user["fan_branch"] / 100.0
            gap = user["gap"] / 100.0
            # around an active stone the stone interaction decides the direction, not the organism
            inzone = np.zeros(len(tips), bool)
            for (zx, zy, zr) in getattr(self, "stone_zones", []):
                inzone |= np.hypot(tx - zx, ty - zy) <= zr
            for i, tp in enumerate(tips):
                if inzone[i] or tp.fast > 1.0:     # (fast = inside the bond zone between stones)
                    continue
                tp.h = float(th0[i])
                if fan[i]:
                    if tp.to_branch > fan_len:
                        tp.to_branch = fan_len * (0.5 + self.rng.random())
                elif tp.to_branch < 0.02:
                    tp.to_branch = 0.02              # no splitting in the inner part
                if free[i]:
                    continue                          # a signal lets a tip break out of everything
                if not (inside[i] or in_band[i]) or margin[i] < gap:
                    held.add(id(tp))
        self._held = held

        # fusions only keep a hypha alive for a while (in v1 they do forever). So hyphae that don't lead
        # to the edge thin out and vanish, and what's left inside is a few thick veins. Faster over the limit.
        n = self.n
        fz = self.fused[:n]
        fz *= math.exp(-dts / (user["vein_memory"] * (0.3 if g < 0 else 1.0)))
        fz[fz < 0.1] = 0.0

        # near the limit: no new side branches, and more die-back once over it
        eff = dict(user)
        eff["lateral_rate"] = user["lateral_rate"] * max(0.0, g)
        eff["dieback"] = user["dieback"] * (1 + 2 * max(0.0, -g))
        eff["max_tips"] = max(0, user["max_tips"] - len(held))
        self.P = eff
        try:
            super().step(dt)
        finally:
            self.P = user

    def _compact(self):
        """Throw away the dead nodes and renumber the rest.

        v3 keeps growing at the edge while old hyphae die inside, so without this it would run out of
        room for nodes after a few minutes. Order is kept, so a parent still comes before its children.
        """
        n = self.n
        keep = np.nonzero(self.alive[:n])[0]
        m = np.full(n, -1, np.int64)
        m[keep] = np.arange(len(keep))
        k = len(keep)
        self.compactions = getattr(self, "compactions", 0) + 1
        self.last_map = m                                   # old index -> new index, for anyone holding node numbers
        for arr in (self.nx, self.ny, self.width, self.owner, self.fused, self.sig_t, self.sig_a):
            arr[:k] = arr[keep]
        self.sig_src[:k] = self.sig_src[keep]
        par = self.parent[keep]
        self.parent[:k] = np.where(par >= 0, m[np.maximum(par, 0)], -1)
        self.alive[:k] = True
        self.alive[k:n] = False
        self.parent[k:n] = -1
        self.adj = [[int(m[j]) for j in self.adj[i] if m[j] >= 0] for i in keep.tolist()]
        self.links = [(int(m[a]), int(m[b])) for a, b in self.links if m[a] >= 0 and m[b] >= 0]
        occ = self.occ
        self.occ = np.where(occ >= 0, m[np.maximum(occ, 0)], -1).astype(np.int32)
        for tp in self.tips:
            tp.node = int(m[tp.node])
        self.tips = [tp for tp in self.tips if tp.node >= 0]
        self.n = k

    def _grow_tips(self, dt):
        # tips waiting at the edge sit this step out, but stay tips (so their hyphae keep being fed)
        everyone = self.tips
        waiting = [tp for tp in everyone if id(tp) in self._held]
        self.tips = [tp for tp in everyone if id(tp) not in self._held]
        super()._grow_tips(dt)
        self.tips = self.tips + waiting

    def stats(self):
        s = super().stats()
        s["cover"] = round(self.cover * 100)
        return s
