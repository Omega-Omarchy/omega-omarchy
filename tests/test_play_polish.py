from dataclasses import replace

from omega_omarchy.enemy_behavior import STAMP_THROW_GAP, STAMP_WARNING_TICKS, tick_shot
from omega_omarchy.field_effects import stamp_hand_pose
from omega_omarchy.mob_animation import mob_pose
from omega_omarchy.physics import Body, InputState, TILE
from omega_omarchy.sim import BOSS_OPENING_COOLDOWN, BOSS_STAMP_DODGE_TICKS, BOSS_WINDUP_TICKS, Entity, GameSim
from omega_omarchy.traversal_challenges import (
    CRUMBLE_HOLD, CRUMBLE_RETURN, PULSE_PERIOD, PULSE_WARNING, challenge_specs, pulse_state,
)


def flat_game():
    sim = GameSim.new("play-polish-test")
    sim.tiles = ["." * 72 for _ in range(10)] + ["#" * 72 for _ in range(3)]
    sim.chapter_map_palettes = ["corrupted"]
    sim.body = Body(34, 142, 0, 0, True, 7, 0, 1)
    sim.scene = "action"
    sim.item_strength = 100
    return sim


def test_bomb_lobs_and_detonates_on_solid_terrain_but_patch_cable_goes_straight():
    sim = flat_game()
    sim._use_side_item()
    start_y = sim.projectiles[0]["y"]
    for _ in range(14):
        sim._tick_projectiles()
    assert sim.projectiles[0]["y"] < start_y - 20
    for _ in range(25):
        sim._tick_projectiles()
    assert not sim.projectiles
    x, y, _ = sim.bomb_bursts[0]
    assert x > sim.body.x + 110 and 152 < y < 10 * TILE
    assert sim.inventory.count("logic-bomb") == 1

    sim.selected_item = sim.inventory.index("patch-cable")
    sim.attack_timer = 0
    sim._use_side_item()
    start_y = sim.projectiles[0]["y"]
    for _ in range(14):
        sim._tick_projectiles()
    assert sim.projectiles[0]["y"] == start_y
    assert "patch-cable" in sim.inventory


def test_blast_reaches_nearby_targets_and_respects_cover():
    sim = flat_game()
    sim.tiles[8] = "." * 7 + "#" + "." * 64
    primary = Entity("enemy", 5, 8, extra={"hp": 5, "max_hp": 5})
    adjacent = Entity("enemy", 6, 8, extra={"hp": 5, "max_hp": 5})
    behind_wall = Entity("enemy", 8, 8, extra={"hp": 5, "max_hp": 5})
    sim.entities = [primary, adjacent, behind_wall]
    sim._detonate_bomb({"x": 109.0, "y": 136.0, "power": 2}, primary)
    assert primary.extra["hp"] == 3
    assert 3 < adjacent.extra["hp"] < 5
    assert behind_wall.extra["hp"] == 5


def test_challenges_are_deterministic_and_a_relay_can_be_jumped_or_waited_out():
    sim = flat_game()
    sim.tiles[10] = "#" * 29 + "MMMM" + "#" * 39
    before = sim.tiles[:]
    specs = list(challenge_specs(sim.tiles))
    assert set(kind for kind, *_ in specs) == {"pulse-trap", "crumble-platform"}
    assert specs == list(challenge_specs(sim.tiles)) and sim.tiles == before
    kind, x, y, extra = next(spec for spec in specs if spec[0] == "pulse-trap")
    relay = Entity(kind, x, y, extra=extra)
    sim.entities = [relay]
    sim.body = replace(sim.body, x=x * TILE + 5)
    relay.extra["clock"] = PULSE_PERIOD - PULSE_WARNING
    sim._tick_route_challenges()
    assert pulse_state(relay.extra["clock"]) == "warning" and sim.player_bs == 0
    relay.extra["clock"] = PULSE_PERIOD - 1
    sim._tick_route_challenges()
    sim._tick_route_challenges()
    assert sim.player_bs == 8
    relay.extra.update(clock=PULSE_PERIOD - 1, hit=False)
    sim.body = replace(sim.body, y=116)
    sim._tick_route_challenges()
    assert sim.player_bs == 8


def test_foothold_supports_a_landing_then_collapses_and_rebuilds():
    sim = flat_game()
    sim.tiles[10] = "#" * 29 + "MMMM" + "#" * 39
    kind, x, y, extra = next(spec for spec in challenge_specs(sim.tiles) if spec[0] == "crumble-platform")
    platform = Entity(kind, x, y, extra=extra)
    sim.entities = [platform]
    sim.body = replace(sim.body, x=x * TILE + 6, y=y * TILE - sim.body.height + 3, on_ground=False, vy=4)
    previous = replace(sim.body, y=sim.body.y - 4)
    assert sim._resolve_traversal_platforms(previous) is platform
    assert sim.body.on_ground and sim.body.feet[1] == y * TILE
    for _ in range(CRUMBLE_HOLD):
        sim.step(InputState())
    assert platform.extra["down"] == CRUMBLE_RETURN
    sim.body = replace(sim.body, y=sim.body.y + 3, on_ground=False, vy=4)
    assert sim._resolve_traversal_platforms(previous) is None
    assert not sim.body.on_ground
    for _ in range(CRUMBLE_RETURN):
        sim._tick_route_challenges()
    sim._resolve_traversal_platforms(previous)
    assert sim.body.on_ground and sim.body.feet[1] == y * TILE


def test_foothold_preserves_strain_until_the_player_lands_on_it_again():
    sim = flat_game()
    sim.tiles[10] = "#" * 29 + "MMMM" + "#" * 39
    kind, x, y, extra = next(spec for spec in challenge_specs(sim.tiles) if spec[0] == "crumble-platform")
    platform = Entity(kind, x, y, extra=extra)
    sim.entities = [platform]
    sim.body = replace(sim.body, x=x * TILE + 6, y=y * TILE - sim.body.height)
    for _ in range(CRUMBLE_HOLD - 2):
        sim.step(InputState())
    assert platform.extra["strain"] == CRUMBLE_HOLD - 2

    sim.step(InputState(jump=True, jump_pressed=True))
    assert not sim.body.on_ground and platform.extra["strain"] == CRUMBLE_HOLD - 2
    sim.body = replace(sim.body, x=(x + 4) * TILE, y=10 * TILE - sim.body.height, vx=0, vy=0, on_ground=True)
    for _ in range(CRUMBLE_HOLD + CRUMBLE_RETURN):
        sim.step(InputState())
    assert platform.extra.get("down", 0) == 0
    assert platform.extra["strain"] == CRUMBLE_HOLD - 2

    sim.body = replace(sim.body, x=x * TILE + 6, y=y * TILE - sim.body.height - 3, vy=4, on_ground=False)
    sim.step(InputState())
    assert platform.extra.get("down", 0) == 0
    sim.step(InputState())
    assert platform.extra["down"] == CRUMBLE_RETURN


def test_bureaucrat_telegraphs_a_staggered_third_throw_and_mobs_react_to_hit():
    sim = flat_game()
    sim.body = replace(sim.body, x=160)
    boss = Entity("boss", 14, 9, extra={"boss": "package-bureaucrat", "ability_cooldown": BOSS_WINDUP_TICKS + 1})
    sim.entities = [boss]
    sim._tick_boss_behaviors()
    assert boss.extra["ability_windup"] == BOSS_WINDUP_TICKS and not sim.enemy_projectiles
    for count in (0, 1, 2):
        sim.enemy_projectiles.clear()
        boss.extra.update(ability_cooldown=1, ability_count=count)
        sim._tick_boss_behaviors()
        shots = sim.enemy_projectiles
        assert len(shots) == (2 if count == 2 else 1)
        assert all(shot["kind"] == "stamp" for shot in shots)
    assert sim.enemy_projectiles[0]["x"] < sim.body.center[0] < sim.enemy_projectiles[1]["x"]
    assert [shot["warning"] for shot in shots] == [STAMP_WARNING_TICKS, STAMP_WARNING_TICKS + STAMP_THROW_GAP]
    volley = sim.stamp_volley
    assert volley.launches == ((shots[0]["x"], 0), (shots[1]["x"], STAMP_THROW_GAP))
    assert stamp_hand_pose(volley, volley.tick) == "release"
    assert stamp_hand_pose(volley, volley.tick + STAMP_THROW_GAP - 1) == "raise"
    assert stamp_hand_pose(volley, volley.tick + STAMP_THROW_GAP) == "release"
    assert stamp_hand_pose(volley, volley.tick + STAMP_THROW_GAP + 5) == ""

    mob = Entity("enemy", 10, 9, extra={"variant": "cache-gremlin", "hp": 5, "max_hp": 5})
    assert sim._damage_side_enemy(mob, 1)
    assert mob_pose("cache-gremlin", sim.tick, extra=mob.extra) == 2
    assert mob_pose("cache-gremlin", sim.tick, extra=mob.extra, acting=False) == 0


def test_three_stamp_opening_and_precision_assist_shortcut():
    for enter_early in (False, True):
        sim = flat_game()
        gate = Entity("boss-gate", 10, 9, extra={"boss": "package-bureaucrat"})
        boss = Entity("boss", 14, 9, extra={"boss": "package-bureaucrat"})
        sim.entities = [gate, boss]
        sim.body = replace(sim.body, x=12 * TILE)

        sim.step(InputState())
        assert gate.extra["state"] == "closing"
        assert sim._boss_in_debate_range(boss) and sim.scene == "action"
        assert not boss.extra.get("ability_count")
        if enter_early:
            sim.step(InputState(interact=True))
            assert sim.scene == "action"
            sim.accessibility.precision_assist = True
            sim.step(InputState(interact=True))
            assert sim.scene == "turn"
            assert not boss.extra.get("ability_count")
            continue

        for _ in range(BOSS_OPENING_COOLDOWN - 1):
            sim.step(InputState())
        assert sim.scene == "action"
        assert boss.extra["ability_count"] == 1
        assert sim.enemy_projectiles[0]["kind"] == "stamp"
        for _ in range(240):
            if boss.extra["ability_count"] == 3:
                break
            sim.step(InputState())
        assert boss.extra["ability_count"] == 3
        for _ in range(BOSS_STAMP_DODGE_TICKS + STAMP_THROW_GAP - 1):
            sim.step(InputState())
        assert sim.scene == "action"
        sim.step(InputState())
        assert sim.scene == "turn"


def test_stamp_leaves_ink_at_its_landing_plane_and_sparks_against_a_wall():
    sim = flat_game()
    ground = 10 * TILE
    falling = dict(kind="stamp", x=160, y=ground-12, vx=0, vy=4, radius=10, ground_y=ground)
    assert tick_shot(sim, falling) is False
    assert sim.stamp_impacts == [(160, ground, sim.tick)]

    sim.tiles[4] = "." * 10 + "#" + "." * 61
    sim.stamp_impacts.clear()
    blocked = dict(kind="stamp", x=156, y=4*TILE, vx=0, vy=2, radius=10, ground_y=ground)
    assert tick_shot(sim, blocked) is False
    assert not sim.stamp_impacts
    assert sim.particles
