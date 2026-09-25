from copy import deepcopy
from dataclasses import replace
import math

import pytest

from omega_omarchy.enemy_behavior import DIRECTED_MOBS, LASERS, TIMING, origins, ray_end, tick_shot
from omega_omarchy.mob_animation import mob_facing, mob_pose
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
    points = []
    for _ in range(500):
        tick(sim)
        points.append((actor.x, actor.y))
        assert not overlapping_tiles(sim.tiles, actor.x*16+2, actor.y*16-5, 12, 21, SOLID)
    assert max(x for x,y in points) - min(x for x,y in points) > 4
    assert max(y for x,y in points) - min(y for x,y in points) > 2
    assert all(abs(x-8)<3.1 and abs(y-9)<3 for x,y in points)
    assert not sim.enemy_projectiles


def test_wasp_stings_on_an_arc_once_then_returns_toward_home():
    sim, actor = arena("packet-wasp")
    sim.body = replace(sim.body, x=205)
    until(sim, lambda: actor.extra.get("attack_state") == "active")
    start = actor.x, actor.y
    positions = []
    until(sim, lambda: (positions.append((actor.x,actor.y)) or actor.extra.get("attack_state") == "recover"))
    assert min(y for x,y in positions) < start[1]-1
    assert actor.x > start[0]+3
    assert sim.score == 965
    away = abs(actor.x - 8)
    for _ in range(45):
        tick(sim)
    assert abs(actor.x - 8) < away and sim.score == 965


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


def test_warning_and_active_rendering_are_read_only_and_reuse_cached_stamp(monkeypatch):
    import os
    os.environ.setdefault("SDL_VIDEODRIVER","dummy")
    os.environ.setdefault("SDL_AUDIODRIVER","dummy")
    import pygame
    from omega_omarchy.enemy_visuals import attack, warning, _stamp
    pygame.init();pygame.display.set_mode((320,180))
    for variant in ("consensus-crier", "justice-signaler", "lint-launcher", *sorted(LASERS)):
        sim, actor = arena(variant)
        until(sim, lambda: actor.extra.get("attack_state") == "windup")
        tick(sim,False)
        before=deepcopy(actor)
        surface=pygame.Surface((320,180))
        warning(surface,actor,sim.tick,(0,0),1)
        assert actor==before
        until(sim, lambda: bool(sim.enemy_projectiles),shots=False)
        shots=deepcopy(sim.enemy_projectiles)
        for shot in sim.enemy_projectiles:
            assert attack(surface,shot,(0,0),1)
        assert sim.enemy_projectiles==shots
    stamp=dict(kind="stamp",x=100,y=30,ground_y=160,warning=24)
    for scale in (2,3,4):
        surface=pygame.Surface((320*scale,180*scale))
        attack(surface,stamp,(0,0),scale)
    warmed=_stamp.cache_info()
    for scale in (2,3,4):
        attack(surface,stamp,(0,0),scale)
    assert _stamp.cache_info().misses==warmed.misses
    pygame.quit()
