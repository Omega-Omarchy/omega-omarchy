from __future__ import annotations

import os
from dataclasses import replace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from omega_omarchy.enemy_behavior import DIRECTED_MOBS, TIMING
from omega_omarchy.physics import Body, InputState, TILE, spawn_body
from omega_omarchy.reachability import validate_level
from omega_omarchy.render import Renderer
from omega_omarchy.sim import EDIT_PALETTE, Entity, GameSim
from omega_omarchy.traversal_challenges import (
    CONVEYOR_SPEED,
    CROSSWIND_PERIOD,
    PHASE_PERIOD,
    PHASE_SOLID,
    PHASE_WARNING,
    SPARK_PERIOD,
    SPARK_WARNING,
    phase_state,
    spark_state,
)


def flat_sim() -> GameSim:
    sim = GameSim.new("world-ots-test")
    sim.tiles = ["." * 60 for _ in range(10)] + ["#" * 60 for _ in range(3)]
    sim.chapter_map_palettes = ["corrupted"]
    sim.body = Body(80.0, 142.0, 0.0, 0.0, True, 7, 0, 1)
    sim.scene = "action"
    sim.cam_x = 0.0
    sim.cam_y = 0.0
    sim.score = 1000
    sim.item_strength = 100
    return sim


def test_detractabot_uses_directed_staggered_two_beat_heckle_burst():
    assert "detractabot" in DIRECTED_MOBS
    sim = flat_sim()
    bot = Entity("enemy", 10, 9, extra={"variant": "detractabot", "behavior": "shoot", "hp": 3, "max_hp": 3, "cooldown": 1, "dir": -1})
    sim.entities = [bot]
    sim.tick += 1
    sim._tick_enemy_behaviors()
    assert bot.extra["attack_state"] == "windup" and not sim.enemy_projectiles
    for _ in range(TIMING["detractabot"][0]):
        sim.tick += 1
        sim._tick_enemy_behaviors()
    assert len(sim.enemy_projectiles) == 1
    assert sim.enemy_projectiles[0]["style"] == "heckle-wave"
    for _ in range(10):
        sim.tick += 1
        sim._tick_enemy_behaviors()
    assert len(sim.enemy_projectiles) == 2


def test_firewall_sentinel_blocks_frontal_hits_but_yields_to_flank_bomb_and_parry():
    sim = flat_sim()
    sentinel = Entity("enemy", 8, 9, extra={"variant": "firewall-sentinel", "behavior": "shoot", "hp": 4, "max_hp": 4, "dir": -1})
    sim.entities = [sentinel]

    # Player in front (left of left-facing sentinel): frontal hit is blocked.
    sim.body = replace(sim.body, x=6 * TILE, facing=1)
    assert sim._damage_side_enemy(sentinel, 2) is False
    assert sentinel.extra["hp"] == 4
    assert sentinel.extra.get("shield_flash", 0) > 0

    # Parried rebuttal pierces the frontal shield.
    assert sim._damage_side_enemy(sentinel, 1, pierce_shield=True) is True
    assert sentinel.extra["hp"] == 3

    # Logic Bomb bypasses the frontal shield.
    assert sim._damage_side_enemy(sentinel, 1, item="logic-bomb") is True
    assert sentinel.extra["hp"] == 2

    # Flanking from behind (right of left-facing sentinel) deals full damage.
    sim.body = replace(sim.body, x=10 * TILE, facing=-1)
    assert sim._damage_side_enemy(sentinel, 1) is True
    assert sentinel.extra["hp"] == 1


def test_linker_drone_tethers_ally_and_halves_damage_until_disrupted():
    sim = flat_sim()
    drone = Entity("enemy", 9, 7, extra={"variant": "linker-drone", "behavior": "fly-shoot", "hp": 2, "max_hp": 2, "cooldown": 90})
    ally = Entity("enemy", 10, 9, extra={"variant": "cache-gremlin", "behavior": "jump", "hp": 4, "max_hp": 4, "cooldown": 90})
    sim.entities = [drone, ally]
    sim.tick += 1
    sim._tick_enemy_behaviors()
    assert drone.extra.get("tether_target") == 1
    assert sim._is_tethered(ally) is True

    # Damage against tethered ally is halved.
    sim._damage_side_enemy(ally, 2.0)
    assert ally.extra["hp"] == 3.0

    # Converting the Linker Drone breaks the tether and restores full damage.
    drone.extra["converted"] = True
    assert sim._is_tethered(ally) is False
    sim._damage_side_enemy(ally, 2.0)
    assert ally.extra["hp"] == 1.0


def test_phase_platform_supports_solid_and_warning_then_drops_on_ghost():
    sim = flat_sim()
    plat = Entity("phase-platform", 5, 7, extra={"width": 3, "clock": 0})
    sim.entities = [plat]
    sim.body = Body(86.0, 7 * TILE - 18.0 + 2.0, 0.0, 3.0, False, 0, 0, 1)
    prev = replace(sim.body, y=sim.body.y - 3.0)
    assert phase_state(0) == "solid"
    assert sim._resolve_traversal_platforms(prev) is plat
    assert sim.body.on_ground

    # Ghost phase passes through cleanly.
    plat.extra["clock"] = PHASE_SOLID + PHASE_WARNING + 5
    assert phase_state(plat.extra["clock"]) == "ghost"
    sim.body = Body(86.0, 7 * TILE - 18.0 + 2.0, 0.0, 3.0, False, 0, 0, 1)
    assert sim._resolve_traversal_platforms(prev) is None


def test_conveyor_deck_pushes_standing_player_without_wall_clipping():
    sim = flat_sim()
    belt = Entity("conveyor-deck", 4, 10, extra={"width": 4, "dir": 1, "speed": CONVEYOR_SPEED})
    sim.entities = [belt]
    sim.body = Body(80.0, 10 * TILE - 18.0, 0.0, 0.5, True, 7, 0, 1)
    prev = replace(sim.body, y=sim.body.y - 1.0)
    before_x = sim.body.x
    assert sim._resolve_traversal_platforms(prev) is belt
    assert sim.body.x == pytest.approx(before_x + CONVEYOR_SPEED)


def test_spark_emitter_warns_drops_parryable_spark_and_retires_when_covered():
    sim = flat_sim()
    sim.tiles[5] = "." * 5 + "===" + "." * 52
    emitter = Entity("spark-emitter", 6, 5, extra={"clock": SPARK_PERIOD - SPARK_WARNING - 1})
    sim.entities = [emitter]
    sim._tick_route_challenges()
    assert spark_state(emitter.extra["clock"]) == "warning"

    emitter.extra["clock"] = SPARK_PERIOD - 1
    sim._tick_route_challenges()
    assert len(sim.enemy_projectiles) == 1
    spark = sim.enemy_projectiles[0]
    assert spark["kind"] == "spark"

    # Kick Rebuttal can parry falling sparks!
    spark["x"] = sim.body.feet[0] + 12.0
    spark["y"] = sim.body.feet[1] - 12.0
    sim._side_attack()
    assert sim.rebuttals == 1
    assert not sim.enemy_projectiles

    # Placing a solid tile beneath the emitter retires it.
    sim.tiles[6] = "." * 6 + "#" + "." * 53
    sim._tick_route_challenges()
    assert not emitter.alive


def test_horizontal_crosswind_pushes_player_and_sliding_halves_drag():
    sim = flat_sim()
    gust = Entity(
        "wind-column", 3, 6,
        extra={"width": 10, "height": 4, "axis": "horizontal", "dir": 1, "strength": 0.42,
               "period": CROSSWIND_PERIOD, "activeTicks": 90, "warningTicks": 32, "phase": 0},
    )
    sim.entities = [gust]
    sim.tick = 10  # active phase

    sim.body = Body(80.0, 142.0, 0.0, 0.0, True, 7, 0, 1, sliding=False)
    sim._apply_crosswinds()
    standing_vx = sim.body.vx
    assert standing_vx == pytest.approx(0.42)

    sim.body = Body(80.0, 142.0, 0.0, 0.0, True, 7, 0, 1, sliding=True)
    sim._apply_crosswinds()
    assert 0.0 < sim.body.vx < standing_vx * 0.6


def test_chapter_one_pacing_warden_vault_and_six_chapter_signatures():
    for seed in ("omega-fixture-1", "fork-in-the-road", "penguin-parade"):
        sim = GameSim.from_play_now(seed)
        ch = sim.world.chapters[0]
        report = validate_level(ch["tiles"], require_logo=False)
        assert report["ok"] and report["bossReachableWithoutRare"]
        assert ch["attempt"] == 0
        enemies = [e for e in sim.entities if e.kind == "enemy"]
        assert len(enemies) >= 8, (seed, len(enemies))
        assert any(e.extra.get("warden") for e in enemies), seed
        assert any(e.kind == "gate" for e in sim.entities), seed
        assert any(e.kind == "conveyor-deck" for e in sim.entities), seed

    # Verify chapter signatures across all 6 chapters.
    sim = GameSim.from_play_now("omega-fixture-1")
    seen_kinds = set()
    has_crosswind = False
    for idx in range(len(sim.world.chapters)):
        sim._load_chapter(idx)
        seen_kinds.update(e.kind for e in sim.entities)
        if any(e.kind == "wind-column" and e.extra.get("axis") == "horizontal" for e in sim.entities):
            has_crosswind = True
    assert {"pulse-trap", "crumble-platform", "conveyor-deck", "phase-platform", "spark-emitter", "gate"} <= seen_kinds
    assert has_crosswind


def test_edit_bonuses_need_a_cache_and_a_newly_blocked_sightline():
    sim = flat_sim()
    sim.original_tiles = list(sim.tiles)
    sim.edit_start = (5, 9)
    sim.edit_goal_ready = True
    sim.entities = [Entity("enemy", 13, 9, extra={"variant": "firewall-sentinel"}),
                    Entity("enemy", 11, 9, extra={"variant": "cache-gremlin"})]
    sim.edit_ops = [{"op": "place", "x": 8, "y": 8, "tile": "#"},
                    {"op": "place", "x": 7, "y": 7, "tile": "^"}]
    summary = sim.edit_tactical_summary()
    assert not summary["clean_patch"] and not summary["kinetic_route"]
    assert summary["cover_blocks"] == 0
    sim.edit_ops[0]["y"] = 9
    assert sim.edit_tactical_summary()["cover_blocks"] == 1
    sim.original_tiles[9] = "." * 10 + "#" + "." * 49
    assert sim.edit_tactical_summary()["cover_blocks"] == 0


def test_ots_edit_palette_tactical_payoffs_and_par_bonuses():
    assert EDIT_PALETTE == ("=", "L", "^", "#", "D")
    sim = GameSim.from_play_now("omega-fixture-1")
    tiles = ["." * 30 for _ in range(12)] + ["....S....................X....", "#" * 30]
    sim.tiles = list(tiles)
    sim.original_tiles = list(tiles)
    sim.chapter_map_tiles = [sim.tiles]
    sim.chapter_map_originals = [list(tiles)]
    sim.chapter_map_upper = [{}]
    relay = Entity("pulse-trap", 8, 13, extra={"clock": 10})
    foe = Entity("enemy", 14, 12, extra={"variant": "lint-launcher", "hp": 3, "max_hp": 3, "dir": -1})
    sim.entities = [relay, foe]
    sim.map_index = 0
    sim.world.chapters[0] = {**sim.chapter, "tiles": list(tiles), "width": 30, "height": 14}
    sim.body = spawn_body(tiles)
    sim.cam_x, sim.cam_y = 0, 48
    sim.player_bs = 20
    sim._begin_flight()
    sim._enter_edit()

    # Cycle through all 5 palette tiles.
    for expected in range(1, 5):
        sim._step_edit(InputState(turn_pressed=True))
        assert sim.edit_tile_index == expected

    # Insulate the pulse-trap by placing a cover block above it, and block foe sightline with `#`.
    sim.edit_ops = [
        {"op": "place", "x": 8, "y": 12, "tile": "#"},
        {"op": "place", "x": 10, "y": 12, "tile": "#"},
        {"op": "place", "x": 11, "y": 12, "tile": "D"},
    ]
    assert sim._refresh_edit_preview()
    summary = sim.edit_tactical_summary()
    assert summary["insulated_hazards"] == 1
    assert summary["cover_blocks"] == 1

    before_bs = sim.player_bs
    before_strength = sim.item_strength
    sim._seal_edit()
    assert sim.scene == "flight"
    assert sim.player_bs < before_bs
    assert sim.item_strength > before_strength


@pytest.mark.parametrize("fidelity", ["sixteen-bit", "high", "ultra"])
def test_new_mobs_hazards_and_enhanced_ots_render_cleanly(fidelity):
    pygame.init()
    pygame.display.set_mode((320, 180))
    sim = GameSim.from_play_now("omega-fixture-1")
    sim.set_presentation(fidelity=fidelity, display="clean")
    renderer = Renderer()

    assert sim.body is not None
    tx = int(sim.body.x // TILE)
    ty = int(sim.body.y // TILE)
    sentinel = Entity("enemy", tx + 4, ty, extra={"variant": "firewall-sentinel", "hp": 4, "max_hp": 4, "dir": -1, "shield_flash": 6})
    drone = Entity("enemy", tx + 5, ty - 2, extra={"variant": "linker-drone", "hp": 2, "max_hp": 2, "tether_target": len(sim.entities)})
    sim.entities.extend([
        sentinel,
        drone,
        Entity("phase-platform", tx + 2, ty - 3, extra={"width": 3, "clock": PHASE_SOLID + 5}),
        Entity("conveyor-deck", tx + 1, ty + 1, extra={"width": 4, "dir": 1, "speed": CONVEYOR_SPEED}),
        Entity("spark-emitter", tx + 3, ty - 4, extra={"clock": SPARK_PERIOD - 10}),
        Entity("wind-column", tx, ty - 3, extra={"width": 8, "height": 4, "axis": "horizontal", "dir": 1, "period": 210, "activeTicks": 90, "warningTicks": 32, "phase": 0}),
    ])
    sim.enemy_projectiles.append(
        {"kind": "spark", "style": "glitch-spark", "x": (tx + 3.5) * TILE, "y": (ty - 2) * TILE, "vx": 0.0, "vy": 1.2, "radius": 3.5, "life": 40, "distance_left": 120}
    )
    frame_action = renderer.frame(sim)
    assert frame_action.get_width() > 0

    # Render overhauled OTS mode with reachability overlay and threat markers.
    sim._begin_flight()
    sim._enter_edit()
    sim.edit_new_reachable = {(tx + 2, ty - 2), (tx + 3, ty - 2)}
    frame_ots = renderer.frame(sim)
    assert frame_ots.get_width() > 0
    pygame.quit()
