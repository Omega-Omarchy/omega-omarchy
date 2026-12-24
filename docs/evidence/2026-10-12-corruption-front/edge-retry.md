# Visible retry field and leading-edge nudges — 2026-10-12

Follow-up to `boss-pressure.md`. The reported invisible field came from two
choices in the preceding implementation: retrying placed it one logical
screen behind the checkpoint, and rendering hid it during a fresh twenty-second
grace period. The state existed, but was both offscreen and temporarily hidden.

Retries now leave the field visibly four tiles behind the validated restart
point (half the available distance near the map's left edge). A five-second
warning precedes resumed movement. Saved arena restarts use the same policy.
The waiting field is visible and has normal pit exposure and pickup expiry;
only forward movement waits. New runs retain their ordinary opening delay.
Expired pickups remain gone, and Cow visits still retain the paused parent front.

Only a one-world-pixel band at the leading edge can nudge a grounded player.
The interior does not carry anyone. Leftward movement is not opposed, and the
existing supported-footprint, obstacle, pit, jump, climb and slide protections
remain in force. Engulfed players retain ordinary movement and pit damage.

`edge-retry-tests.txt`: **185 passed**, covering corruption, boss checkpoints,
scene events and rendering. New checks cover harmless idle movement at the
edge, no movement inside the field, deliberate backward movement, warning-field
damage and pickup expiry, visible retry placement and warning duration, saved
arena restoration, and matching warning/active appearance at all three detail
levels. `edge-retry-loss-tests.txt`: four final checks passed after extending
the arena regression to begin with a real overload/recovery transition.

Ordinary and isolated browser builds were regenerated. The retry preview uses
the ordinary simulation to cause corruption overload, then starts paused on
the recovery screen. Its entry point suppresses unrelated mobs; the main game
retains all mobs and normal encounter timing. Escape resumes, then Z retries.

- Ordinary game: `http://localhost:8865/play/?review=14`
- Boss pressure: `http://localhost:8865/corruption-boss-review-14/`
- Loss/retry check: `http://localhost:8865/corruption-retry-review-14/`

Reproduce the loss/retry build with `tools/build_corruption_review.py
--game-build <ordinary-build> --output <new-disposable-directory>
--warp corruption-boss --retry`. Source and evidence stay in the project;
reproducible preview output stays on mounted scratch storage. No commit, push
or public deployment was performed.

Browser verification followed the actual overload/recovery screen, pressed Z
to retry, and immediately showed the field behind the restored player while
the five-second warning was displayed (`browser-visible-retry.jpg`). No
application errors were recorded. A fresh paused loss/retry preview was left
open for human review. Interior movement and safety are covered by simulation
regressions; this was not a full manual campaign playthrough.
