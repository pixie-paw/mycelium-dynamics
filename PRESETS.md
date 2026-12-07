# The 4 presets and where they come from

The page has four presets at the top of the settings panel. Each one is a set of slider values saved in [`web/presets.json`](web/presets.json), which works as our small preset database. A preset starts from the default settings and only lists what it changes, so to add a fifth one you copy a block in that file, give it a new `id` and change the numbers.

We picked the four to be as different from each other as possible. Two come from the two extreme ways fungi grow, one from how cord-forming fungi build transport networks, and one from research on electrical spikes in mycelium. We also looked at how generative designers draw hyphae, to check that each preset gives a different kind of picture and not just a different speed.

## 1. Guerrilla runners

Few, long, fast hyphae that race across the floor and thicken into cords.

Fungal ecologists describe two opposite foraging strategies, borrowed from plant ecology. In a "guerrilla" strategy hyphae are sparse and fast, branch rarely and explore far, which pays off when food is patchy. So this preset has a high tip speed, long branches (60 cm), a narrow branch angle, almost no side branches, little wiggle and strong thickening with transport.

- Aleklett et al., "Fungal foraging behaviour and hyphal space exploration in micro-structured Soil Chips" (2021), which compares species along the phalanx to guerrilla scale: https://pmc.ncbi.nlm.nih.gov/articles/PMC8163874
- The same ideas explained simply in The Conversation, "The secret life of fungi: how they use ingenious strategies to forage underground": https://theconversation.com/the-secret-life-of-fungi-how-they-use-ingenious-strategies-to-forage-underground-156610

## 2. Phalanx mat

A slow, dense, curly front that fills the floor like felt.

This is the opposite pole. In a "phalanx" strategy the fungus grows a dense mat and moves forward slowly as one united front. So this preset grows slowly, splits every 5 cm at a wide angle, has lots of side branches, strong self-avoidance (so the mat spreads evenly) and almost no thickening or die-back.

The look is close to Anders Hoff's (inconvergent) "Hyphae" drawings, which pack many thin, curly, branching lines tightly together without crossing.

- Same two sources as above for the biology.
- Anders Hoff, inconvergent, generative algorithms including Hyphae: https://inconvergent.net/generative

## 3. Foraging network

Hunts for food patches, links them with thick cords and lets everything else die back.

Cord-forming woodland fungi like *Phanerochaete velutina* grow a fine search front, and once they find food they reinforce the paths that carry it into thick cords and let the rest disappear. Mark Fricker, Lynne Boddy and their colleagues showed that these networks balance carrying a lot of food against surviving damage. So this preset has very patchy food that doesn't grow back, strong pull toward food, fusing over a bigger distance (so patches get linked), the strongest thickening and fast die-back. Touched stones feed the floor a lot, so the network reorganises toward them.

This is also where the look meets Nervous System's "Hyphae" work, which grows vein-like branching networks that merge into each other.

- Bebber, Hynes, Darrah, Boddy and Fricker, "Biological solutions to transport network design" (2007): https://pmc.ncbi.nlm.nih.gov/articles/PMC2288531
- Fricker, Heaton, Jones and Boddy, "The mycelium as a network" (Cardiff University repository): https://orca.cardiff.ac.uk/id/eprint/102028/3/Fricker%20et%20al%20revised%20v2%20text.pdf
- Oxford Biology, "Saprotrophic cord systems: dispersal mechanisms in space and time": https://www.biology.ox.ac.uk/node/1143096
- Nervous System, Hyphae: https://n-e-r-v-o-u-s.com/blog/?tag=hyphae and the growth animations https://n-e-r-v-o-u-s.com/projects/albums/hyphae-animations/

## 4. Spiking nerves

Slow and calm on its own, but every step or touch sends a strong signal far through it.

Andrew Adamatzky and others recorded spike-like electrical activity travelling through mycelium, and showed it changes when the fungus is stimulated. Our signal is a simple version of that idea. So this preset grows slowly and very curly on its own, and puts almost all its energy into the reaction: a fast signal that reaches 4 m, and tips that grow much faster, branch a lot and turn toward the source for 4 seconds. Footsteps and stones send double-strength signals, and a touched stone pulses more often. This is the preset that shows off the interaction the most.

- Adamatzky, "Language of fungi derived from their electrical spiking activity" (2021): https://arxiv.org/pdf/2112.09907.pdf
- Dehshibi and Adamatzky, "Electrical activity of fungi: spikes detection and complexity analysis" (2020): https://arxiv.org/abs/2008.10276
- Adamatzky and Gandia, "Fungi anaesthesia" (2022), spikes stop under chloroform and come back after: https://pmc.ncbi.nlm.nih.gov/articles/PMC8748941

A note on this one: the recordings are real, but the idea that fungi "talk" with these spikes is still debated, so we treat it as inspiration for the interaction, not as proven biology.
