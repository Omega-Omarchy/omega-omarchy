"""Deterministic field choreography and terrain-aware attacks for authored mobs.

All positions are logical pixels. Rendering reads this state; it never advances
an attack, chooses a target, or performs collision work.
"""
from dataclasses import dataclass, replace
import math

from .mob_animation import SOURCE_FACING, mob_facing, mob_pose
from .physics import SOLID, TILE, overlapping_tiles

DIRECTED_MOBS = frozenset({"cache-gremlin", "consensus-crier", "detractabot",
                          "firewall-sentinel", "garden-glitch", "goliath-fragment",
                          "justice-signaler", "linker-drone", "lint-launcher",
                          "packet-wasp", "void-orbiter"})
LASERS = frozenset({"goliath-fragment", "void-orbiter"})
# Warning duration, recovery duration. The target is committed before firing.
TIMING = {"consensus-crier": (26, 70), "detractabot": (24, 78),
          "firewall-sentinel": (30, 88), "justice-signaler": (22, 82),
          "linker-drone": (34, 86), "lint-launcher": (32, 86),
          "goliath-fragment": (48, 105), "void-orbiter": (40, 96),
          "cache-gremlin": (18, 36), "packet-wasp": (26, 70),
          "garden-glitch": (30, 100)}
WASP_DIVE_TICKS = 32
STAMP_WARNING_TICKS = 36
STAMP_THROW_GAP = 9
STAMP_IMPACT_TICKS = 24


@dataclass(frozen=True)
class StampVolley:
    """Render-only launch origins for stamps already committed to their lanes."""

    tick: int
    origin: tuple[float, float]
    facing: int
    launches: tuple[tuple[float, int], ...]

# Normalized points on the accepted 80px square frames, in SOURCE_FACING.
# Lists are indexed by pose, including the articulated attack frame.
MUZZLES = {
    "consensus-crier": ((.17,.34),(.17,.29),(.20,.44),(.17,.28)),
    "detractabot": ((.62,.38),(.62,.36),(.64,.34),(.65,.33)),
    "firewall-sentinel": ((.28,.42),(.26,.40),(.28,.42),(.18,.38)),
    "justice-signaler": ((.3913,.5372),(.3913,.5372),(.3932,.5391),(.3875,.5296)),
    "linker-drone": ((.22,.52),(.22,.48),(.22,.56),(.22,.52)),
    "lint-launcher": ((.18,.56),(.17,.54),(.18,.50),(.14,.51)),
    "goliath-fragment": ((.44,.45),(.38,.48),(.65,.49),(.41,.48)),
    "void-orbiter": ((.39,.51),(.36,.51),(.39,.51),(.37,.49)),
}
STALK = ((.14,.54),(.12,.54),(.14,.54),(.12,.52))


def origins(entity, tick):
    """Emitter points use the same pose, facing and foot registration as art."""
    extra = entity.extra
    variant = extra["variant"]
    pose = mob_pose(variant, tick, extra=extra) or 0
    points = [MUZZLES[variant][pose]]
    if variant == "void-orbiter":
        points.append(STALK[pose])
    flip = mob_facing(variant, extra) != SOURCE_FACING[variant]
    left = entity.x * TILE + 8 - 12 + float(extra.get("offset_x", 0))
    top = entity.y * TILE + 16 - 24 + float(extra.get("offset_y", 0))
    return [(left + (1 - x if flip else x) * 24, top + y * 24) for x, y in points]


def ray_end(tiles, start, target, length=240):
    dx, dy = target[0] - start[0], target[1] - start[1]
    distance = max(.001, math.hypot(dx, dy))
    ux, uy = dx / distance, dy / distance
    end = start
    # Two-pixel ray steps also bound work on very large maps. A beam cannot
    # reach through even a single tile of cover or cross the world boundary.
    for step in range(0, int(length) + 1, 2):
        point = (start[0] + ux * step, start[1] + uy * step)
        if overlapping_tiles(tiles, point[0] - 1, point[1] - 1, 2, 2, SOLID):
            break
        end = point
    return end


def segment_hits(start, end, body, radius=0):
    """Segment versus an expanded player AABB (also handles zero-length shots)."""
    low, high = 0.0, 1.0
    for a, b, lo, hi in ((start[0], end[0], body.x - radius, body.x + body.width + radius),
                          (start[1], end[1], body.y - radius, body.y + body.height + radius)):
        delta = b - a
        if abs(delta) < 1e-9:
            if not lo <= a <= hi:
                return False
        else:
            first, last = sorted(((lo - a) / delta, (hi - a) / delta))
            low, high = max(low, first), min(high, last)
            if low > high:
                return False
    return True


def impact(sim, shot):
    if int(getattr(sim, "hurt_ticks", 0) or 0) > 0:
        return
    direction = 1 if float(shot.get("vx", 0)) >= 0 else -1
    sim.body = replace(sim.body, vx=direction * 2.6, vy=min(sim.body.vy, -2.2))
    style = str(shot.get("style") or "sting")
    sim.messages.append(f"{style.replace('-', ' ').title()} knocks you off balance.")
    sim._penalize_score(int(shot.get("penalty") or 40), f"{style.replace('-', ' ')} impact")
    sim.flash_ticks, sim.flash_kind = 5, "combat"
    if hasattr(sim, "hurt_ticks"):
        sim.hurt_ticks = 26
    if hasattr(sim, "_add_shake"):
        sim._add_shake(3.0, 9)


def _clear(sim, x, y):
    return not overlapping_tiles(sim.tiles, x * TILE, y * TILE - 8, 16, 24, SOLID)


def _move(sim, entity, dx, dy):
    """Substep the mob's physical body; horizontal and vertical contacts slide."""
    steps = max(1, math.ceil(max(abs(dx), abs(dy)) / 2))
    hit_x = hit_y = False
    for _ in range(steps):
        nx, ny = entity.x + dx / steps / TILE, entity.y + dy / steps / TILE
        if _clear(sim, nx, entity.y):
            entity.x = nx
        else:
            hit_x = True
        if _clear(sim, entity.x, ny):
            entity.y = ny
        else:
            hit_y = True
    return hit_x, hit_y


def _recover(extra, duration):
    extra.update(attack_state="recover", attack_ticks=duration)


def _roam(sim, entity, *, wasp=False):
    """Fly between elevated waypoints, with gentle turns and terrain contacts.

    The first leg gains altitude. Later legs explore a broad local region with
    a deterministic, non-repeating sequence rather than a ground-level bob.
    Only one waypoint and a bounded movement step are evaluated each tick.
    """
    extra = entity.extra
    height, spread, radius = (3.5, 1.0, 3.5) if wasp else (4.0, 1.7, 5.5)
    if "flight_x" not in extra:
        extra.update(flight_x=extra["home_x"] * TILE,
                     flight_y=max(10, (extra["home_y"] - height) * TILE),
                     flight_ticks=100, flight_leg=0)
    dx, dy = extra["flight_x"] - entity.x * TILE, extra["flight_y"] - entity.y * TILE
    extra["flight_ticks"] -= 1
    if extra["flight_ticks"] <= 0 or math.hypot(dx, dy) < 6:
        leg = extra["flight_leg"] + 1
        angle = leg * 2.399963 + extra["home_x"] * .37 + extra["home_y"] * .19
        tx = (extra["home_x"] + math.sin(angle) * radius) * TILE
        ty = (extra["home_y"] - height + math.sin(angle * 1.618034) * spread) * TILE
        extra.update(flight_x=max(0, min((len(sim.tiles[0]) - 1) * TILE, tx)),
                     flight_y=max(10, min((len(sim.tiles) - 1) * TILE, ty)),
                     flight_ticks=110, flight_leg=leg)
        dx, dy = extra["flight_x"] - entity.x * TILE, extra["flight_y"] - entity.y * TILE
    vx, vy = float(extra.get("flight_vx", 0)), float(extra.get("flight_vy", 0))
    speed = 1.35 if wasp else 1.55
    vx += max(-.1, min(.1, max(-speed, min(speed, dx * .08)) - vx))
    vy += max(-.1, min(.1, max(-1.3, min(1.3, dy * .08)) - vy))
    hit_x, hit_y = _move(sim, entity, vx, vy)
    extra["flight_vx"], extra["flight_vy"] = (0 if hit_x else vx), (0 if hit_y else vy)
    if hit_x or hit_y:
        # Try another direction soon instead of repeatedly pushing into cover.
        extra["flight_ticks"] = min(extra["flight_ticks"], 12)
    if not hit_x and abs(vx) > .1:
        extra["dir"] = 1 if vx > 0 else -1


def _start(extra, variant, target):
    warning, _ = TIMING[variant]
    extra.update(attack_state="windup", attack_ticks=warning,
                 attack_duration=warning, aim_x=target[0], aim_y=target[1])


def _aim(extra, variant, emitter):
    # Two visibly separate rays bracket the committed center of the player.
    # Both still belong to one volley for damage accounting.
    spread = (-6 if emitter == 0 else 6) if variant == "void-orbiter" else 0
    return extra["aim_x"], extra["aim_y"] + spread


def _emit(sim, entity, variant):
    extra = entity.extra
    for index, start in enumerate(origins(entity, sim.tick)):
        target = _aim(extra, variant, index)
        dx, dy = target[0] - start[0], target[1] - start[1]
        distance = max(1, math.hypot(dx, dy))
        shot = dict(x=start[0], y=start[1], vx=dx / distance * 3.1,
                    vy=dy / distance * 3.1, life=85, age=0, penalty=40,
                    kind="wave", style="megaphone-wave" if variant == "consensus-crier" else "voice-wave",
                    radius=8 if variant == "consensus-crier" else 4,
                    max_radius=12 if variant == "consensus-crier" else 6,
                    distance_left=210 if variant == "consensus-crier" else 145)
        if variant == "consensus-crier":
            # The raised megaphone projects four degrees above horizontal in
            # either facing. A lower player must not tip the wave into the floor.
            shot.update(vx=extra["attack_facing"] * math.cos(math.radians(4)) * 3.1,
                        vy=-math.sin(math.radians(4)) * 3.1)
        elif variant == "detractabot":
            shot.update(style="heckle-wave", vx=dx / distance * 3.2, vy=dy / distance * 3.2,
                        radius=5, max_radius=8, distance_left=170)
        elif variant == "firewall-sentinel":
            shot.update(kind="ball", style="firewall-bolt", vx=extra["attack_facing"] * 3.4,
                        vy=0.0, gravity=0.0, radius=3.5, life=90, distance_left=220)
        elif variant == "linker-drone":
            shot.update(style="link-pulse", vx=dx / distance * 2.8, vy=dy / distance * 2.8,
                        radius=4, max_radius=7, distance_left=165)
        elif variant == "lint-launcher":
            flight = max(24, min(60, abs(dx) / 2.5))
            gravity = .18
            shot.update(kind="ball", style="cannonball", vx=dx / flight,
                        vy=dy / flight - gravity * (flight - 1) / 2,
                        gravity=gravity, radius=3.5, life=110, distance_left=650)
        elif variant in LASERS:
            end = ray_end(sim.tiles, start, target)
            shot.update(kind="beam", style="core-laser" if variant == "goliath-fragment" else "void-laser",
                        vx=dx / distance, vy=dy / distance, life=18, radius=2,
                        end_x=end[0], end_y=end[1], owner=sim.entities.index(entity),
                        emitter=index, volley=f"{sim.tick}:{sim.entities.index(entity)}", hit=False)
        sim.enemy_projectiles.append(shot)
    sim.note("laser-fire" if variant in LASERS else "cannon" if variant == "lint-launcher" else "voice-wave")


def tick_mob(sim, entity):
    """Return True when this mob owns its movement and attack state machine."""
    extra = entity.extra
    variant = str(extra.get("variant") or "")
    if variant not in DIRECTED_MOBS or extra.get("warden"):
        return False
    extra.setdefault("home_x", entity.x)
    extra.setdefault("home_y", entity.y)
    extra["offset_y"] = 0.0
    state = extra.get("attack_state", "idle")
    if extra.get("in_combat"):
        return True
    if variant == "cache-gremlin" and extra.get("airborne") and (state != "active" or extra.get("knockback_ticks", 0)):
        vy = float(extra.get("move_vy", 0))
        _, landed = _move(sim, entity, 0, vy)
        extra["move_vy"] = 0 if landed else min(5, vy + .24)
        if landed and vy >= 0:
            extra["airborne"] = False
    if extra.get("knockback_ticks", 0):
        _recover(extra, 30)
        return True
    target = sim.player_hitbox().center
    distance = math.hypot(target[0] - (entity.x * TILE + 8), target[1] - entity.y * TILE)
    visible = sim._entity_in_viewport(entity)
    # No unseen windup, delayed ambush from an offscreen charge, or targeting
    # across the map. Passive flight stays local to the spawn landmark.
    if not visible and state == "windup":
        _recover(extra, 30)
        state = "recover"
    if state in {"idle", "recover"}:
        ready = True
        if variant == "garden-glitch":
            _roam(sim, entity)
            distance = math.hypot(target[0] - (entity.x * TILE + 8), target[1] - (entity.y * TILE + 4))
        elif variant == "packet-wasp":
            _roam(sim, entity, wasp=True)
            # A sting is a dive from above, never a ground-level leap. In a
            # low tunnel the wasp keeps flying until it has room to climb.
            ready = (entity.y <= extra["home_y"] - 2.5
                     and target[1] - (entity.y * TILE + 4) >= 32)
            distance = math.hypot(target[0] - (entity.x * TILE + 8), target[1] - entity.y * TILE)
        elif variant == "void-orbiter":
            phase = float(extra.get("phase", 0)) + .04
            extra["phase"] = phase
            tx = extra["home_x"] * TILE + math.sin(phase * .6) * 15
            ty = extra["home_y"] * TILE - 10 + math.sin(phase) * 7
            dx = max(-.8, min(.8, tx - entity.x * TILE))
            _move(sim, entity, dx, max(-.7, min(.7, ty - entity.y * TILE)))
            if abs(dx) > .1:
                extra["dir"] = 1 if dx > 0 else -1
        elif variant == "linker-drone":
            phase = float(extra.get("phase", 0)) + .05
            extra["phase"] = phase
            tx = extra["home_x"] * TILE + math.sin(phase * .7) * 14
            ty = max(16.0, (extra["home_y"] - 2.2) * TILE + math.sin(phase * 1.2) * 6)
            dx = max(-.85, min(.85, tx - entity.x * TILE))
            _move(sim, entity, dx, max(-.75, min(.75, ty - entity.y * TILE)))
            if abs(dx) > .1:
                extra["dir"] = 1 if dx > 0 else -1
            # Maintain a visible support tether to the nearest hostile ally.
            best_idx, best_dist = -1, TILE * 8.5
            for idx, other in enumerate(sim.entities):
                if (other is entity or other.kind != "enemy" or not other.alive
                        or other.extra.get("converted") or other.extra.get("variant") == "linker-drone"):
                    continue
                d = math.hypot((other.x - entity.x) * TILE, (other.y - entity.y) * TILE)
                if d < best_dist:
                    best_idx, best_dist = idx, d
            extra["tether_target"] = best_idx
        elif variant == "firewall-sentinel":
            # Braced sentinel holds its facing toward the player slowly when idle.
            if visible and distance < 220 and int(extra.get("turn_cooldown") or 0) <= 0:
                desired = 1 if target[0] >= entity.x * TILE + 8 else -1
                if desired != int(extra.get("dir") or -1):
                    extra["dir"] = desired
                    extra["turn_cooldown"] = 48
            else:
                extra["turn_cooldown"] = max(0, int(extra.get("turn_cooldown") or 0) - 1)
        remaining = int(extra.get("attack_ticks", extra.get("cooldown", 35 + int(entity.x * 7) % 40))) - 1
        extra["attack_ticks"] = remaining
        reach = 320 / 3 if variant == "garden-glitch" else (160 if variant in {"cache-gremlin", "packet-wasp"} else 208)
        if remaining <= 0 and ready and visible and distance < reach:
            extra["attack_facing"] = 1 if target[0] >= entity.x * TILE + 8 else -1
            extra["dir"] = extra["attack_facing"]
            _start(extra, variant, target)
            sim.note("laser-charge" if variant in LASERS else "enemy-alert")
            if variant in {"packet-wasp", "garden-glitch"}:
                extra.update(flight_vx=0, flight_vy=0)
        return True
    extra["attack_ticks"] = int(extra.get("attack_ticks", 0)) - 1
    if state == "windup":
        if variant in LASERS:
            extra["attack_rays"] = [(*start, *ray_end(sim.tiles, start, _aim(extra, variant, index)))
                                    for index, start in enumerate(origins(entity, sim.tick))]
        if extra["attack_ticks"] > 0:
            return True
        extra["attack_state"] = "active"
        if variant == "garden-glitch":
            dx = extra["aim_x"] - (entity.x * TILE + 8)
            dy = extra["aim_y"] - (entity.y * TILE + 4)
            distance = max(.001, math.hypot(dx, dy))
            extra.update(charge_dx=dx / distance, charge_dy=dy / distance,
                         charge_left=distance, attack_ticks=40)
        elif variant == "cache-gremlin":
            # Commit to a supported landing on this ledge. The underpass guard
            # can threaten its roof without jumping into the safe slide lane.
            direction = extra["attack_facing"]
            landing = entity.x
            reach = min(3.5, abs(extra["aim_x"] / TILE - entity.x - .5))
            for step in range(1, int(reach * 4) + 1):
                x = entity.x + direction * step / 4
                support = overlapping_tiles(sim.tiles, x * TILE + 2, (entity.y + 1) * TILE, 12, 2, SOLID)
                if _clear(sim, x, entity.y) and support and abs(x - extra["home_x"]) <= 8:
                    landing = x
                else:
                    break
            # With explicit Euler gravity .24 and initial vy -3.6, the
            # same-height landing occurs on tick 31 (including the apex).
            extra.update(move_vx=(landing - entity.x) * TILE / 31, move_vy=-3.6, attack_ticks=42, airborne=True)
        elif variant == "packet-wasp":
            extra.update(arc_x=entity.x, arc_y=entity.y, attack_ticks=WASP_DIVE_TICKS,
                         arc_end_x=max(extra["home_x"] - 10, min(extra["home_x"] + 10, extra["aim_x"] / TILE - .5)),
                         arc_end_y=max(extra["home_y"] - 4, min(extra["home_y"] + 3, extra["aim_y"] / TILE - .25)))
        elif variant == "detractabot":
            extra["attack_ticks"] = 18
            extra["burst_second"] = True
            _emit(sim, entity, variant)
        else:
            extra["attack_ticks"] = 18 if variant in LASERS else 10
            _emit(sim, entity, variant)
        return True
    if state == "active":
        if variant == "detractabot" and extra.get("burst_second") and extra["attack_ticks"] == 8:
            extra["burst_second"] = False
            _emit(sim, entity, variant)
        if variant == "garden-glitch":
            speed = min(3.8, .8 + (40 - extra["attack_ticks"]) * .3, extra["charge_left"])
            hit_x, hit_y = _move(sim, entity, extra["charge_dx"] * speed, extra["charge_dy"] * speed)
            extra["charge_left"] -= speed
            if hit_x or hit_y or extra["charge_left"] <= .01:
                extra["attack_ticks"] = 0
            if not (hit_x or hit_y) and sim._entity_overlaps_player(entity, full_sprite=False, combat=True):
                impact(sim, {"vx": extra["attack_facing"], "style": "thruster-charge", "penalty": 40})
                extra["contact_grace"] = 50
                extra["attack_ticks"] = 0
        elif variant == "cache-gremlin":
            vx, vy = extra["move_vx"], extra["move_vy"]
            hit_x, hit_y = _move(sim, entity, vx, vy)
            extra["move_vx"] = 0 if hit_x else vx
            extra["move_vy"] = 0 if hit_y else min(5, vy + .24)
            if hit_y and vy >= 0:
                extra["airborne"] = False
                extra["attack_ticks"] = 0
            if abs(vx) > .01:
                extra["dir"] = 1 if vx > 0 else -1
        elif variant == "packet-wasp":
            t = min(1, (WASP_DIVE_TICKS - extra["attack_ticks"]) / WASP_DIVE_TICKS)
            x0, y0 = extra["arc_x"], extra["arc_y"]
            x1, y1 = extra["arc_end_x"], extra["arc_end_y"]
            # Accelerate down into the committed target. Unlike the Gremlin's
            # ballistic hop, this curve never rises before striking.
            tx, ty = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t * t
            hit_x, hit_y = _move(sim, entity, (tx - entity.x) * TILE, (ty - entity.y) * TILE)
            if hit_x or hit_y:
                extra["attack_ticks"] = 0
            elif sim._entity_overlaps_player(entity, full_sprite=False, combat=True):
                impact(sim, {"vx": extra["attack_facing"], "style": "packet-sting", "penalty": 35})
                extra["contact_grace"] = 40
                extra["attack_ticks"] = 0
        if extra["attack_ticks"] <= 0:
            _recover(extra, TIMING[variant][1])
        return True
    _recover(extra, 30)
    return True


def tick_shot(sim, shot):
    """Typed attacks return survival; None delegates old shots to legacy logic."""
    kind = shot.get("kind")
    if kind not in {"beam", "wave", "ball", "stamp", "spark"}:
        return None
    if kind == "stamp" and shot.get("warning", 0) > 0:
        shot["warning"] -= 1
        return True
    player_box = sim.player_hitbox()
    if kind == "beam":
        owner = int(shot.get("owner", -1))
        if not 0 <= owner < len(sim.entities):
            return False
        actor = sim.entities[owner]
        if (not actor.alive or actor.extra.get("converted") or actor.extra.get("in_combat")
                or actor.extra.get("attack_state") != "active"):
            return False
        start = origins(actor, sim.tick)[shot["emitter"]]
        shot["x"], shot["y"] = start
        end = ray_end(sim.tiles, start, (start[0] + shot["vx"] * 240, start[1] + shot["vy"] * 240))
        shot["end_x"], shot["end_y"] = end
        if not shot["hit"] and segment_hits(start, end, player_box, shot["radius"]):
            impact(sim, shot)
            # The Orbiter's two emitters form one attack, not two stacked hits.
            for sibling in sim.enemy_projectiles:
                if sibling.get("volley") == shot["volley"]:
                    sibling["hit"] = True
    else:
        vx, vy = float(shot["vx"]), float(shot["vy"])
        steps = max(1, math.ceil(max(abs(vx), abs(vy)) / 2))
        radius = float(shot["radius"])
        if kind == "wave":
            radius = min(shot["max_radius"], radius + .045)
            shot["radius"] = radius
        for _ in range(steps):
            old = (shot["x"], shot["y"])
            shot["x"] += vx / steps
            shot["y"] += vy / steps
            x, y = shot["x"], shot["y"]
            if kind == "wave":
                speed = max(.01, math.hypot(vx, vy))
                nx, ny = -vy / speed * radius, vx / speed * radius
                rw, rh = abs(nx) + 2, abs(ny) + 2
            else:
                rw, rh = (10, 10) if kind == "stamp" else (radius, radius)
            if overlapping_tiles(sim.tiles, x - rw, y - rh, rw * 2, rh * 2, SOLID):
                ground = shot.get("ground_y")
                if kind == "stamp" and ground is not None and abs(ground - (y + rh)) <= 4:
                    sim.stamp_impacts.append((x, ground, sim.tick))
                    if shot.get("direct") and abs(sim.body.center[0] - x) >= TILE * 2:
                        sim._counter_boss(shot["boss"])
                    if hasattr(sim, "_add_shake"):
                        sim._add_shake(2.8, 8)
                else:
                    sim._spawn_particles(x / TILE, y / TILE, "combat")
                return False
            if kind == "wave":
                hit = segment_hits((x - nx, y - ny), (x + nx, y + ny), player_box, 2)
            else:
                hit = segment_hits(old, (x, y), player_box, radius)
            if hit:
                if int(getattr(sim, "hurt_ticks", 0) or 0) > 0:
                    continue
                impact(sim, shot)
                return False
        if hasattr(sim, "_check_close_call"):
            sim._check_close_call(shot)
        shot["vy"] += float(shot.get("gravity", 0))
        shot["distance_left"] -= math.hypot(vx, vy)
    shot["life"] -= 1
    shot["age"] = int(shot.get("age", 0)) + 1
    return shot["life"] > 0 and float(shot.get("distance_left", 1)) > 0
