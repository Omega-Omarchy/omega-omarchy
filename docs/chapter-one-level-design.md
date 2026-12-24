# Chapter 1 procedural level design

## Advancing corruption prototype — October 12, 2026

Chapter 1's main playfield now has a left-to-right corruption front. It begins
one logical screen behind spawn, waits twenty seconds of active traversal,
then advances at one-quarter of ordinary walking speed. A warning sounds five
seconds before movement begins. A small edge indicator marks the distance in
tiles when the front is behind the camera. It passes through the boss gate
and continues across the entire arena during real-time combat. Arriving early
leaves more time to resolve the boss before corruption engulfs the room.

Only the one-pixel leading edge nudges a grounded, standing player across a
fully supported, clear footprint. The field's interior never carries the
player, and deliberate leftward movement is not opposed. It never pushes over
a pit or ledge, through an obstacle,
off a moving platform, or during a jump, climb, slide or rush. If blocked,
the wall continues and the player retains control. Engulfment shares the
pit exposure counter and all existing effects, including helper corruption.
Overlapping both hazards does not double the penalty.

Fully engulfed loose penguins, items and edit logos remain collectible during
a five-second warning. Their flashing accelerates before they vanish without
granting rewards. Blocks, portals and traversal hardware remain usable. Reduced
Motion holds the pickups and code texture steady; expiry timing is unchanged.
The timer and pickup warnings pause during editing, menus, turn-based encounters
and secret-level visits. The parent front stays exactly where it was for Cow exits.
Retries retain lost pickups and place the field visibly four tiles behind the
validated spawn or arena approach (less near the map's left edge). A five-second
warning precedes its resumed advance. The waiting field remains visible and
hazardous; movement warnings do not suspend pit effects or pickup expiry.
A swallowed arena therefore does not cause an immediate death loop on retry.
Saved arena checkpoints use the same restart; saves returning to the map's
spawn retain the ordinary opening grace period. Both preserve corrupted pickups.

Pit cells and the wall sample a single world-aligned scrolling texture. Mirrored
texture borders meet continuously, and readable binary is baked once per detail
tier. Geometry and sealed world identity remain unchanged. This is a pacing
prototype; the later campaign has no advancing front yet.

Native review: `./scripts/omega run --skip-installer --warp corruption`.
Use `--warp corruption-boss` to test the wall advancing into the boss room.
For a quick browser review, build the ordinary game, then run
`tools/build_corruption_review.py --game-build <build> --output <separate-preview>`.
The ordinary game keeps its installation flow and grace period. The disposable
preview starts paused beside the first pit with the front already approaching;
Escape resumes. Add `--warp corruption-boss` to start inside the arena instead.
That disposable browser review suppresses other mobs and gives the boss a
twenty-second field-combat opening, so their turn-based encounters do not
interrupt the pressure test. Ordinary gameplay and native warps keep all mobs
and normal encounter timing.
Add `--retry` to the boss browser review to begin after a genuine simulated
corruption loss. Escape resumes the preview, then Z restores the checkpoint.

## Underpass encounter — September 25, 2026

Generator `3.16.0` adds a ninth route shape and gives the second encounter a
different decision from the construction workshop. A cache gremlin patrols a
seven-tile roof, two tiles above the floor. Jump onto the roof to confront it,
or slide through the one-tile opening underneath to recover an item without
starting combat. The cache sits far enough from either mouth that the upper
route cannot collect it through the roof. Both approaches use ordinary movement;
editing and rare abilities are optional.

The first encounter remains the workshop; the second introduces the underpass.
Further encounters choose between underpasses and courtyards using the existing
least-used selection and repeat avoidance. Random blocks and floor relief stay
out of the underpass and its runups. Its guard uses the existing cache-gremlin
behavior and animation, and its seven-tile roof supports the full patrol.

In the [local workshop](http://127.0.0.1:8862/editor.html), choose **Underpass**
under **Start**, then **Play draft**. Move to the opening and press Down together
with a direction to slide. A normal jump takes the upper route. The start menu
disables route-specific choices when a small/custom map has no matching route.

Physics regressions exercise entry from both ends, holding and releasing the
controls inside the tunnel, standing up after clearing it, and reaching the roof
with one normal jump. Real-simulation checks distinguish collecting the low
cache without combat from confronting the guard above, and replay the slide
route to verify its final state. These checks complement the ordinary-input
Chapter 1 completion tests; they do not replace a fresh-player pacing review.

Both content packs are resealed for the new generator identity. Existing
3.15.0 draft recordings should be reviewed with their original build.

## Workshop decision and playable drafts — September 24, 2026

Generator `3.15.0` adds an eighth route shape. The first encounter becomes a
workshop: an accessible edit pickup, a three-tile corruption gap beneath a
canopy, and a lint-launcher on an elevated firing perch. The player can build
a permanent covered crossing, take the exposed upper line, or leave the map
untouched and clear the gap with a normal jump. Sealing the bridge unlocks a
two-way skyway portal because it creates somewhere new to stand, even though
the original gap was already jumpable.

The pickup and construction area stay within one edit viewport even in a wide
section. Random blocks and ground relief cannot occupy this reserved space.
Real physics checks exposed a canopy that truncated the unedited jump; the
canopy now leaves five tiles above the floor. Ordinary jumps and the three-tile
bridge are exercised over four seeds at all three difficulties. A separate
simulation check collects the pickup, builds, seals, and checks both portals.
Other optional pickups keep their upper-route placement; this encounter's
pickup is intentionally on the low approach.

Each section records its intended `playerAction` for pacing review. The existing
least-used route selection, repeat avoidance, calm arrival, hoist introduction,
middle breather and final remix remain in place. This is the first workshop
decision, not evidence that longer chapters already have enough variety.

The editor can now play its current draft using the real browser simulation,
then return without changing the draft or undo history. Start at spawn, the
first hoist, the workshop, or the boss approach. Runs can be exported and
replayed against their original fixture; ordinary saves are disabled. See
[level-workshop.md](level-workshop.md) for controls and reproducibility limits.

```sh
./scripts/omega editor --play --seed omega-fixture-1 --port 8862
.venv/bin/python tools/review_mob_animation.py --out .local/chapter-one-workshop/mobs
```

All eleven current mob types also have four authored animation frames, with
converted variants and all three detail tiers. World movement uses limb and
mechanism poses instead of the old whole-image wobble; RPG actors animate only
during their own action. Source sheets, exact generation prompts and the
deterministic compilation instructions live in
`assets/source/mob-animation/`. The local animation gallery lets reviewers
compare tiers and converted appearances independently of combat.

## Wider maps and rider hoists — September 22, 2026

Generator `3.14.0` builds on `dev/wider-vertical-chapter`. Chapter 1's base
widths remain 352 / 384 / 416 tiles for casual / standard / precise, plus the
existing seeded width variation. Seven main-route shapes now include spires.
The first traversal section introduces a three-step spire, a short boarding
jump, and a rider-operated lift. Other traversal choices still vary by seed.

A spire is planned as a complete route: stairs, cab, clear shaft, reward
landing, and a return ladder over safe ground. The cab always rests one tile
above the final stair, so boarding requires an ordinary jump. It rises six
tiles while ridden, waits briefly when the player leaves, and returns empty.
A climax spire travels eight tiles and offers a workshop pickup plus a
breakable lower perch. That dedicated loft replaces the overlapping generic
upper recipe; the floor route remains available throughout.

This pass found that only 7 of 14 planned spires in nine baseline seeds
received their hoist. Random reward blocks, ambient lifts, and branch decks
could occupy the shaft. Spire interiors now reserve their space before those
passes, and narrow sections reduce the stair count to preserve a landing.
The rider contact check also now matches body overlap at the platform edges,
ignores upward passage through the underside, and stops under ceilings added
in the workshop instead of pushing the player into a solid tile.

Ordinary-input playthroughs exposed another clearance problem: a four-tile
ridge beneath a low switchback deck required retreating to its ladder. Ridge
branches now measure their overhead clearance from the ridge crest rather
than the valley floor. A physics regression traverses all seven branch recipes
in both orientations without climbing a ladder; the three full Chapter 1
installer-to-boss playthroughs also pass. Gallery bumpers sit on the actual
ridge surface rather than being buried in the mound.

The atlas and tile editor show each cab at its resting height with its travel
path. A native playtest can start on the boarding stair:

```sh
./scripts/omega run --skip-installer --warp corrupted-install:hoist
```

Local evidence is in `.local/chapter-one-dev/`: baseline and revised map
records, the route atlas, a 90-map sweep, physics regression logs, and a browser
preview at `play/`. `route-review.html` shows boarding, ascent, dismount and
collection frames rendered in 16-bit, High and Ultra. The preview deliberately
skips installation and starts at the hoist; this is development-only packaging.
The sweep covers 30 seeds at each difficulty: all 90 generated on the first
attempt, with all 145 planned
hoists present and clear. Five additional small/large profile combinations
passed static traversal, including 512×96 base dimensions and optional routes
disabled. The simulation tests exercise boarding, riding, collecting the
reward and returning, alongside edge contacts, underside jumps and edited
ceilings. These establish mechanical behavior; player sessions still need to
judge whether the longer chapter earns its running time.

An additional ordinary-input action sweep completed the boss in all 18 runs
(six seeds × three difficulties). The browser build loaded the hoist scene,
accepted jump and pause controls, and emitted no console errors; continuous
ride/landing qualification comes from the simulation replay, not a claim of a
full manual browser playthrough. The editor's live checker also passed the
408×82 fixture map with zero issues.

Final regression run: 656 Python tests passed, one skipped, using
`pytest --ignore=tests/test_assets.py -o addopts='' -q`. The 31 unchanged asset
checks had already passed in the preceding full run; generated assets remain
identical to Git. The final focused generation/gameplay run passed 136 tests,
and all six editor state tests passed. Both content packs validate, the web
bundle builds, and JavaScript/shell syntax plus `git diff --check` are clean.

The generator version and both bundled/example content seals advance together
so older worlds cannot silently share an identity with the new layouts.

## Original paced-route pass — September 8, 2026

The Chapter 1 generator plans a sequence of player decisions before placing
terrain. Generator `3.9.0` replaces the old independent, equally sized sector
rolls with a paced route grammar. The aim is to make the main path interesting
and give side routes a purpose, while keeping editing optional.

## The route grammar

- A calm terraced opening introduces a small height change and a visible,
  optional edit pickup.
- An early discovery offers an upper reward route.
- Traversal and encounter sections vary in order, with a quiet cache garden
  near the middle of the chapter.
- A final remix combines familiar traversal with a reward branch and an
  opponent beyond the landing, followed by the existing boss approach.

Six ground-route shapes supply different situations: terraces, stepped ridges,
two-gap stepping stones, overpasses with upper/lower routes, encounter
courtyards with enemies at different elevations, and cache gardens.
Section widths, route choices, eligible mirrored approaches, ridge heights,
and reward-route recipes are deterministic seed variations. Section width in
a content profile remains a target; the partition absorbs the remainder and
keeps sections at least 24 tiles wide.

The selector prefers less-used choices and avoids the previous two choices
where possible. Consecutive reward routes also avoid the same structural
family: tower, switchback, or platform chain. A content pack with fewer choices
falls back to the available recipes. Its recipe and motif lists still
participate in generation and identity.

Vertical structures are concentrated in discovery sections and the final
remix. This replaces a tall ladder structure in nearly every sector. The
early route stays lower, and the later tower/switchback can reach 16 tiles
above the floor. Continuous ground, small steps, and bounded gaps preserve an
ordinary route to the boss without climbing every optional structure.

## Placement guarantees

- Spawn and boss approaches remain outside the section partition. Section
  joins are protected from the later ground-relief pass.
- Casual gaps span two tiles; standard and precise gaps span three. Encounters
  have dedicated ground/perches instead of being scattered into pit takeoffs.
- The opening and middle breather contain no enemies, corrupt pits, bumpers,
  moving platforms, or wind columns.
- Physical toys are assigned to active traversal/discovery sections. Moving
  platforms need clear space along their full travel and above the platform;
  horizontal travel cannot extend into a quiet section.
- Every Chapter 1 edit pickup must pass reachability validation before a
  generated chapter is accepted. The existing ladder moat remains in force.
- The middle secret crate has a solid base beneath its penguin. Breaking the
  shell exposes a usable landing instead of forcing the repair pass to move
  the reward out of the crate.
- Cosmetic RNG draws cannot alter Chapter 1 collision geometry.

The section plan, including route, beat, dimensions, recipe, and mirroring,
is recorded in the existing placement receipts. Generator compatibility is
now `3.9.0`; both bundled packs were resealed for that version. New worlds have
new deterministic identities. This change does not migrate older saves or
third-party packs.

## Inspect and iterate

From the repository root:

```sh
PYTHONPATH=src .venv/bin/python scripts/review-chapter-one.py \
  --seed omega-fixture-1 --seed chapter-design-a --seed chapter-design-b \
  --out .local/chapter-one-atlas
```

Open the resulting `index.html` in a browser. It shows the actual generated
tiles, section boundaries, recipe/route labels, rewards, and physical toys.
The zoom and toy-visibility controls help inspect joins and alternate routes.
`chapters.json` contains the same generated data for further analysis. The
tool generates only Chapter 1 and does not access installed packs or saves.

Play the matching seed with:

```sh
./scripts/omega run --seed chapter-design-a --skip-installer
```

Use the existing [developer warps](playtest-warps.md) for focused edit or boss
checks. Full pacing checks should begin at the ordinary chapter start.

## Evidence from the implementation pass

The six baseline seeds were `omega-fixture-1` and `chapter-design-a` through
`chapter-design-e`. Their old layouts used one sector width and had zero to
four adjacent recipe repeats. The new layouts use six to eight distinct
section widths and have no adjacent recipe repeats. All six use the six ground
route shapes. Recipe counts between the two versions are not equivalent:
the old choices mostly varied optional climbing structures, while the new
ground-route choices affect the ordinary path.

The final seed sweep covers `chapter-sweep-0` through `chapter-sweep-29` at
casual, standard, and precise difficulty: 90 layouts. All pass on the first
generation attempt, retain six ground-route shapes, contain no adjacent
ground-route repeat, retain at least eight floating blocks, and have usable
edit rewards and clear moving-platform travel bounds.

Targeted verification:

```sh
./scripts/omega test tests/test_chapter_design.py tests/test_generation.py \
  tests/test_golden_path.py tests/test_identity.py tests/test_zone_delta.py
./scripts/omega test tests/test_golden_path.py tests/test_identity.py \
  tests/test_content_packs.py tests/test_zone_delta.py tests/test_save.py \
  tests/test_web.py -k 'not prepared and not audio'
```

The final generation/gameplay selection passed 102 tests; the adjacent
pack/save/web selection passed 36 tests. The ordinary-input completion test
covers `omega-fixture-1`,
`chapter-design-a`, and `chapter-design-b`, from installer through Chapter 1
completion. Pack, save, zone-delta, identity, and web-staging checks cover the
adjacent compatibility surfaces. The full release gate was not run for this
level-design change.

Local artifacts for this pass are under
`.local/chapter-one-design-2026-09-08/`: before/after maps, a browser comparison,
native Ultra stills, the seed-sweep record, and the fixture identity receipt.
These are development evidence, not shipped game assets.

The fixture world identity is
`sha256:9d72b88dd689a849c19e9a3d85a2b1a552853f110c3c92307b1bbccb1a66529b`.
A fresh browser build was produced with `./scripts/omega web --web-out
.local/chapter-one-design-2026-09-08/atlas/play --no-installed-content`.
Its archive contains the current grammar and generator version; the in-app
browser reached the greeter and accepted Return to enter input selection.

This establishes variation and completion, not human enjoyment or the target
10–15 minute pacing. The next playtest should judge whether the upper/lower
route choices are apparent, rewards justify detours, and the quiet section
feels like a deliberate pause. Tune those observations before adding more
route shapes. Native controller feel and browser gameplay need their own
player sessions; browser gameplay qualification in this pass stops at the
installer input screen. Route inspection used the atlas and native stills.
