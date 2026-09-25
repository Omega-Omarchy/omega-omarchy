# Distinct field encounters — September 25, 2026

Development branch: `dev/wider-vertical-chapter`. This is a local gameplay
checkpoint, not a production deployment. See [mob behaviors](../mob-behaviors.md)
for the actor-by-actor changes and how to build the browser encounter lab.

## Verification

- The broad runtime suite passed **862 tests, with one skip** in 628 seconds:
  `pytest --ignore=tests/test_assets.py -o addopts='' -q`. The unchanged asset
  regeneration suite was excluded; existing source/runtime PNGs were not edited.
- After the final facing, landing and RPG beam-display adjustments, **164**
  behavior, animation and rendering-performance tests passed. A separate **41**
  behavior/golden-path selection passed, including all three ordinary-input
  installer-to-Chapter-1-completion runs with the revised Gremlin reach.
- The 38 new behavior checks exercise both facing directions, harmless windup,
  committed aim, emitter registration, four-pose laser preparation, one-hit
  dual-beam volleys, terrain clipping, ballistic trajectories, fast-shot
  substeps, offscreen cancellation, conversion, animal frolicking, airborne
  knockback recovery, bounded projectile counts and deterministic simulation.
- Existing expectation tests were updated for intentional changes: Crier shots
  now have a windup, the Bureaucrat emits one stamp, and directed movers no longer
  get snapped to integer positions by the old patrol loop. Legacy patrol/firing
  facing coverage continues with Cow and Detractabot respectively.
- Warning/projectile render calls preserve actor/shot state. Stamp surfaces are
  cached per detail scale. Effects use small drawing primitives rather than
  full-screen temporary alpha surfaces or regenerated sprite assets.

## Local browser review

The rebuilt workshop draft player contains the new runtime. Its separate
`/encounters/` lab uses the real game simulation, collision rules, renderer and
keyboard mapping in a disposable arena. It includes all eleven mobs and the
Bureaucrat, detail/facing controls, optional cover, restart and pause. Browser
checks covered selection, an actual jump, Ultra lasers and stamp attacks, and
left-facing 16-bit cannonballs. Native renderer captures also reviewed attack
origins and the new projectile shapes.

Observed Chromium/WebAssembly lab timings on this host:

| Encounter | Detail | Render median / p95 | Simulation median / p95 |
| --- | --- | --- | --- |
| Void Orbiter, no cover | Ultra | 7.2 / 10.2 ms | 0.4 / 1.1 ms |
| Bureaucrat | Ultra | 7.4 / 8.8 ms | 0.4 / 0.6 ms |

These are observations from the interactive lab, not paired optimization results
or campaign FPS guarantees. The report excludes the first 24 frames, audio and
display presentation; its sampling window is bounded. No game runtime errors
were observed; the pygbag loader emitted its usual startup/device-pixel-ratio
warnings. Full-chapter human difficulty and pacing review remains the next step.

No map geometry, generation profiles or content seals changed. Recorded draft
inputs remain specific to their original runtime build: changed enemy behavior
can intentionally change the final replay digest.
