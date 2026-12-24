# Campaign review, December 12, 2026

Generator `3.19.0`, algorithm `macro-route-v16-warden-vaults`. This development
build keeps existing sealed layouts when loading a matching 3.18 save.
A real 3.18 campaign save resumed at the chapter result screen. A legacy
single-chapter world still needs a fresh world to access all six chapters.

## Six controlled runs

Run the following from the project root for each seed, with a separate output
directory for each run. Add `--parry` for the second pass. The driver uses
ordinary controls, reads game state, picks the recommended debate response
and leaves construction without making changes. The second pass also tries
to kick incoming shots. A kick can affect nearby enemies too.

```sh
python tools/review_campaign_play.py --seed fork-in-the-road --out "${TMPDIR:-/tmp}/omega-run" --render-review
```

| Seed | Kick at shots | Chapter grades | Parries | Debate ticks | Field ticks |
| --- | --- | --- | ---: | ---: | ---: |
| fork-in-the-road | No | A S S S S | 0 | 10,249 | 21,430 |
| fork-in-the-road | Yes | S S S S S | 14 | 8,925 | 21,672 |
| omega-fixture-1 | No | S S S S S | 0 | 11,501 | 22,060 |
| omega-fixture-1 | Yes | S S S S S | 18 | 10,228 | 22,009 |
| penguin-parade | No | S S S S S | 0 | 11,899 | 21,114 |
| penguin-parade | Yes | S S S S S | 13 | 12,338 | 21,363 |

All six reached the finale, credits and route map with five saves and reloads
each and no retries. Grades and parries cover the five chapter result screens.
Ticks include all six chapters. Removing `--render-review` reproduced the same
input files byte for byte and the same scene counts and events in all six runs.

The runs with kicks spent 6.4% fewer ticks in debate overall. One seed took
longer. In 40 of 42 boss transitions the controller saw only one field volley.
The Garden Gatekeeper got a second volley twice. These are observations about
one controller. Test whether new players discover parrying, see enough of each
boss's patterns and understand the chapter grade before tuning difficulty.

## Focused checks

- All 1,181 Python game tests passed, including the installed Limitless
  example catalog. The isolated asset rebuild matched all 1,376 compared
  files under fidelity, tiles, items, UI, characters and bosses. The 33
  JavaScript editor and website tests and eight Python website tests passed.
- The reachability check found a path to the Warden and a route to the boss
  without rare events on all 24 additional Chapter 1 seeds from
  `vault-review-0` through `vault-review-23`. No generated pulse trap, spark
  emitter or conveyor started in an arrival or breather section in that sample.
- At a staged [vault approach](warden.jpg), both kicks and a [full debate](debate.jpg)
  opened the gate and allowed collection. The [Sentinel guard](sentinel.jpg)
  marks the guarded side. The [construction palette](edit.jpg) uses the
  active map's tiles. The [chapter result](grade.jpg) was captured after the tally.
- Browser checks covered startup, Chapter 1 movement and kicking, construction
  placement and undo, and the standalone credits with accelerated scrubbing.
  Verified the sizes and SHA-256 digests of all 11 browser archives.
  Full campaign runs used the native simulation. Audio quality, controller
  feel and first-time player comprehension still need human review.
