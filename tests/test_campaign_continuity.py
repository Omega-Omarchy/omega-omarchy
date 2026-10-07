"""Save and scene continuity across the complete campaign."""

from copy import deepcopy

import pytest

from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.physics import InputState
from omega_omarchy.save import make_save, write_save
from omega_omarchy.sim import GameSim, STARTING_INVENTORY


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
