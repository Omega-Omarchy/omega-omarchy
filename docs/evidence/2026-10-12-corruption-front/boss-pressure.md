# Corruption through the boss arena — 2026-10-12

The retry placement and nudge behavior below were subsequently refined in
[edge-retry.md](edge-retry.md); this file preserves the preceding validation.

Follow-up to the initial prototype, on `dev/wider-vertical-chapter` at `1e3e8db`
with existing uncommitted work preserved. No commit, push or public deployment.

The wall now advances to the main map's right edge. Crossing or sealing the
boss gate does not stop it. It continues during real-time field combat and
real-time encounters; engulfment uses the same pit exposure, BS meter and
recovery path. Arriving early leaves more room and time for the boss encounter.
Menus, editing, turn-based encounters and Cow visits still pause it. The
five-second pickup warning, safe nudge rules and continuous texture are intact.

Every retry and saved checkpoint restart places a fresh wall one logical screen
behind the validated spawn or arena approach, with the usual twenty-second
grace period. This avoids respawning into a swallowed room. Lost pickups and
their irreversible warning state are retained.

`boss-pressure-tests-final.txt`: **109 passed**, covering corruption, boss
checkpoints, scene events, campaign continuity and physics. New regressions
verify the sealed gate and entire arena can be overtaken, real-time boss play
advances the clock, encounter actions preserve exposure damage, overload
enters recovery, turn-based play pauses, and arena retries/save restoration
remain safe without restoring expired pickups. The initial test run in
`boss-pressure-tests.txt` records two test setup corrections and a fixed combat
state synchronization regression; it is superseded by the passing final run.
`boss-preview-tests.txt`: two additional checks passed after placing the quick
review start inside the arena, avoiding an approach guard that otherwise
intercepted the shortcut with a Cache Gremlin encounter.

The ordinary browser bundle rebuilt successfully (`boss-build.txt`). Packaged simulation,
corruption and renderer sources match the workspace byte-for-byte. The
disposable preview changes only its entry point, skips setup, warps to
`corruption-boss`, and starts paused. Changed Python sources compile and
`git diff --check` passes. This was a focused change; no new performance claim
or full manual campaign qualification is implied.

Local/LAN review:

- Ordinary game: `http://localhost:8865/play/?review=13`
- Boss room: `http://localhost:8865/corruption-boss-review-13/`
- Native: `./scripts/omega run --skip-installer --warp corruption-boss`

The quick preview starts just inside the arena with the front four tiles
behind the character, already advancing. It uses `omega-fixture-1`, the seed
used in the arena regressions. Escape resumes. The ordinary game retains the normal
installation and opening grace period. Builds use reproducible scratch
storage; source, tests and evidence remain in the project.

Browser inspection of the ordinary seed showed the red front extending to the
right of the arena gate, followed by a Justice Signaler encounter pausing its
clock (`browser-arena-turn.jpg`). This is expected: reaching the boss room
does not remove nearby mobs or change turn-based timing. The dedicated fixture
preview suppresses other mobs and grants the boss a twenty-second field-combat
opening, keeping their RPG encounters from interrupting this isolated pressure
test. These accommodations belong only to the disposable browser entry point;
the ordinary game and native warp retain all mobs and normal encounter timing.

The final isolated browser review showed the front progressing beyond the
sealed gate and filling the entire room while the Bureaucrat moved and dropped
rubber stamps. The player was carried to the safe right edge, then accumulated
normal pit exposure (`browser-boss-wall.jpg`). Pause/resume worked and no
application errors were recorded. A fresh paused preview was left open for
human review; this was not a full boss victory or campaign playthrough.
