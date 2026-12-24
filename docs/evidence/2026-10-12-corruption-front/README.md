# Advancing corruption prototype — 2026-10-12

This records the initial prototype. Its boss-room cutoff and checkpoint freeze
were subsequently removed; see [boss-pressure.md](boss-pressure.md) for the
current behavior and follow-up validation.

Source: `dev/wider-vertical-chapter`, based on `1e3e8db`, with prior uncommitted
polish preserved. No public deployment, product version bump, commit or push.

Chapter 1's main map now has a deterministic advancing corruption front. It
starts one screen behind spawn, waits 20 seconds of active traversal, and moves
at one-quarter of walking speed. It stops one screen before the boss gate.
Grounded nudges check swept clearance and the full supported footprint; they
stop at obstacles, unsafe edges and pits, and do not automate jumping,
climbing, sliding or riding a moving platform. The wall advances independently
when a nudge is unsafe. Its exposure uses the existing pit counter, penalties,
fall-speed cap, sound, flash and helper corruption. Simultaneous wall/pit contact
is charged once.

Loose penguins, items and edit logos flash increasingly quickly for **five
seconds** after becoming fully engulfed, and remain collectible until expiry.
Expiry awards nothing. Blocks, portals and traversal hardware remain intact.
Reduced Motion disables blinking and code scrolling. Menus, editing,
encounters, transfers, Cow visits and checkpoint boss fights freeze advancement
and pickup timers. Cow returns retain the parent front. Spawn retries reset
the front safely but retain expired pickups; save restoration follows the
existing spawn/arena restart policy and preserves corrupted pickup state.

The renderer samples a single world-aligned field instead of independent
random tile crops. Reflected texture borders match; Ultra binary is baked into
the cached texture. The wall's translucent foreground wash copies that cache
rather than rebuilding it. Collision maps and sealed world identity are unchanged.

## Validation

- `tests.txt`: 191 broader physics, scene, checkpoint, campaign continuity,
  rehearsal and renderer checks passed. This run included the initial 34
  corruption regressions.
- `front-tests.txt`: the final 48 corruption checks passed. Added checks cover
  real simulation at a pit edge, safe idle carrying, Cow recovery, and opaque
  and translucent field continuity at four scales and three camera positions.
- The final ordinary WebAssembly bundle built successfully. The separate quick
  preview changes only its entry point: it bypasses setup, warps to the first
  pit with the front approaching, and starts paused. Escape resumes.
- Browser inspection verified the wall and continuous pit field, engulfment
  effects, a player remaining at a safe edge, and pause/resume. It was not a
  full manual campaign playthrough; jumping/escape and checkpoint guarantees
  are covered by simulation regressions. No application errors were recorded.
- `browser-wall.jpg` is the actual browser view. The three tier PNGs are native
  renderer samples.
- `git diff --check` and compilation of changed Python sources passed.

## Rendering measurements

`native-render.json` and `browser-render.json` record renderer-only timings
for a fixed pit scene with the wall absent, half a screen wide, or filling the
screen. World generation, simulation, audio, presentation, and initial cache
preparation are excluded. These are local samples, not a guarantee for other
hardware or total game frame times.

Ultra browser median/p95: **8.3/9.4 ms** with the wall offscreen,
**9.5/10.6 ms** at half-screen, **10.2/11.4 ms** at full-screen.
The corresponding native full-screen sample was **5.84/7.86 ms**.
The browser measurements preceded the final cache-copy refinement; warmed
texture pixels and rendering operations are unchanged, verified by the final
continuity tests. `benchmark.py` and `benchmark-main.py` preserve the timing
harness; it runs from a disposable copy of the ordinary pygbag archive, with
its output displayed in the page. The temporary benchmark tab was closed.

## Review

- Ordinary game: `http://localhost:8865/play/?review=8`
- Paused quick preview: `http://localhost:8865/corruption-review-8/`
- Native: `./scripts/omega run --skip-installer --warp corruption`

Preview output is reproducible scratch storage. Source, tests and evidence stay
in the project. The existing LAN server and firewall rule are reused. Human
pacing review remains the next decision before expanding this to more levels.
