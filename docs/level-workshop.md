# Level workshop and customization experiments

**2026-09-29 update:** Play draft runs single-map campaign chapters in the real browser game,
with isolated state and deterministic input recordings. Build and serve it with:

```sh
./scripts/omega editor --play --seed omega-fixture-1 --chapter corrupted-install --chapter walled-garden --port 8863
```

Choose Spawn, First hoist, Workshop, Construction ascent, Underpass or Boss approach, select a detail
tier, then **Play draft**. The toolbar can pause, restart, export a replay, or return to the
unchanged editor and its undo history. Normal game saves, character imports,
Omega Code exports and Limitless are disabled in this disposable session.
Keyboard and controller movement still use the game's normal input mapping.
Route-specific starts are disabled if the selected map lacks that encounter.
The underpass start faces a low cache lane (Down + direction to slide) and a
guarded roof reachable with a normal jump.

**Replay run** accepts an exported recording for the selected original map. A
recording includes original chapter metadata (including moving objects), edited
tiles, world identity, presentation settings, starting point and input per tick.
The player verifies the fixture digest and checks its final simulation state.
Transient state rounds floats to nine decimal places so native/WebAssembly
trigonometry does not produce false mismatches; fixtures and world identities
remain exact. New recordings include a final state snapshot so a mismatch can
identify the first differing field.
Replays are bounded to fifteen minutes and intended for the same game build and
runtime; a state mismatch is reported rather than accepted as a traversal pass.
The camera advances with simulation ticks, so headless recording, rendering and
pausing cannot change enemy activation. Cooperative checks take the same tick
schedule with cold or warm caches. The Distro Front's linked hardware islands still need
native campaign review. Development draft builds contain all chapter backgrounds;
the public game's smaller Chapter 1 download is unchanged.

`tools/review_construction_routes.py` can record a build-and-climb walkthrough
from an atlas's `chapters.json`. It sends ordinary movement and editor inputs,
then verifies physical collection of the construction reward. Import the result
through **Replay run** to review it in the browser. The importer preserves the
original JSON bytes so JavaScript cannot alter numbers inside the fixture digest.

`tools/check_campaign_routes.py` sweeps seeds and difficulties, checking that
upper paths start inaccessible and that their bounded ladder repair reaches the
reward and upper landings. `tools/benchmark_construction.py` measures a recorded
walkthrough with cold and warm traversal caches; it excludes rendering and audio.

Generated maps use [physical construction ascents](skyways.md), with an upper
traversal tier and invisible platforms in Walled Garden. The cache placement
system below remains a fallback when a pickup has no nearby authored ascent.

The local Chapter 1 atlas now includes a browser editor. Start it from the
repository root:

```sh
./scripts/omega editor
# Add repeatable maps or choose another port/output directory:
./scripts/omega editor --seed omega-fixture-1 --seed chapter-design-a --port 8814
```

Open `http://127.0.0.1:8814/editor.html`. The server binds to localhost and serves
the generated atlas and editor. It runs until stopped. No external service or
JavaScript dependency is needed.

## Editing maps

- **Zoom:** fit the full map or choose 25%, 50%, 75%, 100%, 150%, 200%, 300%, or
  400%. The original atlas also has stepped zoom in place of its checkbox.
- **Lock:** maps start locked. Inspect and pan while locked; unlock to change
  tiles, import, repair, or change history. Switching maps locks the new map.
- **Tiles:** select a palette tile and click or drag. A continuous drag becomes
  one undo level. Spawn, boss, and progression anchors are protected.
- **History:** undo/redo or jump to an earlier history entry. Each map keeps up
  to 100 undo levels in the current session. Resetting to the original is also
  undoable. Starting a new edit after undo discards that branch's redo history.
- **Navigation:** Space+drag or the Pan tool moves the view. Go to spawn brings
  the starting area back into view. Arrow keys select a cell; Enter paints and
  Delete erases when the canvas is focused and unlocked.
- **Drafts:** changed tiles are saved in browser storage. Reload restores the
  draft as one history entry. Export/import portable JSON to keep a copy or
  share it with another developer. The seed and original tile digest must match
  the selected map, so a draft cannot quietly attach to a different generation.

Exports contain a draft tile layer with its source identity. They do not replace
active saves or automatically become a sealed content pack. Dynamic platforms
and wind remain visible as dashed outlines for context; their positions, timing,
and other chapter metadata are not editable in this first version. Browser
storage is convenience storage, so export important drafts.

## Traversal checks

The browser posts its current tile array to the local Python service. The
service calls the same `validate_level` and `reachable_from` functions as the
generator; there is no second JavaScript implementation to drift out of sync.

The result checks boss access without rare events, every edit pickup, ladder
endpoints, and penguin routes. Green cells show reachability. Coordinate-based
errors link to the affected tile. **Repair ladder ends** runs the existing
normalizer and adds one undo level; it may add landing tiles or remove an
obstructing tile, so inspect the highlighted changes. Painting, importing,
undoing, or resetting clears the previous result. Late responses from an older
draft cannot mark a newer map as passed.

This is a **static route forecast**, with standing clearance, slide tunnels,
ladders, and normal/double jumps. It does not model damage from corruption,
enemies, or moving-platform timing. A passed map still needs an actual gameplay
test; use Play draft for that check. A
standalone `editor.html` can edit and export without a server; live checks need
the server above.

## Over-the-shoulder events

The previous event always staged a high cache on five newly added platforms.
Entering the event changed both the working map and its original baseline, so
cancel left those platforms behind. Sealing an empty edit also awarded 500
points. The player had little feedback connecting their construction to a
useful result.

The revised event has a short, visible objective: **build to the gold cache,
seal, then collect it**.

- The camera frames the build space above the player's left-behind pose.
- Generated ascents use their existing suspended cache as the objective. The
  nine-cell break fits the placement budget, with further rest landings and
  rewards above. Sealing preserves the physical route; it creates no portal.
- When no authored ascent is nearby, cache placement uses the local geometry. It seeks an initially disconnected
  target with a scaffold that fits the 16-placement budget under the static
  checker. It avoids existing entities, protected cells, and the ordinary
  pickup envelope around reachable terrain. That scaffold is a feasibility
  check only; it is never added to the map for the player.
- If there is no suitable location, the event offers free building rather than
  staging an arbitrary target. The objective recognizes a newly connected
  landing and invites the player to try that approach. This is a fallback,
  not another puzzle type.
- A gold marker points to the cache and turns green when the forecast connects
  it. A bounded local check runs cooperatively between frames after painting
  pauses; subsequent edits cancel stale checks. Sealing checks the whole map,
  including detours outside the construction view.
- Actual cache collection pays an additional **300 points**, once. A creative
  route can still earn this when the static checker did not recognize it.
  Sealing a changed map retains the existing 500-point edit reward; an empty
  seal awards nothing. Uncollected sealed caches survive saving and reloading;
  collected caches do not respawn.
- Cancel removes a temporary pending cache (or preserves an authored one) and restores the event's exact entry
  terrain, including changes made during action play. Entry itself grants no
  platforms. Reset keeps the objective available for another attempt.

This improves feedback and consequence, but it still has one main objective
family. More visual variation around a cache would not fix that limitation.
Before authored ascents were added, a survey of 12 actual pickup locations across three Chapter 1 seeds
found five suitable cache targets; seven used the free-build fallback. The
scaffold check supports bridging from elevated ledges as well as a vertical
ladder. That survey describes the earlier fallback, not the new generator's
coverage. The current twelve-seed check covers physical ascents in all 120
chapter/island maps; neither survey establishes that encounters are fun.

## Next encounter designs to prototype

Each event should change the player's next action and make the consequence
visible on returning to play. Chapter 1 already has a short workshop crossing;
the following are proposals for broader encounter families and variations.

| Encounter | Player decision | Visible consequence | Placement rule |
| --- | --- | --- | --- |
| Broken crossing | Spend material on a direct bridge, or use staggered landings to keep more material available | Cross the route they just built | An optional detour around corruption; preserve the original safe path |
| Penguin extraction | Bring a landing toward the penguin or build an approach from below | Reach the penguin using the new approach | Use a clearly visible optional rescue with enough headroom; avoid replacing every cache with a differently colored pickup |
| Crossfire workshop | Build cover, take the high route, or leave an opening for a thrown item | Enemy shots interact with the chosen terrain | Introduce only after the relevant enemy attack has been demonstrated |
| Two-way shortcut | Build an ascent that also provides a fast return, or trade return speed for a nearby reward | Traversal changes in both directions | Use a real loop or branch, not another isolated high platform |
| Companion relay | Arrange a route around a recruited helper's demonstrated capability | The helper contributes to opening or defending the route | Offer only when the player already has the required helper |

**Start with the broken crossing and penguin extraction.** They create different
spatial problems using current movement, tiles, and pickups. Crossfire is a
useful next step once enemy pressure can be rehearsed reliably. Companion relay
needs more rules and presentation work, so it should follow those experiments.

Keep Chapter 1's first workshop simple: one visible objective and room for two
solutions. A later event should change the purpose of building. Across seeds,
choose event families with recent-history exclusion and attach them to suitable
terrain; do not simply rotate labels on the same layout. Give difficult events
a calm approach and keep cancellation available.

The **Play draft** tool now rehearses a disposable copy with the actual game
simulation. Use it to try movement or replay an input trace, then return to the
editor without changing normal saves. Keep the static checker as the fast first
check and record actual rehearsal success separately. Linked hardware islands
still require native play.

Evaluate encounters by whether players understand the objective, attempt more
than one solution, use their construction after returning, and encounter a
different decision at the next workshop. A large count of random layouts alone
does not establish that they are interesting.

## Focused checks

```sh
./scripts/omega test tests/test_level_editor.py tests/test_edit_challenge.py
node --test tests/level_editor_state.test.cjs
./scripts/omega test tests/test_gameplay_upgrade.py tests/test_sim_events.py tests/test_flight_render.py -k 'edit or flight'
# Generate the controlled before/after art review in the atlas directory:
PYTHONPATH=src .venv/bin/python scripts/review-customization.py
```

The checks cover API agreement with the generator, malformed inputs, ladder
repair, draft isolation, grouped undo, anchor protection, event cancellation,
empty-seal rewards, route forecast updates, and collection payout. One generated
fixture is also sealed and traversed using ordinary walking/climbing inputs in
the actual simulation, without teleporting the player. This is a concrete
physics check of that route, not a substitute for testing all generated events.

For the original cache/editor pass, the broader affected suite passed 105 Python tests. A final
targeted run added the free-build fallback check and three Chapter 1 golden
paths, for 109 distinct Python tests in total; five JavaScript checks also
passed. Browser interaction checks exercised stepped zoom, grouped painting,
ladder error reporting and repair, undo, direct history selection, locking,
and draft separation across maps. The isolated browser game build was refreshed.

Implementation lives in `tools/level-editor/`, `level_editor.py`,
`scripts/review-chapter-one.py`, `edit_challenge.py`, and the edit-related parts
of `sim.py` and `render.py`.
