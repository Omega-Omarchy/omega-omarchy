# Physical construction and hanging gardens — September 29, 2026

Development branch: `dev/wider-vertical-chapter`. Generator: `3.17.0`.
This is a development checkpoint, not a production deployment or a claim that
all six chapters have passed human playtesting.

## Player-facing changes

- The Walled Garden has its own suspended-route grammar: vine stairs, courts,
  split canopies and hidden bridges. Primary terraces rise up to 28 tiles above
  the roots; side climbs and return ladders make the vertical space playable.
- New campaign maps, hardware islands and the Cow Level offer physical upper
  ascents. A nine-cell ladder break fits the construction budget. Building,
  climbing and collecting the cache earns its item and a 300-point bonus.
  Rest landings contain further tools. New edits do not manufacture portals.
- The editor supports held painting, accelerating cursor movement, undo/redo,
  distinct placement/change budgets, and a cache marker. Route forecasting,
  preparation and sealing run cooperatively. Sealing can be cancelled before
  terrain, score or rewards are committed.
- Hardware terminals have stable landing aprons. Island validation no longer
  invents a local shortcut between terminals that actually lead to other maps.
- The browser workshop supports disposable single-map campaign drafts and
  construction starts. Linked hardware islands remain a native review task.
- Entering a boss arena establishes a nearby retry checkpoint. Its identity
  survives saving; the landing is derived from the current terrain and a short
  movement check. Old saves and blocked approaches use the existing map spawn.
  Checkpoints stay on their hardware island and reset at the next chapter.
  Retries retain inventory, conversions and current boss-phase progress, reopen
  the gate and bring companions along. Goliath's proxies wait for re-entry.

The generator/content update requires a fresh world for these layouts. Saves
retain their original content identity; no silent migration is performed. The
legacy ring-portal traversal code remains available for legacy-format worlds.

## Determinism and correctness

Camera easing now advances with simulation ticks, never drawing calls. A test
compares otherwise identical runs with zero, one and two renders per tick.
Cooperative checks retain the same tick schedule with cold and warm caches.

The browser importer preserves the recording's original JSON representation.
Transient replay hashes round floats to nine decimal places: Chromium/native
math produced an animated angle of `0.009405790379377013` versus
`0.00940579037937701`. Fixture, content and world hashes remain exact. A new test
checks that a 0.001-pixel motion still changes the state hash. Final-state
snapshots make mismatches diagnosable instead of returning only a failed hash.

The ordinary-input Garden recording builds its ladder, returns to action,
climbs and collects its bonus. Native cold/warm replay and Chromium/WebAssembly
playback have returned matching final-state hashes. This qualifies that route;
it does not establish whole-chapter pacing or controller-hardware feel.

Ordinary-input chapter probes now cover the fixture seed as follows:

| Chapter | Result | Ticks | Verification |
| --- | --- | ---: | --- |
| The Corrupted Install | Chapter complete | 4,136 | Native/browser state match |
| Package Wilderness | Chapter complete | 4,463 | Native simulation |
| The Distro Front | All four islands and chapter complete | 4,525 | Native simulation |
| The Walled Garden | Gatekeeper converted; Oligarchy scene | 7,014 | Native/browser state match |
| The Singularity Core | Chapter complete | 5,608 | Native simulation |
| Goliath | Penguin, duel, two proxies and ending | 9,177 | Native/browser state match |

The Garden recording climbs all thirteen main terraces, exhausts its BS meter
at the boss and succeeds after one nearby retry. The Distro controller initially
stalled because it did not send the directional press needed to initiate a
slide, and stopped descending ladders before reaching their bottom landing.
Correcting the controller completed the existing layout without terrain or
combat changes.

These are separate chapter starts on one seed, with fresh progress rather than
a full campaign's accumulated helpers and inventory. They are not a continuous
six-chapter campaign run, human pacing feedback, controller-hardware review, or
evidence for changing combat balance. The native/browser replays use gameplay
commit `af73821`.

## Performance observations

Native measurements on this host, with rendering and audio excluded:

| Work | Before | After |
| --- | ---: | ---: |
| Largest construction-entry simulation step, cold | 689 ms | 21 ms |
| Largest construction-seal simulation step, cold | 1,797 ms | 31 ms |
| Paint step median | 2.16 ms | 2.15 ms |
| Seal-check median, cold | One blocking call | 3.39 ms per step |

These are observations from the same route and host, not browser FPS guarantees.
Sealing deliberately finishes over several frames; the player can cancel it.
The cold path includes warming jump geometry. The warm run's entry maximum was
17 ms and sealing maximum 32 ms. Timing varies with host load; painting remains
roughly the same cost in the cold comparison.

Landing indexing and row-packed collision masks retain the original swept jump
cells, including one-way ceilings and ladder crossings. Six original/repaired
Chapter 1, Garden and Singularity maps returned identical reachable-node sets;
their native graph checks were about 3–4.6 times faster. Randomized boundary,
solid, ceiling and crossing cases also compare packed sweeps with the original
cell-wise implementation.

## Reproduction and remaining qualification

```sh
./scripts/omega editor --play --seed omega-fixture-1 \
  --chapter corrupted-install --chapter walled-garden --port 8863
.venv/bin/python tools/review_construction_routes.py \
  .local/chapter-one-atlas/chapters.json --out .local/garden-replay.json
.venv/bin/python tools/benchmark_construction.py .local/garden-replay.json
.venv/bin/python tools/check_campaign_routes.py --count 12
```

The final seed sweep checked 120 chapter/island maps over twelve seeds and all
three difficulties: required generation checks passed; upper entrances stayed
locked initially; each authored repair reached its cache and upper landings.
Moving-object timing and combat pressure are not proven by that static graph.

Current raw receipts, replay, timing samples and qualification logs are in
`.local/closeout-review/`. The development coordination packet is
`develish packet -s game-closeout -i campaign-play`.

The local portable Linux development archive passed checksum, packaged-asset,
version and content-pack lifecycle verification. It also completed a 120-tick
headless launch with networking, the source checkout and system Python
executables unavailable, and its assets mounted read-only. Its world identity
matched the source build. The archive uses the checked-out application version;
the builder previously read stale editable-install metadata on this host.

The final archive was rebuilt from clean gameplay commit `af73821` and passed
the same verification and isolated launch. Its SHA-256 is
`5ae8c62d1ad97ac725bf8fa8c257028f8b64eed8d3e1cc300c72aec9563b657b`.
It is under `.local/closeout-review/native-final/`; the separate public browser
bundle is `.local/closeout-review/public-web-final/`. Neither was deployed.
The isolated run still uses the host's kernel and shared libraries, so it is
not an independent clean-machine
qualification. Generic UI font discovery fell back to pygame's default without
`fc-list`; credit fonts are bundled separately. Check UI font consistency during
the independent-machine review.

The full release gate passed: **951 tests passed, one skipped**, both content
packs validated, identity and campaign receipts matched, the headless game
launched and the public web bundle built successfully. The skipped integration
test requires an external Limitless example catalog. Six editor JavaScript
checks also passed.
After a final fix preventing held painting from repeating feedback at the map
edge, all **83 focused construction, editing and gameplay checks** passed.
Fresh-player pacing, full later-chapter ordinary-input runs, physical controller
review, clean-machine native packaging and the independent public-cutover gates
remain separate qualification work.

## Boss retry follow-up

Eighteen arena probes covered all six chapters on three seeds. Each found a
supported approach and crossed back through the gate using ordinary movement.
The largest retry step in that native sample was 5.03 ms, excluding rendering
and audio. The recorded Chapter 1 retry uses only ordinary inputs after the
controlled boss-approach start: enter the arena, overload the BS meter through
combat, choose Retry, then stand outside the reopened gate. No damage, score or
position is injected during those 808 ticks.

The final checkpoint/mob suite passed 72 tests, including old saves, malformed
checkpoint metadata, changed terrain, linked-island isolation, companions and
Goliath's remaining proxies. The separate scene/save/replay suite passed all
32 tests, for 104 focused checks on this follow-up. The Goliath campaign
recording still reaches the ending in 9,177 ticks with the same inputs; the
expected state now includes its reached-arena checkpoint. The 808-tick retry
recording also returned a verified native/browser state on `af73821`.

The editor now clears a previous replay-import error when a valid replay is
loaded, so returning from successful playback does not leave a stale error.
Its six JavaScript state checks and syntax check passed.
