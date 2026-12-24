from hashlib import sha256
from types import SimpleNamespace

import pygame
import pytest

from omega_omarchy.audio import AudioManager
from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.score import score_for
from omega_omarchy.sim import GameSim, PROLOGUE_BEATS


def test_chapter_music_waits_for_a_world():
    sim = GameSim.new()
    for sim.scene in ("action", "turn", "flight", "edit", "network"):
        assert score_for(sim) is None


def test_score_has_a_loop_for_every_setting_and_one_victory_excerpt():
    manager = AudioManager(enabled=False)
    selected = set()
    sim = SimpleNamespace(world={}, combat=None, boss_checkpoint=None)
    for index, chapter in enumerate(CAMPAIGN_ROSTER):
        sim.scene = "level-intro"
        sim.level_intro_target = index
        cue = score_for(sim)
        assert cue not in selected
        selected.add(cue)
        sim.active_palette = chapter.palette
        for sim.scene in ("action", "flight", "edit", "network", "turn"):
            assert score_for(sim) == cue
        sim.combat = SimpleNamespace(boss_id=chapter.boss.id)
        selected.add(score_for(sim))
        sim.combat = None

    sim.scene = "action"
    sim.active_palette = "cow"
    selected.add(score_for(sim))
    sim.scene = "stage-map"
    for seed in ("ordinary", "irrational-desktop", "ghost-in-the-shell-script", "super-key-sleigh"):
        sim.season = SimpleNamespace(seed=seed)
        selected.add(score_for(sim))
    sim.scene = "prologue"
    for sim.story_beat, (_, _, shot) in enumerate(PROLOGUE_BEATS):
        cue = score_for(sim)
        assert cue == ("score-rift" if shot in {"corrupt", "rift", "login"} else "score-machine")
        selected.add(cue)
    for sim.scene in ("installer", "appeal", "recovery", "oligarchy", "chapter-complete"):
        selected.add(score_for(sim))
    assert selected == set(manager.score)
    for cue, track in manager.score.items():
        assert track["loop"] == (cue != "score-clear")
        path = manager.cue_path(cue)
        assert path.is_file()
        assert sha256(path.read_bytes()).hexdigest() == track["sha256"]
        assert manager.cue_path(cue, "sixteen-bit") == path


def test_arena_cue_follows_gate_and_intermediate_defeats():
    gate = SimpleNamespace(kind="boss-gate", extra={"state": "closing"})
    sim = SimpleNamespace(world={}, scene="action", active_palette="front", boss_checkpoint=(2, "boss"),
                          map_index=2, entities=[gate], combat=None)
    assert score_for(sim) == "score-boss"
    gate.extra["state"] = "open"
    assert score_for(sim) == "score-front"
    sim.scene = "boss-defeat"
    for phase in ("duel", "minions", "advance"):
        sim.boss_defeat = {"nextPhase": phase}
        assert score_for(sim) == ("score-clear" if phase == "advance" else "score-final")
    for sim.scene in ("ending", "credits", "chapter-credits"):
        assert score_for(sim) is None


def test_score_follows_mute_menu_and_quality_without_restarting(monkeypatch):
    manager = AudioManager(enabled=False)
    manager.available = True
    calls, levels = [], []
    monkeypatch.setattr(pygame.mixer.music, "stop", lambda: None)
    monkeypatch.setattr(pygame.mixer.music, "load", lambda path: None)
    monkeypatch.setattr(pygame.mixer.music, "play", lambda **kw: calls.append(kw["loops"]))
    monkeypatch.setattr(pygame.mixer.music, "set_volume", levels.append)
    monkeypatch.setattr(manager, "_preload_next_effect", lambda: None)
    manager.update(scene="action", score="score-home", in_combat=False, settings={})
    full = levels[-1]
    assert full > 0
    manager.update(scene="turn", score="score-home", in_combat=True, settings={})
    assert 0 < levels[-1] < full
    manager.update(scene="pause", in_combat=False, settings={"audioFidelity": "high"})
    assert 0 < levels[-1] < full
    manager.update(scene="action", score="score-home", in_combat=False, settings={"audio": {"muted": True}})
    assert levels[-1] == 0
    manager.update(scene="action", score="score-home", in_combat=False, settings={})
    assert levels[-1] == pytest.approx(full)
    for scene in ("boss-defeat", "chapter-complete"):
        manager.update(scene=scene, score="score-clear", in_combat=False, settings={})
    assert calls == [-1, 0]
