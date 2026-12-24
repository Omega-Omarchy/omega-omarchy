"""Save and scene continuity across the complete campaign."""

from copy import deepcopy
from dataclasses import replace

import pytest

from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.generation import generate_world
from omega_omarchy.physics import Body, InputState, TILE
from omega_omarchy.save import make_save, write_save
from omega_omarchy.sim import Entity, GameSim, STARTING_INVENTORY


@pytest.fixture(scope="module")
def campaign():
    return GameSim.from_play_now("omega-fixture-1")


def restore(sim, tmp_path):
    sim.save_path = tmp_path / "continuity.json"
    sim.save_to_disk()
    loaded = GameSim.new("unused-loader-seed")
    loaded.save_path = sim.save_path
    loaded.load_from_disk()
    return loaded


def test_chapter_grade_starts_fresh_and_survives_a_save(campaign, tmp_path):
    sim = deepcopy(campaign)
    sim.score, sim.penguins = 14000, 20
    sim.rebuttals, sim.best_combo, sim.close_calls = 5, 9, 6
    sim._load_chapter(1)
    assert sim.chapter_rank()[0] == "C"
    assert (sim.score, sim.penguins) == (14000, 20)
    assert (sim.rebuttals, sim.best_combo, sim.close_calls) == (0, 0, 0)
    sim.score += 3000
    sim.penguins += 1
    sim.rebuttals, sim.best_combo, sim.close_calls = 1, 4, 1
    assert sim.chapter_rank()[0] == "A"
    loaded = restore(sim, tmp_path)
    assert loaded.chapter_rank() == sim.chapter_rank()
    assert (loaded.rebuttals, loaded.best_combo, loaded.close_calls) == (1, 4, 1)
    assert (loaded.chapter_start_score, loaded.chapter_start_penguins) == (14000, 20)


def test_workshop_bonus_survives_on_authored_and_new_items(campaign, tmp_path):
    sim = deepcopy(campaign)
    existing = next(e for e in sim.entities if e.kind == "item" and not e.extra.get("vault"))
    created = Entity("item", 4, 2, extra={"item": "patch-cable"})
    sim.entities.append(created)
    for item in (existing, created):
        item.extra.update(edit_reward=True, edit_route_bonus=True, edit_clean_patch=True, edit_kinetic_route=True)
    loaded = restore(sim, tmp_path)
    for item in (existing, created):
        restored = [e for e in loaded.entities if e.kind == "item" and (e.x, e.y) == (item.x, item.y)]
        assert len(restored) == 1
        assert restored[0].extra["edit_clean_patch"] and restored[0].extra["edit_kinetic_route"]


@pytest.mark.parametrize("version,digest", [
    ("3.18.0", "0872b4126d515e5565761d8420f470824ec03458abed24f27fe81ae2fda5654d"),
    ("3.19.0", "df15f3c8ebd8a30f8bf270a8a0c339ab484ed83922a40e807809cdea60bbb2da"),
])
def test_previous_generator_digest_is_accepted_only_for_matching_saved_maps(campaign, tmp_path, version, digest):
    from omega_omarchy.content import ContentCompatibilityError, load_content, require_exact_content

    sim = deepcopy(campaign)
    previous = replace(sim.world.identity, generator_version=version, content_digest="sha256:" + digest)
    sim.world = replace(sim.world, identity=previous)
    assert restore(sim, tmp_path).world.seal_digest() == sim.world.seal_digest()
    content = load_content()
    with pytest.raises(ContentCompatibilityError):
        require_exact_content(previous, content)
    with pytest.raises(ContentCompatibilityError):
        require_exact_content(replace(previous, content_digest="sha256:" + "0" * 64), content, sealed_save=True)


@pytest.mark.parametrize("debate", [False, True])
def test_vault_requires_the_warden_and_can_be_entered_and_left(campaign, debate):
    sim = deepcopy(campaign)
    guard = next(e for e in sim.entities if e.extra.get("warden"))
    cache = next(e for e in sim.entities if e.extra.get("vault"))
    x, y = int(guard.x), int(guard.y)
    sim.body = Body((x - 1) * TILE + 3, (y + 1) * TILE - 18, 0, 0, True, 7, 0, 1)
    sim._snap_camera()
    for _ in range(20):
        sim.step(InputState(right=True))
    assert sim.scene == "action" and cache.alive and sim.tiles[y][x + 1] == "G"
    if debate:
        sim.step(InputState(interact=True))
        assert sim.scene == "turn" and guard.extra["in_combat"]
        sim._finish_combat(converted=True)
    else:
        for _ in range(4):
            sim.step(InputState(action_pressed=True))
    assert guard.extra["converted"]
    assert all(sim.tiles[row][x + 1] == "." for row in range(y - 2, y + 1))
    for _ in range(20):
        sim.step(InputState(right=True))
    assert not cache.alive and sim.body.center[0] > (x + 2) * TILE
    for _ in range(25):
        sim.step(InputState(left=True))
    assert sim.body.center[0] < (x + 1) * TILE


def test_chapter_one_browser_save_expands_and_can_enter_chapter_two(campaign, tmp_path):
    sim = deepcopy(campaign)
    sim.world = generate_world(
        campaign.world.identity.seed,
        settings=campaign.world.settings,
        character=campaign.world.character,
        force_logo=campaign.world.receipt["forceLogo"],
        chapter_ids=(CAMPAIGN_ROSTER[0].id,),
    )
    sim.converted.append(CAMPAIGN_ROSTER[0].boss.id)
    sim.inventory = ["patch-cable"]
    sim.score = 8100
    sim._advance_after_boss(CAMPAIGN_ROSTER[0].boss.id)
    loaded = restore(sim, tmp_path)
    assert loaded.world.seal_digest() == campaign.world.seal_digest()
    assert loaded.inventory == sim.inventory and loaded.score == sim.score
    assert loaded.converted == sim.converted and loaded.scene == "chapter-complete"
    for _ in range(50):
        loaded.step(InputState())
    loaded.step(InputState(turn_pressed=True))
    assert loaded.scene == "stage-map" and loaded.stage_cursor == 1
    for _ in range(60):
        loaded.step(InputState())
    loaded.step(InputState(jump_pressed=True))
    for _ in range(400):
        loaded.step(InputState())
    assert loaded.scene == "action" and loaded.chapter["chapterId"] == CAMPAIGN_ROSTER[1].id
    assert loaded.inventory == sim.inventory and loaded.score == sim.score


def test_legacy_browser_save_with_an_older_generator_keeps_its_original_chapter(campaign, tmp_path):
    sim = deepcopy(campaign)
    sim.world = replace(sim.world, identity=replace(sim.world.identity, generator_version="3.0.0"),
                        chapters=sim.world.chapters[:1])
    loaded = restore(sim, tmp_path)
    assert loaded.world.seal_digest() == sim.world.seal_digest()
    assert loaded.unlocked_stage_indices() == (0,)


def test_load_preserves_saved_bs_and_an_empty_inventory(campaign, tmp_path):
    sim = deepcopy(campaign)
    sim.player_bs = 42
    sim.inventory = []
    sim.item_strength = 0
    sim.score = 765
    sim.penguins = 3
    sim.converted = ["justice-signaler", "provenance-pass"]
    loaded = restore(sim, tmp_path)
    assert loaded.player_bs == 42
    assert loaded.inventory == []
    assert loaded.item_strength == 0
    assert loaded.score == 765 and loaded.penguins == 3
    assert loaded.converted == sim.converted
    assert len([e for e in loaded.entities if e.extra.get("companion")]) == 1


@pytest.mark.parametrize("missing", [True, False])
def test_legacy_unset_inventory_restores_starter_items(campaign, tmp_path, missing):
    record = campaign.save_record()
    progress = record["progress"]
    if missing:
        progress.pop("inventory")
    else:
        progress["inventory"] = None
    path = tmp_path / "legacy.json"
    write_save(path, make_save(record["world"], progress))
    loaded = GameSim.new("unused-loader-seed")
    loaded.save_path = path
    loaded.load_from_disk()
    assert loaded.inventory == list(STARTING_INVENTORY)


def test_load_resumes_paused_oligarchy_reveal_and_its_next_chapter(campaign, tmp_path):
    sim = deepcopy(campaign)
    sim._load_chapter(3)
    boss = CAMPAIGN_ROSTER[3].boss
    sim.converted.extend([boss.id, boss.capability])
    sim._advance_after_boss(boss.id)
    assert sim.scene == "oligarchy"
    sim.step(InputState(pause=True))
    loaded = restore(sim, tmp_path)
    assert loaded.scene == "oligarchy"
    assert loaded.oligarchy and loaded.hud_wordmark == "OLIGARCHY"
    assert loaded.pending_chapter == 4
    loaded.step(InputState(interact=True))
    assert loaded.scene == "chapter-complete" and loaded.pending_chapter == 4


def test_loading_action_resets_stale_pause_return_state(campaign, tmp_path):
    sim = deepcopy(campaign)
    sim.save_path = tmp_path / "action.json"
    sim.save_to_disk()
    sim.scene = "pause"
    sim.paused_from = "turn"
    sim.load_from_disk()
    sim.step(InputState(pause=True))
    sim.step(InputState(pause=True))
    assert sim.scene == "action" and sim.combat is None
