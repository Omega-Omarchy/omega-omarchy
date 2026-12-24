from copy import deepcopy
from dataclasses import replace
import math

import pytest

from omega_omarchy.enemy_behavior import DIRECTED_MOBS, LASERS, TIMING, origins, ray_end, tick_shot
from omega_omarchy.mob_animation import mob_facing, mob_pose, mob_tilt
from omega_omarchy.physics import Body, SOLID, overlapping_tiles
from omega_omarchy.sim import BOSS_BEHAVIORS, ENEMY_BEHAVIORS, Entity, GameSim


def arena(variant, direction=1):
    sim = GameSim.new("enemy-choreography")
    sim.tiles = ["." * 24 for _ in range(10)] + ["#" * 24 for _ in range(3)]
    sim.cam_x = sim.cam_y = 0
    sim.scene = "action"
    sim.body = Body(240 if direction == 1 else 30, 142, 0, 0, True, 7, 0, 1)
    sim.score = 1000
    actor = Entity("enemy", 8, 9, extra={"variant": variant, "behavior": ENEMY_BEHAVIORS[variant][0],
                                         "home": 8, "dir": -direction, "cooldown": 1, "hp": 5})
    sim.entities = [actor]
    return sim, actor


def tick(sim, shots=True):
    sim.tick += 1
    sim._tick_enemy_behaviors()
    if shots:
        sim._tick_enemy_projectiles()


def until(sim, predicate, limit=250, shots=True):
    for _ in range(limit):
        tick(sim, shots)
        if predicate():
            return
    pytest.fail("behavior did not reach the expected state")


@pytest.mark.parametrize("variant", ["consensus-crier", "justice-signaler", "lint-launcher", *sorted(LASERS)])
@pytest.mark.parametrize("direction", [-1, 1])
def test_ranged_attack_warns_commits_aim_and_fires_from_its_sprite(variant, direction):
    sim, actor = arena(variant, direction)
    tick(sim, False)
    assert actor.extra["attack_state"] == "windup" and not sim.enemy_projectiles
    assert mob_facing(variant, actor.extra) == direction
    aim = actor.extra["aim_x"], actor.extra["aim_y"]
    sim.body = replace(sim.body, x=sim.body.x + 25)
    for _ in range(TIMING[variant][0] - 1):
        tick(sim, False)
        assert not sim.enemy_projectiles
    tick(sim, False)
    assert (actor.extra["aim_x"], actor.extra["aim_y"]) == aim
    assert mob_pose(variant, sim.tick, extra=actor.extra) == 3
    assert len(sim.enemy_projectiles) == (2 if variant == "void-orbiter" else 1)
    for start, shot in zip(origins(actor, sim.tick), sim.enemy_projectiles):
        assert (shot["x"], shot["y"]) == start
        assert shot["vx"] * direction > 0
    assert actor.extra["dir"] == direction


@pytest.mark.parametrize("direction", [-1, 1])
def test_gremlin_jumps_toward_player_and_lands_on_supported_ledge(direction):
    sim, actor = arena("cache-gremlin", direction)
    start = actor.x, actor.y
    until(sim, lambda: actor.extra.get("attack_state") == "active")
    positions = []
    until(sim, lambda: (positions.append((actor.x, actor.y)) or actor.extra.get("attack_state") == "recover"))
    assert (actor.x - start[0]) * direction > 1
    assert min(y for _, y in positions) < start[1] - 1
    assert abs(actor.y - start[1]) < .15
    assert overlapping_tiles(sim.tiles, actor.x*16+2, (actor.y+1)*16, 12, 2, SOLID)


def test_gremlin_stays_on_underpass_roof_and_stops_at_walls():
    sim, actor = arena("cache-gremlin")
    sim.tiles[8] = "......#######..........."
    actor.y = 7
    sim.tiles[6] = "............#..........."
    for _ in range(300):
        tick(sim)
        assert actor.x < 12
        assert actor.y <= 7.1
        assert not overlapping_tiles(sim.tiles, actor.x*16+2, actor.y*16-5, 12, 21, SOLID)


def test_thrusters_move_the_garden_in_both_axes_within_its_home_region():
    sim, actor = arena("garden-glitch")
    sim.body = replace(sim.body, x=600)
    points = []
    for _ in range(900):
        tick(sim)
        points.append((actor.x, actor.y))
        assert not overlapping_tiles(sim.tiles, actor.x*16+2, actor.y*16-5, 12, 21, SOLID)
    assert max(x for x,y in points) - min(x for x,y in points) > 7
    assert max(y for x,y in points[100:]) - min(y for x,y in points[100:]) > 2
    assert all(abs(x-8)<5.7 and 3.1<y<=9 for x,y in points)
    # After gaining altitude it explores the upper region, not the floor.
    assert all(y < 7 for _,y in points[100:])
    assert all(math.dist(a,b) < .14 for a,b in zip(points, points[1:]))
    assert not sim.enemy_projectiles


@pytest.mark.parametrize("direction", [-1, 1])
def test_wasp_climbs_then_dive_bombs_once_and_regains_altitude(direction):
    sim, actor = arena("packet-wasp", direction)
    sim.body = replace(sim.body, x=205 if direction == 1 else 50)
    until(sim, lambda: actor.extra.get("attack_state") == "active")
    start = actor.x, actor.y
    assert start[1] <= 6.5
    positions = []
    until(sim, lambda: (positions.append((actor.x,actor.y)) or actor.extra.get("attack_state") == "recover"))
    assert all(b[1] >= a[1] for a,b in zip([start]+positions, positions))
    assert (actor.x-start[0])*direction > 3
    assert actor.y > start[1]+1
    assert sim.score == 965
    bottom = actor.y
    for _ in range(60):
        tick(sim)
    assert actor.y < bottom-2 and sim.score == 965
    assert actor.extra["attack_state"] == "recover"


def test_wasp_dive_commits_target_and_can_be_dodged():
    sim, actor = arena("packet-wasp")
    until(sim, lambda: actor.extra.get("attack_state") == "windup")
    target = actor.extra["aim_x"], actor.extra["aim_y"]
    sim.body = replace(sim.body, x=20)
    until(sim, lambda: actor.extra.get("attack_state") == "recover")
    assert (actor.extra["aim_x"], actor.extra["aim_y"]) == target
    assert actor.x > 11 and sim.score == 1000


def test_wasp_can_reach_a_player_near_the_edge_of_its_detection_range():
    sim, actor = arena("packet-wasp")
    actor.x = 7
    sim.body = replace(sim.body, x=253)
    until(sim, lambda: actor.extra.get("attack_state") == "recover")
    assert sim.score == 965


def test_wasp_dive_stops_at_cover():
    sim, actor = arena("packet-wasp")
    for y in range(10):
        sim.tiles[y] = sim.tiles[y][:11] + "#" + sim.tiles[y][12:]
    until(sim, lambda: actor.extra.get("attack_state") == "recover")
    assert actor.x <= 10 and sim.score == 1000


@pytest.mark.parametrize("variant", ["packet-wasp", "garden-glitch"])
def test_fliers_roam_under_low_ceiling_without_clipping_or_ground_level_dives(variant):
    sim, actor = arena(variant)
    if variant == "garden-glitch":
        sim.body = replace(sim.body, x=600)
    sim.tiles[7] = "#" * 24
    positions = []
    for _ in range(500):
        tick(sim)
        positions.append((actor.x,actor.y))
        assert not overlapping_tiles(sim.tiles, actor.x*16, actor.y*16-8, 16, 24, SOLID)
        assert actor.extra.get("attack_state") not in {"windup", "active"}
    assert max(x for x,y in positions)-min(x for x,y in positions) > 2
    assert sim.score == 1000


def test_idle_wasp_explores_a_wider_elevated_flight_band():
    sim, actor = arena("packet-wasp")
    sim.body = replace(sim.body, x=600)
    positions = []
    for _ in range(700):
        tick(sim)
        positions.append((actor.x,actor.y))
    assert max(x for x,y in positions)-min(x for x,y in positions) > 4
    assert all(4.2 < y < 7 for _,y in positions[100:])
    assert all(math.dist(a,b) < .13 for a,b in zip(positions, positions[1:]))


@pytest.mark.parametrize("direction", [-1, 1])
def test_garden_warns_leans_then_charges_once_toward_the_player(direction):
    sim, actor = arena("garden-glitch", direction)
    actor.y = 6
    sim.body = replace(sim.body, x=200 if direction == 1 else 50)
    tick(sim)
    assert actor.extra["attack_state"] == "windup"
    start = actor.x, actor.y
    tilts, poses = set(), set()
    for _ in range(30):
        tilts.add(mob_tilt("garden-glitch", actor.extra))
        poses.add(mob_pose("garden-glitch", sim.tick, extra=actor.extra))
        tick(sim)
        assert (actor.x, actor.y) == start and sim.score == 1000
    assert tilts == {0, 15, 30, 45} and len(poses) > 1
    assert actor.extra["attack_state"] == "active"
    assert mob_facing("garden-glitch", actor.extra) == direction
    until(sim, lambda: actor.extra["attack_state"] == "recover")
    assert (actor.x-start[0])*direction > 2
    assert sim.score == 960 and actor.extra["contact_grace"] > 0
    for _ in range(75):
        tick(sim)
    assert sim.score == 960 and mob_tilt("garden-glitch", actor.extra) == 0


def test_garden_only_alerts_within_a_third_of_the_logical_screen():
    sim, actor = arena("garden-glitch")
    sim.body = replace(sim.body, x=250)
    for _ in range(20):
        tick(sim)
        assert actor.extra.get("attack_state") != "windup"
    sim.body = replace(sim.body, x=200)
    tick(sim)
    assert actor.extra["attack_state"] == "windup"


@pytest.mark.parametrize("cover", [False, True])
def test_garden_commits_charge_aim_and_respects_cover(cover):
    sim, actor = arena("garden-glitch")
    actor.y = 6
    sim.body = replace(sim.body, x=205)
    if cover:
        for y in range(10):
            sim.tiles[y] = sim.tiles[y][:11] + "#" + sim.tiles[y][12:]
    until(sim, lambda: actor.extra.get("attack_state") == "windup")
    aim = actor.extra["aim_x"], actor.extra["aim_y"]
    if not cover:
        sim.body = replace(sim.body, x=20)
    until(sim, lambda: actor.extra.get("attack_state") == "recover")
    assert (actor.extra["aim_x"], actor.extra["aim_y"]) == aim
    assert sim.score == 1000
    assert not overlapping_tiles(sim.tiles, actor.x*16, actor.y*16-8, 16, 24, SOLID)
    if cover:
        assert actor.x <= 10


@pytest.mark.parametrize("variant", sorted(LASERS))
def test_beams_have_harmless_charge_and_one_hit_per_volley(variant):
    sim, actor = arena(variant)
    poses = set()
    for _ in range(TIMING[variant][0]):
        tick(sim)
        poses.add(mob_pose(variant, sim.tick, extra=actor.extra))
        assert sim.score == 1000 and not sim.enemy_projectiles
    assert {0,1,2,3} <= poses
    tick(sim)
    assert sim.score == 960
    for _ in range(30):
        tick(sim)
    assert sim.score == 960 and not sim.enemy_projectiles


def test_beams_stop_at_cover_and_end_when_the_source_is_converted():
    sim, actor = arena("void-orbiter")
    for y in range(10):
        row = list(sim.tiles[y]); row[12] = "#"; sim.tiles[y] = "".join(row)
    until(sim, lambda: bool(sim.enemy_projectiles))
    assert sim.score == 1000
    assert all(s["end_x"] < 12*16 for s in sim.enemy_projectiles)
    actor.extra["converted"] = True
    sim._tick_enemy_projectiles()
    assert not sim.enemy_projectiles


def test_ray_is_bounded_and_wall_clipped_in_both_directions():
    tiles = ["..........#..........."] * 12
    assert ray_end(tiles, (50,50), (300,50))[0] < 160
    assert ray_end(tiles, (270,50), (20,50))[0] > 176
    assert math.dist((25,25), ray_end(["."*100]*10,(25,25),(300,25))) <= 240


def test_cannonball_has_gravity_and_does_not_home_after_launch():
    sim, actor = arena("lint-launcher")
    until(sim, lambda: bool(sim.enemy_projectiles), shots=False)
    shot = sim.enemy_projectiles[0]
    start = deepcopy(shot)
    sim.body = replace(sim.body, x=360, y=0)
    for n in range(1, 16):
        sim._tick_enemy_projectiles()
        assert shot["vx"] == start["vx"]
        assert shot["y"] == pytest.approx(start["y"] + start["vy"]*n + .18*n*(n-1)/2)
    assert shot["vy"] > start["vy"]


@pytest.mark.parametrize("kind", ["ball", "stamp"])
def test_fast_physical_projectiles_do_not_tunnel_through_cover(kind):
    sim, _ = arena("lint-launcher")
    sim.tiles[5] = "..........#............."
    shot = dict(kind=kind, style="cannonball", x=140., y=88., vx=35., vy=0., radius=3,
                life=40, distance_left=300, gravity=.18)
    assert tick_shot(sim, shot) is False
    assert shot["x"] < 160 and sim.score == 1000


def test_crier_wave_is_wider_and_travels_further_than_justice_voice():
    shots = []
    for variant in ("consensus-crier", "justice-signaler"):
        sim, _ = arena(variant)
        until(sim, lambda: bool(sim.enemy_projectiles), shots=False)
        shots.append(sim.enemy_projectiles[0])
    assert shots[0]["radius"] > shots[1]["radius"]
    assert shots[0]["distance_left"] > shots[1]["distance_left"]
    assert {s["style"] for s in shots} == {"megaphone-wave", "voice-wave"}


@pytest.mark.parametrize("direction", [-1, 1])
def test_crier_projects_slightly_upward_in_both_directions(direction):
    sim, _ = arena("consensus-crier", direction)
    until(sim, lambda: bool(sim.enemy_projectiles), shots=False)
    shot = sim.enemy_projectiles[0]
    assert shot["vx"] * direction > 0 and shot["vy"] < 0
    assert 2 < math.degrees(math.atan2(-shot["vy"], abs(shot["vx"]))) < 6
    assert math.hypot(shot["vx"],shot["vy"]) == pytest.approx(3.1)
    # The pitch is shallow enough that its wide front still threatens a player
    # on the same floor at ordinary encounter distance.
    sim.entities = []
    for _ in range(60):
        sim._tick_enemy_projectiles()
    assert sim.score == 960


def test_offscreen_windup_is_cancelled_and_conversion_prevents_emission():
    sim, actor = arena("goliath-fragment")
    tick(sim)
    sim.cam_x = 600
    for _ in range(70):
        tick(sim)
    assert not sim.enemy_projectiles and actor.extra["attack_state"] == "recover"
    sim.cam_x = 0
    tick(sim)
    actor.extra["converted"] = True
    for _ in range(60):
        tick(sim)
    assert not sim.enemy_projectiles


def test_bureaucrat_locks_a_single_stamp_then_drops_it_under_gravity():
    sim, _ = arena("lint-launcher")
    boss = Entity("boss", 15, 9, extra={"boss":"package-bureaucrat", "ability_cooldown":1, "hp":10})
    sim.entities = [boss]
    sim._tick_boss_behaviors()
    assert BOSS_BEHAVIORS["package-bureaucrat"][2] == "rubber-stamp"
    assert len(sim.enemy_projectiles) == 1
    shot = sim.enemy_projectiles[0]
    x, y = shot["x"], shot["y"]
    sim.body = replace(sim.body, x=30)
    for _ in range(36):
        sim._tick_enemy_projectiles()
        assert (shot["x"],shot["y"]) == (x,y)
        assert sim.score == 1000
    sim._tick_enemy_projectiles()
    assert shot["x"] == x and shot["y"] > y and shot["vy"] > .5
    for _ in range(80):
        sim._tick_enemy_projectiles()
    assert not sim.enemy_projectiles and sim.score == 1000


@pytest.mark.parametrize("variant", sorted(DIRECTED_MOBS))
def test_behavior_replays_are_deterministic_and_projectile_counts_bounded(variant):
    sim, _ = arena(variant)
    clone = deepcopy(sim)
    peak = 0
    for _ in range(360):
        tick(sim); tick(clone)
        peak = max(peak, len(sim.enemy_projectiles))
    assert sim.entities == clone.entities
    assert sim.enemy_projectiles == clone.enemy_projectiles
    assert sim.body == clone.body and sim.score == clone.score
    assert peak <= 2


def test_knockback_interrupts_a_gremlin_attack_without_suspending_it():
    sim, actor = arena("cache-gremlin")
    until(sim, lambda: actor.extra.get("attack_state") == "active")
    for _ in range(9):
        tick(sim)
    assert actor.y < 8
    sim._knockback_side_enemy(actor, -1)
    for _ in range(40):
        tick(sim)
    assert abs(actor.y - 9) < .15
    assert not actor.extra.get("airborne")


def test_wave_front_stops_at_cover_without_ricocheting():
    sim, _ = arena("consensus-crier")
    for y in range(10):
        row = list(sim.tiles[y]);row[12]="#";sim.tiles[y]="".join(row)
    until(sim, lambda: bool(sim.enemy_projectiles), shots=False)
    sim.entities = []
    for _ in range(90):
        sim._tick_enemy_projectiles()
    assert not sim.enemy_projectiles and sim.score == 1000


@pytest.mark.parametrize("variant", ["cow", "llama"])
def test_animals_keep_their_frolic_and_reverse_patrol(variant):
    sim, actor = arena(variant)
    actor.x=11; actor.extra["dir"]=1
    sim._patrol_enemies()
    assert actor.extra["dir"] == -1 and actor.x == 11
    sim._patrol_enemies()
    assert actor.x == 10
    heights=[]
    for _ in range(60):
        tick(sim)
        heights.append(actor.extra["offset_y"])
    assert min(heights) < -8 and max(heights) == 0
    assert not sim.enemy_projectiles


def test_warning_and_active_rendering_are_read_only_and_reuse_cached_stamp():
    import os
    os.environ.setdefault("SDL_VIDEODRIVER","dummy")
    os.environ.setdefault("SDL_AUDIODRIVER","dummy")
    import pygame
    from omega_omarchy.enemy_visuals import attack, warning
    from omega_omarchy.field_effects import _stamp_sprite, _stamp_target
    pygame.init();pygame.display.set_mode((320,180))
    for variant in ("cache-gremlin", "packet-wasp", "consensus-crier", "justice-signaler", "lint-launcher", *sorted(LASERS)):
        sim, actor = arena(variant)
        until(sim, lambda: actor.extra.get("attack_state") == "windup")
        tick(sim,False)
        before=deepcopy(actor)
        surface=pygame.Surface((320,180))
        for scale in (1,2,3,4):
            warning(surface,actor,sim.tick,(0,0),scale)
        assert actor==before
        if variant in {"cache-gremlin", "packet-wasp"}:
            continue
        until(sim, lambda: bool(sim.enemy_projectiles),shots=False)
        shots=deepcopy(sim.enemy_projectiles)
        for shot in sim.enemy_projectiles:
            assert attack(surface,shot,(0,0),1)
        assert sim.enemy_projectiles==shots
    stamp = dict(kind="stamp", x=100, y=62, ground_y=160, warning=24, radius=10)
    for scale in (1, 2, 3):
        surface=pygame.Surface((320*scale,180*scale))
        attack(surface,stamp,(0,0),scale)
    warmed = (_stamp_sprite.cache_info().misses, _stamp_target.cache_info().misses)
    for scale in (1, 2, 3):
        attack(surface,stamp,(0,0),scale)
    assert (_stamp_sprite.cache_info().misses, _stamp_target.cache_info().misses) == warmed
    pygame.quit()


@pytest.mark.parametrize("direction", [-1, 1])
def test_high_flier_alert_fan_stays_below_the_hud(monkeypatch, direction):
    import pygame
    from omega_omarchy.enemy_visuals import warning
    actor = Entity("enemy",8,2,extra={"variant":"garden-glitch", "attack_state":"windup", "attack_facing":direction})
    lines = []
    monkeypatch.setattr(pygame.draw,"line",lambda surf,color,a,b,width: lines.append((a,b)))
    warning(pygame.Surface((960,540)),actor,0,(0,0),3)
    assert len(lines) == 3 and all(y >= 30*3 for line in lines for x,y in line)
