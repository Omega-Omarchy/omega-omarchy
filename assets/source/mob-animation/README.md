# Mob animation sources

These reviewed, transparent pose sheets extend the game's eleven existing mob
designs. They were generated with the built-in `image_gen` tool on 2026-09-24.
The exact prompts, reference descriptions, generated-file provenance and source
SHA-256 hashes are in [generation-prompts.json](generation-prompts.json). Existing
art remains in `assets/source/rendered`. Justice Signaler's static portraits now
use the new neutral frames so their signs match the animated character.

Each sheet has four cells in reading order: neutral, two movement/mechanical
poses, and an attack. Detractabot uses revision 2 to keep the full placard inside
each cell. `src/omega_omarchy/mob_art.py` crops the cells, uses a shared scale and
foot baseline, registers the wasp by its thorax, and composites Detractabot's sign.
The converted signs still say **LINUX FREEDOM** and **OMARCHY 4 LIFE**. Converted
animals keep their natural colors.

Garden Glitch revision 3 combines four articulated plant poses with distinct
cyan exhaust shapes. The compiler anchors the rigid jar by its cap rather than
by the changing flame tips, preventing the whole character from jumping around
as the thrusters fire. Revision 2 is retained as the intermediate flame edit.

Justice Signaler revision 2 has separate hostile and ally source sheets, with
**LINUX JUSTICE** and **LINUX FREEDOM** painted directly into the physical sign.
The old rectangular text overlays have been removed from its animation path.
Both allegiances share the same compilation scale. Earlier sheets remain as
source history; the prompt manifest records each revision and its reference.

All four recruited mob types now use their attack pose for twelve ticks when
they assist in side-view combat, including Detractabot's projectile redirection.
Stale pre-conversion jump/shot state no longer freezes an ally in an attack pose.
RPG actors continue to animate only during their own action.

Every mob has a reviewed source-facing direction. Side-view actors turn with
their patrol, face their shot target while firing, and follow the player when
recruited. RPG foes face left and companions face right. Non-text sprites reuse
cached flips. Justice Signaler and Detractabot instead have baked reverse views:
the actor and metal frame are mirrored, then each sign face is reprojected onto
its reflected plane with readable lettering. This preserves the sign's tilt and
authored ink without mirroring the words. Both directions share the exact
mirrored silhouette, body colors and foot baseline. No sign processing occurs
during gameplay. The gallery's Facing control reviews either direction or turns
automatically, including converted sprites at every tier.

Field attack state now drives preparation, active and recovery poses. Laser
carriers run through the four frames before firing; their emitters and other
mob muzzles use registered per-pose points. See
[`docs/mob-behaviors.md`](../../../docs/mob-behaviors.md) for movement, attacks
and the interactive encounter lab. No additional source art is required.

Run `./scripts/omega assets` for the complete deterministic asset build, or:

```sh
.venv/bin/python -c 'from pathlib import Path; from omega_omarchy.mob_art import compile_mobs; compile_mobs(Path("assets"))'
.venv/bin/python tools/review_mob_animation.py --out .local/mob-animation
```

The compiler emits 312 animation PNGs: 264 native views (four poses × eleven mobs
× two allegiances × three detail tiers) plus 48 reverse sign views, approximately
1.9 MB total. Reverse views add approximately 301 KB. Only these small outputs ship in the
browser build. The source sheets remain authoring material. Existing project
asset terms in `ASSET-LICENSE.md` apply; this file does not grant additional
rights to third-party marks or likenesses.
