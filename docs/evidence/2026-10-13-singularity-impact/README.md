# Singularity defeat impact — October 13, 2026

The ordinary defeat landing now releases two floor ripples and twelve core
sparks, fading over 48 ticks (0.8 seconds). Geometry is deterministic from
the existing defeat timer, with no random or simulation state added. The
accepted sprites, collision, rewards and 48+180-tick defeat sequence are
unchanged. Pause freezes the effect; either Reduced Motion setting omits it.

The renderer reuses one 128×84 logical-pixel RGB surface and adds its light
to the scenery. No full-screen flash or per-frame surface allocation is
introduced. `receipt.json` records native effect-only median costs of roughly
0.05 / 0.09 / 0.12 ms across the detail tiers; these are not browser frame-rate
measurements. The Ultra plate retains less than 0.4 MB.

Nine focused choreography checks passed (`tests.txt`), including deterministic
rendering, pause, lifetime, Reduced Motion, and unchanged boss transitions.
`review.py` renders the real scene at every tier, beginning with a floating boss
and ending after its ordinary held defeat. The animated WebP files are sampled
every four simulation ticks. These are controlled native render captures,
not manual campaign playtesting. The normal browser package was also rebuilt
and its renderer byte-verified against the working source (`web-build.json`).

```sh
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy .venv/bin/python -m pytest -o addopts='' -q tests/test_choreography.py
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy .venv/bin/python docs/evidence/2026-10-13-singularity-impact/review.py
```
