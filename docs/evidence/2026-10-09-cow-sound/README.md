# Cow portals and sound design — 2026-10-09

Local work on `dev/wider-vertical-chapter`, based on `1e3e8db`. No release,
commit, push, or deployment is included in this pass. The earlier feedback,
startup, and seed changes remain in the same working tree.

## Result

- Cow exit portals show a cached view of the saved return map and position,
  preserving the existing doorway frame. The old floor ellipse is removed.
- Entry displays `SECRET COW LEVEL!!!` in outlined, raised Omarchy lettering
  for three seconds, with a small entrance motion and alternating colors.
  Reduced Motion keeps the title stationary and one color.
- Twenty semantic effects now cover movement, rewards, damage, breaking blocks,
  enemy windups, lasers, voice waves, cannons, portals, menus and victories.
  Empty blocks no longer play the reward cue.
- Jeremy's references are Super Mario Bros., Mega Man and Final Fantasy.
  The new recipes use original synthesized notes, rhythms and noises; no
  console recordings or samples were imported. Cow discovery includes a
  synthesized lowing flourish. Music work stays with CatchyTune.
- Priority, cooldowns and same-frame deduplication reduce competing effects.
  Only an owned, lower-priority effect can yield its channel; streamed and
  cast music are protected from this replacement logic.

## Verification

The related audio, credits, web and new presentation suite passed **72 tests**,
with the redundant audio-transcode test deselected because the actual audio
and browser package builds had already succeeded. The final focused suite
also passed after the empty-block sound adjustment. Logs are alongside this
file. Earlier new-test fixture failures were corrected before those runs.

Browser checks covered startup, Chapter 1, F10 Cow Level entry, the title and
exit scenery, and walking into the exit with Up to return to Chapter 1.
The listening page played Ultra Cow discovery and 16-bit boss victory with
no media playback error. This verifies playback, not subjective listening
quality or every browser/device combination.

All three visual tiers have native render evidence. Portal comparison images
show the original entrance on the left and the return-map exit on the right.
`measurements.json` records 60 effect files totaling 556,565 bytes, a maximum
encoded sample peak of -5.2 dBFS, and six runtime music files byte-identical
to HEAD. Cached portal lookup measured about 0.7 microseconds locally; this
is a narrow cache check, not an overall browser frame-rate claim.

## Resume / review

- Game: http://127.0.0.1:8865/play/?review=6
- Listening page: http://127.0.0.1:8865/sound-review/
- Rebuild listening page: `python3 tools/build_sound_review.py --out PATH`.
- Source cues: `audio_build.py` and `assets/source/audio/audio-manifest.toml`.
- Main integration: `sim.py`, `enemy_behavior.py`, `audio.py`, `render.py`.
- Next useful review: listen to the sound families and a busy encounter at
  normal music volume, then tune individual cue gains/timbres from feedback.
