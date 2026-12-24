# Singularity defeat sprite — October 13, 2026

The accepted `assets/source/refinement/singularity-v1.png` has three poses.
The active pose crosses six pixels into the defeated pose's nominal third
(sheet x=1448..1453); a transparent gutter separates it from the fallen boss
(which begins at x=1501). The offline extractor previously included that
fragment, producing the left-side speck in every detail tier.

`boss_masters()` now begins this one cell 32 pixels into its third, inside the
empty gutter. It retains the original artwork, including disconnected fallen
armor. The source sheet, shared scale and floor baseline are unchanged.
This is a correction to the existing extraction pipeline, not regenerated art.

The ordinary `emit_refinement_art()` build changed only Singularity's defeated
and converted images in 16-bit, High and Ultra: six files. The other 84 boss
images are byte-identical. `asset-rebuild.json` and `asset-hashes-before.json`
record that comparison. The raw before sprites are retained here for review.

The regression reproduces the artifact in all three original runtime sprites.
The corrected gutter check permits only negligible resampling alpha (<=8),
compared with original maxima of 30, 52 and 123. A synthetic atlas regression
also verifies that removing a neighboring pose preserves disconnected armor.
Defeated and converted aliases remain identical.

`review.py` exercises the real Singularity arena, applies defeat for this
visual review, lets the ordinary settling sequence complete, and renders the
held defeat pose at every tier. The PNGs and `render-receipt.json` are native
headless presentation evidence, not a manual campaign completion or boss
balance test. Reproduce with:

```sh
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy .venv/bin/python docs/evidence/2026-10-13-singularity-defeat/review.py
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy .venv/bin/python -m pytest -o addopts='' -q tests/test_refinement.py tests/test_choreography.py
```
