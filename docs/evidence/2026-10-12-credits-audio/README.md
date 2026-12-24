# Credits audio investigation — 2026-10-12

Branch `dev/wider-vertical-chapter`, based on `1e3e8db`, preserving earlier
uncommitted work. Local builds only; no commit, push or public deployment.

## Confirmed music unlock failure

The credit tracks were present and valid. The unchanged native audio path
passed 69 initial regressions, and a real SDL dummy-device smoke test played
direct rolls and cast-to-roll transitions in all three audio tiers. A fresh
browser F11 roll also produced an audio signal. Those checks alone did not
explain the reported silence.

The normal Enter startup consumes keyboard propagation so the installer does
not receive the same confirmation. That can prevent the SDK's one-shot audio
unlock listener from running. Python marked audio as unlocked and resumed the
short-effect context, but left the independent SDL music context suspended.
Its mixer could report a loaded, busy track and advancing position while its
actual output remained silent (`startup-before.json`).

The controlled browser comparison starts a roll after accepting Enter, without
another DOM keyboard gesture, modeling a subsequent controller-only path.
Both copies use the same simulation, assets, mixer settings and probe code;
only `effects.js` differs. Before: the music device remained suspended with
time zero and zero signal, despite a busy `credits-roll` stream. After: that
device ran and produced a nonzero signal (`unlock-comparison.json`). Public
Web Audio analyser taps measured output reaching the context destination;
physical speaker output and tab/OS mute were not recorded. No physical
gamepad was used.

The regular input-unlock bridge now resumes both contexts, including when
effects already run or the SDK initializes later. Feedback pause remains
respected. The developer `audio_debug=1` display includes music device state.
Playback cues, gains, timing, streaming and fidelity selection are unchanged.

## Separate cast regression

The rebuilt browser cast catalog counted animation frames and reverse sign
views as actors. Its cinematic grew from 112 to 268 seconds, exceeding the
233.36-second cast recording, and requested nonexistent names such as
`cache-gremlin-converted-frame-0-converted.png`. Browser testing confirmed
the missing-file crash (`browser-output.json`).

Cast generation now accepts one neutral/converted pair per actor. The final
web catalog has 18 mobs, lasts 112 seconds, and includes every required
conversion pose at all three detail levels. Animation images remain in asset
attribution. The native credit manifest was regenerated.

## Validation and reproduction

- `final-tests.txt`: 70 audio, credit generation/rendering and scrubbing
  regressions passed. New checks reject pose duplicates, validate conversion
  assets and ensure the current cast fits its music.
- `bridge-tests.txt`: browser bridge checks passed, including independent
  music unlock, late SDK initialization, missing-SDK fallback, feedback
  pause/resume, existing effect scheduling, priorities and tiers.
- `native-stream-smoke.txt`: actual native mixer playback in all audio tiers.
- Final ordinary and corruption previews rebuilt. Packaged cast conversion
  sprites and the audio bridge were checked against current source.
- Ordinary startup, F1 Play Now and the pause-menu credits entry produced
  active streamed output (`pause-menu-playback.json`). F12 then completed the
  entire corrected 112-second cast and entered the roll with output still
  active and no application errors (`full-cast-transition.json`).
- Source compilation and `git diff --check` passed.

`probe.py`, `context-probe.js` and `controller-entry-hook.py` preserve the
temporary instrumentation. It is not part of the normal game. The context
probe wraps public AudioContext construction and taps destination connections
with analysers, displaying state and signal in the page. The controller-style
hook queues credits from the first installer update after accepting startup.
Disposable copies on mounted scratch storage inject these hooks into the
generated main entry; no underlying audio implementation is replaced.

Review the ordinary game at `http://localhost:8865/play/?review=17`, or the
paused boss preview at `http://localhost:8865/corruption-boss-review-17/`.
F11 opens the roll; F12 opens the cast cinematic followed by the roll.
