# Mob animation sources

These eleven reviewed, transparent pose sheets extend the game's existing mob
designs. They were generated with the built-in `image_gen` tool on 2026-09-24.
The exact prompts, reference descriptions, generated-file provenance and source
SHA-256 hashes are in [generation-prompts.json](generation-prompts.json). Existing
art remains in `assets/source/rendered`; no accepted static portrait was replaced.

Each sheet has four cells in reading order: neutral, two movement/mechanical
poses, and an attack. Detractabot uses revision 2 to keep the full placard inside
each cell. `src/omega_omarchy/mob_art.py` crops the cells, uses a shared scale and
foot baseline, registers the wasp by its thorax, and composites exact sign copy.
The converted signs still say **LINUX FREEDOM** and **OMARCHY 4 LIFE**. Converted
animals keep their natural colors.

Run `./scripts/omega assets` for the complete deterministic asset build, or:

```sh
.venv/bin/python -c 'from pathlib import Path; from omega_omarchy.mob_art import compile_mobs; compile_mobs(Path("assets"))'
.venv/bin/python tools/review_mob_animation.py --out .local/mob-animation
```

The compiler emits 264 PNGs (four poses × eleven mobs × two allegiances × three
detail tiers), approximately 1.6 MB total. Only these small outputs ship in the
browser build. The source sheets remain authoring material. Existing project
asset terms in `ASSET-LICENSE.md` apply; this file does not grant additional
rights to third-party marks or likenesses.
