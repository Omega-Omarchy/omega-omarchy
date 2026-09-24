# Chapter 1 workshop and mob animation verification

Development branch: `dev/wider-vertical-chapter`. Generator: `3.15.0`.
The preceding hoist and boss-performance work was checkpointed as `0a5b6b4`.

## Automated checks

- The initial full Python run completed with 729 passes, one skip and thirteen
  failures. Twelve were the new workshop jump cases: the canopy interrupted
  an ordinary jump. Raising it one tile fixed those physical crossings. The
  remaining failure was an old assertion requiring every edit pickup to be on
  an upper route; it now exempts only the workshop's deliberately low pickup.
- The final affected selection passed **192 tests**: Chapter 1 design,
  generation, replay sessions, mob animation, edit challenges, skyways,
  identity and web packaging. This reran every failure from the full run after
  the fixes, as well as the real pickup/build/seal/portal regression.
- The ordinary-input installer-to-Chapter-1-completion checks and browser
  editor/server tests passed **13 tests**. Completion covers `omega-fixture-1`,
  `chapter-design-a` and `chapter-design-b`.
- Both normal-game and draft-player staging tests passed after adding the
  explicit entry-point separation checks: **2 passes**.
- All **6 JavaScript editor state tests** passed. Python compilation,
  JavaScript/shell syntax and `git diff --check` passed.
- The earlier adjacent content-pack/gameplay selection passed **76 tests**.
- All eleven animation source hashes match their prompt manifest. A fresh
  temporary compilation reproduced all **264 PNGs byte-for-byte**.

The final affected selection was:

```sh
.venv/bin/python -m pytest tests/test_chapter_design.py tests/test_generation.py \
  tests/test_rehearsal.py tests/test_mob_animation.py tests/test_edit_challenge.py \
  tests/test_skyway.py tests/test_identity.py tests/test_web.py
.venv/bin/python -m pytest tests/test_golden_path.py tests/test_level_editor.py
.venv/bin/python -m pytest tests/test_web.py -k stage
node --test tests/level_editor_state.test.cjs
```

Logs are local development artifacts in `.local/next-phase-*-tests.log`.
Counts above overlap; they are not a sum of unique tests or a claim that the
entire suite was rerun after every correction.

## Browser verification

Built the real WebAssembly draft player and served the editor at port 8862.
Using only the visible controls:

1. Made two reversible tile changes and started at the workshop.
2. Moved into the pickup and reached the over-the-shoulder edit event.
3. Paused after roughly seven seconds of recorded simulation and chose
   **Replay run**. The replay finished with **state verified**.
4. Returned to the editor: both changed tiles and the exact undo history were
   retained. Undo restored the original map.
5. Checked traversal: **1245 reachable cells, zero issues** on the 408×82
   `omega-fixture-1` map.
6. Reviewed the mob gallery at Ultra and the converted frames at High/16-bit.
   The editor/player and gallery emitted no browser console errors.

An earlier browser attempt found pygbag's default navigation confirmation was
blocking restarts. Draft builds now use `--can_close 1`; normal builds retain
the existing setting. The successful replay above used the corrected build.

## Limits and next qualification

The browser interaction was a short mechanical smoke test, not a full manual
chapter playthrough or an FPS benchmark. The real simulation tests cover the
bridge construction and resulting two-way portal; the static route checker
does not certify timing or enemy encounters. Replays require the same game
build/runtime and report divergence rather than declaring success.

Player sessions should now evaluate the hoist introduction, the value and
clarity of the workshop decision, chapter length, and the new animation rhythm
in actual combat. The development build has not been deployed to production.
