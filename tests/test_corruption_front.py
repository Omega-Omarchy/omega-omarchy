from dataclasses import replace
from copy import deepcopy

import pygame
import pytest

from omega_omarchy.corruption import (
    FRONT_SPEED, GRACE_TICKS, NUDGE_EDGE_WIDTH, PICKUP_FADE_TICKS, WARNING_TICKS,
    CorruptionFront, pickup_visible, safe_nudge,
)
from omega_omarchy.physics import TILE, Body, InputState
from omega_omarchy.render import Renderer
from omega_omarchy.sim import Entity, GameSim


def ground(glyph="#"):
    return ["." * 30] * 5 + [glyph * 30] + ["#" * 30]


def standing(x=32, **changes):
    return replace(Body(x, 5 * TILE - 18, 0, 0, True, 0, 0, 1), **changes)


@pytest.fixture(scope="module")
def template():
    return GameSim.from_play_now()


@pytest.fixture
def sim(template):
    game = deepcopy(template)
    game.tiles = ground()
    game.original_tiles = list(game.tiles)
    game.entities = []
    game.chapter_map_tiles[0] = game.tiles
    game.chapter_map_entities[0] = game.entities
    game.body = standing()
    game.corruption_front = CorruptionFront(0, 300, GRACE_TICKS)
    return game


def test_front_grace_speed_limit_and_single_warning():
    front = CorruptionFront(-320, 20)
    warnings = []
    for _ in range(GRACE_TICKS):
        if front.advance():
            warnings.append(front.elapsed)
    assert warnings == [GRACE_TICKS - 300]
    assert front.x == -320
    front.advance(0.75)
    assert front.x == pytest.approx(-320 + FRONT_SPEED * 0.75)
    for _ in range(900):
        front.advance()
    assert front.x == 20


def test_safe_grounded_push_and_stationary_obstacle():
    body = standing()
    assert safe_nudge(ground(), body, body.x + .5).x > body.x
    rows = ground()
    rows[3] = rows[3][:3] + "#" + rows[3][4:]
    body = standing(x=3 * TILE - 10)
    assert safe_nudge(rows, body, body.x + .5) == body


@pytest.mark.parametrize("overlap", [NUDGE_EDGE_WIDTH + .01, 5, 10, 100])
def test_field_interior_does_not_nudge_even_on_clear_ground(overlap):
    body = standing()
    assert safe_nudge(ground(), body, body.x + overlap) == body


def test_deliberate_leftward_movement_is_not_opposed_at_the_edge():
    body = standing(vx=-.18)
    assert safe_nudge(ground(), body, body.x + .5) == body


@pytest.mark.parametrize("glyph", ["M", ".", "^", "L"])
def test_push_stops_before_unsupported_or_hazardous_footprint(glyph):
    rows = ground()
    rows[5] = rows[5][:3] + glyph + rows[5][4:]
    body = standing(x=3 * TILE - 10 - .5)
    assert safe_nudge(rows, body, body.x + .5) == body
    for _ in range(40):
        body = safe_nudge(rows, body, body.x + .5)
    assert body.x == 3 * TILE - 10 - .5


@pytest.mark.parametrize("changes", [{"on_ground": False, "vy": -3}, {"on_ladder": True},
    {"sliding": True}, {"crouching": True}, {"rushing": True}, {"ladder_sliding": True}])
def test_nudge_preserves_jump_climb_slide_and_rush(changes):
    body = standing(**changes)
    assert safe_nudge(ground(), body, body.x + .5) == body


@pytest.mark.parametrize("in_pit", [False, True])
def test_front_uses_exact_pit_penalty_without_double_counting(sim, in_pit):
    baseline = deepcopy(sim)
    baseline.corruption_front = None
    for game in (baseline, sim):
        game.score = 500
        game.body = replace(game.body, y=5 * TILE, on_ground=False, vy=4)
    baseline.tiles = ground("M")
    sim.tiles = ground("M" if in_pit else ".")
    sim.corruption_front.x = sim.body.x + 20
    sim.corruption_front.elapsed += 1
    for tick in range(24):
        baseline.tick = sim.tick = tick
        baseline._tick_corruption_pit()
        sim._tick_corruption_pit()
    assert (sim.score, sim.player_bs, sim.flash_kind, sim.flash_ticks, sim.body.vy,
            sim.sfx, sim.messages) == (
        baseline.score, baseline.player_bs, baseline.flash_kind, baseline.flash_ticks,
        baseline.body.vy, baseline.sfx, baseline.messages)
    assert sim.score == 460 and sim.player_bs == 4
    sim.body = replace(sim.body, x=sim.corruption_front.x + 1)
    sim.tiles = ground()
    sim._tick_corruption_pit()
    assert sim.pit_exposure_ticks == 0


def test_wall_overtakes_a_ledge_without_pushing_player_in_and_jump_still_works(sim):
    rows = ground()
    rows[5] = "#" * 3 + "M" * 3 + "#" * 24
    sim.tiles = rows
    sim.body = standing(x=3 * TILE - 11)
    sim.score = 1000
    sim.corruption_front.x = sim.body.x - 1
    sim.corruption_front.elapsed += 1
    before = sim.body
    for _ in range(90):
        sim.step(InputState())
    assert sim.body.x == before.x
    assert sim.body.y == pytest.approx(before.y, abs=1e-6)
    assert sim.body.on_ground and sim.corruption_front.x > sim.body.x + sim.body.width
    assert sim.player_bs > 0 and sim.score < 1000
    sim.step(InputState(right=True, jump=True, jump_pressed=True))
    assert not sim.body.on_ground and sim.body.y < before.y and sim.body.x > before.x


def test_idle_on_safe_ground_is_carried_without_corruption_damage(sim):
    sim.corruption_front.x = sim.body.x - 1
    sim.corruption_front.elapsed += 1
    original_x = sim.body.x
    for _ in range(90):
        sim.step(InputState())
    assert sim.body.x > original_x + 40
    assert sim.body.x > sim.corruption_front.x and sim.player_bs == 0


def test_engulfed_idle_player_is_not_carried_and_can_move_backwards(sim):
    sim.body = standing(x=200)
    sim.corruption_front.x = sim.body.x + sim.body.width + 8
    sim.corruption_front.elapsed += 1
    original_x = sim.body.x
    for _ in range(60):
        sim.step(InputState())
    assert sim.body.x == original_x and sim.player_bs > 0
    for _ in range(12):
        sim.step(InputState(left=True))
    assert sim.body.x < original_x


def test_stationary_warning_field_still_has_pit_effects_and_pickup_expiry(sim):
    sim.corruption_front.x = sim.body.x + sim.body.width + 8
    sim.corruption_front.elapsed = GRACE_TICKS - WARNING_TICKS
    pickup = Entity("penguin", 0, 4, extra={"corruption_age": PICKUP_FADE_TICKS - 1})
    sim.entities.append(pickup)
    position = sim.body.x
    edge = sim.corruption_front.x
    for _ in range(12):
        sim.step(InputState())
    assert sim.body.x == position and sim.corruption_front.x == edge
    assert sim.player_bs == 2
    assert not pickup.alive and pickup.extra["corruption_lost"]


def test_front_also_uses_pit_companion_corruption(sim):
    baseline = deepcopy(sim)
    baseline.corruption_front = None
    for game in (baseline, sim):
        game.tiles = ground("M")
        game.body = replace(game.body, x=35, y=5 * TILE, on_ground=False)
        game.converted = ["justice-signaler"]
        game.entities = [Entity("enemy", 2, 4, extra={"variant": "justice-signaler",
                                                     "companion": True, "converted": True})]
    sim.corruption_front.x = 90
    sim.corruption_front.elapsed += 1
    for tick in range(240):
        baseline.tick = sim.tick = tick
        baseline._tick_corruption_pit()
        sim._tick_corruption_pit()
    assert sim.entities == baseline.entities
    assert sim.converted == baseline.converted == []
    assert sim.entities[0].extra["pit_trapped"]


def test_warning_pickups_are_collectible_then_expire_without_reward(sim):
    sim.corruption_front.x = 80
    pickup = Entity("penguin", 2, 4)
    safe_pickup = Entity("item", 10, 4, extra={"item": "logic-bomb"})
    block = Entity("omega-block", 2, 3)
    sim.entities.extend([pickup, safe_pickup, block])
    for _ in range(PICKUP_FADE_TICKS - 1):
        sim._tick_corruption_front(0)
    assert pickup.alive
    assert pickup.extra["corruption_age"] == PICKUP_FADE_TICKS - 1
    sim._tick_corruption_front(0)
    assert not pickup.alive and pickup.extra["corruption_lost"]
    assert sim.score == sim.penguins == 0
    assert safe_pickup.alive and block.alive
    second = Entity("penguin", sim.body.x / TILE, 4, extra={"corruption_age": 10})
    sim.entities.append(second)
    sim.step(InputState())
    assert not second.alive and not second.extra.get("corruption_lost")
    assert sim.penguins == 1


def test_blink_accelerates_and_reduced_motion_stays_visible():
    transitions = []
    for start in (0, PICKUP_FADE_TICKS // 3, PICKUP_FADE_TICKS * 2 // 3):
        frames = [pickup_visible(t) for t in range(start, start + 60)]
        transitions.append(sum(a != b for a, b in zip(frames, frames[1:])))
    assert transitions[0] < transitions[1] < transitions[2]
    assert all(pickup_visible(t, reduced_motion=True) for t in range(PICKUP_FADE_TICKS))


@pytest.mark.parametrize("boss", [False, True])
def test_pause_and_turn_based_combat_freeze_wall_and_pickup_timer(sim, boss):
    pickup = Entity("penguin", 0, 4, extra={"corruption_age": 25})
    sim.entities.append(pickup)
    before = replace(sim.corruption_front)
    sim.step(InputState(pause=True))
    for _ in range(30):
        sim.step(InputState())
    assert sim.corruption_front == before and pickup.extra["corruption_age"] == 25
    sim.step(InputState(pause=True))
    enemy = Entity("boss" if boss else "enemy", 10, 4,
                   extra={"boss": "package-bureaucrat", "variant": "cache-gremlin"})
    sim._begin_combat(enemy, boss=boss)
    for _ in range(30):
        sim.step(InputState())
    assert sim.corruption_front == before and pickup.extra["corruption_age"] == 25


def test_secret_return_freezes_parent_and_other_chapters_have_no_front():
    game = GameSim.from_play_now()
    game.corruption_front.elapsed = GRACE_TICKS + 20
    game.corruption_front.x = 10
    before = replace(game.corruption_front)
    position = (game.body.x, game.body.y)
    game._enter_secret_level()
    assert game.active_corruption_front is None
    for _ in range(25):
        game.step(InputState())
    assert game.corruption_front == before
    game._retry_checkpoint()
    assert game.corruption_front == before
    game._leave_secret_level()
    assert game.corruption_front == before
    assert (game.body.x, game.body.y) == position
    game._load_chapter(1)
    assert game.corruption_front is None


def test_front_crosses_sealed_boss_gate_and_entire_arena(template):
    game = deepcopy(template)
    gate = next(e for e in game.entities if e.kind == "boss-gate")
    assert game.corruption_front.limit == len(game.tiles[0]) * TILE
    game.corruption_front.elapsed = GRACE_TICKS + 1
    game.corruption_front.x = gate.x * TILE - 20 * TILE
    game.body = replace(game.body, x=(gate.x + 1) * TILE + 1)
    game._tick_boss_gates()
    assert game.boss_checkpoint is not None
    for _ in range(630):
        game._tick_corruption_front(1)
    assert game.corruption_front.x > (gate.x + 1) * TILE
    boss = next(e for e in game.entities if e.kind == "boss")
    while game.corruption_front.x < game.corruption_front.limit:
        game._tick_corruption_front(1)
    assert game.corruption_front.x > boss.x * TILE
    for _ in range(12):
        game._tick_corruption_pit()
    assert game.player_bs == 2


def test_field_boss_combat_keeps_front_moving(template):
    game = deepcopy(template)
    game.dev_warp("corruption-boss")
    gate = next(e for e in game.entities if e.kind == "boss-gate")
    assert game.body.x > (gate.x + 1) * TILE and game.boss_checkpoint is not None
    boss = next(e for e in game.entities if e.kind == "boss")
    boss.extra.update(field_fight_ticks=500, ability_cooldown=500)
    before = replace(game.corruption_front)
    for _ in range(60):
        game.step(InputState())
    assert game.scene == "action"
    assert game.corruption_front.elapsed == before.elapsed + 60
    assert game.corruption_front.x == pytest.approx(before.x + FRONT_SPEED * 60)


@pytest.mark.parametrize("attack", [False, True])
def test_real_time_encounter_shares_corruption_damage_and_pickup_expiry(sim, attack):
    sim.body = standing(x=len(sim.tiles[0]) * TILE - sim.body.width)
    sim.corruption_front.x = sim.corruption_front.limit = len(sim.tiles[0]) * TILE
    sim.corruption_front.elapsed += 1
    sim.score = 500
    sim.player_bs = 20
    sim._begin_combat(Entity("boss", 20, 4, extra={"boss": "package-bureaucrat"}), boss=True)
    sim.combat = replace(sim.combat, mode="action")
    sim.scene = "action"
    pickup = Entity("penguin", 0, 4, extra={"corruption_age": PICKUP_FADE_TICKS - 1})
    sim.entities.append(pickup)
    baseline = deepcopy(sim)
    baseline.corruption_front = None
    for tick in range(12):
        inp = InputState(action_pressed=attack and tick == 11)
        sim.step(inp)
        baseline.step(inp)
    assert sim.combat.player.bs == sim.player_bs == baseline.player_bs + 2
    assert sim.score == 480 and not pickup.alive and pickup.extra["corruption_lost"]
    assert sim.corruption_front.elapsed == GRACE_TICKS + 13


def test_engulfed_real_time_boss_encounter_can_trigger_recovery(sim):
    sim.body = standing(x=len(sim.tiles[0]) * TILE - sim.body.width)
    sim.corruption_front.x = sim.corruption_front.limit = len(sim.tiles[0]) * TILE
    sim.corruption_front.elapsed += 1
    sim.player_bs = 98
    sim._begin_combat(Entity("boss", 20, 4, extra={"boss": "package-bureaucrat"}), boss=True)
    sim.combat = replace(sim.combat, mode="action")
    sim.scene = "action"
    for _ in range(12):
        sim.step(InputState())
    assert sim.scene == "recovery" and sim.combat is None and sim.player_bs == 100


def test_engulfed_arena_retry_restarts_front_behind_checkpoint_and_keeps_losses(template):
    game = deepcopy(template)
    game.dev_warp("boss")
    gate = next(e for e in game.entities if e.kind == "boss-gate")
    game.body = replace(game.body, x=(gate.x + 1) * TILE + 1)
    game._tick_boss_gates()
    pickup = next(e for e in game.entities if e.kind == "penguin")
    pickup.alive = False
    pickup.extra.update(corruption_age=PICKUP_FADE_TICKS, corruption_lost=True)
    game.corruption_front.x = game.corruption_front.limit
    game.corruption_front.elapsed = GRACE_TICKS + 5000
    game.player_bs = 98
    game.pit_exposure_ticks = 11
    lost_position = game.body.x
    game.step(InputState())
    assert game.scene == "recovery" and game.body.x == lost_position
    game._retry_checkpoint()
    assert game.body == game._boss_checkpoint_body()
    assert game.corruption_front.x == game.body.x - 4 * TILE
    assert game.cam_x < game.corruption_front.x < game.body.x
    assert game.corruption_front.elapsed == GRACE_TICKS - WARNING_TICKS - 1
    assert game.pit_exposure_ticks == 0
    assert not pickup.alive and pickup.extra["corruption_lost"]
    edge = game.corruption_front.x
    game._tick_corruption_front(1)
    assert game.messages[-1].startswith("Corruption advances in 5 seconds.")
    for _ in range(WARNING_TICKS):
        game._tick_corruption_front(1)
    assert game.corruption_front.x == edge
    game._tick_corruption_front(1)
    assert game.corruption_front.x == pytest.approx(edge + FRONT_SPEED)
    for _ in range(60):
        game.step(InputState())
    assert game.scene == "action" and game.player_bs == 0


def test_spawn_retry_resets_front_but_keeps_expired_pickups():
    game = GameSim.from_play_now()
    pickup = next(e for e in game.entities if e.kind == "penguin")
    pickup.alive = False
    pickup.extra.update(corruption_age=PICKUP_FADE_TICKS, corruption_lost=True)
    game.corruption_front.x = 1000
    game.corruption_front.elapsed = 5000
    game._retry_checkpoint()
    assert 0 < game.corruption_front.x < game.body.x
    assert game.cam_x < game.corruption_front.x
    assert game.corruption_front.elapsed == GRACE_TICKS - WARNING_TICKS - 1
    assert not pickup.alive


@pytest.mark.parametrize("checkpoint", [False, True])
def test_load_preserves_vanished_pickups_and_restarts_front_safely(template, tmp_path, checkpoint):
    game = deepcopy(template)
    if checkpoint:
        gate = next(e for e in game.entities if e.kind == "boss-gate")
        game.body = replace(game.body, x=(gate.x + 1) * TILE + 1)
        game._tick_boss_gates()
    pickup = next(e for e in game.entities if e.kind == "penguin")
    pickup.alive = False
    pickup.extra.update(corruption_age=PICKUP_FADE_TICKS, corruption_lost=True)
    game.corruption_front.x = 1000
    game.save_path = tmp_path / "front.json"
    game.save_to_disk()
    restored = GameSim.from_play_now("different-seed")
    restored.save_path = game.save_path
    restored.load_from_disk()
    same = next(e for e in restored.entities if (e.kind, e.x, e.y) == (pickup.kind, pickup.x, pickup.y))
    assert not same.alive and same.extra["corruption_lost"]
    if checkpoint:
        assert restored.body == restored._boss_checkpoint_body()
        assert restored.corruption_front.x == restored.body.x - 4 * TILE
        assert restored.cam_x < restored.corruption_front.x < restored.body.x
        assert restored.corruption_front.elapsed == GRACE_TICKS - WARNING_TICKS - 1
    else:
        assert restored.corruption_front.x == restored.body.x - 320
        assert restored.corruption_front.elapsed == 0


@pytest.mark.parametrize("fidelity", ["sixteen-bit", "high", "ultra"])
def test_retry_field_is_rendered_during_its_movement_warning(template, fidelity):
    pygame.init()
    pygame.display.set_mode((320, 180))
    game = deepcopy(template)
    game.dev_warp("corruption-boss")
    game._retry_checkpoint()
    game.fidelity = fidelity
    renderer = Renderer(ensure_assets=False)
    warning = pygame.image.tobytes(renderer.frame(game), "RGB")
    game.corruption_front.elapsed = GRACE_TICKS + 1
    moving = pygame.image.tobytes(renderer.frame(game), "RGB")
    assert warning == moving
    game.corruption_front = None
    absent = pygame.image.tobytes(renderer.frame(game), "RGB")
    assert warning != absent


@pytest.mark.parametrize("scale", [1, 2, 3, 4])
@pytest.mark.parametrize("camera", [(0, 0), (13, 19), (121, 250)])
@pytest.mark.parametrize("alpha", [64, 255])
def test_corruption_tiles_are_exact_crops_of_one_continuous_field(sim, scale, camera, alpha):
    pygame.display.init()
    pygame.display.set_mode((320, 180))
    renderer = Renderer(ensure_assets=False)
    renderer._vs = scale
    renderer._fid_cur = "ultra" if scale == 4 else "high"
    size = 64 * scale
    full = pygame.Surface((size, size))
    pieces = pygame.Surface((size, size))
    full.fill((20, 40, 60))
    pieces.fill((20, 40, 60))
    sim.tick = 411
    renderer._corruption_region(full, sim, full.get_rect(), *camera, alpha=alpha)
    cached = renderer._corruption_texture(sim, alpha=alpha)
    for y in range(0, size, 16 * scale):
        for x in range(0, size, 16 * scale):
            renderer._corruption_region(pieces, sim, pygame.Rect(x, y, 16 * scale, 16 * scale), *camera, alpha=alpha)
    assert pygame.image.tobytes(full, "RGB") == pygame.image.tobytes(pieces, "RGB")
    assert renderer._corruption_texture(sim, alpha=alpha) is cached
    for y in range(cached.get_height()):
        assert cached.get_at((0, y)) == cached.get_at((cached.get_width() - 1, y))
    sim.accessibility.reduced_motion = True
    full.fill((20, 40, 60))
    pieces.fill((20, 40, 60))
    renderer._corruption_region(full, sim, full.get_rect(), *camera, alpha=alpha)
    sim.tick += 400
    renderer._corruption_region(pieces, sim, pieces.get_rect(), *camera, alpha=alpha)
    assert pygame.image.tobytes(full, "RGB") == pygame.image.tobytes(pieces, "RGB")
