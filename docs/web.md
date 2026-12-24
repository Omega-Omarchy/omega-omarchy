# Browser build

The browser build includes the full six-chapter development campaign, the
Cow Level, and the Goliath finale. It uses the same simulation, renderer,
input mapping, installer, and collision rules as native play. External content
packs can be installed in the native game.

## Build and run locally

Prerequisites are Python 3.11+, the pinned development requirements, and
`ffmpeg` on `PATH`. From a clean checkout:

```bash
./scripts/omega doctor
./scripts/omega web
./scripts/omega web-serve
```

Then open <http://127.0.0.1:8000/>. Set `OMEGA_WEB_PORT` to choose another
loopback port. Opening `index.html` through `file://` does not work.

`./scripts/omega web` stages source into `build/web-stage/`, validates runtime
audio as browser-safe Ogg, and writes the deployable output to `dist/web/`.
Pass `--web-out PATH` for a disposable build. The archive contains the runtime
art for the built-in campaign and contains no source masters.

## What is packaged

- the authoritative Python simulation and renderer;
- all three visual-fidelity tiers for every chapter and the Cow Level;
- installer, prologue, map, UI, character, enemy, boss, item, tile, and effect
  assets needed by those paths;
- all three independently selectable Ogg sound tiers and the runtime cue manifest;
- localStorage-backed saves and reroll archives;
- the selected Omega Omarchy application icon.

The production launcher downloads a content-hashed startup ZIP of about
27.5 MiB. It contains the installer, shared assets, and Chapter 1. Selecting
a later chapter loads that chapter’s art in all three tiers. The Cow Level
loads on entry. Credits audio loads when the sequence opens. The browser
continues to use the lightweight Super Key Love stream for the roll.

The loader waits for required assets before advancing the scene and can retry
an interrupted download without resetting play. The game reuses previously
mounted packs within a session. `asset-index.json` lists the exact archives and
hashes included in a build. The workshop player still uses one local archive
so a draft can start in any supported chapter.

## Runtime and current boundaries

The launcher is built with pinned Pygbag 0.9.3 and downloads that version’s
CPython/Pygame WebAssembly runtime from `pygame-web.github.io` on first load.
Consequently the artifact is not offline-capable and deployment needs network
access plus a normal HTTP(S) origin. BrowserFS 1.4.3 is vendored and loaded
before the runtime because Pygbag 0.9.3’s generated BrowserFS CDN URL currently
returns 404. The launcher also installs Pygame explicitly and executes the
packaged entry point directly, bypassing an upstream dependency-scanner stall
with larger local import graphs. These workarounds are covered by tests and
should be removed when an upstream release is qualified.

Desktop Chromium has been smoke-tested through installer input and the Goliath
arena. Firefox, Safari, mobile layout/touch, controllers, long-session memory,
audio autoplay, resume/suspend, and production-host caching remain unqualified.
Loading a Chapter 1 save expands it when the saved generator, built-in content,
and first chapter match. Existing progress carries over to the route map. A
save from an older generator may need a new world to access later chapters.

## Focused verification

```bash
./scripts/omega test-scope web
./scripts/omega web --web-out build/web-smoke
OMEGA_WEB_PORT=8010 ./scripts/omega web-serve
```

Manual smoke checklist:

1. first screen appears without a click-to-unlock loop or console exception;
2. Enter advances once to installer input selection;
3. keyboard navigation and typed character name work;
4. Play Now reaches the prologue and ordinary advance/skip behavior works;
5. Chapter 1 starts, moves, jumps, pauses, and resumes;
6. a save survives a same-origin reload;
7. Chapter 1 completion opens the route map, and the next chapter loads.
8. the first accepted key gesture unlocks music, Pause → Sound changes tiers,
   and mute/captions continue working after a same-origin reload.

When reporting a web defect, include browser/version, OS, commit, whether the
runtime was cached, launch URL/origin, exact input sequence, console errors,
and a screenshot. Do not attach browser profiles or storage databases.

## Troubleshooting

- `No module named pygbag`: rerun the pinned CI requirement install or remove
  an incomplete `.venv` and let `./scripts/omega` bootstrap it.
- `web packaging requires ffmpeg`: install the distro’s `ffmpeg` package.
- Blank screen before the installer: hard-refresh once, confirm the CDN is
  reachable, and inspect the console for `[omega-web]` milestones.
- Stale code after rebuilding: close the old tab or use a cache-busting query
  parameter; Pygbag retains WebAssembly resources between loads.
- A campaign download failed: use **Retry download**. On a deployed site,
  confirm the indexed ZIP is present in the shared pack directory.
- Saves missing: keep the same scheme/host/port. Browser persistence is scoped
  to the page origin and is separate from native save files.
