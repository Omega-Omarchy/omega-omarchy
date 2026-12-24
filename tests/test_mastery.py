"""The optional route must pay off without becoming a progression gate."""

from copy import deepcopy
from dataclasses import replace

import pytest

from omega_omarchy import arena
from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.chapter_jobs import FORMATIONS, JOBS, LEGACY_JOB, RACE_TICKS, JobProgress
from omega_omarchy.physics import Body, InputState, TILE
from omega_omarchy.sim import BOSS_FIELD_HEALTH, Entity, GameSim


@pytest.fixture(scope="module")
def campaign():
    return GameSim.from_play_now("omega-fixture-1")


@pytest.fixture
def sim(campaign):
    result = deepcopy(campaign)
    result.scene = "action"
    return result


def place(sim, x, y):
    sim.body = Body(x * TILE + 3, (y + 1) * TILE - 18, 0, 0, True, 7, 0, 1)
    sim._snap_camera()


def reload_save(sim, path):
    sim.save_path = path
    sim.save_to_disk()
    loaded = GameSim.new("unused")
    loaded.save_path = path
    loaded.load_from_disk()
    return loaded


@pytest.mark.parametrize("ability", sorted(arena.PROGRAMS))
def test_openings_rotate_through_three_distinct_releases(ability):
    moves = set()
    for n in range(3):
        before = {"ability": ability, "ability_count": n, "ability_windup": 1}
        after = {"ability": ability, "ability_count": n + 1}
        assert arena.current_pattern(before) == arena.current_pattern(after) == arena.PROGRAMS[ability][n]
        if ability == "rubber-stamp":
            moves.add(arena.stamp_columns(100, 2, 1, n))
        else:
            shots = []

            def emit(*args, **kwargs):
                shots.append((args, tuple(sorted(kwargs.items()))))

            arena.fire_pattern(emit, ability, n, (159, 60), (63, 82), 96, 1.0)
            assert shots
            moves.add(tuple(shots))
    assert len(moves) == 3


def test_counters_and_pressure_allow_but_do_not_force_early_debate(sim):
    boss = next(e for e in sim.entities if e.kind == "boss")
    sim._start_opening(boss)
    sim._damage_side_enemy(boss, arena.EARLY_PRESSURE - 1)
    assert not sim.debate_ready(boss, manual=True)
    sim._damage_side_enemy(boss, 1)
    assert sim.debate_ready(boss, manual=True)
    assert not sim.debate_ready(boss, manual=False)
    sim._damage_side_enemy(boss, BOSS_FIELD_HEALTH // 2)
    assert "RESOLVE" in sim.mastery_medals
    boss.extra["field_damage"] = 0
    sim._counter_boss(boss.extra["boss"])
    assert sim.debate_ready(boss, manual=True)
    sim._start_opening(boss)
    assert not sim.debate_ready(boss, manual=True)


def test_job_skips_one_wave_grants_focus_and_is_not_repeatable(sim):
    sim.job.vault = True
    sim._check_job()
    sim._check_job()
    assert sim.score == 500 and sim.job.complete
    boss = next(e for e in sim.entities if e.kind == "boss")
    gate = next(e for e in sim.entities if e.kind == "boss-gate")
    place(sim, gate.x + 2, boss.y)
    sim._tick_boss_gates()
    assert boss.extra["opening_length"] == 2
    sim._begin_combat(boss, boss=True)
    assert sim.combat.focus == arena.JOB_FOCUS


@pytest.mark.parametrize("index", sorted(FORMATIONS))
def test_formation_matches_sealed_map_and_routes_remain_editable(sim, index):
    sim._load_chapter(index)
    plan = sim.chapter["sideJob"]
    assert len(plan["guards"]) == 1
    for pair in plan["guards"]:
        group = [e for e in sim.chapter_map_entities[pair["map"]] if e.extra.get("formation")]
        assert tuple(e.extra["variant"] for e in group) == FORMATIONS[index]
        assert group[0].extra["cooldown"] < group[1].extra["cooldown"]
    for node in plan["nodes"]:
        sim._activate_map(node["map"], reset_body=True, spawn_companions=False)
        assert (node["x"], node["y"]) in sim.edit_reserved_cells()


def test_both_packages_can_be_collected_in_reverse_order_across_save(sim, tmp_path):
    sim._load_chapter(1)
    for i in (1, 0):
        package = sim.chapter["sideJob"]["nodes"][i]
        place(sim, package["x"], package["y"])
        sim.step(InputState())
        sim.step(InputState())
        assert len(sim.job.marks) == 2 - i
        if i:
            assert not sim.job.complete
            sim = reload_save(sim, tmp_path / "parcel.json")
    assert sim.job.complete


def test_switch_needs_kick_and_changes_only_its_own_island(sim, tmp_path):
    sim._load_chapter(2)
    for i in (1, 2):
        sim._activate_map(i, reset_body=True, spawn_companions=False)
        node = next(e for e in sim.entities if e.kind == "job-node")
        belt = Entity("conveyor-deck", 7, 7, extra={"dir": -1})
        spark = Entity("spark-emitter", 9, 7)
        sim.entities.extend((belt, spark))
        place(sim, node.x, node.y)
        sim.step(InputState())
        assert node.extra["mark"] not in sim.job.marks and belt.extra["dir"] == -1
        sim.step(InputState(action_pressed=True))
        assert belt.extra["dir"] == 1 and not spark.alive and spark.extra["bypassed"]
        assert len(sim.job.marks) == i
    restored = reload_save(sim, tmp_path / "switch.json")
    assert restored.job.complete
    for island in (1, 2):
        for e in restored.chapter_map_entities[island]:
            if e.kind == "conveyor-deck":
                assert e.extra["dir"] == 1
            if e.kind == "spark-emitter":
                assert e.extra["bypassed"] and not e.alive


def test_glass_spans_count_distinct_grounded_contacts():
    tiles = ["." * 15] * 3 + ["III.III.III...."]
    body = Body(3, 30, 0, 0, True, 7, 0, 1)
    job = JobProgress()
    job.glass_landing(tiles, replace(body, on_ground=False))
    assert not job.marks
    for x in (0, 1, 2, 4, 8):
        job.glass_landing(tiles, replace(body, x=x*TILE+3))
    assert job.count(3, 0) == JOBS[3].goal


def test_race_is_opt_in_and_climbable_from_its_clock(sim):
    sim._load_chapter(4)
    clock, flag = sim.chapter["sideJob"]["nodes"]
    place(sim, clock["x"], clock["y"])
    sim.step(InputState())
    assert not sim.job.timer
    sim.step(InputState(up=True))
    assert sim.job.timer == RACE_TICKS
    sim.step(InputState(pause=True))
    sim.step(InputState())
    assert sim.job.timer == RACE_TICKS
    sim.step(InputState(pause=True))
    for _ in range(RACE_TICKS):
        if sim.body.feet[1] > (flag["y"] + 1) * TILE + .01:
            sim.step(InputState(up=True))
        else:
            sim.step(InputState(left=flag["x"] < clock["x"], right=flag["x"] > clock["x"]))
        if sim.job.complete:
            break
    assert sim.job.complete and sim.job.timer == 0


def test_expired_race_rearms_and_does_not_survive_reload_or_retry(sim, tmp_path):
    sim._load_chapter(4)
    clock, flag = sim.chapter["sideJob"]["nodes"]
    sim.job.timer = 1
    place(sim, flag["x"], flag["y"])
    sim.step(InputState())
    assert not sim.job.complete
    sim.accessibility.precision_assist = True
    place(sim, clock["x"], clock["y"])
    sim.step(InputState(up=True))
    assert sim.job.timer == RACE_TICKS * 2
    assert not reload_save(sim, tmp_path / "race.json").job.timer
    sim._retry_checkpoint()
    assert not sim.job.timer


@pytest.mark.parametrize("vault,built,parries", [(1, 1, 0), (1, 0, 2), (0, 1, 2)])
def test_goliath_accepts_any_two_different_methods(sim, vault, built, parries):
    sim._load_chapter(5)
    sim.rebuttals = 12
    sim._check_job()
    assert not sim.job.complete
    sim.job.vault, sim.job.built, sim.rebuttals = bool(vault), bool(built), parries
    sim._check_job()
    assert sim.job.complete


def test_best_grade_persists_and_lower_grade_does_not_replace_it(sim, tmp_path):
    chapter = CAMPAIGN_ROSTER[0]
    sim.job.boss_read = 3
    sim.rebuttals = 2
    sim.score = 8000
    sim._advance_after_boss(chapter.boss.id)
    assert sim.chapter_bests == {chapter.id: "S"}
    loaded = reload_save(sim, tmp_path / "grade.json")
    assert loaded.chapter_bests == sim.chapter_bests
    loaded._load_chapter(0)
    assert not loaded.mastery_medals
    loaded._advance_after_boss(chapter.boss.id)
    assert loaded.chapter_bests == sim.chapter_bests


def test_old_campaign_without_markers_offers_a_playable_fallback(sim):
    sim.world.chapters[1].pop("sideJob")
    sim._load_chapter(1)
    assert sim.job_brief == LEGACY_JOB
    sim.rebuttals = 2
    sim._check_job()
    assert sim.job.complete and "JOB" in sim.mastery_medals
