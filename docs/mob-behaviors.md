# Field encounters

The September 25 behavior pass gives the existing sprites distinct field
movement and attacks. `enemy_behavior.py` owns simulation, target commitment,
terrain contacts and attack timing. `mob_animation.py` selects the matching
authored pose; `enemy_visuals.py` draws warnings and projectiles without changing
simulation state. RPG actors still animate only during their own turns.

| Actor | Field behavior |
| --- | --- |
| Cache Gremlin | Shows three alert rays for 18 ticks, then jumps toward the player's committed position. It chooses a supported landing on its ledge, respects walls/ceilings, and recovers before another hop. The underpass's slide lane remains a safe alternative. |
| Consensus Crier | Prepares for 26 ticks, then projects a focused, expanding sound wave from the megaphone at a slight upward angle in either facing. |
| Cow / Llama | Keep their existing alternating patrol and frolicking hops. |
| Garden Glitch | Roams an elevated region across roughly eleven tiles. Within one third of the logical screen (about 107px), it shows three alert rays for 30 ticks and leans 45 degrees toward the player, then accelerates toward the committed position. Solid cover stops the charge. One impact is followed by 100 ticks of recovery and resumed roaming. |
| Goliath Fragment | Runs through all four poses during a 48-tick charge, shows a dashed aim line, then fires an 18-tick solid beam from its chest core. |
| Justice Signaler | Prepares for 22 ticks, then emits a smaller, shorter-range voice wave from its mouth. Its sign lettering remains correctly oriented. |
| Lint Launcher | Prepares for 32 ticks, then lobs a cannonball from the barrel. Constant gravity produces a parabola toward the committed target; the ball does not home or ricochet. |
| Packet Wasp | Gains altitude and roams a seven-tile-wide region. Three alert rays precede a 32-tick accelerating dive toward the committed target. It attempts one sting, then climbs back to cruising height with its wings still beating. Cover interrupts the dive; a low ceiling prevents ground-level attack launches. |
| Void Orbiter | Hovers locally, charges through its poses for 40 ticks, then fires separate eye and stalk beams for 18 ticks. The two rays bracket the committed target and count as one damaging volley. |
| Detractabot | Retains its current talking-point attack and companion redirection. It can redirect waves and cannonballs, but cannot capture a sustained beam or a falling stamp. |
| Package Bureaucrat | Targets the current position, leads the run, then drops two staggered stamps with space between. A clean sidestep on the first stamp opens early debate. |
| Dependency Hydra | A broad fan splits into two branches, then narrows to a burst at different speeds. |
| Distro Commissar | Low banners, split lanes and a high crossing reward changing stance. |
| Garden Gatekeeper | Eight spokes give way to a two-level wall, then six offset spokes. |
| Singularity | A seeking pair splits around a fast center shot, followed by a straight fan. |
| Remote penguin | Aimed fish, a low shoal and a high crest. |
| Goliath | A broad argument, a two-way echo off the arena walls and a tighter final fan. |

The arena panel shows each pattern during windup. The [controls guide](controls.md)
covers early debate and job rewards.

Timing is in fixed 60 Hz simulation ticks. Preparation is harmless; aim is
committed at the start of preparation. Shots begin at pose-specific points on
the actual registered sprites in either facing direction. Strong attacks have
explicit recovery intervals. New charges cannot start offscreen, and leaving
the viewport cancels an unfinished charge.

Beams stop at solid cover, use segment/body collision, and end when their source
is converted, defeated or interrupted. Each volley can penalize the player only
once. Physical shots substep their motion, so fast cannonballs and stamps cannot
tunnel through a tile. Wave fronts also stop at cover. Projectile lifetimes and
travel budgets are bounded. The legacy projectile path retains its existing
ricochet rules for attacks that still use it.

All incoming attacks and hostile contact use the player's current visible
pose bounds, including head/neck hits and shorter slide poses. Bounds derive
from the accepted Ultra artwork, including custom packs, and stay identical
across detail settings. The movement box stays unchanged for terrain, ladders,
and slide passages. F3 shows combat bounds in gold and movement bounds in green.

## Review locally

Build the workshop player, then build a separate disposable encounter lab:

```sh
.venv/bin/python tools/review_enemy_behaviors.py \
  --game-build .local/chapter-one-workshop/rehearsal \
  --out .local/chapter-one-workshop/encounters
```

With the workshop server running on port 8862, open
<http://127.0.0.1:8862/encounters/>. Select a mob, detail tier, direction and
optional cover. Move, jump, attack and enter RPG encounters with the normal
controls; Restart restores the disposable arena. This uses the actual game
simulation and renderer. It is a development fixture with persistence disabled,
not campaign content or a production build. The timing report excludes audio
and display presentation and should not be treated as end-to-end FPS.

The existing workshop's **Play draft** remains the place to test these behaviors
in Chapter 1's hoist, workshop, underpass and boss encounters. Map generation and
content seals are unchanged. Old draft recordings remain tied to their original
runtime build; these intentional combat changes can change their final state.
