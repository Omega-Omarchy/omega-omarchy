# Chapter 1 underpass qualification — September 25, 2026

Development branch: `dev/wider-vertical-chapter`; generator `3.16.0`.
This is a local gameplay iteration, not a production deployment.

The second encounter now offers a low slide/cache lane and a guarded roof.
It replaces a repeated courtyard, uses one existing animated cache gremlin,
and introduces no new per-frame rendering or collision machinery. The roof
supports the guard's entire patrol. Random blocks and relief cannot obstruct
the tunnel or either approach.

## Simulation checks

- Four seeds at casual, standard and precise difficulty: complete generation
  on attempt zero, reachable rewards, calm opening/breather, safe seams and
  preserved workshop/hoist routes.
- Both directions through every generated underpass: walking stops at the
  entrance, sliding clears the tunnel, releasing controls inside remains safe,
  and the player regains the standing hitbox after exiting.
- A single normal jump reaches the roof from either side; no double jump or
  editing is needed.
- Real `GameSim` input collects the lower cache without triggering the guard.
  The upper route starts combat with that guard and leaves the cache below.
- Native replay of the slide route reproduces its final simulation digest.
- All three ordinary-input installer-to-Chapter-1-completion tests pass.
- Small/large content profiles, optional routes disabled, generator identity,
  both content packs, and editor validation remain covered.

The combined chapter-design, rehearsal, golden-path, spire, generation and
identity run passed 244 tests. The final rehearsal suite, including the newly
added roof encounter check, passed 10 tests. All 26 content-pack/editor tests
and six JavaScript editor-state tests also passed. Test sets overlap.
JavaScript syntax and `git diff --check` are clean.

## Local visual and browser checks

The rebuilt workshop is at `http://127.0.0.1:8862/editor.html`; select
**Underpass → Play draft**. Route-specific starts are disabled on maps that
lack them. The 408×82 `omega-fixture-1` map reports 1,226 reachable cells and
zero static traversal issues.

Local captures in `.local/underpass-review/` cover approach, slide, exit and
roof combat at all three detail tiers. The low pose fits beneath the roof and
the cache is visible from the approach. The browser loaded both routes through
the ordinary editor replay upload. The 150-frame slide replay completed with
**state verified**, matching the native recording.

Cross-runtime replay remains outside the documented guarantee. The review
harness must use the editor's JSON number representation before computing its
fixture digest (JavaScript serializes `0.0` as `0`). The 61-frame roof recording
reached the correct cache-gremlin combat scene in the browser but did not match
the native final-state digest. This does not establish cross-runtime replay
equivalence; keep recordings with their originating runtime/build. Replaying
the roof recording again against its browser-produced final digest completed
with **state verified**, confirming repeatability within that runtime.

These checks establish traversal, encounter behavior and repeatability. A fresh
player still needs to judge whether the choice is readable and helps Chapter
1's pacing.
