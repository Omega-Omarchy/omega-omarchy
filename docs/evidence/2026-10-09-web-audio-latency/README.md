# Browser effect latency — 2026-10-09

Jeremy reported delayed action sounds in the LAN web build. The simulation
already dispatches effects before drawing the same frame. Browser observation
found a 512-sample SDL ScriptProcessor at 48 kHz. A first jump took 134 ms to
reach its non-silent mixer callback, with estimated scheduled playback at
144.67 ms after the key event. The next recorded jump measured 40.67 ms to
scheduled playback. These are browser timing observations, not microphone
measurements; output-device delay is additional and varied during testing.

## Change

The web build exposes the short effect bank alongside its APK (about 557 kB
for all three tiers). `effects.js` asynchronously decodes the selected tier
with four concurrent requests while the WASM game loads. `AudioManager`
starts ready effects directly through Web Audio, preserving gain, mute,
cooldowns, priority and voice limits. Cold/failed cues fall back to SDL at
the original request time; completion of a decode never replays a stale cue.
Feedback suspends/resumes both playback paths. Native effects and streamed
music retain their existing paths; all six music files match HEAD.

## Evidence

- `baseline.json`: two observed SDL jump timings.
- `after-ultra.json`: direct jump requests at 4.5 and 8.2 ms after Z.
- `after-sixteen-bit.json`: direct double jump at 2.7 ms; all 60 buffers ready
  after visiting all three quality settings. Startup preloads only 20.
- `feedback-paused.json`: effects context suspended while the report is open.
- Tests: **46 audio/web/feedback tests passed**, one redundant transcode test
  deselected; **46 credits tests passed**. The actual web build succeeded.
- Browser: first/repeat jumps, quality switching, feedback pause/resume and
  credit-roll entry; no browser error logs during these checks.

The before/after endpoints differ: the baseline measures the mixer callback
and its scheduled playback; the replacement measures the immediate buffer
start request. Its additional browser scheduling delay is zero; browser base
and device output latency still apply. No percentage reduction in physical
audible latency is asserted. Speaker/headphone listening on Jeremy's device
is the next confirmation.

## Review / resume

Game: http://localhost:8865/play/?review=7

Add `&audio_debug=1` for a small local timing panel; full samples are available
in that panel's `data-snapshot` attribute. The request timer observes the
default Z jump key. Source files: `assets/ui/effects.js`, `audio.py`,
`web_build.py`, and the feedback pause hook. Automated behavior checks are
in `tests/effects_checks.cjs`, `test_sound_design.py` and `test_web.py`.

The SDL browser implementation uses a main-thread ScriptProcessor callback:
[upstream source](https://github.com/libsdl-org/SDL/blob/release-2.32.10/src/audio/emscripten/SDL_emscriptenaudio.c).
The observed runtime is the pinned pygbag 0.9.3 build, not a claim that its
entire implementation matches that newer upstream revision.

This work is local and uncommitted on `dev/wider-vertical-chapter`; no public
deployment or version change is included. Earlier uncommitted work remains.
