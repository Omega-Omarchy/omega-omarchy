# Whole-game improvement pass — October 6, 2026

Local development on `dev/wider-vertical-chapter`, based on `f49c324`.
Generator `3.18.0`, algorithm `macro-route-v15-construction-choices`.
This pass does not publish a release or qualify all six chapters as finished.
Start a fresh world for the new geometry. Existing saves remain tied to their
original sealed content/build; this pass does not migrate their identities.

## Changes supported by the review

- Save restoration preserves accumulated BS and an empty inventory. Pausing
  during the Oligarchy reveal no longer loses that scene or its next chapter.
  Loading an action save clears a stale pause return target.
- UI controls use bundled regular/bold DejaVu Sans Mono: directional arrows
  render in the browser and layout no longer depends on installed fonts.
  Installer and prologue control hints have more readable contrast. Credits
  retain their dedicated typefaces.
- The first construction ascent teaches ladder repair. Suitable subsequent
  sites offer suspended steps: six placed platform tiles or a longer ladder
  can reach the reward and upper route. Neither solution exceeds the existing
  placement budget. Neighboring terraces cannot bypass the construction gap.
- Hardware-island route checks now start at the network entrance and verify
  workshop access instead of assuming the workshop itself is reachable.
- The browser workshop reserves the actual toolbar height, including wrapped
  controls, so its toolbar cannot cover the game HUD or wordmark.
- Uniform translucent shading uses the browser's faster surface-alpha blend.
  Native blending is unchanged; no effects, actors or artwork were removed.

## Campaign and construction evidence

`campaign.json` records the current fixture campaign, beginning at the greeter,
using ordinary `InputState` actions, carrying inventory and recruited helpers
through every chapter, saving/reloading at all five chapter-result screens,
and reaching the cast cinematic, complete credits and stage map. There were
68,643 input/load records and no recovery retries. The controller explicitly
chooses the development continuation after Chapter 1. It skips the prologue
through the ordinary hold control; it does not skip the ending or credits.

`campaign-inputs.json.gz` preserves those records. They are a diagnostic trace,
not the browser editor's replay format. The controller inspects simulation
state to choose inputs; it never warps, injects damage, edits terrain, or swaps
chapters after starting. Its runtime is accelerated native simulation time,
not a player's completion time or browser performance result.

An additional seed (`chapter-design-a`) stalled in the heuristic controller's
Distro island descent. That run is not counted as a completion. Broader human
campaign play and controller qualification remain open; this evidence proves
one continuous campaign, not every possible seed or enjoyable human pacing.

`routes.json` covers six fresh worlds, ten maps each (including hardware
islands), with two worlds per casual/standard/precise movement profile. All 60
maps pass required-route and upper-construction checks. Focused physics tests
also jump the platform-only solution and climb the ladder alternative.

Reproduce from the repository with `PYTHONPATH=src`:

```sh
.venv/bin/python tools/review_campaign_play.py --seed omega-fixture-1 --out <output>/campaign
.venv/bin/python tools/check_campaign_routes.py --count 6 --prefix whole-pass --out <output>/routes.json
.venv/bin/python tools/review_game_scenes.py --out <output>/scenes
```

Use expendable mounted scratch storage for generated galleries and builds.

## Presentation and browser review

The scene gallery contains 49 fixtures at all three detail tiers: installer,
prologue, map, six chapter openings/fights/defeats/results, construction,
settings, cast and credits. These controlled screenshots are presentation
checks, not ordinary-input gameplay evidence. Representative PNGs are retained
here. Browser review also covered workshop toolbar wrapping at 560×740,
control glyphs, and representative roaming/projectile encounters.

`shading-browser.json` compares 12 cases in one Chromium-based Codex browser,
pygame-ce 2.5.7 / SDL 2.28.4. Each pair renders the same simulation state in
alternating order; 12 warm-up frames precede 40 measured pairs. Simulation,
audio, display presentation and pixel validation are excluded from timing.
Every pair preserved gameplay state. The largest pixel difference was one RGB
intensity level out of 255. Other local validation work was running, so these
small samples establish direction and an approximate size of improvement,
not a portable frame-rate guarantee. Native forced-web-path coverage is in
`shading-native.json`; native defaults deliberately keep the previous blend.

The initial measurement used a saved renderer with the same new fonts and
all other changes, before changing `_solid_overlay`. The reusable benchmark's
default `PerPixelShadingRenderer` reproduces that old method exactly; its
overlay pixels were checked against the saved reference.

```sh
PYTHONPATH=src:tools .venv/bin/python tools/benchmark_shading.py --frames 40 --out <output>/shading-native.json
PYTHONPATH=src:tools .venv/bin/python tools/build_render_benchmark.py \
  --game-build <ordinary-web-build> --suite shading --frames 40 --output <new-comparison-directory>
```

Serve the comparison locally and read its visible `COMPLETE` report. Never
publish a diagnostic benchmark build.

## Final validation

- Full suite: **978 passed, one skipped** in 1,504.70 seconds. Ten existing
  Pillow `getdata` deprecation warnings remain. See `validation.txt`.
- Five final save-compatibility tests pass, including two additional cases
  for legacy absent/null inventory added after the full suite was collected.
  Empty inventory remains empty; unset legacy inventory gets starter items.
- Asset generation and both sealed content packs validated. The first release
  command was interrupted during tests; the complete suite and all remaining
  stages were then rerun to completion. `asset-packs.txt` retains the earlier
  successful build/pack results.
- Identity/campaign dumps and the native headless launch passed. Production
  and development workshop web builds succeeded using scratch staging.
- The final rebuilt workshop opens directly into the construction edit event;
  `workshop-browser.jpg` shows its clear toolbar and readable controls. The
  browser editor's current Chapter 1 check reports 1,226 reachable cells and
  zero traversal issues. No generated artwork changed in the final diff.
- The reusable shading benchmark builder and all suite entry points compile;
  its default baseline matches the saved reference's overlay pixels.
  A second browser run against the final production build completed all 12
  cases with 20 measured pairs each, unchanged gameplay and at most one RGB
  level difference. Every median and p95 improved in that confirmation run;
  see `shading-browser-final-build.json`. The larger original sample remains
  the source of the performance table.

Human pacing, a physical controller pass, independent-machine native package
qualification and production deployment remain separate work. The existing
fresh-player qualification task stays open.
