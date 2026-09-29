from copy import deepcopy
from dataclasses import replace

import pytest

from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.physics import TILE, InputState, spawn_body, step_body
from omega_omarchy.save import make_save, write_save
from omega_omarchy.sim import GameSim


@pytest.fixture(scope="module")
def campaign():
    return GameSim.from_play_now("omega-fixture-1")


@pytest.fixture
def sim(campaign):
    return deepcopy(campaign)


def enter_arena(sim, chapter=0):
    sim.dev_warp(f"{CAMPAIGN_ROSTER[chapter].id}:boss")
    gate = next(entity for entity in sim.entities if entity.kind == "boss-gate")
    sim.body = replace(sim.body, x=(gate.x + 1) * TILE + 1)
    sim._tick_boss_gates()
    return gate


@pytest.mark.parametrize("chapter", range(len(CAMPAIGN_ROSTER)))
def test_reached_arena_retries_on_a_clear_supported_approach(sim, chapter):
    gate = enter_arena(sim, chapter)
    sim.score = 500
    sim.player_bs = 100
    sim._retry_checkpoint()
    body = sim.body
    assert (gate.x - 10) * TILE < body.x < (gate.x - 2) * TILE
    assert gate.extra["state"] == "open"
    assert step_body(body, InputState(), sim.tiles).y == pytest.approx(body.y, abs=1e-5)
    # Traverse back through the entry with ordinary movement, including the
    # Package Wilderness ladder cap. No warp may be needed after the retry.
    for _ in range(100):
        sim.body = step_body(sim.body, InputState(right=True, jump=True,
                                                 jump_pressed=_ % 20 == 0), sim.tiles)
        sim._tick_boss_gates()
        if gate.extra["state"] != "open":
            break
    assert gate.extra["state"] != "open"
    assert sim.score == 400 and sim.player_bs == 0


def test_gate_does_not_award_checkpoint_before_body_clears_it(sim):
    sim.dev_warp("boss")
    gate = next(entity for entity in sim.entities if entity.kind == "boss-gate")
    sim.body = replace(sim.body, x=(gate.x + 1) * TILE)
    sim._tick_boss_gates()
    assert sim.boss_checkpoint is None
    assert "bossCheckpoint" not in sim.progress_record()
    sim._retry_checkpoint()
    assert sim.body == spawn_body(sim.tiles)


def test_unsafe_edited_approach_falls_back_to_map_spawn(sim):
    gate = enter_arena(sim)
    # Seal the approach beside the gate, up the whole map. A standing ledge
    # on its left is insufficient when there is no route into the arena.
    for y, row in enumerate(sim.tiles):
        cells = list(row)
        cells[int(gate.x) - 1] = "#"
        sim.tiles[y] = "".join(cells)
    sim._retry_checkpoint()
    assert sim.body == spawn_body(sim.tiles)


def test_checkpoint_is_bound_to_its_hardware_island_and_resets_per_chapter(sim):
    enter_arena(sim, 2)
    arena_map = sim.map_index
    assert arena_map != 0
    sim._activate_map(0, reset_body=True)
    sim._retry_checkpoint()
    assert sim.map_index == 0
    assert sim._boss_checkpoint_body() is None
    sim._activate_map(arena_map, reset_body=True)
    sim._retry_checkpoint()
    assert sim.body == sim._boss_checkpoint_body()
    sim._load_chapter(3)
    assert sim.boss_checkpoint is None


def test_retry_keeps_goliath_phase_damage_inventory_and_companions(sim):
    gate = enter_arena(sim, 5)
    boss = next(entity for entity in sim.entities if entity.kind == "boss")
    sim._start_goliath_duel(boss)
    boss.extra["hp"] = 7
    sim.converted.append("justice-signaler")
    sim.inventory.append("checksum-key")
    sim._retry_checkpoint()
    assert sim.goliath_stage == "duel"
    assert boss.extra["hp"] == 7 and not boss.extra["arena_ready"]
    assert "checksum-key" in sim.inventory
    helpers = [entity for entity in sim.entities if entity.extra.get("companion")]
    assert len(helpers) == 1
    assert abs(helpers[0].x * TILE - sim.body.center[0]) < 3 * TILE
    assert sim.body.x < gate.x * TILE


def test_goliath_proxies_wait_for_reentry_without_restoring_defeated_proxy(sim):
    gate = enter_arena(sim, 5)
    boss = next(entity for entity in sim.entities if entity.kind == "boss")
    sim._start_goliath_minion_phase(boss)
    proxies = [entity for entity in sim.entities if entity.extra.get("goliath_minion")]
    sim._damage_side_enemy(proxies[0], 5)
    survivor = proxies[1]
    sim._retry_checkpoint()
    before = deepcopy(survivor)
    for _ in range(90):
        sim._tick_enemy_behaviors()
    assert survivor == before
    assert sim.goliath_stage == "minions" and sim.goliath_minions_defeated == 1
    assert not sim.enemy_projectiles
    sim.body = replace(sim.body, x=(gate.x + 1) * TILE + 1)
    sim._tick_boss_gates()
    sim._tick_enemy_behaviors()
    assert survivor != before


@pytest.mark.parametrize("legacy", [False, True])
def test_checkpoint_save_round_trip_and_legacy_fallback(sim, tmp_path, legacy):
    gate = enter_arena(sim, 3)
    progress = sim.progress_record()
    if legacy:
        progress.pop("bossCheckpoint")
    path = tmp_path / "checkpoint.json"
    write_save(path, make_save(sim.world.to_record(), progress))
    sim._load_chapter(0)
    sim.save_path = path
    sim.load_from_disk()
    assert sim.scene == "action" and sim.chapter_index == 3
    if legacy:
        assert sim.boss_checkpoint is None
        assert sim.body == spawn_body(sim.tiles)
    else:
        assert (gate.x - 10) * TILE < sim.body.x < gate.x * TILE
        assert sim.body == sim._boss_checkpoint_body()


@pytest.mark.parametrize("invalid", [
    {"chapter": "wrong", "map": 0, "boss": "package-bureaucrat"},
    {"chapter": "corrupted-install", "map": -1, "boss": "package-bureaucrat"},
    {"chapter": "corrupted-install", "map": True, "boss": "package-bureaucrat"},
    {"chapter": "corrupted-install", "map": 0, "boss": "wrong"},
    [0, "package-bureaucrat"],
])
def test_invalid_checkpoint_metadata_is_ignored(sim, tmp_path, invalid):
    progress = sim.progress_record()
    progress["bossCheckpoint"] = invalid
    path = tmp_path / "checkpoint.json"
    write_save(path, make_save(sim.world.to_record(), progress))
    sim.save_path = path
    sim.load_from_disk()
    assert sim.boss_checkpoint is None
    assert sim.body == spawn_body(sim.tiles)
