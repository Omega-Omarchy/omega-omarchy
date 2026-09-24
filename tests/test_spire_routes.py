"""Board, ride and leave the generated hoists through ordinary game ticks."""

from copy import deepcopy
from dataclasses import replace

import pytest

from omega_omarchy.chapter_design import spire_layout
from omega_omarchy.generation import generate_world
from omega_omarchy.physics import InputState, SOLID, TILE, overlapping_tiles
from omega_omarchy.sim import GameSim


@pytest.fixture(scope="module")
def world():
    return generate_world("omega-fixture-1", chapter_ids=("corrupted-install",), force_logo=True)


@pytest.fixture
def sim(world):
    sim = GameSim.new()
    sim.world = deepcopy(world)
    sim._load_chapter(0)
    sim.scene = "action"
    return sim


def _hoist(sim):
    return next(entity for entity in sim.entities if entity.extra.get("motion") == "hoist")


def _on_cab(sim, cab, x):
    sim.body = replace(sim.body, x=x, y=cab.y * TILE - 18, vx=0, vy=0, on_ground=True)


def test_hoist_warp_stages_on_the_boarding_stair(sim):
    assert sim.dev_warp("corrupted-install:hoist") == "corrupted-install:hoist:map-1"
    cab = _hoist(sim)
    assert sim.body.feet[0] == (cab.x - 2.5) * TILE
    assert sim.body.feet[1] == (cab.extra["restY"] + 1) * TILE
    assert not overlapping_tiles(sim.tiles, sim.body.x, sim.body.y, sim.body.width, sim.body.height, SOLID)
    for _ in range(10):
        sim.step(InputState())
    assert sim.body.on_ground


@pytest.mark.parametrize("side", ["left", "right"])
def test_hoist_carries_partial_body_contact_at_either_edge(sim, side):
    cab = _hoist(sim)
    sim.entities = [cab]
    # Two pixels of the body still overlap the top face. Contact must agree
    # with the platform landing resolver, which also uses body overlap.
    x = cab.x * TILE - 8 if side == "left" else (cab.x + cab.extra["width"]) * TILE - 2
    _on_cab(sim, cab, x)
    # Stop short of the landing overhang: an off-center rider should have to
    # jump onto that shelf, rather than being carried through its underside.
    for _ in range(60):
        sim.step(InputState())
    assert cab.y == pytest.approx(cab.extra["restY"] - 3)
    assert sim.body.feet[1] == pytest.approx(cab.y * TILE)
    assert sim.body.on_ground


def test_jumping_up_through_a_hoist_does_not_activate_it(sim):
    cab = _hoist(sim)
    sim.entities = [cab]
    _on_cab(sim, cab, (cab.x + 1) * TILE)
    sim.body = replace(sim.body, y=sim.body.y + 1, vy=-1, on_ground=False)
    sim.step(InputState())
    assert cab.y == cab.extra["restY"]
    assert not sim.body.on_ground


def test_hoist_stops_below_an_edited_ceiling_and_resumes_after_removal(sim):
    cab = _hoist(sim)
    sim.entities = [cab]
    _on_cab(sim, cab, (cab.x + 1) * TILE)
    x, y = int(cab.x + 1), int(cab.y) - 4
    row = sim.tiles[y]
    sim.tiles[y] = row[:x] + "=" + row[x + 1:]
    for _ in range(80):
        sim.step(InputState())
        assert not overlapping_tiles(sim.tiles, sim.body.x, sim.body.y, sim.body.width, sim.body.height, SOLID)
    assert cab.extra["crownY"] < cab.y < cab.extra["restY"]
    sim.tiles[y] = row
    for _ in range(150):
        sim.step(InputState())
    assert cab.y == pytest.approx(cab.extra["crownY"])


def test_board_ride_collect_and_return_without_an_air_jump(sim):
    section = next(s for s in sim.chapter["placements"] if s["route"] == "spire")
    layout = spire_layout(section, len(sim.tiles) - 4)
    cab = _hoist(sim)
    _left, right, rise = layout["stairs"][-1]
    sim.body = replace(sim.body, x=(right - .8) * TILE - 5,
                       y=(len(sim.tiles) - 4 - rise) * TILE - 18, vx=0, vy=0, on_ground=True)
    initial_score = sim.score
    for tick in range(80):
        sim.step(InputState(right=sim.body.feet[0] < (cab.x + 1.5) * TILE - 1,
                            jump=tick < 30, jump_pressed=tick == 0))
    for _ in range(200):
        sim.step(InputState())
    assert cab.y == pytest.approx(cab.extra["crownY"])
    assert sim.body.feet[1] == pytest.approx(cab.y * TILE)
    reward = next(e for e in sim.entities if e.kind == "item"
                  and e.x == layout["shelf"]["left"] + 1 and e.y == layout["shelf"]["y"] - 1)
    for tick in range(70):
        sim.step(InputState(right=sim.body.feet[0] < (reward.x + .5) * TILE - 4,
                            jump=tick < 30, jump_pressed=tick == 0))
    assert sim.body.on_ground
    assert sim.body.feet[1] == pytest.approx(layout["shelf"]["y"] * TILE)
    assert sim.score > initial_score
    assert not reward.alive
    assert not sim.body.air_jump_used
    # Walk off the reward shelf onto the safe lower route; the empty lift
    # returns to its boarding height for a second attempt.
    for _ in range(50):
        sim.step(InputState(right=True))
    for _ in range(180):
        sim.step(InputState())
    assert cab.y == pytest.approx(cab.extra["restY"])
    assert sim.body.on_ground
    assert sim.player_bs == 0
