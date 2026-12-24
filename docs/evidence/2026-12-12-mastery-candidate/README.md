# Omega Omarchy mastery candidate, December 12, 2026

Local development candidate for the proposed 0.1.3 release. The product
still displays 0.1.2 and the base revision. Generator 3.20.0 seals optional
job locations and encounters. The [review record](review.json) includes
world identities, grades, medals, staged climb results and archive hashes.
The [controls guide](../../controls.md#optional-chapter-jobs) covers the rules.

## Six full campaigns

The native driver starts at the installer, plays through six chapters with
normal inputs, saves and reloads the five chapter results, then reaches the
cast, credits and return map. It reads game state, follows the recommended
debate responses and skips construction. The second strategy kicks incoming
shots and uses earned debate openings. Neither strategy warps through levels.

| Seed | Strategy | Releases before each boss debate | Grades 1–5 | Finale grade | Retries |
| --- | --- | --- | --- | --- | --- |
| fork-in-the-road | Standard | 3 3 3 3 3 3 3 | A A A S A | A | 0 |
| omega-fixture-1 | Standard | 3 3 3 2 3 3 3 | A A A S A | A | 0 |
| penguin-parade | Standard | 3 3 3 2 3 3 3 | A A A S A | A | 0 |
| fork-in-the-road | Parry | 1 2 3 1 1 1 3 | S S S S S | S | 0 |
| omega-fixture-1 | Parry | 1 2 2 1 2 1 1 | A S S S S | S | 0 |
| penguin-parade | Parry | 1 1 1 1 1 3 1 | A S S S S | S | 0 |

The last two fights are the remote penguin and Goliath. The finale grade
comes from the transition into the ending. The results screen follows the
other five chapters. All 30 reloads preserved tracked progress.

The standard strategy saw 61 releases across 21 openings, including two
shortened by Glass Act. The counter strategy saw 31. In the
[previous review](../2026-12-12-overhaul-review/README.md) 40 of 42
openings ended after one release. This driver now knows how to take the
new shortcut and how to hop a one-tile step on the way to a network portal.
The comparison describes these runs, with different layouts and inputs.

The two strategies earned S on 3 and 13 of their 15 respective results.
All three standard runs earned S in the Walled Garden. No retries with an
intent-aware driver leaves first-time difficulty open. Watch players discover
parries, read the stamp cues and decide whether to leave the main route
before adjusting rewards or difficulty.

## Optional routes and presentation

A route search alone missed stacked ladder crossings where Up stopped a
tile below a marker. Placement now picks a landing with usable headroom.
The staged check begins at each ladder base with live enemies. It passed all
100 climbs across 20 seeds, including one interrupted by a Detractabot debate.
These tests isolate the approach to each marker. The campaign runs above
check end-to-end progression separately.

- [Boss opening](boss.jpg) and [pause objectives](pause.jpg)
- [Dependency Tree](package.jpg) and [Peer to Peer](switch.jpg)
- [Glass Act result](grade.jpg) and [Race Condition finish](finish.jpg)
- [Final chapter defenders](guards.jpg)

The gameplay images show staged native checks on the fixture world. The
chapter result comes from its continuous standard campaign.

## Release checks

- 1,205 Python game tests passed on Python 3.12, including 23 new mastery
  tests. Tests ran in groups with the asset rebuild isolated. All 1,376
  compared fidelity, tile, item, UI, character and boss files matched.
- 33 JavaScript tests and eight website Python tests passed. Both content
  packs, fixture identity, campaign dump, two-tick headless launch, credits
  freshness and Python dependency checks passed.
- The browser package passed size, SHA-256 and ZIP integrity checks on
  all 11 archives. Bootstrap is 29,237,027 bytes. All packs including
  bootstrap total 82,891,978 bytes. All 56 packaged Python modules with repository counterparts were
  compared with their packaged sources.
- A fresh browser session completed the normal installer with David,
  fork-in-the-road, standard difficulty, Ultra audio and graphics, clean
  display and local-only play. Tested the prologue skip, route map,
  Chapter 1 movement, kick and pause. F6 staged the arena approach. The
  player recruited a Justice Signaler and the Bureaucrat, earned B with
  Resolve at 2,970 rank points and unlocked Package Wilderness. F4 loaded
  the final chapter and its job. No console errors appeared in these checks.
  The web runtime logged warnings at display scale 1.03125. Hidden-tab
  timing under concurrent tests is unsuitable for a frame-rate comparison.
- SDL 2.32.10 virtual controller passed stick dead zone, four D-pad edges,
  seven button actions, remapped jump, movement, pause, navigation and
  resume. Physical controller feel, audio quality, browser endurance across
  all six chapters and first-time player comprehension remain unverified.

## Reproducing gameplay checks

Use the project's Python environment from the repository root. Repeat the
first two commands with each seed in the table and separate output paths.

```sh
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
python tools/review_campaign_play.py --seed omega-fixture-1 --render-review --out build/review-standard
python tools/review_campaign_play.py --seed omega-fixture-1 --render-review --parry --out build/review-parry
python tools/review_chapter_jobs.py fork-in-the-road penguin-parade omega-fixture-1 circuit-{3..19}
python tools/review_virtual_controller.py
```

The climb command uses Bash brace expansion. The controller probe uses the
Linux pygame-ce wheel with bundled SDL2. The repository release gate is
`./scripts/omega release-check`. Run it from a clean release checkout
before tagging since it rebuilds assets in place.
