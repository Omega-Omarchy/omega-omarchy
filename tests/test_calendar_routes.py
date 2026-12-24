"""Calendar presentation, actual pickups, and local-save boundaries."""

from copy import deepcopy
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
import re

import pytest

from omega_omarchy import field_save, seasons
from omega_omarchy.feedback import capture_context
from omega_omarchy.physics import SOLID, TILE, InputState, step_body
from omega_omarchy.save import make_save, read_save, write_save
from omega_omarchy.sim import GameSim, RARE_BS_RESET_ITEM


@pytest.fixture(scope="module", params=[(r.seed, d) for r in seasons.ROUTES
                                        for d in ("casual", "standard", "precise")],
                ids=lambda row: "-".join(row))
def run(request):
    seed, difficulty = request.param
    game = GameSim.new(seed)
    game.installer.choices.difficulty = difficulty
    game.confirm_play_now(skip_prologue=True)
    return game


def test_annual_local_spotlights():
    for year in (2026, 2027, 2028):
        day = date(year, 1, 1)
        while day.year == year:
            expected = None
            if day == date(year, 3, 14):
                expected = "Pi Day"
            elif date(year, 10, 20) <= day <= date(year, 10, 31):
                expected = "Halloween"
            elif date(year, 12, 20) <= day <= date(year, 12, 31):
                expected = "Christmas"
            active = seasons.featured(day)
            assert (active.name if active else None) == expected, day
            day += timedelta(days=1)


def test_site_calendar_matches_the_game():
    source = (Path(__file__).resolve().parents[1] / "website/site.js").read_text()
    assert re.findall(r"start: (\d+), end: (\d+), image: '(\w+)'", source) == [
        (str(r.month * 100 + r.first_day), str(r.month * 100 + r.last_day), r.token)
        for r in seasons.ROUTES
    ]


def test_annual_local_spotlights_leave_an_ordinary_install_unchanged():
    sim = GameSim.new("my-own-seed")
    sim.calendar = seasons.ROUTES[-1]
    sim.step(InputState(interact=True))
    assert sim.installer.step == "input" and sim.installer.choices.seed == "my-own-seed"
    sim = GameSim.new()
    sim.calendar = None
    sim.step(InputState(item=True))
    assert sim.installer.step == "greeter" and sim.calendar is seasons.ROUTES[0]
    sim.step(InputState(left_pressed=True))
    sim.step(InputState(item=True))
    assert sim.installer.step == "input" and sim.installer.choices.seed == "super-key-sleigh"


def test_all_pairs_have_a_real_takeoff_and_a_once_only_reward(run):
    sim = deepcopy(run)
    route = sim.season
    for chapter in range(6):
        pair = route.pair(chapter, sim.world.identity.difficulty)
        sim._load_chapter(chapter)
        previous = sim.inventory.count(route.prize)
        for i, (m, x, y) in enumerate(pair):
            sim._activate_map(m, reset_body=True)
            row = y + 1 + 3*i
            assert sim.tiles[row][x] in "#=I"
            assert all(tiles[x] not in SOLID for tiles in sim.tiles[y-1:row])
            sim.body = replace(sim.body, x=x*TILE+3, y=row*TILE-18, on_ground=True)
            e = next(e for e in sim.entities if e.kind == "souvenir" and e.extra["slot"] == chapter*2+i)
            if i:
                assert not sim._entity_overlaps_player(e, full_sprite=True)
                for frame in range(20):
                    sim.body = step_body(sim.body, InputState(jump=True, jump_pressed=frame == 0), sim.tiles)
                    if sim._entity_overlaps_player(e, full_sprite=True):
                        break
            assert sim._entity_overlaps_player(e, full_sprite=True)
            sim._collect_souvenir(e)
            assert not e.alive
        assert sim.inventory.count(route.prize) == previous + 1
        sim._load_chapter(chapter)
        assert not any(e.kind == "souvenir" for entities in sim.chapter_map_entities for e in entities)
    assert len(sim.souvenirs) == 12 and RARE_BS_RESET_ITEM in sim.inventory
    assert capture_context(sim)["souvenirs"] == list(range(12))


def test_separate_slots_and_greeter_resume(run, monkeypatch, tmp_path):
    monkeypatch.setattr("omega_omarchy.sim.user_data_dir", lambda: tmp_path)
    sim = deepcopy(run)
    first = next(e for e in sim.entities if e.kind == "souvenir")
    sim._collect_souvenir(first)
    assert sim.save_to_disk()
    slot = tmp_path / (sim.season.seed + ".json")
    assert slot.is_file() and not (tmp_path / "save.json").exists()
    # Even an older or damaged regular save must not block a seasonal one.
    (tmp_path / "save.json").write_text("damaged")
    other = GameSim.new()
    other.step(InputState(turn_pressed=True))
    assert len(other.load_slots) == 2
    other.step(InputState(jump_pressed=True))
    assert other.world is None and other.save_notice_ticks
    other.step(InputState(down_pressed=True))
    other.step(InputState(jump_pressed=True))
    assert other.scene == "action" and other.season == sim.season and other.souvenirs == {0}
    assert other.save_path == slot and other.installer.world is other.world
    assert not any(e.kind == "souvenir" and e.extra["slot"] == 0 for e in other.entities)
    other.save_to_disk()
    assert (tmp_path / "save.json").read_text() == "damaged"


def test_field_resume_revalidates_terrain_and_keeps_spent_pickups(run, tmp_path):
    sim = deepcopy(run)
    x, y = next((x, y) for x in range(100, 150) for y in range(2, len(sim.tiles))
                if field_save.landing(sim.tiles, sim.entities, x, y))
    sim.body = field_save.landing(sim.tiles, sim.entities, x, y)
    sim._remember_landing()
    sim._enter_recovery()
    sim.step(InputState(jump_pressed=True))
    assert sim.body.feet == (x*TILE + 8, y*TILE)
    penguin = next(e for e in sim.entities if e.kind == "penguin")
    block = next(e for e in sim.entities if e.kind == "block")
    sim._trigger_block(block)
    penguin.alive = False
    sim.save_path = tmp_path / "field.json"
    sim.step(InputState(pause=True))
    sim.step(InputState(action_pressed=True))
    restored = GameSim.new()
    restored.save_path = sim.save_path
    restored.step(InputState(turn_pressed=True))
    assert restored.scene == "action" and restored.body.feet == sim.body.feet
    for old in (penguin, block):
        assert not next(e for e in restored.entities if (e.kind, e.x, e.y) == (old.kind, old.x, old.y)).alive
    assert restored.tiles[int(block.y)][int(block.x)] == "."
    assert restored.score == sim.score
    progress = read_save(sim.save_path)["progress"]
    progress["field"]["landings"] = [[0, -1, y], [0, x, 1], [0, len(sim.tiles[0])-1, y]]
    write_save(sim.save_path, make_save(sim.world.to_record(), progress))
    restored.load_from_disk()
    assert not restored.rest_stops and restored.body.feet != sim.body.feet


def test_failed_save_and_malformed_progress_do_not_replace_live_session(run, tmp_path, monkeypatch):
    sim = deepcopy(run)
    sim.save_path = tmp_path / "bad.json"
    progress = dict(sim.progress_record(), chapterIndex=999, score=999)
    write_save(sim.save_path, make_save(sim.world.to_record(), progress))
    sim.scene = "pause"
    world, body = sim.world, sim.body
    sim.step(InputState(turn_pressed=True))
    assert sim.scene == "pause" and sim.world is world and sim.body is body and sim.score != 999

    def denied(*args):
        raise OSError("disk full")

    monkeypatch.setattr("omega_omarchy.sim.write_save", denied)
    sim.step(InputState(action_pressed=True))
    assert sim.save_notice_ticks and "failed" in sim.save_notice


def test_warden_and_gate_restore_together(run):
    sim = deepcopy(run)
    guard = next(e for e in sim.entities if e.extra.get("warden"))
    sim._convert_side_enemy(guard)
    data = field_save.journal(sim)
    restored = deepcopy(run)
    field_save.restore(restored, data)
    guard = next(e for e in restored.entities if e.extra.get("warden"))
    assert guard.extra["converted"] and restored.tiles[guard.y][guard.x + 1] == "."
    assert not any(e.alive and e.kind == "gate" and e.x == guard.x + 1 for e in restored.entities)
