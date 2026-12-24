# Omega Omarchy 0.5.0 · Christmas playtest

Local candidate reviewed December 23–24, 2026. The build includes uncommitted changes on top of `1e3e8db`. That revision alone cannot reproduce the candidate. Its published history counterpart is `52c67c9` after removal of machine-specific notes. No release has been tagged or deployed.

![Christmas welcome](christmas.png)

## A first run

Press **Left** or **Right** on the installer welcome screen, then **C** to select a hunt. **Return** starts a regular installation, including on the holiday. Each hunt has one manual save slot shared across difficulty levels. **R** opens the available saves. A new retry point does not write a save. See the [controls](../../controls.md#seasonal-routes).

The first candidate highlighted each holiday for one day. For the development branch, Halloween runs October 20–31 and Christmas runs December 20–31. Pi Day stays on March 14. The clock never changes an active campaign. Keep the highlighted seed to play its route on any day. Look for the first star on a landing and jump for the second. In the Distro Front, travel between the first and last islands to find both.

![Seasonal route in the field](hunt.png)

## What the review exercised

- [Nineteen continuous runs](review.json) from the greeter through the credits, using 1,403,825 input records and 114 reloads. The controller reads game state and sends ordinary controls. It does not warp or give itself items. Each run restored five chapter results and the post-credits passport. No retry was required in those runs. Losing and retrying have separate checks.
- All nine combinations of the three hunts and three difficulties collected 12 of 12 with deliberate parries. The Standard run through Halloween without deliberate parries finished with 11 pumpkins. Missing one does not prevent completion. Twelve additional seeds generated 120 maps without a route validation failure.
- Each of the six Appeals Court opponents beat an idle player and lost to deliberate counters. Results matched across three graphics settings. The Distro Commander scored one strike. The other five scored none. Rematch records survived reloading.
- In the normal browser build, checked startup, seasonal selection, setup, the map, saving, reloading, movement and pause. In separate accelerated browser copies, replayed Standard Christmas and Precise Pi Day. Each restored six saves, loaded seven packs and matched the native world identity, six grades and twelve finds. These checks render selected frames and omit audio. They cannot measure real-time performance, sound timing or player enjoyment.
- A virtual SDL gamepad exercised movement and menu interaction. The visual review renders 61 staged scenes at three detail levels. Its fixtures include the save picker, both states of recruitment and the ending. They are independent of the completion runs.

![Recruitment available at all three thresholds](recruit.png)
![Passport after six rematches](passport.png)

## Packages and checks

- The game suite passed 1,267 tests under Python 3.12 across separate runs. The 30 checks that exercise the art rebuild used an isolated asset directory. The source-location check ran against the repository. All 274 targeted checks repeated after the art refresh passed. The website passed eight Python tests and the JavaScript suites passed 33. The site export validated both pages, 80 links, all 18 preview images and the character kit.
- The Pillow update changed 497 generated PNGs, both built-in character manifests and the agent kit. Every changed image retained its dimensions and mode. The earlier and updated builds produced identical input records, grades, souvenirs and scene durations for all 19 native runs. The six rematches also repeated across all three graphics settings.
- The [browser archive index](web.json) records 11 archives totaling 82,929,428 bytes. The initial game archive is 29,274,639 bytes, excluding runtime downloads. Each archive passed length, checksum and ZIP checks. All 60 packaged Python files with source counterparts matched. Diagnostic inputs were absent.
- The [Linux x86-64 checksum](omega-omarchy-0.5.0-linux-x86_64.tar.gz.sha256) identifies the local test build. It passed extraction, startup, asset integrity and content pack lifecycle checks in an isolated profile. The candidate must be rebuilt from the release commit.

## Repeating the checks

Use the project Python environment with the game installed. Supply fresh output directories and keep review copies separate from the publishable web build.

```sh
python tools/review_campaign_play.py --seed super-key-sleigh --parry --out build/sleigh
python tools/review_campaign_play.py --seed irrational-desktop --difficulty precise --parry --out build/pi
python tools/review_appeals.py --save build/sleigh/campaign-save.json --detail high --out build/court
python tools/review_game_scenes.py --out build/gallery
python tools/review_web_replay.py dist/web build/sleigh build/replay
```

Serve the replay on an isolated local origin. A pass appears in its browser title. Never publish this copy.

## Initial release decision

**This report covers the local preview.** For the subsequent development branch, see the [dependency scope check](../../release-audit.md#pillow-1300--review-due-january-31-2027). The pinned audit toolchain passed all 28 package checks. The 16-package game and build inventory still reports CVE-2026-137940 against Pillow 13.0.0. The [upstream advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) names 13.1.0 as the patched version. The package index stopped at 13.0.0 during this review. The game does not call ImageMath. The Linux packager excludes the evaluator and its native operators, the verifier checks for the native module, and the browser archives contain no Pillow package. These precautions leave the dependency gate intact. Once a patched wheel is available, update the runtime pin, audit inventory and notices together and recheck asset output, character packs and replays.

The local release scan classified the dependency finding as a blocker. Its 415 other review flags covered 312 historical references, 70 tracked source references, 32 Linux licensing or dependency contacts and one web repository link. A separate scan of untracked inputs found 41 path or local URL references. Review those files before staging. The 15 absolute paths in the mob art manifest were reduced to filenames and all recorded image hashes verified. No history was rewritten.

The next human pass should use a new profile, an independent Linux machine and a desktop browser. Check whether a new player can spot the first two stars, understand the corruption line, recover from a boss loss, and recruit the Bureaucrat without instructions. Check sound onset and smoothness with a physical controller, then save before leaving and resume the same route. Press **F** at the first confusing point. Review the report before sharing it.

Before publication, review the pending source and history findings, resolve the dependency gate, run clean CI on the chosen commit, verify the issue template on the default branch, and rebuild and verify the exact release artifacts. Retain the previous deployment for rollback.
