# Boss retry health — October 13, 2026

The existing checkpoint reset reopened the gate and repositioned the boss,
but reused its damaged `hp` and `field_damage`. Field damage also weakened the
next RPG encounter via `_carry_side_pressure()`. Attack motion/flash state
survived, and bosses without an explicit base cooldown retained their remaining
cooldown rather than starting a fresh attack cycle.

Retries now restore unfinished bosses to maximum health, clear carried field
damage, and reset motion, phasing, attack flash and cooldown. Inventory,
recruited helpers, the validated approach, and corruption restart rules remain
in force. Completed ordinary bosses are not made hostile again.

Jeremy selected restarting Goliath's **whole encounter** after a loss. The
retry resets its stage to the cyborg penguin, restores that form's health and
behavior, clears the proxy counter, and removes proxies from the failed attempt.
Normal saves of an ongoing encounter still preserve completed stages; a save
recorded on the loss screen (including a paused loss) uses the ordinary Retry
path on load, clearing the player's overloaded BS meter and applying its usual
100-point penalty.

The regression reproduces damaged retries in every boss's field/RPG path.
Coverage also exercises Goliath's later stages, inventory/helpers, re-entry
gating, saved losses and existing save/corruption/campaign behavior. `before.txt`
records 16 reproduced failures before the fix (the initial proxy assertions
were then updated for Jeremy's whole-encounter choice). See `tests.txt` for the
final test result: **97 passed** across boss checkpoints and the corruption
front. The surrounding save, corruption-effect and campaign checks also passed;
the intermediate integration log retains a subsequently repaired test assertion
that had assumed an absent `converted` key was present.

`verify_preview.py` exercises the actual disposable retry entry point: the
Bureaucrat is damaged to 15/30 HP, corruption produces a real loss, normal Retry
input restores 30/30 HP and zero field damage, then ordinary movement re-enters
the gate and opens a fresh RPG encounter. The native receipt and screenshots
record these steps. In the browser, Escape resumed the prepared loss, Z retried,
and directional input re-entered the arena and opened Round 01. Before/after
browser screenshots are retained. The normal game and two isolated previews
contain byte-verified current simulation code (`web-build.json`).

Local normal game: `http://localhost:8865/play/?review=20`.
Prepared loss: `http://localhost:8865/corruption-retry-review-20/`.
No public deployment is part of this change.
