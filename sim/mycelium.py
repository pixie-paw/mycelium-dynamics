"""The mycelium model: how hyphae grow on their own, and how they react to an excitation.

This is a simple version of the hyphal growth models from fungal biology (tip growth, branching,
anastomosis, nutrient uptake and transport). Everything is in metres and seconds.

What is in it
-------------
The mycelium is a graph. Nodes are points along the hyphae (one every 1.5 cm), and every node
except the start points has a parent: the node it grew from. Segments connect a node to its parent,
plus the extra segments made when two hyphae fuse.

1. Tip growth. Only the tips move. Every step a tip
     - eats food from the floor under it and gets some food sent from the network behind it,
     - spends energy for every centimetre it grows, and stops for good when it runs out,
     - grows at a speed that depends on its energy (a well-fed tip grows at "Tip speed"),
     - turns a little: at random (wiggle), toward more food (chemotropism) and away from places
       that are already full of hyphae (self-avoidance).
2. Branching. Every tip draws how far it will grow before it splits ("Average branch length",
   with some variation). Then it splits into two tips at "Branch angle". Older hyphae also sprout
   side branches now and then.
3. Fusing (anastomosis). A tip that runs into another hypha joins it and stops.
4. Transport and thickness. Every node counts how many growing tips it feeds (all the tips further
   down its branches). Hyphae that feed many tips get thicker. Hyphae that don't feed any tip
   anymore slowly thin out and disappear (die-back).
5. Food. The floor is a grid of food that spreads slowly and comes back slowly after it's eaten.

The excitation
--------------
An excitation happens at a point: a footstep in the interaction zone, or a hand on a stone
(the ESP32 in the lid) on the main canvas. It can
  - change the floor locally: release food (footstep, touched stone) or press on the hyphae (footstep),
  - send a signal into the hyphae nearby. The signal travels along the hyphae (not straight through
    the air) at "Signal speed" and fades with distance. When it reaches a tip, that tip reacts for
    "Response time": it grows faster or slower, branches more, and turns toward or away from the source.
Real mycelium does send electrical spikes through its hyphae, so this is the natural way for a touch
in one place to cause a change somewhere else.
"""
import math
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from .params import DEFAULTS, LAYOUT

NODE_GAP = 0.015          # a node every 1.5 cm along a hypha
FOOD_CELL = 0.05          # the food grid: 5 cm cells
OCC_CELL = 0.02           # the grid used to find nearby hyphae for fusing: 2 cm cells
MAX_NODES = 150000
TAU = 2 * math.pi


class Tip:
    __slots__ = ("x", "y", "h", "node", "energy", "to_branch", "grown", "ox", "oy", "boost", "bsrc", "id", "incoming", "fast", "goal")

    def __init__(self, x, y, h, node, energy, to_branch, tid):
        self.x, self.y, self.h, self.node = x, y, h, node
        self.energy, self.to_branch = energy, to_branch
        self.grown = 0.0                     # how far it has grown since its last node
        self.ox, self.oy = x, y              # where this tip started (it doesn't fuse right next to it)
        self.boost = 0.0                     # how strongly a signal is affecting it right now (0..)
        self.bsrc = None                     # where that signal came from
        self.incoming = []                   # signals on their way to this tip: (arrival time, strength, source)
        self.id = tid
        self.fast = 1.0                      # speed multiplier from a stone interaction (the bond zone)
        self.goal = None                     # a stone this tip is heading for (footstep branches), or None


class Mycelium:
    def __init__(self, params=None):
        self.P = dict(DEFAULTS)
        if params:
            self.P.update(params)
        self.L = LAYOUT
        self.reset()

    # ------------------------------------------------------------------ setup
    def reset(self):
        P, L = self.P, self.L
        self.rng = np.random.default_rng(int(P["seed"]))
        self.t = 0.0
        self.W, self.H = L["width"], L["depth"]
        # nodes
        self.nx = np.zeros(MAX_NODES, np.float32)
        self.ny = np.zeros(MAX_NODES, np.float32)
        self.parent = np.full(MAX_NODES, -1, np.int32)
        self.width = np.zeros(MAX_NODES, np.float32)        # thickness of the segment node -> parent (mm)
        self.alive = np.zeros(MAX_NODES, bool)
        self.owner = np.zeros(MAX_NODES, np.int32)          # which tip made this node
        self.fused = np.zeros(MAX_NODES, np.float32)        # fused nodes keep their path alive
        self.sig_t = np.full(MAX_NODES, np.inf, np.float32)  # when the last signal arrives here
        self.sig_a = np.zeros(MAX_NODES, np.float32)        # how strong it is when it arrives
        self.sig_src = np.zeros((MAX_NODES, 2), np.float32)
        self.n = 0
        self.adj = []                                        # adjacency: list of [neighbour, ...] per node
        self.links = []                                      # extra segments from fusing: (a, b)
        self.tips = []
        self.next_tip = 0
        self.touched = set()
        self.last_pulse = {}
        self.extra_tips = 0                                  # room for more tips, given by a stone interaction (the idle bloom)
        self.steps = 0
        # food grid
        self.fc, self.fr = int(math.ceil(self.W / FOOD_CELL)), int(math.ceil(self.H / FOOD_CELL))
        base = P["food_level"]
        patches = self._smooth_noise(self.fr, self.fc, 8)
        self.food = (base * (1 - P["patchiness"] + P["patchiness"] * 2 * patches)).astype(np.float32)
        self.food_base = self.food.copy()
        self.dens = np.zeros((self.fr, self.fc), np.float32)    # how many hypha nodes per food cell
        # fusing grid: the newest node in every 2 cm cell
        self.oc, self.orr = int(math.ceil(self.W / OCC_CELL)), int(math.ceil(self.H / OCC_CELL))
        self.occ = np.full((self.orr, self.oc), -1, np.int32)
        # walkers for "Simulated visitors"
        self.walkers = []
        # start points
        for (x, y) in self._start_points():
            r0 = L["stone_r"] + 0.02 if self._inside_stone(x, y) else 0.0
            root = self._add_node(x, y, -1, -1)
            k = int(P["start_tips"])
            for i in range(k):
                h = i / k * TAU + self.rng.uniform(-0.3, 0.3)
                if r0 > 0:                            # around a stone: start on its edge, not inside it
                    sx, sy = x + math.cos(h) * r0, y + math.sin(h) * r0
                    node = self._add_node(sx, sy, root, -1)
                    self._add_tip(sx, sy, h, node)
                else:
                    self._add_tip(x, y, h, root)

    def _smooth_noise(self, rows, cols, blobs):
        """A smooth random field between 0 and 1 (a few soft blobs, then blurred)."""
        f = self.rng.random((rows // blobs + 2, cols // blobs + 2))
        f = np.kron(f, np.ones((blobs, blobs)))[:rows, :cols]
        for _ in range(6):
            f = (f + np.roll(f, 1, 0) + np.roll(f, -1, 0) + np.roll(f, 1, 1) + np.roll(f, -1, 1)) / 5
        f -= f.min()
        return f / (f.max() or 1)

    def _start_points(self):
        P, L, rng = self.P, self.L, self.rng
        mode = P["start"]
        z = L["interaction"]
        if mode == "stones":
            return [(s["x"], s["y"]) for s in L["stones"]]
        if mode == "both":
            return [(s["x"], s["y"]) for s in L["stones"]] + [(z["x"] + z["w"] * 0.4, z["y"] + z["h"] * 0.3),
                                                              (z["x"] + z["w"] * 0.6, z["y"] + z["h"] * 0.72)]
        if mode == "interaction":
            return [(z["x"] + rng.uniform(0.3, z["w"] - 0.3), z["y"] + rng.uniform(0.3, z["h"] - 0.3)) for _ in range(3)]
        if mode == "center":
            return [(self.W / 2, self.H / 2)]
        pts = []
        while len(pts) < 5:
            x, y = rng.uniform(0.3, self.W - 0.3), rng.uniform(0.3, self.H - 0.3)
            if not self._inside_stone(x, y):
                pts.append((x, y))
        return pts

    # ------------------------------------------------------------------ graph helpers
    def _add_node(self, x, y, parent, owner):
        if self.n >= MAX_NODES:
            return -1
        i = self.n
        self.n += 1
        self.nx[i], self.ny[i], self.parent[i], self.owner[i] = x, y, parent, owner
        self.width[i] = self.P["base_width"]
        self.alive[i] = True
        self.adj.append([])
        if parent >= 0:
            self.adj[i].append(parent)
            self.adj[parent].append(i)
        ci, cj = int(x / FOOD_CELL), int(y / FOOD_CELL)
        if 0 <= ci < self.fc and 0 <= cj < self.fr:
            self.dens[cj, ci] += 1
        oi, oj = int(x / OCC_CELL), int(y / OCC_CELL)
        if 0 <= oi < self.oc and 0 <= oj < self.orr:
            self.occ[oj, oi] = i
        return i

    def _add_tip(self, x, y, h, node):
        P = self.P
        if len(self.tips) >= P["max_tips"] + self.extra_tips:
            return
        self.next_tip += 1
        self.tips.append(Tip(x, y, h, node, 1.0, self._branch_length(), self.next_tip))

    def _branch_length(self):
        """How far a new tip grows before it splits: a gamma distribution around the average."""
        P = self.P
        mean = P["branch_len"] / 100.0
        var = P["branch_var"]
        if var < 0.02:
            return mean
        shape = 1.0 / (var * var)                 # variation = coefficient of variation
        return float(self.rng.gamma(shape, mean / shape))

    def _food_at(self, x, y):
        i, j = int(x / FOOD_CELL), int(y / FOOD_CELL)
        if 0 <= i < self.fc and 0 <= j < self.fr:
            return i, j
        return None

    def _stone_hit(self, x, y):
        r = self.L["stone_r"]
        for s in self.L["stones"]:
            if (s["x"] - x) ** 2 + (s["y"] - y) ** 2 < r * r:
                return s
        return None

    def _inside_stone(self, x, y):
        r = self.L["stone_r"]
        for s in self.L["stones"]:
            if (s["x"] - x) ** 2 + (s["y"] - y) ** 2 < r * r:
                return True
        return False

    # ------------------------------------------------------------------ one step
    def step(self, dt):
        P = self.P
        dt *= P["time_scale"]
        self.t += dt
        self.steps += 1
        self._walkers(dt)
        self._stones(dt)
        self._grow_tips(dt)
        self._side_branches(dt)
        if self.steps % 8 == 0:
            self._transport(dt * 8)
        self._food_step(dt)

    def _grow_tips(self, dt):
        P, rng = self.P, self.rng
        v_max = P["tip_speed"] / 100.0
        wig = math.radians(P["wiggle"]) * math.sqrt(dt)
        cost = P["cost"] * 100.0                 # energy per metre
        fuse_d = P["fuse_dist"] / 100.0
        food, dens = self.food, self.dens
        new_tips = []
        for tip in self.tips:
            # did a signal arrive at this tip?
            if tip.incoming:
                for (at, a, src) in tip.incoming:
                    if at <= self.t and a > tip.boost:
                        tip.boost, tip.bsrc = a, src
                tip.incoming = [s for s in tip.incoming if s[0] > self.t]
            if tip.boost > 0:
                tip.boost = max(0.0, tip.boost - dt / P["resp_time"])

            cell = self._food_at(tip.x, tip.y)
            if cell is None:
                tip.energy = -1
                continue
            i, j = cell
            # eat, get some food from the network, spend some on growing
            take = min(food[j, i], food[j, i] * P["uptake"] * 0.3 * dt)
            food[j, i] -= take
            tip.energy = min(1.5, tip.energy + take + P["support"] * 0.05 * dt)
            speed = v_max * min(1.0, tip.energy) * max(0.0, 1 + P["resp_growth"] * tip.boost) * tip.fast
            if speed <= 0:
                continue                          # stopped by a signal (Growth change = -1)
            ds = speed * dt
            tip.energy -= cost * ds * 0.1         # "Cost of growing" is energy per 10 cm

            # turning: random + toward food + away from crowded places + toward/away from a signal
            h = tip.h + rng.normal(0, wig)
            if P["chemotropism"] > 0 or P["self_avoid"] > 0:
                i0, i1 = max(i - 1, 0), min(i + 1, self.fc - 1)
                j0, j1 = max(j - 1, 0), min(j + 1, self.fr - 1)
                gx = (food[j, i1] - food[j, i0]) * P["chemotropism"] - (dens[j, i1] - dens[j, i0]) * P["self_avoid"] * 0.05
                gy = (food[j1, i] - food[j0, i]) * P["chemotropism"] - (dens[j1, i] - dens[j0, i]) * P["self_avoid"] * 0.05
                g = math.hypot(gx, gy)
                if g > 1e-6:
                    want = math.atan2(gy, gx)
                    h += math.sin(want - h) * min(1.0, g) * 4.0 * dt
            if tip.bsrc is not None and tip.boost > 0 and P["resp_turn"] != 0:
                want = math.atan2(tip.bsrc[1] - tip.y, tip.bsrc[0] - tip.x)
                h += math.sin(want - h) * P["resp_turn"] * tip.boost * 3.0 * dt
            tip.h = h
            nx, ny = tip.x + math.cos(h) * ds, tip.y + math.sin(h) * ds
            if nx < 0 or ny < 0 or nx > self.W or ny > self.H:
                tip.energy = -1               # reached the edge of the floor: stops there
                continue
            st = self._stone_hit(nx, ny)
            if st is not None:                # ran into a stone: slides along its side instead
                out = math.atan2(tip.y - st["y"], tip.x - st["x"])
                side = 1 if math.sin(h - out) > 0 else -1
                tip.h = out + side * math.pi / 2
                continue
            tip.x, tip.y = nx, ny
            tip.grown += ds
            tip.to_branch -= ds

            # lay down a node every 1.5 cm
            if tip.grown >= NODE_GAP:
                tip.grown = 0.0
                node = self._add_node(nx, ny, tip.node, tip.id)
                if node < 0:
                    tip.energy = -1
                    continue
                tip.node = node
                # fusing: is there a node of another hypha right here?
                if P["fuse"] and tip.goal is None:    # (footstep hyphae only join where they're headed)
                    o = self._near_node(nx, ny, fuse_d, tip)
                    if o >= 0:
                        self.adj[node].append(o)
                        self.adj[o].append(node)
                        self.links.append((node, o))
                        self.fused[node] = self.fused[o] = 1.0
                        tip.energy = -1
                        continue

            # branching: split in two when this tip has grown its branch length
            boost_branch = 1 + P["resp_branch"] * tip.boost
            if tip.to_branch <= 0 or (tip.boost > 0 and rng.random() < 0.02 * P["resp_branch"] * tip.boost * dt * 10):
                half = math.radians(P["branch_angle"]) / 2
                new_tips.append(Tip(tip.x, tip.y, h + half, tip.node, tip.energy * 0.6, self._branch_length() / boost_branch, 0))
                tip.h = h - half
                tip.energy *= 0.6
                tip.to_branch = self._branch_length() / boost_branch
                new_tips[-1].boost, new_tips[-1].bsrc, new_tips[-1].incoming = tip.boost, tip.bsrc, list(tip.incoming)
                new_tips[-1].goal = tip.goal

        self.tips = [tp for tp in self.tips if tp.energy > 0]
        for tp in new_tips:
            if len(self.tips) >= P["max_tips"] + self.extra_tips:
                break
            self.next_tip += 1
            tp.id = self.next_tip
            self.tips.append(tp)

    def _near_node(self, x, y, d, tip):
        """A node of another hypha within d of (x, y), or -1."""
        if math.hypot(x - tip.ox, y - tip.oy) < 0.06:
            return -1                             # right next to where this tip started: that's its own family
        oi, oj = int(x / OCC_CELL), int(y / OCC_CELL)
        r = int(math.ceil(d / OCC_CELL))
        best, bd = -1, d * d
        for j in range(max(oj - r, 0), min(oj + r + 1, self.orr)):
            for i in range(max(oi - r, 0), min(oi + r + 1, self.oc)):
                k = self.occ[j, i]
                if k < 0 or not self.alive[k] or self.owner[k] == tip.id or k == self.parent[tip.node]:
                    continue
                q = (self.nx[k] - x) ** 2 + (self.ny[k] - y) ** 2
                if q < bd:
                    best, bd = int(k), q
        return best

    def _side_branches(self, dt):
        """Older hyphae sprout new tips from their side now and then."""
        P = self.P
        if P["lateral_rate"] <= 0 or self.n < 10 or len(self.tips) >= P["max_tips"]:
            return
        length = self.n * NODE_GAP                    # roughly how many metres of hypha there are
        k = self.rng.poisson(P["lateral_rate"] * length * dt)
        for _ in range(int(k)):
            i = int(self.rng.integers(1, self.n))
            p = self.parent[i]
            if p < 0 or not self.alive[i] or self.width[i] < P["base_width"] * 0.5:
                continue
            h = math.atan2(self.ny[i] - self.ny[p], self.nx[i] - self.nx[p])
            h += (1 if self.rng.random() < 0.5 else -1) * math.radians(P["branch_angle"])
            self._add_tip(float(self.nx[i]), float(self.ny[i]), h, i)

    def _transport(self, dt):
        """Count how many growing tips every node feeds, and make the hyphae thicker or thinner."""
        P, n = self.P, self.n
        lo = (self.fused[:n] * 0.5).tolist()          # a fused connection keeps its path in use
        for tp in self.tips:
            lo[tp.node] += 1.0
        par = self.parent[:n].tolist()
        # children always come after their parent, so walking backwards adds up whole branches
        for i in range(n - 1, 0, -1):
            p = par[i]
            if p >= 0:
                lo[p] += lo[i]
        load = np.array(lo, np.float32)
        w = self.width[:n]
        alive = self.alive[:n]
        target = P["base_width"] * (1 + P["flow_width"] * np.sqrt(load) * 0.35)
        feeding = load > 0
        w[feeding] += (target[feeding] - w[feeding]) * min(1.0, dt * 0.8)
        w[~feeding] -= P["dieback"] * dt
        dead = alive & (w <= 0.05)
        if dead.any():
            alive[dead] = False
            w[dead] = 0
            idx = np.nonzero(dead)[0]
            ci = np.clip((self.nx[idx] / FOOD_CELL).astype(int), 0, self.fc - 1)
            cj = np.clip((self.ny[idx] / FOOD_CELL).astype(int), 0, self.fr - 1)
            np.subtract.at(self.dens, (cj, ci), 1)

    def _food_step(self, dt):
        P, f = self.P, self.food
        if P["food_diffusion"] > 0:
            k = min(0.24, P["food_diffusion"] * dt * 4)
            lap = np.roll(f, 1, 0) + np.roll(f, -1, 0) + np.roll(f, 1, 1) + np.roll(f, -1, 1) - 4 * f
            f += k * lap
        if P["regrow"] > 0:
            f += (self.food_base - f) * min(1.0, P["regrow"] * dt)
        np.clip(f, 0, None, out=f)

    # ------------------------------------------------------------------ excitation
    def excite(self, x, y, strength, radius):
        """Send a signal into the hyphae near (x, y). It travels along the hyphae (Dijkstra over the graph)."""
        P = self.P
        if strength <= 0 or self.n == 0:
            return
        n = self.n
        d2 = (self.nx[:n] - x) ** 2 + (self.ny[:n] - y) ** 2
        near = np.nonzero((d2 < radius * radius) & self.alive[:n])[0]
        if len(near) == 0:
            return
        reach, speed = P["signal_reach"], max(1e-3, P["signal_speed"])
        maxd = reach * 3                              # past this it's too weak to matter
        # the hyphae as a graph: every node to its parent, plus the fusions. One extra node (n) is the
        # footstep or stone itself, linked to the hyphae under it. Then Dijkstra gives the distance
        # along the hyphae from there to every node (scipy does it in C, fast enough for 100k nodes).
        a_ = np.nonzero(self.alive[:n] & (self.parent[:n] >= 0))[0]
        b_ = self.parent[a_]
        ok = self.alive[b_]
        a_, b_ = a_[ok], b_[ok]
        if self.links:
            la = np.array(self.links, np.int32)
            la = la[self.alive[la[:, 0]] & self.alive[la[:, 1]]]
            a_, b_ = np.concatenate([a_, la[:, 0]]), np.concatenate([b_, la[:, 1]])
        w = np.hypot(self.nx[a_] - self.nx[b_], self.ny[a_] - self.ny[b_]) + 1e-6
        rows = np.concatenate([a_, np.full(len(near), n)])
        cols = np.concatenate([b_, near])
        wts = np.concatenate([w, np.sqrt(d2[near]) + 1e-6])
        g = csr_matrix((wts, (rows, cols)), shape=(n + 1, n + 1))
        dd = dijkstra(g, directed=False, indices=n, limit=maxd)[:n]
        hit = np.nonzero(np.isfinite(dd))[0]
        amp = strength * np.exp(-dd[hit] / reach)
        keep = amp >= 0.03
        hit, amp = hit[keep], amp[keep]
        self.sig_t[hit] = self.t + dd[hit] / speed
        self.sig_a[hit] = amp
        self.sig_src[hit] = (x, y)
        dist = dict(zip(hit.tolist(), dd[hit].tolist()))
        # tell the tips at the end of those hyphae when the signal will get to them
        for tip in self.tips:
            d = dist.get(tip.node)
            if d is not None:
                a = strength * math.exp(-d / reach)
                if a >= 0.03:
                    tip.incoming.append((self.t + d / speed, a, (x, y)))

    def footstep(self, x, y):
        """A footstep in the interaction zone (the only place people are tracked)."""
        z, P = self.L["interaction"], self.P
        if not (z["x"] <= x <= z["x"] + z["w"] and z["y"] <= y <= z["y"] + z["h"]):
            return
        r = P["contact"]
        self._add_food(x, y, r, P["step_food"])
        if P["step_pressure"] > 0:
            for tp in self.tips:
                if (tp.x - x) ** 2 + (tp.y - y) ** 2 < r * r and self.rng.random() < P["step_pressure"]:
                    tp.energy = -1
            n = self.n
            near = ((self.nx[:n] - x) ** 2 + (self.ny[:n] - y) ** 2 < r * r) & self.alive[:n]
            self.width[:n][near] *= (1 - P["step_pressure"] * 0.5)
        self.excite(x, y, P["step_signal"], r)

    def touch(self, stone_id, on):
        """A hand on a stone (its lid is wired to an ESP32)."""
        if on:
            self.touched.add(stone_id)
            self.last_pulse[stone_id] = -1e9          # pulse right away
        else:
            self.touched.discard(stone_id)

    def _stones(self, dt):
        P = self.P
        for s in self.L["stones"]:
            if s["id"] not in self.touched:
                continue
            reach = P["stone_reach"]
            self._add_food(s["x"], s["y"], reach, P["stone_food"] * dt)
            if self.t - self.last_pulse.get(s["id"], -1e9) >= P["stone_pulse"]:
                self.last_pulse[s["id"]] = self.t
                self.excite(s["x"], s["y"], P["stone_signal"], self.L["stone_r"] + reach)

    def _add_food(self, x, y, r, amount):
        if amount <= 0:
            return
        i0, i1 = int((x - r) / FOOD_CELL), int((x + r) / FOOD_CELL) + 1
        j0, j1 = int((y - r) / FOOD_CELL), int((y + r) / FOOD_CELL) + 1
        for j in range(max(j0, 0), min(j1, self.fr)):
            for i in range(max(i0, 0), min(i1, self.fc)):
                d = math.hypot((i + 0.5) * FOOD_CELL - x, (j + 0.5) * FOOD_CELL - y) / r
                if d < 1:
                    self.food[j, i] += amount * (1 - d * d)

    def _walkers(self, dt):
        """Simulated visitors: they wander around the interaction zone and leave a footstep every 70 cm."""
        P, z, rng = self.P, self.L["interaction"], self.rng
        want = int(P["visitors"])
        while len(self.walkers) < want:
            self.walkers.append(dict(x=rng.uniform(z["x"] + 0.2, z["x"] + z["w"] - 0.2), y=rng.uniform(0.2, z["h"] - 0.2),
                                     h=rng.uniform(0, TAU), since=0.0, side=1))
        del self.walkers[want:]
        speed = 1.0
        for w in self.walkers:
            w["h"] += rng.normal(0, 0.8 * math.sqrt(dt))
            nx, ny = w["x"] + math.cos(w["h"]) * speed * dt, w["y"] + math.sin(w["h"]) * speed * dt
            if not (z["x"] + 0.1 < nx < z["x"] + z["w"] - 0.1 and z["y"] + 0.1 < ny < z["y"] + z["h"] - 0.1):
                w["h"] += math.pi * 0.7
                continue
            w["x"], w["y"] = nx, ny
            w["since"] += speed * dt
            if w["since"] >= 0.7:
                w["since"] = 0.0
                w["side"] = -w["side"]
                off = 0.09 * w["side"]
                self.footstep(nx - math.sin(w["h"]) * off, ny + math.cos(w["h"]) * off)

    # ------------------------------------------------------------------ for the web page
    def frame(self):
        """Everything the page needs to draw one frame, packed as bytes.

        int32 header: number of segments, number of tips, food columns, food rows (0 if hidden), walkers
        float16 segments: x1, y1, x2, y2, width (mm), signal (0..1)   (6 per segment, half floats to keep frames small)
        float32 tips: x, y, boost                                        (3 per tip)
        float32 walkers: x, y                                            (2 per walker)
        uint8 food: one byte per cell (only when "Show the food" is on)
        """
        n, P = self.n, self.P
        idx = np.nonzero(self.alive[:n] & (self.parent[:n] >= 0))[0]
        par = self.parent[idx]
        ok = self.alive[par]
        idx, par = idx[ok], par[ok]
        if P["show_signal"]:
            dtm = self.t - self.sig_t[:n]
            on = (dtm >= 0) & (dtm < 0.6)
            sig = np.zeros(n, np.float32)
            sig[on] = self.sig_a[:n][on] * (1 - dtm[on] / 0.6)
        else:
            sig = np.zeros(n, np.float32)
        seg = np.stack([self.nx[par], self.ny[par], self.nx[idx], self.ny[idx], self.width[idx], np.maximum(sig[idx], sig[par])], 1)
        if self.links:
            la = np.array(self.links, np.int32)
            keep = self.alive[la[:, 0]] & self.alive[la[:, 1]]
            la = la[keep]
            if len(la):
                a, b = la[:, 0], la[:, 1]
                extra = np.stack([self.nx[a], self.ny[a], self.nx[b], self.ny[b],
                                  (self.width[a] + self.width[b]) / 2, np.maximum(sig[a], sig[b])], 1)
                seg = np.concatenate([seg, extra])
        tips = np.array([(t.x, t.y, t.boost) for t in self.tips], np.float32).reshape(-1, 3) if P["show_tips"] else np.zeros((0, 3), np.float32)
        walk = np.array([(w["x"], w["y"]) for w in self.walkers], np.float32).reshape(-1, 2)
        food = b""
        fc = fr = 0
        if P["show_food"]:
            fc, fr = self.fc, self.fr
            food = np.clip(self.food / max(0.01, P["food_level"] * 1.6) * 255, 0, 255).astype(np.uint8).tobytes()
        head = np.array([len(seg), len(tips), fc, fr, len(walk)], np.int32).tobytes()
        segb = seg.astype(np.float16).tobytes()          # 12 bytes per segment, so the next block stays 4-byte aligned
        return head + segb + tips.tobytes() + walk.tobytes() + food

    def stats(self):
        n = self.n
        return dict(t=round(self.t, 1), tips=len(self.tips), nodes=int(self.alive[:n].sum()), fused=len(self.links),
                    touched=sorted(self.touched))
