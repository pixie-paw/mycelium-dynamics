"""Every setting of the model in one list.

The web page builds its sliders from this list, so adding a setting here is enough to get a
slider for it. Units are real ones (metres, centimetres, seconds) so the numbers mean something.

kind:
  "live"   (default) the model reads it every step, so a change shows right away
  "reset"  only used when the mycelium starts again (press Reset)
"""

PARAMS = [
    # ---------------- growth: how a single hyphal tip moves ----------------
    dict(id="tip_speed", group="Growth", label="Tip speed", min=0.5, max=20, step=0.5, value=4, unit="cm/s",
         hint="How fast a well-fed tip grows. Only the tips move: a hypha grows at its very end and the rest stays where it is."),
    dict(id="wiggle", group="Growth", label="Wiggle", min=0, max=120, step=1, value=30, unit="°",
         hint="How much a tip wanders off its course at random (degrees per square root of a second). 0 grows dead straight."),
    dict(id="chemotropism", group="Growth", label="Pull toward food", min=0, max=3, step=0.05, value=1.0,
         hint="How strongly tips bend toward places with more food (chemotropism)."),
    dict(id="self_avoid", group="Growth", label="Avoid own hyphae", min=0, max=3, step=0.05, value=0.8,
         hint="How strongly tips bend away from places that are already full of hyphae, so the colony spreads out instead of piling up."),
    dict(id="time_scale", group="Growth", label="Time speed", min=0.1, max=5, step=0.1, value=1.0, unit="×",
         hint="Runs the whole simulation faster or slower. Real mycelium grows millimetres per day, so this is sped up a lot anyway."),

    # ---------------- branching: how big the branches get ----------------
    dict(id="branch_len", group="Branching", label="Average branch length", min=2, max=100, step=1, value=20, unit="cm",
         hint="How far a tip grows, on average, before it splits in two. Small values give a dense, bushy mycelium with short branches, big values give long sparse runners."),
    dict(id="branch_var", group="Branching", label="Branch length variation", min=0, max=1, step=0.05, value=0.5,
         hint="How much the branch length differs from one branch to the next. 0 makes every branch exactly the average length."),
    dict(id="branch_angle", group="Branching", label="Branch angle", min=10, max=90, step=1, value=40, unit="°",
         hint="The angle between the two tips after a split."),
    dict(id="lateral_rate", group="Branching", label="Side branches", min=0, max=2, step=0.05, value=0.2,
         hint="How often new tips sprout from the side of older hyphae (per metre of hypha, per second)."),
    dict(id="max_tips", group="Branching", label="Max tips", min=20, max=2000, step=10, value=600,
         hint="A cap on the number of growing tips, so the simulation stays fast."),

    # ---------------- thickness: transport makes busy hyphae thicker ----------------
    dict(id="base_width", group="Thickness", label="Base thickness", min=0.3, max=5, step=0.1, value=1.0, unit="mm",
         hint="How thick a fresh hypha is drawn."),
    dict(id="flow_width", group="Thickness", label="Thicker with transport", min=0, max=3, step=0.05, value=1.0,
         hint="Hyphae that feed many growing tips carry more food and get thicker (they turn into cords). 0 keeps every hypha the same thickness."),
    dict(id="dieback", group="Thickness", label="Die-back", min=0, max=2, step=0.05, value=0.3, unit="mm/s",
         hint="Hyphae that don't lead to any growing tip anymore slowly thin out and disappear."),

    # ---------------- food: the substrate under the floor ----------------
    dict(id="food_level", group="Food", label="Food in the floor", min=0, max=2, step=0.05, value=1.0, kind="reset",
         hint="How much food there is to start with."),
    dict(id="patchiness", group="Food", label="Patchiness", min=0, max=1, step=0.05, value=0.6, kind="reset",
         hint="0 spreads the food evenly, 1 puts it in rich patches with poor ground in between."),
    dict(id="food_diffusion", group="Food", label="Food spreading", min=0, max=1, step=0.05, value=0.3,
         hint="How fast food spreads out through the floor."),
    dict(id="regrow", group="Food", label="Food coming back", min=0, max=0.5, step=0.01, value=0.03,
         hint="How fast eaten-up food comes back (per second)."),
    dict(id="uptake", group="Food", label="Eating", min=0, max=3, step=0.05, value=1.0,
         hint="How much food a tip takes from the floor under it."),
    dict(id="cost", group="Food", label="Cost of growing", min=0, max=3, step=0.05, value=0.6,
         hint="How much energy a tip uses per centimetre it grows. A tip that runs out of energy stops."),
    dict(id="support", group="Food", label="Supply from the network", min=0, max=3, step=0.05, value=0.5,
         hint="Food the network sends to its tips from behind, so tips can cross poor ground for a while."),

    # ---------------- network ----------------
    dict(id="fuse", group="Network", label="Fuse when touching", type="toggle", value=True,
         hint="When a tip runs into another hypha it joins it and stops (anastomosis). That's what turns the tree into a network."),
    dict(id="fuse_dist", group="Network", label="Fuse distance", min=0.5, max=5, step=0.1, value=1.5, unit="cm",
         hint="How close a tip has to get to another hypha to fuse with it."),

    # ---------------- signals: how an excitation travels ----------------
    dict(id="signal_speed", group="Signal", label="Signal speed", min=0.05, max=5, step=0.05, value=0.8, unit="m/s",
         hint="An excitation sends a signal through the hyphae (real mycelium sends electrical spikes). This is how fast it travels along them."),
    dict(id="signal_reach", group="Signal", label="Signal reach", min=0.1, max=5, step=0.05, value=1.5, unit="m",
         hint="How far along the network the signal gets before it has faded to about a third."),

    # ---------------- response: what tips do when the signal reaches them ----------------
    dict(id="resp_growth", group="Response", label="Growth change", min=-1, max=3, step=0.05, value=1.0,
         hint="What the signal does to the speed of the tips it reaches. Positive grows faster, negative slows down, -1 stops them."),
    dict(id="resp_branch", group="Response", label="Branching change", min=0, max=5, step=0.1, value=2.0,
         hint="How much more the reached tips branch while the signal lasts."),
    dict(id="resp_turn", group="Response", label="Turn toward the source", min=-1, max=1, step=0.05, value=0.5,
         hint="Positive: reached tips turn toward where the excitation came from. Negative: they turn away from it. 0: no turning."),
    dict(id="resp_time", group="Response", label="Response time", min=0.2, max=10, step=0.1, value=2.0, unit="s",
         hint="How long the reaction lasts after the signal arrived."),

    # ---------------- footsteps: the interaction zone ----------------
    dict(id="step_signal", group="Footsteps", label="Signal strength", min=0, max=2, step=0.05, value=1.0,
         hint="How strong the signal is that a footstep sends into the hyphae under it."),
    dict(id="step_food", group="Footsteps", label="Food per step", min=0, max=3, step=0.05, value=0.3,
         hint="A footstep can also release food into the floor (like pressing on wet soil)."),
    dict(id="step_pressure", group="Footsteps", label="Pressure damage", min=0, max=1, step=0.05, value=0.0,
         hint="How much a footstep damages the hyphae right under it: tips stop and hyphae get thinner. 0: no damage."),
    dict(id="contact", group="Footsteps", label="Foot size", min=0.05, max=1, step=0.01, value=0.2, unit="m",
         hint="The radius around a footstep that it affects."),
    dict(id="visitors", group="Footsteps", label="Simulated visitors", min=0, max=8, step=1, value=0,
         hint="People walking around the interaction zone on their own, so you can test without the mouse."),

    # ---------------- stones: the ESP32 lids on the main canvas ----------------
    dict(id="stone_signal", group="Stones", label="Signal strength", min=0, max=2, step=0.05, value=1.2,
         hint="A touched stone sends a signal into the hyphae around it, again and again while it's touched."),
    dict(id="stone_pulse", group="Stones", label="Time between pulses", min=0.3, max=5, step=0.1, value=1.5, unit="s",
         hint="How often a touched stone sends a new signal."),
    dict(id="stone_food", group="Stones", label="Food from a touched stone", min=0, max=3, step=0.05, value=1.0,
         hint="A touched stone also feeds the floor around it, so hyphae grow toward it."),
    dict(id="stone_reach", group="Stones", label="Stone reach", min=0.1, max=1.5, step=0.05, value=0.5, unit="m",
         hint="How far around a stone it feeds and picks up hyphae for its signal."),

    # ---------------- start ----------------
    dict(id="start", group="Start", label="Start from", type="select", value="both", kind="reset",
         options=[["both", "The stones and the interaction zone"], ["stones", "The 4 stones"], ["interaction", "The interaction zone"], ["center", "The middle"], ["random", "Random spots"]],
         hint="Where the mycelium starts growing when you press Reset. Footsteps only do something where there are hyphae under them, so with only the stones it takes a while before the interaction zone reacts."),
    dict(id="start_tips", group="Start", label="Tips per start point", min=1, max=16, step=1, value=6, kind="reset",
         hint="How many tips grow out of every start point."),
    dict(id="seed", group="Start", label="Random seed", min=0, max=999, step=1, value=7, kind="reset",
         hint="The same seed and settings give the same mycelium every time."),

    # ---------------- view (only changes the drawing) ----------------
    dict(id="show_food", group="View", label="Show the food", type="toggle", value=False,
         hint="Shows the food in the floor as grey, brighter where there's more."),
    dict(id="show_signal", group="View", label="Show the signal", type="toggle", value=True,
         hint="Colours the hyphae where a signal is passing through."),
    dict(id="show_tips", group="View", label="Show the tips", type="toggle", value=True,
         hint="Marks every growing tip with a small dot."),
]

DEFAULTS = {p["id"]: p["value"] for p in PARAMS}

# the installation, in metres (the same layout as the NoC lab)
LAYOUT = dict(
    width=7.0, depth=3.0,
    interaction=dict(x=0.0, y=0.0, w=2.4, h=3.0),
    canvas=dict(x=2.4, y=0.0, w=4.6, h=3.0),
    stones=[dict(id="k1", x=2.9, y=0.5), dict(id="k2", x=4.1, y=2.45),
            dict(id="k3", x=5.3, y=0.5), dict(id="k4", x=6.5, y=2.45)],
    stone_r=0.225,
)
