# Mycelium dynamics

This is the bare skeleton of how our mycelium moves. It has no design on top yet: just plain lines on a dark floor, so we can understand and tune the physics first. Everything else (the look, the light, the TouchDesigner version) gets built on top of this later.

There are two halves:

1. **The natural model.** How mycelium grows when nobody touches it.
2. **The excitation.** What happens when someone steps in the interaction zone or touches a stone on the main canvas.

The model runs in Python, and a small web page shows it and gives you a slider for every setting. Moving a slider changes the animation straight away.

## Running it

You need Python 3.9 or newer. The first time:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Then every time:

```bash
.venv/bin/python app.py
```

and open http://localhost:8765. Stop it with Ctrl+C in the terminal.

## Using the page

- Move the mouse over the **interaction zone** (the left part) to walk. The **Footsteps** switch in the top bar turns this on and off. Every 35 cm of mouse movement is a footstep, landing a bit left and right of your path like real feet. A click there is a single footstep. Hold Shift to move without stepping.
- Click a **stone** on the main canvas to put your hand on it, click again to take it off. A touched stone turns orange.
- **Growth speed** in the top bar makes everything grow and react faster or slower at once, without changing how it grows. It's the same as "Time speed" in the Growth group, and double-clicking it puts it back to 1×.
- **Reset** starts the mycelium again. Settings marked "on reset" only do something after you press it.
- **Defaults** puts every setting back. Double-clicking a slider puts just that one back.
- Your settings are saved in the browser, so they survive a reload.

## v3 Organisms

The third tab, **v3 Organisms** (http://localhost:8765/#organism), runs a different growth model, built on top of the natural one in `sim/organism.py`. v1 and v2 don't change. It's inspired by how a slime mould grows from above: a dense core, thick veins that split into thinner ones, and rounded lobes at the edge.

- **Every start point is one organism with an edge.** The edge moves outward at "Edge speed" and has "Lobes" (petals) with a "Lobe depth". Tips that reach the edge wait there, so they pile up along it, and tips keep pointing away from their organism's middle ("Outward pull").
- **Territories.** Organisms grow toward each other but stop a "Gap between organisms" apart, like fungal colonies on a plate, and never get bigger than "Max organism size". So there's always empty floor between them.
- **Fans.** Tips only split in the outer part of an organism ("Fan zone", "Fan density"), so the inside stays a few clean veins and the edge gets dense fans. Tips that reach the edge can run along it for a few cm ("Edge band"), which draws the rounded rim of the lobes.
- **Veins.** Fused hyphae only stay alive for "Vein memory" seconds unless they lead to a growing tip. So behind the edge only a few thick veins stay.
- **Max coverage** (default 68%). Near the limit the edges slow down and side branches stop. Over it, the edges pull back and die-back gets stronger. It settles just under the limit and keeps slowly "Breathing".
- **Reacting.** A tip that a signal reaches may cross the edge, so steps and touched stones make hyphae break out of the outline.

v3 keeps its own settings (separate from v1 and v2), and the 4 presets only show in v1 and v2. Switching between v3 and the other tabs starts a fresh mycelium, because it's a different model. With the territories and the max size, it settles around 30 to 45% coverage on its own, well under the 68% limit. "Avoid own hyphae" is 0 in v3, because on the 5 cm grid it pushes tips along the x and y axes and draws straight crosses through the organisms.

## v1 and v2: two views of the natural model

v1 and v2 are two ways of drawing the same natural mycelium. The growth, the presets and all the physics settings are shared, only the drawing changes.

- **v1 Lines** (http://localhost:8765/#lines) is the first version: plain lines, thicker where the hyphae carry more.
- **v2 Point cloud** (http://localhost:8765/#pointcloud) draws every hypha as a trail of fine dots, like a LiDAR scan. Busy cords get more dots, and a scan line sweeps across the floor and lights up the dots it passes. It has its own "Point cloud look" settings at the top of the panel (dot density, scan noise, dot size, scan speed, fade). Those stay in the browser and don't touch the model.

Each view has its own address, so you can bookmark both. The point cloud is heavier to draw, so on a full floor it can drop below 60 fps. Fewer dots per cm helps.

## Readouts: is it pleasant to look at?

Above the floor there are two live numbers, updated every second. Hover them for an explanation. They turn green in their sweet spot.

- **Complexity** is the fractal dimension of the pattern, measured by box counting (cover the floor with boxes from 2 to 64 cm and see how the number of boxes with a hypha in them grows as the boxes shrink). 1 is a single line, 2 is a filled floor. Research on "fractal fluency" by Richard Taylor and colleagues finds that people like natural patterns around 1.3 to 1.5 best. Shorter branches, more side branches and more wiggle push it up.
- **Coverage** is how much of the floor has hyphae on it, counted in 4 cm cells (about the smallest gap you still see as empty floor). A third to a half leaves enough empty space for the floor not to read as noise. Die-back and max tips push it down.

Both are worked out in the page from what it already draws, so they don't change the model.

## Presets

At the top of the settings panel there are four presets: Guerrilla runners, Phalanx mat, Foraging network and Spiking nerves. Clicking one sets every slider for that look and starts the mycelium again. If you then move a slider, the preset says "(changed)", and clicking it again takes you back. "No preset" turns them off and goes back to the default settings. Picking a preset keeps your growth speed.

The presets live in `web/presets.json`, our small preset database. [PRESETS.md](PRESETS.md) explains each one and links the research behind it.

## How the natural model works

The mycelium is a graph of points (nodes) along the hyphae, one every 1.5 cm. Every node remembers the node it grew from.

- **Tip growth.** Only the tips move. Each tip eats food from the floor, gets a bit of food from the network behind it and spends energy for every centimetre it grows. A well-fed tip grows at "Tip speed". A tip that runs out of energy stops.
- **Steering.** Every step a tip turns a little at random ("Wiggle"), toward more food ("Pull toward food", chemotropism) and away from places that are already full of hyphae ("Avoid own hyphae").
- **Branching.** Every tip picks how far it will grow before it splits in two. That length comes from "Average branch length" with some "Branch length variation", so this is the slider for how big the branches get. Older hyphae also sprout side branches ("Side branches").
- **Fusing.** When a tip runs into another hypha it joins it and stops (anastomosis). This is what turns the tree into a network.
- **Thickness.** Every hypha counts how many growing tips it feeds. Hyphae that feed many tips get thicker, like the cords you see in real mycelium. Hyphae that don't lead anywhere anymore thin out and disappear ("Die-back").
- **Food.** The floor is a grid of 5 cm cells with food in them. Food spreads slowly and comes back slowly after it's eaten.

## How the excitation works

Two things can excite the mycelium, the same two the installation has:

- **A footstep in the interaction zone** (the only place we track people). It can release food under the foot and damage the hyphae right under it ("Pressure damage", off by default).
- **A hand on a stone** (the ESP32 in the lid). While it's touched, the stone feeds the floor around it and sends a pulse every "Time between pulses".

Both send a **signal into the hyphae**. Real mycelium sends electrical spikes through its hyphae, so this is the natural way for a touch in one place to change something somewhere else. The signal travels along the hyphae, not through the air, at "Signal speed", and gets weaker the further it goes ("Signal reach"). You can see it as an orange tint running along the lines.

When the signal gets to a tip, that tip reacts for "Response time":

- it grows faster, slower or stops ("Growth change"),
- it branches more ("Branching change"),
- it turns toward the source, or away from it if you go negative ("Turn toward the source").

A footstep only does something where there are hyphae under it. That's why the mycelium starts both at the stones and in the interaction zone by default.

## Hooking up the real stones later

The page talks to the model over a websocket at `ws://localhost:8765/ws`. A stone touch is just this message:

```json
{"type": "touch", "id": "k1", "on": true}
```

and a footstep is `{"type": "step", "x": 1.2, "y": 0.8}` in metres. So the ESP32s (or the tracking) can send the same messages instead of the mouse.

## Files

- `sim/params.py` has every setting with its range, unit and explanation. The sliders are built from this list, so a new setting here gets a slider automatically.
- `sim/mycelium.py` is the model.
- `app.py` runs the model at 30 steps a second and streams it to the page.
- `web/` is the page, and `web/presets.json` holds the presets. `web/pointcloud.js` is the v2 point cloud drawing, and `web/readouts.js` works out the two readouts.

## Limits

It's a sketch, so it's not tuned for speed. After a couple of minutes the floor gets full (around 100k nodes) and it slows down. Press Reset when that happens. The model stops adding nodes at 150k.
