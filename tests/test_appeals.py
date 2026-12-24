"""Campaign mastery, genuine replays and disposable practice arenas."""
from copy import deepcopy

import pytest

from omega_omarchy import save
from omega_omarchy.appeals import BREAK_TICKS
from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.feedback import capture_context
from omega_omarchy.physics import InputState
from omega_omarchy.rehearsal import state_digest
from omega_omarchy.sim import GameSim
from omega_omarchy.web_packs import required_packs
from tools.review_appeals import respond


@pytest.fixture(scope="module")
def campaign():
    return GameSim.from_play_now("omega-fixture-1")


@pytest.fixture
def sim(campaign, tmp_path):
    game = deepcopy(campaign)
    game.scene = "stage-map"
    game.save_path = tmp_path / "test.json"
    return game


def court(sim, i):
    sim.stage_cursor = i
    sim.converted.append(CAMPAIGN_ROSTER[i].boss.id)
    sim.step(InputState(action_pressed=True))
    assert sim.scene == "appeal" and sim.appeal.phase == "brief"
    sim.step(InputState(jump_pressed=True))
    return sim.appeal


def test_locked_routes_and_uncleared_boss_do_not_offer_appeal(sim):
    sim.step(InputState(turn_pressed=True))
    sim.step(InputState(up_pressed=True))
    assert sim.stage_cursor == 5 and capture_context(sim)["screen"] == "passport"
    sim.step(InputState(action_pressed=True))
    assert sim.scene == "stage-map" and sim.appeal is None
    sim.step(InputState(down_pressed=True))
    sim.step(InputState(action_pressed=True))
    assert sim.scene == "level-intro" and not sim.passport


@pytest.mark.parametrize("index", range(6))
def test_rematch_from_inputs_is_winnable_and_does_not_change_campaign(sim, index):
    sim.step(InputState(turn_pressed=True))
    sim.converted = [c.boss.id for c in CAMPAIGN_ROSTER]
    sim.stage_cursor = index
    sim.score, sim.player_bs = 7500, 82
    sim.appeal_bests[CAMPAIGN_ROSTER[index].id] = (2, 200)
    before = deepcopy(sim.progress_record())
    original = deepcopy((sim.world, sim.entities, sim.body, sim.tiles))
    sim.step(InputState(action_pressed=True))
    a = sim.appeal
    assert required_packs(sim) == (CAMPAIGN_ROSTER[index].palette,)
    assert a.game.inventory == [] and a.game.active_corruption_front is None
    assert a.ruling and a.phase == "brief"
    sim.step(InputState(jump_pressed=True))
    for _ in range(1200):
        sim.step(InputState())
        if a.phase != "live":
            break
    assert a.phase == "lost" and a.strikes == 3 and not a.seals
    assert sim.appeal_bests[a.best_key] == (2, 200)
    sim.step(InputState(jump_pressed=True))
    b = sim.appeal
    assert b is not a and b.elapsed == b.seals == b.strikes == 0
    patterns, decisions = [], []
    for _ in range(1200):
        if b.recovery == 1:
            patterns.append(b.pattern.name)
        if b.can_kick:
            assert not any(p.get("kind") == "stamp" for p in b.game.enemy_projectiles)
        sim.step(respond(b))
        if b.intermission == BREAK_TICKS:
            decisions.append(b.decision)
        if b.phase != "live":
            break
    assert b.phase == "won" and b.seals == 3 and b.new_best
    assert len(set(patterns)) == 3
    assert sim.appeal_bests[b.best_key] == (b.strikes, b.elapsed)
    if index == 0:
        assert decisions == ["SIDESTEP", "COUNTERKICK", "COUNTERKICK"]
    if index == 5:
        assert b.game.goliath_stage == "duel"
    sim.step(InputState(interact=True))
    assert sim.scene == "stage-map" and sim.passport and not sim.appeal
    before["appealBests"] = {b.best_key: [b.strikes, b.elapsed]}
    assert before == sim.progress_record()
    assert original == (sim.world, sim.entities, sim.body, sim.tiles)


def test_pause_report_assist_and_early_exit(sim):
    sim.settings["precisionAssist"] = True
    a = court(sim, 2)
    assert a.window == 54
    sim.step(InputState(right=True, customize=True, item=True))
    assert a.game.scene == "action"
    sim.step(InputState(pause=True))
    frozen = state_digest(a.game)
    for _ in range(30):
        sim.step(InputState(left=True, action_pressed=True))
    assert a.phase == "paused" and a.elapsed == 1 and state_digest(a.game) == frozen
    context = capture_context(sim)
    assert context["map"] == "appeals-court" and context["chapterIndex"] == 2
    assert context["phase"] == "paused" and context["pattern"] == a.pattern.name
    sim.step(InputState(pause=True))
    assert a.phase == "live"
    sim.step(InputState(interact=True))
    assert sim.scene == "stage-map" and not sim.appeal_bests


def test_ties_keep_the_faster_time_and_clean_beats_fast(sim):
    a = court(sim, 1)
    sim.appeal_bests[a.best_key] = (0, 250)
    for _ in range(1000):
        sim.step(respond(a))
        if a.phase != "live":
            break
    assert a.phase == "won" and not a.new_best and sim.appeal_bests[a.best_key] == (0, 250)


def test_medals_accumulate_but_s_plus_requires_three_in_one_run(sim):
    spec = CAMPAIGN_ROSTER[0]
    sim.score = 6100
    sim.job.built = True
    sim._advance_after_boss(spec.boss.id)
    sim.job.built = False
    sim.job.boss_read = 3
    sim.rebuttals = 2
    sim._advance_after_boss(spec.boss.id)
    assert sim.chapter_medals[spec.id] == ["REFLEX", "BUILD", "RESOLVE"]
    assert sim.chapter_bests[spec.id] == "S"
    sim.job.complete = True
    sim._advance_after_boss(spec.boss.id)
    sim.score = 0
    sim._advance_after_boss(spec.boss.id)
    assert sim.chapter_bests[spec.id] == "S+"
    assert sim.chapter_medals[spec.id] == ["REFLEX", "BUILD", "JOB", "RESOLVE"]


def test_passport_save_restores_selected_cleared_route_with_unfinished_neighbors(sim):
    spec = CAMPAIGN_ROSTER[0]
    sim.converted.append(spec.boss.id)
    sim.chapter_medals = {spec.id: ["BUILD", "JOB", "RESOLVE"]}
    sim.chapter_bests = {spec.id: "S+"}
    sim.appeal_bests = {spec.id: (0, 470)}
    sim.step(InputState(turn_pressed=True))
    sim.step(InputState(item=True))
    assert sim.passport_saved > 0
    loaded = GameSim.new()
    loaded.save_path = sim.save_path
    loaded.load_from_disk()
    assert loaded.scene == "stage-map" and loaded.stage_cursor == 0
    assert loaded.chapter_medals == sim.chapter_medals
    assert loaded.chapter_bests == sim.chapter_bests
    assert loaded.appeal_bests == sim.appeal_bests
    assert not loaded.passport and loaded.appeal is None


def test_failed_browser_save_does_not_announce_success_or_end_the_game(sim, monkeypatch):
    class FullStorage:
        def setItem(self, key, value):
            raise RuntimeError("QuotaExceededError")
    monkeypatch.setattr(save, "_browser_storage", FullStorage)
    sim.step(InputState(turn_pressed=True))
    sim.step(InputState(item=True))
    assert sim.passport_saved < 0 and sim.scene == "stage-map"
    sim.step(InputState(pause=True))
    assert not sim.passport


@pytest.mark.parametrize("index", [0, 5])
def test_replayed_routes_have_real_debates_even_after_the_ending(sim, index):
    sim.converted = [c.boss.id for c in CAMPAIGN_ROSTER]
    sim.goliath_stage, sim.ending = "surrendered", True
    sim.stage_cursor = index
    sim.step(InputState(jump_pressed=True))
    assert sim.scene == "level-intro"
    while sim.scene == "level-intro":
        sim.step(InputState())
    assert sim.chapter_index == index and sim.goliath_stage == "penguin" and not sim.ending
    boss = next(e for e in sim.entities if e.kind == "boss")
    boss.extra["arena_ready"] = True
    gate = sim._boss_gate(boss)
    if gate:
        gate.extra["state"] = "closed"
    sim._begin_combat(boss, boss=True)
    assert sim.scene == "turn" and sim.combat.boss_id == CAMPAIGN_ROSTER[index].boss.id
    if index == 5:
        assert sim.combat.foe.id == "goliath-cyborg-penguin"


def test_one_kick_counts_one_parry_but_rewards_every_shot(sim):
    x, y = sim.body.center
    sim.player_bs = 40
    sim.enemy_projectiles = [dict(x=x, y=y, vx=-2, vy=0) for _ in range(3)]
    assert sim._parry_enemy_projectiles(24) == 3
    assert len(sim.projectiles) == 3 and sim.player_bs == 28 and sim.score >= 360
    assert sim.rebuttals == 1 and "REFLEX" not in sim.mastery_medals
