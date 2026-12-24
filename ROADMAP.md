# Omega Omarchy roadmap

This is a small directional roadmap, not a promise or community vote. The lead
maintainer owns ordering, scope, canon, and release decisions.

## Current checkpoint

The development branch uses generator `3.20.0`, with wider Chapter 1 maps,
rider-operated hoists, a workshop crossing that rewards construction, and nine
route shapes. The new underpass offers a low slide/cache lane beneath a guarded
roof that can be reached by a normal jump. The Walled Garden now has a dedicated
hanging-garden grammar with suspended courts, vine climbs, split canopies and
hidden glass bridges. Construction opens physical ascents with rewards and
rest landings; new worlds no longer award a portal for each useful edit.
Later construction sites offer jumping-platform and ladder solutions instead
of repeating the introductory repair at every workshop.
Reached boss arenas establish nearby retry checkpoints, including across saves,
so a failed fight does not repeat the entire approach through a larger map.
The browser workshop can run disposable single-map campaign drafts through the
real simulation and export/replay inputs, including construction walkthroughs.
Thirteen mobs have authored pose
frames across the three detail tiers. Boss-rendering performance work has
measured native/browser evidence in `docs/evidence`.

Mobs now turn with readable signs and have distinct field behaviors: aimed
hops, thruster roaming, arcing stings, voice waves, ballistic cannonballs and
charged lasers. The Firewall Sentinel protects its front and the Linker Drone
shields a nearby ally. Chapter 1 offers an optional Warden vault and a choice
of field or debate tactics. The Bureaucrat drops a telegraphed rubber stamp. A disposable
browser encounter lab supports review of each behavior, direction and cover;
see [field encounters](docs/mob-behaviors.md).

The October whole-game pass adds portable control glyphs and clearer hints,
save continuity fixes, and measured browser shading improvements for RPG
combat and construction. A continuous input-driven fixture run reaches the
ending and credits with chapter-result save/reloads. Sixty fresh maps pass
route checks; see the [evidence and its limits](docs/evidence/2026-10-06-whole-game/README.md).

The [mastery candidate](docs/evidence/2026-12-12-mastery-candidate/README.md)
adds optional jobs, four medals, best grades, paired defenders and seven
three-pattern boss openings with earned shortcuts.

The [replay pass](docs/evidence/2026-12-12-encore/README.md) adds a campaign
passport, S+ grades, six Appeals Court rematches and a post-credits save.
The **0.5.0 playtest candidate** adds recurring hunts for Pi Day, Halloween
and Christmas, separate local saves, field checkpoints, visible recruitment
targets and an accelerated browser replay check. See the
[qualification report](docs/evidence/2026-12-23-christmas-050/README.md).
The earlier milestones below still describe useful playtest and release goals.

The next qualification step is fresh-player feedback across the full chapter,
including the hoist introduction, workshop and underpass choices, return paths
and boss.
Automated traversal and replay checks do not establish that the pacing is fun.
This is still a technical alpha:
preview feedback should concentrate on fun, clarity, pacing,
movement, combat, and first-run friction rather than treating later chapters
as complete.

## Accepted: 0.2 Open Development Alpha

- Polish and human-qualify a coherent 10–15 minute Chapter 1.
- Ship and clean-environment-test the portable native Linux artifact.
- Complete the contribution, security, rights, history-audit, and public-claim
  surfaces required by the cutover gates.
- Expand the safe data-only content-pack contract beyond generation profiles.
- Demonstrate one genuine two-installation Limitless publish/discover/apply
  exchange with local verification and rollback.
- Produce curated release screenshots and a short honest gameplay trailer.

## Accepted direction: 0.2.x

- Accessibility, performance, tooling, pack-ecosystem growth, and Chapter 1
  refinement/content breadth.
- Independent audio fidelity, an authored three-tier Chapter 1 soundtrack, and
  the cue/manifest pipeline defined in `docs/sound-support.md`.

## Accepted direction: 0.3+

- End-to-end production and qualification of Chapters 2–6 in deliberate slices.
- Ghost/replay viewing, broader platform work, and additional asynchronous
  sharing as each surface becomes production-ready.
- Omarchy native-shell panel qualification on supported hardware.

## Exploratory, not committed

- A Godot presentation migration, only if measured export, shader, controller,
  startup, memory, and maintenance results beat the pygame-ce target.
- Full-campaign web parity and broader browser/mobile qualification.
- Synchronous multiplayer and broader network services.
- Photo-derived character creation after privacy and rights design.

## Out of scope for 0.2

- Claiming all six chapters are complete.
- Design-by-committee control of voice or canon.
- Arbitrary executable mods or agent access to the host filesystem.
- Mandatory accounts, network access, Limitless, telemetry, or silent sharing.
- A public repository cutover without the founder's exact-commit approval.
