from dataclasses import replace

import pytest

from omega_omarchy.generation import generate_world
from omega_omarchy.physics import Body, InputState, TILE, step_body
from omega_omarchy.reachability import normalize_ladder_tiles, reachable_from
from omega_omarchy.sim import GameSim
from omega_omarchy.zone_delta import apply_operations, MAX_PLACED


@pytest.fixture(scope="module", params=["omega-fixture-1", "hanging-gardens-b"])
def world(request):
    return generate_world(request.param, force_logo=True)


def repaired(rows, ascent):
    ops = [{"op": "place", "x": x, "y": y, "tile": "L"} for x, y in ascent["repair"]]
    assert len(ops) <= MAX_PLACED
    return normalize_ladder_tiles(apply_operations(rows, ops))


def test_every_playfield_has_a_physical_buildable_ascent_and_safe_required_route(world):
    for chapter in world.chapters:
        for spec in [chapter, *chapter["maps"]]:
            upper, rows = spec["upperTraversal"], spec["tiles"]
            assert upper["mode"] == "construction" and upper["ascents"], chapter["chapterId"]
            assert not upper["lifts"] and not any("K" in row for row in rows)
            baseline = reachable_from(rows, tuple(upper["ascents"][0]["trigger"]), network_pairs=upper.get("networkPairs", True))
            assert all(tuple(p) not in baseline for p in upper["entries"])
            for ascent in upper["ascents"]:
                assert tuple(ascent["base"]) in baseline
                assert tuple(ascent["goal"]) not in baseline
                reached = reachable_from(repaired(rows, ascent), tuple(ascent["base"]), network_pairs=upper.get("networkPairs", True))
                assert tuple(ascent["goal"]) in reached
                assert all(tuple(p) in reached for p in upper["entries"])


def test_repaired_climbs_work_with_actual_ladder_physics(world):
    for chapter in world.chapters:
        ascent = chapter["upperTraversal"]["ascents"][0]
        rows = repaired(chapter["tiles"], ascent)
        x, y = ascent["base"]
        body = Body(x*TILE+3, (y+1)*TILE-18, 0, 0, True, 7, 0, 1)
        for tick in range(1000):
            body = step_body(body, InputState(up=True), rows)
            if body.feet[1] <= 13*TILE:
                break
        assert body.feet[1] <= 13*TILE, (chapter["chapterId"], body)


def test_later_construction_sites_offer_a_platform_solution_as_well_as_ladders(world):
    sites = [(chapter, ascent) for chapter in world.chapters
             for ascent in chapter["upperTraversal"]["ascents"]
             if ascent["style"] == "stepping-stones"]
    assert sites, "the campaign must include construction beyond the introductory ladder"
    for chapter, ascent in sites:
        ops = ascent["platformRepair"]
        assert len(ops) <= MAX_PLACED
        rows = normalize_ladder_tiles(apply_operations(chapter["tiles"], ops))
        reached = reachable_from(rows, tuple(ascent["base"]))
        assert tuple(ascent["goal"]) in reached
        assert all(tuple(p) in reached for p in chapter["upperTraversal"]["entries"])
        x, base = ascent["base"]
        body = Body(x*TILE+3, (base+1)*TILE-18, 0, 0, True, 7, 0, 1)
        # Physically jump between the built steps, the authored suspended
        # step and the cache landing. The optional ladder is never installed.
        for column, feet_y in ((x-3, base-2), (x+1, base-5), (x+3, base-8),
                               (x+1, base-12)):
            for tick in range(180):
                dx = column*TILE+8-body.center[0]
                # Rise beside the cache before steering onto it; moving
                # underneath its solid edge first would bonk the ceiling.
                if feet_y == base-12 and body.feet[1] > feet_y*TILE and tick < 25:
                    dx = 0
                body = step_body(body, InputState(left=dx < -1, right=dx > 1,
                                                  jump=True, jump_pressed=tick < 2), rows)
                if body.on_ground and abs(body.feet[1]-feet_y*TILE) < .01:
                    break
            else:
                pytest.fail(f"{chapter['chapterId']}: platform route stalled at {column,feet_y}: {body}")


def edit_ascent():
    sim = GameSim.from_play_now(seed="omega-fixture-1")
    ascent = sim.active_upper_route["ascents"][0]
    x, y = ascent["trigger"]
    sim.body = replace(sim.body, x=x*TILE+3, y=(y+1)*TILE-18, vx=0, vy=0)
    sim._snap_camera(); sim._begin_flight(); sim._enter_edit()
    assert sim.edit_reward == tuple(ascent["goal"])
    return sim, ascent


def test_cancel_preserves_the_authored_reward():
    sim, ascent = edit_ascent()
    reward = next(e for e in sim.entities if (e.x,e.y) == tuple(ascent["goal"]))
    sim._step_edit(InputState(interact=True))
    assert reward.alive and not reward.extra.get("edit_route_bonus")
    assert not reward.extra.get("edit_pending")


def test_sealed_construction_is_physical_persistent_and_has_one_reward(tmp_path):
    sim, ascent = edit_ascent()
    sim.edit_ops = [{"op": "place", "x": x, "y": y, "tile": "L"} for x,y in ascent["repair"]]
    assert sim._refresh_edit_preview() and sim.edit_goal_ready
    sim._seal_edit()
    assert sim.scene == "flight", sim.messages[-1]
    assert sim.active_upper_route["unlocked"]
    assert not any(e.extra.get("skyway") for e in sim.entities)
    assert sim.world.chapters[0]["upperTraversal"]["unlocked"]
    sim.save_path = tmp_path / "built-ascent.json"
    sim.save_to_disk(); sim.load_from_disk()
    rewards = [e for e in sim.entities if e.alive and (e.x,e.y) == tuple(ascent["goal"])]
    assert len(rewards) == 1 and rewards[0].extra.get("edit_route_bonus")
    assert all(sim.tiles[y][x] in "L+" for x,y in ascent["repair"])
    assert sim.active_upper_route["unlocked"]


def test_garden_routes_reach_deep_into_the_vertical_playfield(world):
    garden = next(c for c in world.chapters if c["chapterId"] == "walled-garden")
    sections = garden["placements"]
    assert len({s["route"] for s in sections}) == 4
    assert max(s["rise"] for s in sections) >= 26
    assert all(a["route"] != b["route"] for a,b in zip(sections,sections[1:]))
    floor = garden["height"] - 4
    assert sum(row.count("C") for row in garden["tiles"][:floor-20]) >= 10
    assert garden["reachability"]["bossReachableWithoutRare"]


def test_brush_undo_redo_and_budget_rendering_do_not_repeat_map_scans(monkeypatch):
    from test_edit_challenge import workshop
    sim = workshop()
    sim.edit_cursor = (10,10)
    sim._step_edit(InputState(action_pressed=True))
    sim.tick += 1
    sim._step_edit(InputState(right=True, action=True))
    assert sim.edit_budget_used == sim.edit_placed_used == 2
    sim._step_edit(InputState(interact=True))
    assert sim.edit_budget_used == 1 and sim.tiles[10][11] == "."
    sim._step_edit(InputState(turn=True, turn_pressed=True, interact=True))
    assert sim.edit_budget_used == 2 and sim.tiles[10][11] == "="
    assert sim.edit_tile_index == 0
    assert len(sim.zone_history) <= 2
    def unexpected(*args):
        raise AssertionError("an idle budget label must not reapply the entire map")
    monkeypatch.setattr("omega_omarchy.sim.apply_operations", unexpected)
    for _ in range(30):
        assert sim.edit_budget_used == sim.edit_placed_used == 2


def test_live_forecast_is_cooperative_and_discards_an_undone_stroke():
    sim, ascent = edit_ascent()
    sim.edit_tile_index = 1
    for point in ascent["repair"]:
        sim.edit_cursor = tuple(point)
        sim._step_edit(InputState(action_pressed=True))
    assert sim.edit_forecast_job is not None and not sim.edit_goal_ready
    for _ in range(180):
        sim._step_edit(InputState())
        if sim.edit_forecast_job is None:
            break
    assert sim.edit_forecast_job is None and sim.edit_goal_ready
    sim._step_edit(InputState(interact=True))
    assert sim.edit_forecast_job is not None and not sim.edit_goal_ready
    sim._step_edit(InputState(customize=True))
    assert sim.edit_forecast_job is None and not sim.edit_goal_ready


def test_holding_the_brush_at_a_map_edge_does_not_repaint_or_repeat_feedback():
    from test_edit_challenge import workshop
    sim = workshop()
    sim.edit_cursor = (sim._edit_bounds()[2], 5)
    sim._step_edit(InputState(action_pressed=True))
    before = list(sim.messages)
    for _ in range(180):
        sim.tick += 1
        sim._step_edit(InputState(right=True, action=True))
    assert sim.edit_budget_used == 1
    assert sim.messages == before


def test_new_cow_map_uses_the_same_physical_construction_system():
    sim = GameSim.from_play_now()
    sim.dev_warp("cow")
    upper = sim.active_upper_route
    assert upper["mode"] == "construction" and upper["ascents"]
    ascent = upper["ascents"][0]
    assert tuple(ascent["goal"]) not in reachable_from(sim.tiles, tuple(ascent["trigger"]))
    reached = reachable_from(repaired(sim.tiles, ascent), tuple(ascent["trigger"]))
    assert tuple(ascent["goal"]) in reached
