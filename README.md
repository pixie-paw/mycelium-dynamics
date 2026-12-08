# Mycelium dynamics

This is the bare skeleton of how our mycelium moves. It has no design on top yet: just plain lines on a dark floor, so we can understand and tune the physics first. Everything else (the look, the light, the TouchDesigner version) gets built on top of this later.

There are two halves:

1. **The natural model.** How mycelium grows when nobody touches it.
2. **The excitation.** What happens when someone steps in the interaction zone or touches a stone on the main canvas.

The model runs in Python, and a small web page shows it and gives you a slider for every setting. Moving a slider changes the animation straight away.

## The website version
The same tool also runs online at **https://pixie-paw.github.io/mycelium-dynamics/**, with no server. The page loads Python into the browser with [Pyodide](https://pyodide.org) (web/worker.js) and runs the exact same files from `sim/`, so the physics and the random numbers are identical to the local version. The first visit takes a few seconds to load Python, after that the browser keeps it. Every merge to main republishes the site (.github/workflows/pages.yml).

Online there's no settings-live.json, so use the **Copy settings** button in the top bar and paste the text instead. Locally you can try the browser version too with http://localhost:8765/?browser.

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
- The **stones** are switched on in the **Stone interaction** box at the top of the panel (see below). An active stone only gets a lighter outline, nothing is drawn around it.
- **Growth speed** in the top bar makes everything grow and react faster or slower at once, without changing how it grows. It's the same as "Time speed" in the Growth group, and double-clicking it puts it back to 1×.
- **Reset** starts the mycelium again. Settings marked "on reset" only do something after you press it.
- **Defaults** puts every setting back. Double-clicking a slider puts just that one back.
- Your settings are saved in the browser, so they survive a reload.

## v4 Natural forms

The fourth tab, **v4 Natural forms** (http://localhost:8765/#forms), runs its own model in `sim/forms.py`, so v1 to v3 don't change. Every stone grows one natural growth form, all four at the same time, so you can compare them. Each colony is round and stops at its own size, so it stays a controlled shape. There are no footsteps or stone templates here.

Pick a form for each stone in the dropdowns ("k1: form" and so on) and press **Reset** to grow it from the start:

- **Rhizomorphic (thick cords):** a fixed number of rope-like cords that grow out from the stone and fork now and then.
- **Tomentose (cottony mat):** runners that keep sprouting short, curly side hyphae, so they make a fuzzy, even disc.
- **Rings:** straight thin runners that only grow fuzz in bands, so the colony shows rings around the stone (like a fungus growing on a day and night rhythm).
- **Foraging fan (sparse, fractal):** branches that stop when they come close to another one, so they make a fractal fan with a lot of empty space.
- **Sectors:** wedges that alternate between the cord look and the cottony look.

Every stone has its own size and speed, and every form has a few sliders of its own (number of cords, curl, ring spacing, fan spacing and so on), all in the Natural forms group.

## v3 Organisms

The third tab, **v3 Organisms** (http://localhost:8765/#organism), runs a different growth model, built on top of the natural one in `sim/organism.py`. v1 and v2 don't change. It's inspired by how a slime mould grows from above: a dense core, thick veins that split into thinner ones, and rounded lobes at the edge.

- **Every start point is one organism with an edge.** The edge moves outward at "Edge speed" and has "Lobes" (petals) with a "Lobe depth". Tips that reach the edge wait there, so they pile up along it, and tips keep pointing away from their organism's middle ("Outward pull").
- **Territories.** Organisms grow toward each other but stop a "Gap between organisms" apart, like fungal colonies on a plate, and never get bigger than "Max organism size". So there's always empty floor between them.
- **Fans.** Tips only split in the outer part of an organism ("Fan zone", "Fan density"), so the inside stays a few clean veins and the edge gets dense fans. Tips that reach the edge can run along it for a few cm ("Edge band"), which draws the rounded rim of the lobes.
- **Veins.** Fused hyphae only stay alive for "Vein memory" seconds unless they lead to a growing tip. So behind the edge only a few thick veins stay.
- **Max coverage** (default 68%). Near the limit the edges slow down and side branches stop. Over it, the edges pull back and die-back gets stronger. It settles just under the limit and keeps slowly "Breathing".
- **Reacting.** A tip that a signal reaches may cross the edge, so steps and stone pulses make hyphae break out of the outline. Around an active stone the stone interaction decides the direction, not the organism.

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

## Stone interaction templates

The **Stone interaction** box at the top of the panel says which of the 4 stones (k1 to k4) are active. Pick how many (Off, 1, 2, 3 or 4), then pick which ones: clicking another stone swaps it in for the stone you picked longest ago, so the count stays the same. Your choice is saved in the browser. For now there's no hand on a real lid, the stones are just switched on here.

The **Touch 1 s / 3 s / 10 s** buttons play a visitor: they put a hand on the picked stones for that long, then let go. At the fair some people touch a stone for a second and some for ten, and both have to see something happen. With all stones Off, the k buttons only choose which stones a Touch uses. The small **Defaults** button in the box puts only the stone settings back.

What an active stone does is set by **templates** in `sim/interactions.py`. Each template has its own on/off switch, and several can be on at once, so they mix.

1. **Reach for each other** (on by default). New hyphae sprout from the rim of every active stone, a burst when it turns on ("Tips when a stone turns on") and then a few more every second ("New tips per second"). Inside the "Area of influence" around each active stone, the local growth lines up:
   - 1 stone: it grows out all around the stone, in every direction.
   - 2 stones: the growth near each stone points toward the other one, so the two reach for each other.
   - 3 or 4 stones: the growth near each stone points toward the others (the sum of the directions to them), so you get 3 or 4 bundles aiming into the middle.

   "Alignment strength" is how hard the tips turn (it fades out toward the edge of the area), and "Spread" is how wide each bundle fans out. Outside the areas the mycelium grows as usual.
2. **Fast bond zone** (on by default). Tips grow faster ("Speed in the zone", 2.5× by default) inside a zone that depends on the active stones, so the bond between them shows up before the rest:
   - 1 stone: a ring around it.
   - 2 stones: a band from one to the other.
   - 3 or 4 stones: with "Zone shape" set to "Area between the stones", the whole area between them (their outline, made wider by "Zone width"). With "Lines between every pair", only bands along the lines from each stone to each other one.

   Tick "Show the zone" to see it as a faint thin outline. It's only a guide, and off by default.
3. **Touch flash** (on by default). Made so a 1 second touch is already visible: the moment a stone turns on, the tips within "Flash reach" of it grow "Flash speed" times faster (12× by default), fading back to normal over "Flash time", and one signal runs through the hyphae from the stone (the orange tint). A longer touch keeps "Reach for each other" and the bond zone going, so a 10 second touch grows a real bond between the stones.
4. **Idle cycle** (on by default). For when nobody touches a stone. One stone at a time grows a round bloom from underneath it: a few thick veins inside ("Bloom density" only lets hyphae split in the outer part) and a fine fan at the edge, which stops at "Bloom size". After "Bloom time" (once the bloom has reached its edge all around) it shows the full bloom for a few seconds, fades away over "Fade time", and the next stone starts (k1, k2, k3, k4, k1, ...). "Quiet floor" stops everything else from growing meanwhile, so the bloom is the only thing on the dark floor. It also clears what grew in the interaction zone on its own (the start points there), so the only hyphae in the zone are the ones your footsteps make. When someone touches a stone, the cycle waits until nobody has touched one for 3 seconds. The panel shows which stone is blooming.
5. **Footsteps grow toward the stone** (on by default). Every footstep in the interaction zone sprouts a few hyphae at the foot ("Hyphae per footstep") that grow fast toward a stone: the closest touched stone, or else the stone that is blooming. When they arrive they turn into normal hyphae. Steps that are close together ("Same person within", 0.8 m, and "Steps of one walk", 2 s) count as one person. Only their first step sprouts hyphae. At every next step no new hyphae start: the ones they already have grow on to the new step (and wait there), so one person draws one path that follows their steps. When they stop walking, the path grows on toward the stone. The footstep hyphae grow like the bloom and use its settings: "Bloom speed" for how fast, and "Bloom density" for how often the path sends off a side branch, which fans out like a small bloom (about a third of "Bloom size").
6. **Pulse and feed** (off by default). The stone behaviour from before: an active stone feeds the floor around it and sends a signal pulse every "Time between pulses" (settings in the Stones group).

A new template is a small class with a `step()` and its own `PARAMS`, added to `TEMPLATES` in `sim/interactions.py`. Its settings show up in the box automatically.

## How the excitation works

Two things can excite the mycelium, the same two the installation has:

- **A footstep in the interaction zone** (the only place we track people). It can release food under the foot and damage the hyphae right under it ("Pressure damage", off by default).
- **An active stone** (later: a hand on the ESP32 in the lid). What it does depends on the stone interaction templates above. With "Pulse and feed" on, it feeds the floor around it and sends a pulse every "Time between pulses".

Both send a **signal into the hyphae**. Real mycelium sends electrical spikes through its hyphae, so this is the natural way for a touch in one place to change something somewhere else. The signal travels along the hyphae, not through the air, at "Signal speed", and gets weaker the further it goes ("Signal reach"). You can see it as an orange tint running along the lines.

When the signal gets to a tip, that tip reacts for "Response time":

- it grows faster, slower or stops ("Growth change"),
- it branches more ("Branching change"),
- it turns toward the source, or away from it if you go negative ("Turn toward the source").

A footstep only does something where there are hyphae under it. That's why the mycelium starts both at the stones and in the interaction zone by default.

## Hooking up the real stones later

The page talks to the model over a websocket at `ws://localhost:8765/ws`. One stone turning on or off is just this message:

```json
{"type": "touch", "id": "k1", "on": true}
```

and `{"type": "stones", "ids": ["k1", "k3"]}` sets all the active stones at once (that's what the page sends).

and a footstep is `{"type": "step", "x": 1.2, "y": 0.8}` in metres. So the ESP32s (or the tracking) can send the same messages instead of the mouse.

## Filament look
The **Look** menu in the top bar switches how the hyphae are drawn: **Lines** (the normal drawing) or **Filament**. Filament keeps the same growth and only changes the drawing. Every hypha becomes a thin see-through hairline, a thick hypha (a vein or cord) becomes a bundle of parallel hairlines, and every hypha that ends gets a small bead. Where many lines run together the bundle gets brighter by itself, so there's no glow. It works in v1, v3 and v4, and its sliders (hairlines per mm, bundle spread, line width, opacity, beads) are in the "Filament look" box. They stay in the browser and never go to Python.

## Looking at your settings

Whenever a setting changes, the server writes all the current settings of the page to `settings-live.json` (not in git). So if you like what you see, the settings that made it are in that file, and they can be turned into a preset.

## Files
- `sim/session.py`: one running model and the messages it understands, shared by app.py and the website.
- `web/worker.js`: runs the Python model in the browser for the website.
- `web/filament.js`: the Filament look (drawing only).

- `sim/params.py` has every setting with its range, unit and explanation. The sliders are built from this list, so a new setting here gets a slider automatically.
- `sim/mycelium.py` is the model, `sim/organism.py` the v3 model and `sim/interactions.py` the stone interaction templates.
- `app.py` runs the model at 30 steps a second and streams it to the page.
- `web/` is the page, and `web/presets.json` holds the presets. `web/pointcloud.js` is the v2 point cloud drawing, and `web/readouts.js` works out the two readouts.

## Limits

It's a sketch, so it's not tuned for speed. After a couple of minutes the floor gets full (around 100k nodes) and it slows down. Press Reset when that happens. The model stops adding nodes at 150k.
