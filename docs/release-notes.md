# Release notes

## 0.5.1 · The soundtrack update · December 24, 2026

The Christmas playtest now has music from the installer to the final boss.
Listen for the same tune in different disguises across nineteen original
pieces, including a banjo chase in the Cow Level and three seasonal map themes.
Suvikyi's *Boot Up Your New Digital World* plays when you win a boss fight.

- Story cues follow your pace. Editing and debates lower the music so the
  game can still warn you about incoming trouble.
- The browser fetches music as you play and skips new downloads while muted.
  Linux includes the recordings for offline play.
- The world generator stays at **3.20.0**. Continue your 0.5.0 save with **R**.

## 0.5.0 · Christmas playtest · December 24, 2026

This playtest brings the six-chapter campaign to desktop browsers and Linux.
Press **F** to report a confusing turn, broken route or good idea from the
spot where it happened. You choose what to share.

- Find twelve presents on **Super Key Sleigh**. Pi Day and Halloween have
  their own routes. The seasonal welcome runs March 14, October 20–31
  and December 20–31 in local time. Use Left and Right on the welcome screen, then C to play
  any hunt throughout the year. Each has its own local save.
- Choose **Super Key Sleigh** to play as **Gingerbread Man**. The installer
  now accepts cookies.
- Press R at the welcome screen to resume. The route strip shows where you
  are, the corruption front, checkpoints and seasonal finds. Long maps now
  give you additional retry points. Save manually before you quit.
- Debate shows all three recruitment targets. Your own BS meter stays by
  your name, separate from your opponent’s.
- Skipping the installer wait keeps the game updating during preparation.
  The browser downloads later chapters as you reach them.
- Wider and taller Chapter 1 routes introduce hoists, underpasses, optional
  upper paths, and construction challenges with ladder or stepping-platform
  solutions. Start a fresh world to see the new layouts.
- Play through all six chapters and the Goliath finale in the browser. A
  compatible Chapter 1 browser save opens the full campaign on load.
- The startup download contains Chapter 1 and shared assets. Later chapters,
  the Cow Level, and credits music download when reached.
- Mobs have authored animation, readable signs in either facing direction,
  and distinct attacks: Gremlin leaps, Wasp dives, Glitch charges, directed
  waves, cannonballs and lasers. The Bureaucrat leads your run and drops staggered stamps.
- Every boss form has a three-pattern opening. Parry a shot, sidestep the
  Bureaucrat's first stamp or deal five damage to start debate early. The
  immediate option remains available with Precision Assist.
- Take on an optional job in each chapter. Grab packages, rewire an island,
  illuminate glass bridges or race a clock. A completed job shortens the boss
  opening and grants extra focus. Pause for progress and medal requirements.
- Paired defenders combine shield links, aerial threats and conveyor pressure.
  Earn two different medals and 5,500 rank points for S, or three at that
  score for S+. The [campaign passport](controls.md#campaign-passport-and-appeals-court)
  keeps your best grades and 24 collectible medals. Save after the finale
  and revisit cleared chapters for fresh boss fights.
- Your victory has been appealed. Face any converted boss in **Appeals
  Court**, win three exchanges and try for a clean sweep. Practice carries
  no campaign penalty. Precision Assist extends the counterkick window.
- A kick that reflects several shots now counts as one parry toward medals
  and jobs. Every reflected shot still pays. Battle results have dedicated
  space below the intent display, clear of the Bureaucrat's raised stamp.
- Character import tools appear during setup and get out of the way for play.
- Kick incoming shots back at the opposition. The Firewall Sentinel guards
  its front and the Linker Drone protects a nearby ally. At a locked vault,
  choose field attacks or debate to win over the Checksum Warden.
- Conveyors, crosswinds, phase platforms and falling sparks vary the routes.
  Construction adds cover and cracked blocks, a tactical preview, and bonuses
  for short builds, bumper routes and neutralizing hazards.
- Consecutive reads and companion combinations reward deliberate choices
  in debates. Each chapter grades its own performance. Campaign totals and
  earned construction bonuses survive a save and reload.
- Boss retries restore validated arena checkpoints. Save restoration better
  preserves inventory, accumulated BS, and campaign transitions. Losing starts
  the boss again at full health with field damage and attack timing reset.
  Goliath restarts the entire encounter from the cyborg penguin; completed
  stages and proxy defeats from the failed attempt do not carry over. Loading
  a saved loss applies the same recovery instead of resuming with a full BS meter.
- Browser rendering refinements retain the existing art and effects. Bundled
  interface fonts make controls more consistent across machines.
- Press **F** to report a bug or suggest an improvement. The game pauses and
  marks the scene, world, map tile and build. Review the report on GitHub or
  save it locally, with an optional screenshot. Nothing posts automatically.
  See [controls](controls.md) for native behavior and the Ctrl+F fallback.
- Native and browser startup now display the Omega Omarchy wordmark, then
  wait for **PRESS ENTER TO CONTINUE** once ready. The browser also accepts
  a click; gamepad confirm works in both versions.
- Setup offers two fresh world seeds, **fork-in-the-road** and
  **penguin-parade**, and **Generate new seed**. Review the generated seed
  before accepting it, or generate another. Supplied seeds remain supported.
- Cow Level exits show a view of the actual return location inside their
  portal frame. The old floor ellipse is gone. Entry gets a brief
  **SECRET COW LEVEL!!!** announcement in the Omarchy font and a secret-stage
  fanfare; Reduced Motion disables the title's movement and color flashing.
- An expanded, classic-console-inspired sound palette distinguishes double
  jumps, landings, block breaks, damage, enemy warnings, lasers, voice waves,
  cannon fire, portal travel and victory. Original musical phrases and a
  synthesized Cow Level moo keep the parody its own. Effect priorities,
  cooldowns and voice limits help busy encounters stay readable.
- Browser effects decode ahead of gameplay and start through Web Audio,
  reducing first-use stalls and action-to-sound delay while preserving the
  selected audio quality and existing music behavior.
- Browser input unlocks both the effects and music devices, fixing a path
  where credits could appear to play silently. Cast credits count each mob
  once, avoiding animation-frame duplicates, missing-sprite crashes and a
  cinematic that outlasted its backing track.
- Singularity's defeated and converted sprites no longer include a stray
  fragment of the neighboring animation pose in any graphics setting. Its
  collapse now releases a brief floor ripple and fading core sparks;
  Reduced Motion retains the still presentation.
- A Chapter 1 corruption-front prototype slowly advances across the main
  playfield. Its leading edge permits a gentle forward nudge on safe ground;
  its interior never carries the player. Gaps, obstacles,
  jumps, climbs and slides retain player control. Engulfment uses the same
  exposure effects as corruption pits. Abandoned loose pickups flash with
  increasing frequency for five seconds, then vanish. Editing, turn-based
  encounters and Cow Level visits pause the front. It continues through the
  boss arena during real-time combat; retries leave it visible behind the
  checkpoint with a five-second warning, without restoring vanished pickups.
  Pit artwork now forms a continuous, scrolling field across tile boundaries.
- Rebuilt all seven environments with independently rendered parallax layers,
  chapter-specific ground and platform materials, and wider terrain patterns.
  All three graphics settings retain their original output sizes.
- The gameplay HUD has a rebuilt header, indigo and teal gradients behind
  items and abilities, and segmented meters in field and turn-based combat.
- Lighter foreground materials define the walkable surface. Timber rungs and
  planks mark organic settings, with riveted metal in industrial settings
  and motorized lifts.
- Timed relay discharges and crumbling footholds add rhythm to existing
  routes. Footholds weaken only while supporting the player. Logic Bombs lob
  and splash on impact. Bosses telegraph their
  attacks and vary the pattern periodically, while mobs react to hits and
  animate through windup and recovery.

Matching sealed 3.18 and 3.19 saves keep their layouts. Start a fresh world to
see all physical job markers. Older layouts can substitute a two-parry job.
Version 0.5.0 uses generator **3.20.0**.

See the [Christmas playtest report](evidence/2026-12-23-christmas-050/README.md)
and [feedback review](evidence/2026-10-09-feedback/README.md). Feedback on
controller feel, browser performance and campaign pacing is especially welcome.
Press **F** where you encounter a problem so your report includes the location.

The notes below preserve earlier development history; their private-alpha
status statements describe that period, not the current public repository.

## Historical development notes — 0.1.0 technical alpha

Private development alpha. Not a release candidate. Not announced, not
submitted, not published as a public service.

What this pass actually demonstrates:

- Generator `3.12.0` reserves a full descent before the boss gate. Invisible
  platforms use Omarchy green. Slower foreground robots, gentler corruption
  shake and a larger cannon label refine the presentation. Character art
  preloads from the greeter; real generation now appears inside the installer
  progress and elapsed time, with clearer video/audio choices and setup copy.

- Generator `3.11.0` ends skyways before boss gates and opens the space below
  their decks. Contact-triggered ring portals replace the lift helper overlays.
  Traversal validation checks body clearance and physics-based jump arcs.
  Royal framing/slide registration, animated boss states, longer boss cards,
  articulated prologue robots and a pre-rendered Cow EXIT sign receive an art
  pass. See [the refinement review](refinement-review.md). Revised layouts need
  a new world; built-in royal appearance fixes also apply to existing saves.

- Character selection adds The Omarch King and The Omarch Queen, with every
  player view following the selected appearance. A portable agent kit specifies
  all 26 poses, and a compiler derives the three fidelities. Validated character
  packs can be installed natively or imported locally in the browser; saves
  retain their exact art digest. See [character creation](character-creation.md).

- Generator `3.10.0` adds workshop-only skyways to every chapter and hardware
  island, plus the Cow secret map. Sealing a connected new landing builds a
  persistent two-way lift. Walled Garden gains invisible platforms with
  proximity reveal and rare shimmer. See [skyways and invisible platforms](skyways.md).

- A local browser level workshop adds stepped zoom, map locking, tile painting,
  100-level undo/redo, portable drafts, and the generator's live traversal
  checker. Over-the-shoulder editing now shows an objective and new reachable
  landings and preserves terrain on cancellation. Generated maps use the new
  skyway objective; older maps retain the cache objective.
  See [the workshop notes](level-workshop.md) for the prototype's limits and
  proposed encounter families. Start with `./scripts/omega editor`.

- Chapter 1 now plans a paced sequence of varied ground routes, encounters,
  discovery loops, and a quiet cache garden. Variable section widths and
  limits on repeated route families replace uniform, independently rolled
  tower sectors. Edit rewards must be reachable, section joins stay protected,
  and moving platforms require clear travel space. This route grammar was
  introduced in generator `3.9.0`; see [the level-design notes](chapter-one-level-design.md).

- *Make It Come Alive* is now the preserved Ultra credits master for a complete
  first audio-system pass: a deterministic Ultra/High/sixteen-bit credits cue
  and SFX, semantic cue manifest, scene switching, streamed music, bounded voices,
  independent Pause/installer sound quality, mixer buses, captions, save
  migration, no-device fallback, and browser gesture unlock. The maintainer
  reports direct creator permission to use this recording with or without
  attribution; archived evidence, distribution-scope confirmation, and human
  listening approval remain explicit gates.
  Installation, level, and boss music intentionally await their own masters.

- The browser output now runs the authoritative Pygame simulation and renderer
  instead of a separate canvas mock-up. It packages Chapter 1/Cow assets in a
  fast stored archive, emits Ogg audio, persists saves through localStorage,
  and has passed installer/keyboard smoke testing in desktop Chromium.
- The sound-support design now documents the implemented master-to-runtime
  system and keeps authored re-orchestration, pack audio, and listening/browser
  qualification visible as later work.
- Contributor setup now includes a non-destructive `doctor`, a loopback web
  server command, a focused web test scope, web issue labeling, and a dedicated
  browser troubleshooting/smoke guide.

- Five Omega Omarchy emblem concepts derived from a shared rough-metal,
  Omarchy-green Omega brief. Powered Artifact is now the selected master shown
  in the README and used for deterministic native-window and browser icons.
- F2 stages the current chapter exactly 15 tiles left of its generated boss;
  F4 switches to the final chapter and applies the same geometry-relative
  placement for Goliath.
- The Goliath scaffold is now a four-stage field/RPG encounter: an enormous
  remote cyborg penguin controlled from an elevated booth, the existing direct
  Goliath exchange, an @goliathfyi X block notice with two proxy minions, and
  surrender only after both proxies are defeated. Phase state is saved.
- Goliath's first two phases fire at one-quarter their previous rate. Float-safe
  minion patrol eliminates the phase-three indexing crash seen in playtesting.
- Pivot platforms derive leverage from the player's actual contact patch, so
  even a one-pixel overlap at either far end contributes full-direction torque.
- Checkpoint retry reopens and rearms boss gates, and both player and helper
  projectiles stop at closing or closed gate panels.
- Issue-dependent developer verification: exact pytest selectors and maintained
  subsystem scopes are the normal workflow, while `release-check` remains the
  explicit full asset/pack/test/identity/native-smoke/web gate. A bare script or
  bare `test` command no longer runs the entire suite unexpectedly.
- Gust jumps now receive the ordinary grounded jump impulse; cannon entry has a
  larger airborne capture area and a post-entry input lock requiring a fresh
  Jump press. The cannon landing no longer emits a redundant completion status.
- RPG action copy uses a dedicated three-line field, and neutral beats visibly
  separate player, helper, and foe actions without shortening their writing.
- The doorway-recession party now ends 25% smaller than its previous destination
  scale while retaining its continuous grounded path into the door.
- The standalone Code of Conduct was removed by maintainer direction. DCO,
  provenance, governance, triage, and private security reporting remain scoped
  to their specific jobs.

- A usable installer whose choices (character, seed, difficulty, accessibility,
  art fidelity, independent sound fidelity, display, Limitless, sharing) are
  selectable and bound into the generated session/world as appropriate
- **Play Now** as the completion action
- Six large deterministic procedural macro-route maps with multi-screen
  vertical ladder, bumper, and platform routes, with the first chapter
  golden-path qualified for movement, penguins, blocks, a Logic Bomb,
  action and turn-based conversion combat, and a boss that ordinary keys can
  convert. The default path now ends on a dedicated Chapter 1 completion and
  credits surface; later development chapters require an explicit R/Y opt-in.
- OMARCHY-logo fly-out and fly-back transitions plus viewport-bounded,
  multi-tile over-the-shoulder editing with a staged high reward, using a
  dedicated looking-away model separate from traversal and climbing art.
  Placement/removal now previews live, with single-step undo and full reset
  before validation and sealing.
- Authored idle, four-phase walk, jump/fall/land, item/attack jump, and
  four-phase back-climb art
  across the fidelity tiers
- A SNES-class 64-color baseline, 256-color 32-bit-era High treatment, and
  unquantized modeled pre-rendered Ultra treatment at 1×/2×/3× raster density
  without changing collision space
- Six original Ultra panorama masters; Ultra-textured tiles, ladders, gates,
  bumpers, cracked kick tiles; seven items; six boss-motif enemy families; and
  oversized bosses
- Zelda-like C/X header slots with David's shoe, projectile item use, source
  score popups, air-jump/rush/crouch-slide combination moves, persistent
  ladder grip, fast ladder slides, terminal-input guards, walkable ladder/deck
  crossings, and platform-aware ladder dismounts
- Correct gamepad edge handling for D-pad/stick menu navigation and rushes,
  Start pause, Back/View customization, hot-plug identity, and multiple-pad
  input aggregation
- A player-facing Pause → Controls remapper for primary/alternate keyboard
  bindings and physical gamepad action buttons, with conflict swaps, per-binding
  and device resets, last-active-device binding prompts, save/reroll persistence,
  and per-fidelity render inspection
- Player-visible BS-overload recovery with a checkpoint retry and disclosed
  score deduction, plus a two-step, default-No world reroll that generates the
  successor before swapping state and archives the previous sealed world as a
  validated save
- Pause menu: normalized current-direction portrait, full item/attack loadout,
  save/load, Limitless customize, audio mute
- Direct-contact JRPG conversion combat with David idle on the left, enlarged
  foes on the right, R Reuse, real enemy turns, BS meters, floating deltas,
  dedicated battle staging, spatially separated recruited helpers, flashed
  actor cues, delayed player/helper/foe turns, and no duplicate traversal avatar
- Independently adjustable CRT scanline size/depth, curvature, and phosphor
  bloom without RGB channel tint. Curvature uses cached SDL row-band transforms
  rather than a per-frame full-resolution NumPy remap, and static overlays are
  reused across frames.
- Official Omarchy logo geometry in the installer and HUD, oligarchy.fyi's
  block-geometry OLIGARCHY mark after the event, the offset OMEGA title
  modifier, and edge-triggered Return submission
- An eight-beat, skippable in-engine title prologue with Mega Man-style text-box
  exposition, an implied circular "spaceship" campus, capture, consciousness
  transfer, and corrupt-install handoff into play
- A six-node boss route screen between chapters, plus authored field movement
  and named projectile abilities for every boss before RPG contact
- Three cross-system score chains; five collectible O-M-E-G-A hardware blocks
  rendered above the OMARCHY HUD mark; and a spawned, Up-activated secret door
  into a 236×36 Cow Level with bumpers, gusts, launch-trajectory rewards near
  the cannon and denser conventional rewards beyond them,
  seven instant-convert cow/llama helpers, and an oversized aim/charge cannon
  whose ballistic state can smash even ordinarily unbreakable tiles
- RPG intent/counter telegraphs and named David/helper combinations, including
  side-view talking-point redirection by Detractabot
- A finite, non-wrapping pre-rendered panorama; generated material UI frames;
  fitted/ellipsized interface text; and a staged JRPG battle layout
- Indoor Corrupted Install and computer-hardware Distro Front panoramas derived
  into every fidelity tier. Distro Front adds a true-alpha foreground component
  plane, four physically separated hardware regions, bidirectional Ethernet and
  Wi-Fi portals, six unique seeded connection operations, and a brief dedicated
  network-traversal interstitial.
- Three fly-out-edit pickups in every pre-Oligarchy chapter (four in the forced
  Chapter 1 QA fixture), plus a surface-registered slide that returns to a
  standing idle lock when its held combo has exhausted momentum.
- Distro Front's hardware regions are now four independently mounted runtime
  maps rather than one traversable canvas. Arrival portals require a complete
  exit and re-entry before reactivation, while the unique foreground overlay
  moves faster than the playfield on both axes.
- Generated routes now include rider-weighted 4–6-tile pivot platforms, moving
  lifts, and updraft columns. Corrupted Matrix-code pits and talking-point
  impacts drain a clamped score, while tool pickups fill a capped strength meter
  that scales both side-view and RPG item effects.
- Edit pickups enforce a two-tile ladder moat, floating OMARCHY blocks enforce
  vertical clearance, the edit cursor has a slower repeat and tile-art preview,
  and the over-the-shoulder/slide silhouettes are grounded lower in frame.
- Deterministic world identity for a pinned seed
- Linux native pygame-ce play target
- Runtime asset generation removed: measured installer launch is 0.77 seconds;
  the 46-second production-art build is explicit/offline only
- A playable Chapter 1 browser alpha using the native simulation and renderer
- A versioned, data-only Chapter 1 content-pack loader with explicit activation,
  deterministic add-on ordering, canonical digests, exact save compatibility,
  a fail-closed validator/sealer, and a maintained Vertical Garden example. A
  consent-gated native lifecycle reviews sealed directories or ZIPs, installs
  them disabled into game-owned storage, and supports list, enable, disable,
  and remove with revalidation at use. This remains a narrow generation-profile
  surface; later content and custom assets remain outside the supported contract.
- An 83 MB-class portable Linux player bundle that embeds Python and native
  runtime dependencies, excludes production-source masters and optional
  Limitless code, records commit/dependency/asset identities, includes player
  docs and provisional rights notices, publishes a SHA-256 file, and is safely
  extracted plus headless-smoke-tested by a dedicated verifier. Its v2 archive
  preserves only independently validated in-root PyInstaller library links,
  avoiding duplicated native payload.
- A read-only-permission GitHub CI definition and the tracked
  contributor surface: governance, roadmap, DCO, security policy,
  contribution guide, issue-dependent verification protocol, triage taxonomy,
  five issue forms, and evidence-focused pull-request template. Hosted
  default-branch CI is green; pull-request execution, branch protection,
  applied labels, and a dry-run external contribution remain cutover evidence
  gaps.
- A redacting release-audit pipeline inventories reachable refs/history,
  current files, commit identities/messages, large binaries, source/wheel/native
  and web artifacts, source maps, SPDX packages, bundled libraries, and pinned
  Python advisories without reproducing matched values. The first preflight
  found no credential signatures, remediated current temporary paths and 19
  unique dependency advisories, and leaves one historical machine-path
  fingerprint plus independent/native review explicitly open.
- Synthesized WAV generation now uses fixed-point phase, envelope, mixing, and
  PCM conversion. This removes Python/NumPy/libm rounding drift from the tracked
  audio gate while preserving sample rate, duration, bounds, and retro timbre.

Still scaffolding / future work:

- End-to-end ordinary-input qualification of chapters 2–6 and their set pieces
- Remappable controller axes/hats, high-contrast presentation, and live text scaling
- Ghost replay viewer
- Omarchy QML panel loaded inside a live Omarchy shell
- Godot presentation (qualification rerun in this pass; pygame remains unless
  measurement wins)
- Disposable-VM installer recapture (hypervisor still absent here)
