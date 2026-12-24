# Feedback, startup, and seed selection review — 2026-10-09

Local work on `dev/wider-vertical-chapter`, based on `1e3e8db`. Screenshots
display that base revision and version 0.1.2; they include uncommitted changes.
Nothing in this review publishes, tags, or certifies the proposed 0.1.3 release.

## Changes and verification

- F opens player-reviewed feedback, freezing the scene and audio. Context
  includes the build, scene, seed, map/tile, and relevant edit/combat/credits
  position. Native opens a local browser form; browser uses an overlay. Names,
  full saves and local paths are excluded. Screenshots are separate opt-in
  attachments. No issue was submitted during verification.
- Browser checks covered installation, gameplay location capture, pause-menu
  feedback, Escape dismissal and a GitHub login page retaining the issue draft
  query. The credits stayed at 8.88 seconds across an 18-second report pause:
  see [browser-check.json](browser-check.json).
- The download UI prepared a report, but automation's download event timed out.
  The actual report Blob, screenshot link and encoded issue body were verified
  with the Node unit harness; a downloaded browser file was not verified.
- Native and browser startup show the accepted wordmark, then wait for Enter
  or gamepad confirm; browser also accepts a click. The opening input does not
  advance the installer. Browser F at startup captured `screen=startup`, tick 0;
  closing the form returned to the ready screen. Headless/QA entry points bypass
  the wait. Native control flow was tested with dummy SDL and injected input;
  independent native hardware/gamepad review remains outstanding.
- Seed selection now has `fork-in-the-road`, `penguin-parade`, and Generate new
  seed. Generation selects a visible review row and waits for confirmation.
  Preset browsing retains the last generated/supplied seed. Explicit CLI seeds
  and fixture defaults for qualification are preserved. Generated seeds reach
  the confirmation table, sealed world, and feedback context.
- Browser generated `omega-f49192b8948f`, then `omega-ad54116e5177`; the second
  appeared on confirmation and finished installation successfully. Tests verify
  replay identity and both new presets' Chapter 1 boss reachability.

## Automated results

- Initial related regression set: 132 passed, one deselected (audio transcoding).
  Covers feedback, remapping, installer, credits, render layout, rehearsal, audio,
  saves and web packaging. Final pause-layout correction: 25 passed.
- Startup integration and launcher set: 28 passed, one deselected.
- Seed/installer/startup/feedback/web/golden-path set: 51 passed, one deselected.
- Final seed and feedback checks, including both preset routes: 30 passed.
- Browser package rebuilt successfully after the final runtime change.
- Runtime and tooling dependency audits: no known vulnerabilities, isolated
  environment `pip check` passed. Reports: [runtime](runtime-audit.json) and
  [tooling](tooling-audit.json). Tooling urllib3 was updated to 2.8.0 to address
  the failing dependency audit. Hosted CI was not rerun in this local review.
- CI test timeout increased from 25 to 45 minutes: the expanded baseline suite
  already took about 25 minutes, before setup and packaging. The prior full
  campaign qualification remains documented in `../2026-10-06-whole-game/`;
  it was not repeated for this UI pass.

## Before release

Commit the reviewed candidate and run its hosted CI, do a browser Chapter 1
and boss playthrough, and publish the feedback issue template to the default
branch alongside the browser game. Retain the previous deployment for rollback.
Public browser scope remains Chapter 1 and the Cow Level. Later campaign pacing
and independent native/controller qualification remain separate queued work.

## Visual checks

![Browser seed review](browser-seed-generated.jpg)
![Browser startup](browser-startup.jpg)
![Native startup](native-startup.png)
