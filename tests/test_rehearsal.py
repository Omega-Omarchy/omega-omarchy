from copy import deepcopy
from pathlib import Path

import pytest

from omega_omarchy.canonical import sha256_json
from omega_omarchy.generation import generate_world
from omega_omarchy.identity import GENERATOR_VERSION
from omega_omarchy.physics import InputState
from omega_omarchy.rehearsal import FORMAT, Rehearsal, state_digest


@pytest.fixture(scope="module")
def payload():
    world = generate_world("draft-replay", chapter_ids=("corrupted-install",), force_logo=True)
    chapter = world.chapters[0]
    record = {"seed": world.identity.seed, "worldIdentity": world.identity.to_record(),
              "chapter": chapter, "settings": world.settings, "character": world.character}
    draft = {"format": "omega-level-draft-v1", "generatorVersion": GENERATOR_VERSION,
             "seed": record["seed"], "chapterId": chapter["chapterId"],
             "baseDigest": sha256_json(chapter["tiles"]), "tiles": list(chapter["tiles"])}
    return {"format": FORMAT, "fixture": {"record": record, "draft": draft}}


def test_real_input_replay_matches_and_never_mutates_source(payload, monkeypatch):
    before = deepcopy(payload)
    session = Rehearsal(payload)
    def refuse(*args, **kwargs):
        raise AssertionError("Draft wrote a normal save")
    monkeypatch.setattr("omega_omarchy.sim.write_save", refuse)
    for tick in range(300):
        inp = InputState(right=tick < 170, jump=tick % 50 < 20, jump_pressed=tick % 50 == 0,
                         action_pressed=tick % 29 == 0)
        session.sim.step(session.input(inp), frame_seconds=1 / 60)
    session.sim.save_to_disk()
    session.sim.load_from_disk()
    session.sim.export_omega_code()
    session.sim._reroll_world()
    exported = session.export()
    replay = Rehearsal(exported)
    while (inp := replay.input(InputState(left=True))) is not None:
        replay.sim.step(inp, frame_seconds=1 / 60)
    assert state_digest(replay.sim) == exported["finalDigest"]
    assert session.sim.body.x > 4 * 16
    assert payload == before


@pytest.mark.parametrize("mutation", ["version", "anchor", "digest", "mask", "seed"])
def test_rejects_stale_or_malformed_runs(payload, mutation):
    changed = deepcopy(payload)
    draft = changed["fixture"]["draft"]
    if mutation == "version": draft["generatorVersion"] = "old"
    elif mutation == "digest": changed["fixtureDigest"] = "wrong"
    elif mutation == "seed": draft["seed"] = "wrong"
    elif mutation == "mask": changed["inputs"] = [True, -1]
    else:
        y = next(y for y, row in enumerate(draft["tiles"]) if "S" in row)
        draft["tiles"][y] = draft["tiles"][y].replace("S", ".")
    with pytest.raises(ValueError):
        Rehearsal(changed)


def test_discard_and_restart_preserve_original_and_dynamic_features(payload):
    first = Rehearsal(payload)
    second = Rehearsal(payload)
    assert first.sim.body == second.sim.body
    assert first.sim.entities == second.sim.entities
    assert any(e.extra.get("motion") == "hoist" for e in first.sim.entities)
    first.sim.tiles[20] = "#" * len(first.sim.tiles[20])
    assert second.sim.tiles != first.sim.tiles


def test_workshop_pickup_build_and_skyway_payoff_use_real_simulation(payload):
    from omega_omarchy.chapter_design import workshop_layout
    changed = deepcopy(payload)
    changed["fixture"]["start"] = "workshop"
    session = Rehearsal(changed)
    sim = session.sim
    for _ in range(140):
        sim.step(InputState(right=sim.scene == "action"))
        if sim.scene == "edit":
            break
    assert sim.scene == "edit", "walking into the workshop pickup should open the event"
    section = next(s for s in sim.chapter["placements"] if s["route"] == "workshop")
    plan = workshop_layout(section, len(sim.tiles) - 4)
    for x in range(*plan["gap"]):
        sim.edit_cursor = (x, plan["floor"])
        sim.step(InputState(action_pressed=True))
    assert sim.edit_budget_used == 3
    assert sim.edit_goal_ready
    sim.step(InputState(jump_pressed=True))
    assert sim.scene == "flight"
    assert len([e for e in sim.entities if e.extra.get("skyway")]) == 2
    assert all(sim.tiles[plan["floor"]][x] == "=" for x in range(*plan["gap"]))
