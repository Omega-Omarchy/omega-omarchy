from __future__ import annotations

import os
from dataclasses import replace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from omega_omarchy.combat import (
    apply_foe_turn,
    apply_player_turn,
    companion_combo_actions,
    enter_turn_based,
    focus_tier,
    make_foe,
    make_player,
    start_encounter,
)
from omega_omarchy.enemy_behavior import impact
from omega_omarchy.physics import Body, InputState, TILE
from omega_omarchy.render import Renderer
from omega_omarchy.sim import BOSS_WINDUP_TICKS, Entity, GameSim


def flat_sim() -> GameSim:
    sim = GameSim.new("excitement-test")
    sim.tiles = ["." * 60 for _ in range(10)] + ["#" * 60 for _ in range(3)]
    sim.chapter_map_palettes = ["corrupted"]
    sim.body = Body(80.0, 142.0, 0.0, 0.0, True, 7, 0, 1)
    sim.scene = "action"
    sim.cam_x = 0.0
    sim.cam_y = 0.0
    sim.score = 1000
    sim.item_strength = 100
    return sim


def test_kick_rebuttal_parries_deflectable_fire_and_ignores_beams_and_stamps():
    sim = flat_sim()
    sim.player_bs = 20
    shooter = Entity("enemy", 10, 9, extra={"variant": "consensus-crier", "hp": 4, "max_hp": 4})
    sim.entities = [shooter]
    wave = dict(
        kind="wave", style="megaphone-wave", x=sim.body.feet[0] + 18, y=sim.body.feet[1] - 12,
        vx=-3.0, vy=0.0, life=40, age=0, penalty=40, radius=6, max_radius=12, distance_left=150,
    )
    beam = dict(
        kind="beam", style="core-laser", x=sim.body.feet[0] + 14, y=sim.body.feet[1] - 12,
        vx=-1.0, vy=0.0, life=12, radius=2, end_x=0.0, end_y=0.0, owner=0, emitter=0, volley="1:0", hit=False,
    )
    stamp = dict(
        kind="stamp", style="rubber-stamp", x=sim.body.feet[0] + 12, y=sim.body.feet[1] - 12,
        vx=0.0, vy=3.0, radius=10, warning=0, life=40, distance_left=200, ground_y=160.0,
    )
    sim.enemy_projectiles = [wave, beam, stamp]

    sim._side_attack()

    assert sim.rebuttals == 1
    assert sim.player_bs == 16
    assert sim.score > 1000
    assert sim.shake_ticks > 0
    assert sim.kick_arcs and sim.kick_arcs[-1]["parry"] is True
    assert {s["kind"] for s in sim.enemy_projectiles} == {"beam", "stamp"}
    reflected = [s for s in sim.projectiles if s.get("parried")]
    assert len(reflected) == 1 and reflected[0]["vx"] > 0

    for _ in range(30):
        sim._tick_projectiles()
    assert shooter.extra["hp"] < 4


def test_distinct_field_attacks_have_unique_effects_and_visual_arcs():
    # Reason shaves BS on hit.
    sim = flat_sim()
    sim.player_bs = 15
    foe = Entity("enemy", 6, 9, extra={"variant": "cache-gremlin", "hp": 4, "max_hp": 4})
    sim.entities = [foe]
    sim.selected_attack = "reason"
    sim._side_attack()
    assert foe.extra["hp"] == 3
    assert sim.player_bs == 13
    assert sim.kick_arcs[-1]["style"] == "reason"

    # Patch-strike hits for 2 and triggers punchy shake.
    sim = flat_sim()
    foe = Entity("enemy", 6, 9, extra={"variant": "cache-gremlin", "hp": 4, "max_hp": 4})
    sim.entities = [foe]
    sim.selected_attack = "patch-strike"
    sim._side_attack()
    assert foe.extra["hp"] == 2
    assert sim.shake_ticks > 0
    assert sim.kick_arcs[-1]["style"] == "patch-strike"

    # Fork-pulse strikes two foes within its wider reach.
    sim = flat_sim()
    foe1 = Entity("enemy", 6, 9, extra={"variant": "cache-gremlin", "hp": 3, "max_hp": 3})
    foe2 = Entity("enemy", 7, 9, extra={"variant": "cache-gremlin", "hp": 3, "max_hp": 3})
    sim.entities = [foe1, foe2]
    sim.selected_attack = "fork-pulse"
    sim._side_attack()
    assert foe1.extra["hp"] == 2 and foe2.extra["hp"] == 2
    assert sim.kick_arcs[-1]["style"] == "fork-pulse"


def test_close_call_rewards_active_dodging_but_ignores_idle_player():
    sim = flat_sim()
    sim.player_bs = 10
    sim.body = replace(sim.body, vx=2.0)
    run_box = sim.player_hitbox()
    shot = dict(x=run_box.x - 6.0, y=run_box.y + 4.0, vx=-2.0, vy=0.0, radius=2.5, life=30, distance_left=100)

    # Standing still does not trigger close call.
    sim.body = replace(sim.body, vx=0.0)
    assert sim._check_close_call(shot) is False
    assert sim.close_calls == 0

    # A projectile still approaching the hitbox can turn into a direct hit.
    sim.body = replace(sim.body, vx=2.0)
    assert sim._check_close_call({**shot, "vx": 2.0}) is False
    assert sim.close_calls == 0
    # Actively moving/jumping narrowly past the shot triggers once.
    assert sim._check_close_call(shot) is True
    assert sim.close_calls == 1
    assert sim.player_bs == 8
    assert sim.score >= 1050
    # Same shot cannot graze twice.
    assert sim._check_close_call(shot) is False


def test_hurt_invulnerability_prevents_stacked_same_frame_volley_hits():
    sim = flat_sim()
    shot1 = dict(x=sim.body.center[0], y=sim.body.center[1], vx=-2.5, vy=0.0, style="version-volley", penalty=40)
    shot2 = dict(x=sim.body.center[0], y=sim.body.center[1], vx=-2.5, vy=0.0, style="version-volley", penalty=40)
    impact(sim, shot1)
    score_after_first = sim.score
    bs_after_first = sim.player_bs
    assert sim.hurt_ticks > 0
    impact(sim, shot2)
    assert sim.score == score_after_first
    assert sim.player_bs == bs_after_first


def test_combo_milestone_clears_bs_and_tracks_peak_combo():
    sim = flat_sim()
    sim.player_bs = 18
    for _ in range(3):
        sim._award_score(50, "chain")
    assert sim.combo == 3
    assert sim.best_combo == 3
    assert sim.player_bs == 14


def test_boss_enters_heated_escalation_at_half_field_hp():
    sim = flat_sim()
    boss = Entity(
        "boss",
        10,
        9,
        extra={"boss": "dependency-hydra", "hp": 14, "max_hp": 30, "ability_cooldown": 1, "base_cooldown": 68},
    )
    sim.entities = [boss]
    sim._tick_boss_behaviors()
    assert boss.extra.get("heated") is True
    assert boss.extra["ability_cooldown"] < 68
    assert boss.extra["ability_cooldown"] >= BOSS_WINDUP_TICKS + 12
    assert any("ESCALATION PROTOCOL" in msg for msg in sim.messages)


def test_debate_focus_tiers_read_streaks_and_companion_synergies():
    assert focus_tier(10) == ""
    assert focus_tier(40) == "FOCUSED"
    assert focus_tier(65) == "FLOW"
    assert focus_tier(95) == "BREAKTHROUGH"

    assert companion_combo_actions(["justice-signaler"]) == {"reason", "demonstrate"}
    assert companion_combo_actions(["justice-signaler", "detractabot"]) == {"reason", "demonstrate", "patch", "reuse"}

    # Breakthrough focus empowers fork and calms player BS.
    base = enter_turn_based(start_encounter(make_player(), make_foe("cache-gremlin"), mode="action"))
    high_focus = replace(base, focus=92, player=replace(base.player, bs=30))
    low_result = apply_player_turn(base, "fork")
    high_result = apply_player_turn(high_focus, "fork")
    assert high_result.foe.trust > low_result.foe.trust
    assert high_result.player.bs < high_focus.player.bs

    # Read streak reduces incoming BS pressure from foe reply.
    no_streak = apply_foe_turn(replace(base, foe_intent="spike-bs", read_streak=0))
    with_streak = apply_foe_turn(replace(base, foe_intent="spike-bs", read_streak=3))
    assert with_streak.player.bs < no_streak.player.bs


def test_battle_queue_tracks_read_streak_and_resets_on_miss():
    sim = flat_sim()
    foe = Entity("enemy", 7, 9, extra={"variant": "cache-gremlin", "hp": 3, "max_hp": 3})
    sim.entities = [foe]
    sim._begin_combat(foe, boss=False)
    assert sim.combat is not None
    # First counter read -> streak 1.
    counter1 = sim.combat.counter_for_intent(has_evidence=False)
    sim._queue_battle_round(action=counter1, use_item=False, has_evidence=False, has_reuse=False)
    while sim.battle_queue or sim.battle_delay_ticks:
        sim.step(InputState())
    assert sim.combat is not None and sim.combat.read_streak == 1

    # Second consecutive counter read -> streak 2.
    counter2 = sim.combat.counter_for_intent(has_evidence=False)
    sim._queue_battle_round(action=counter2, use_item=False, has_evidence=False, has_reuse=False)
    while sim.battle_queue or sim.battle_delay_ticks:
        sim.step(InputState())
    assert sim.combat is not None and sim.combat.read_streak == 2

    # Non-counter resets streak.
    wrong = "fork" if sim.combat.counter_for_intent(has_evidence=False) != "fork" else "reason"
    sim._queue_battle_round(action=wrong, use_item=False, has_evidence=False, has_reuse=False)
    while sim.battle_queue or sim.battle_delay_ticks:
        sim.step(InputState())
    assert sim.combat is not None and sim.combat.read_streak == 0


def test_camera_shake_respects_reduced_motion_and_never_mutates_cam():
    sim = flat_sim()
    sim._add_shake(3.0, 8)
    sim.tick = 1
    assert sim.shake_offset() != (0, 0)
    cam_before = (sim.cam_x, sim.cam_y)
    sim.settings["reducedMotion"] = True
    assert sim.shake_offset() == (0, 0)
    assert (sim.cam_x, sim.cam_y) == cam_before


def test_chapter_rank_scales_with_performance():
    sim = flat_sim()
    sim.score = 800
    assert sim.chapter_rank() == ("C", "SURVIVOR")
    sim.score = 2400
    assert sim.chapter_rank() == ("B", "CONTRIBUTOR")
    sim.score = 3900
    assert sim.chapter_rank() == ("A", "MAINTAINER")
    sim.score = 5200
    sim.rebuttals = 2
    assert sim.chapter_rank()[0] == "A"
    sim.job.built = True
    assert sim.chapter_rank() == ("S", "COHERENTIST")


@pytest.mark.parametrize("fidelity", ["sixteen-bit", "high", "ultra"])
def test_enhanced_effects_hud_battle_and_chapter_complete_render_cleanly(fidelity):
    pygame.init()
    pygame.display.set_mode((320, 180))
    sim = GameSim.from_play_now()
    sim.set_presentation(fidelity=fidelity, display="clean")
    renderer = Renderer()

    # Action scene with combo, kick arc, parried orb, damaged mob, heated boss, and shake.
    sim.combo = 5
    sim.best_combo = 5
    sim.combo_ticks = 90
    sim.rebuttals = 2
    sim.close_calls = 3
    sim._add_shake(2.5, 6)
    assert sim.body is not None
    sim.kick_arcs.append(
        {"x": sim.body.feet[0] + 10, "y": sim.body.feet[1] - 12, "facing": 1, "style": "fork-pulse", "age": 2, "life": 8, "parry": True}
    )
    sim.projectiles.append(
        {"x": sim.body.feet[0] + 24, "y": sim.body.feet[1] - 12, "vx": 6.0, "vy": 0.0, "life": 20, "item": "", "power": 2.0, "ally": True, "parried": True}
    )
    sim.entities.append(Entity("enemy", int(sim.body.x // TILE) + 3, int(sim.body.y // TILE), extra={"variant": "cache-gremlin", "hp": 1, "max_hp": 3, "hit_react_until": sim.tick + 5}))
    frame_action = renderer.frame(sim)
    assert frame_action.get_width() > 0

    # Turn-based battle scene with companion synergy, read streak, and high focus.
    sim.converted.append("justice-signaler")
    foe = Entity("enemy", int(sim.body.x // TILE) + 2, int(sim.body.y // TILE), extra={"variant": "cache-gremlin", "hp": 2, "max_hp": 2})
    sim.entities.append(foe)
    sim._begin_combat(foe, boss=False)
    assert sim.combat is not None
    sim.combat = replace(sim.combat, focus=92, read_streak=3)
    frame_battle = renderer.frame(sim)
    assert frame_battle.get_width() > 0

    # Chapter complete scene with Run Rank.
    sim.combat = None
    sim.scene = "chapter-complete"
    sim.post_boss_ticks = 999
    frame_complete = renderer.frame(sim)
    assert frame_complete.get_width() > 0

    pygame.quit()
