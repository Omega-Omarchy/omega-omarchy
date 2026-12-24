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


def test_later_chapter_rehearsal_preserves_its_campaign_identity_and_construction_start():
    world = generate_world("garden-rehearsal", force_logo=True)
    chapter = world.chapters[3]
    record = {"seed": world.identity.seed, "worldIdentity": world.identity.to_record(),
              "chapter": chapter, "worldChapters": world.chapters, "settings": world.settings,
              "character": world.character}
    draft = {"format": "omega-level-draft-v1", "generatorVersion": GENERATOR_VERSION,
             "seed": record["seed"], "chapterId": chapter["chapterId"],
             "baseDigest": sha256_json(chapter["tiles"]), "tiles": chapter["tiles"]}
    sim = Rehearsal({"format": FORMAT, "fixture": {"record": record, "draft": draft,
                                                  "start": "construction"}}).sim
    assert sim.chapter_index == 3 and sim.chapter["palette"] == "garden"
    assert next(e for e in sim.entities if e.kind == "boss").extra["boss"] == "garden-gatekeeper"
    for _ in range(600):
        sim.step(InputState())
        if sim.scene == "edit":
            break
    assert sim.scene == "edit" and sim.edit_reward is not None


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


def test_replay_digest_ignores_libm_roundoff_but_detects_real_motion(payload):
    from dataclasses import replace
    sim = Rehearsal(payload).sim
    sim.entities[0].extra["angle"] = 0.00940579037937701
    before = state_digest(sim)
    sim.entities[0].extra["angle"] = 0.009405790379377013
    assert state_digest(sim) == before
    sim.body = replace(sim.body, x=sim.body.x + .001)
    assert state_digest(sim) != before


def test_rendering_frequency_cannot_change_camera_or_replay_state(payload):
    import os
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    from omega_omarchy.render import Renderer

    pygame.init()
    pygame.display.set_mode((320, 180))
    renderer = Renderer(ensure_assets=False)
    simulations = [Rehearsal(payload).sim for _ in range(3)]
    initial_x = simulations[0].cam_x
    try:
        for tick in range(55):
            inp = InputState(right=True, jump=tick < 20, jump_pressed=tick == 0)
            for renders, sim in enumerate(simulations):
                sim.step(inp)
                before = state_digest(sim)
                for _ in range(renders):
                    renderer.frame(sim)
                assert state_digest(sim) == before
            assert len({state_digest(sim) for sim in simulations}) == 1
        assert simulations[0].cam_x != initial_x
    finally:
        pygame.quit()


def test_underpass_roof_route_meets_guard_and_leaves_low_cache(payload):
    from omega_omarchy.chapter_design import underpass_layout
    changed = deepcopy(payload)
    changed["fixture"]["start"] = "underpass"
    sim = Rehearsal(changed).sim
    section = next(s for s in sim.chapter["placements"] if s["route"] == "underpass")
    plan = underpass_layout(section, len(sim.tiles) - 4)
    for tick in range(160):
        sim.step(InputState(right=True, jump=tick < 25, jump_pressed=tick == 5))
        if sim.scene == "turn":
            break
    assert sim.scene == "turn"
    assert next(e for e in sim.entities if e.extra.get("in_combat")).extra["home"] == plan["sentry"][0]
    assert next(e for e in sim.entities if e.kind == "item" and (e.x, e.y) == plan["cache"]).alive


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


def test_workshop_pickup_build_opens_a_physical_covered_crossing(payload):
    from omega_omarchy.chapter_design import workshop_layout
    changed = deepcopy(payload)
    changed["fixture"]["start"] = "workshop"
    session = Rehearsal(changed)
    sim = session.sim
    for _ in range(600):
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
    sim.step(InputState(jump_pressed=True))
    for _ in range(1200):
        if sim.scene != "edit":
            break
        sim.step(InputState())
    assert sim.scene == "flight"
    assert not any(e.extra.get("skyway") for e in sim.entities)
    assert all(sim.tiles[plan["floor"]][x] == "=" for x in range(*plan["gap"]))


def test_underpass_slide_collects_cache_without_triggering_roof_guard(payload):
    from omega_omarchy.chapter_design import underpass_layout
    changed = deepcopy(payload)
    changed["fixture"]["start"] = "underpass"
    session = Rehearsal(changed)
    sim = session.sim
    section = next(s for s in sim.chapter["placements"] if s["route"] == "underpass")
    plan = underpass_layout(section, len(sim.tiles) - 4)
    a, b = plan["roof"]
    before = len(sim.inventory)
    sliding = False
    for _ in range(180):
        start_slide = not sliding and sim.body.x + sim.body.width >= a * 16 - 1
        sliding |= start_slide
        inp = InputState(right=True, down=sliding and sim.body.x < b * 16,
                         down_pressed=start_slide)
        sim.step(session.input(inp))
        assert sim.scene == "action"
        if sim.body.x > (b + 1) * 16:
            break
    assert sim.body.x > (b + 1) * 16
    assert len(sim.inventory) == before + 1
    assert not next(e for e in sim.entities if e.kind == "item"
                    and (e.x, e.y) == plan["cache"]).alive
    assert next(e for e in sim.entities if e.kind == "enemy"
                and e.extra.get("home") == plan["sentry"][0]).alive
    exported = session.export()
    replay = Rehearsal(exported)
    while (inp := replay.input(InputState())) is not None:
        replay.sim.step(inp)
    assert state_digest(replay.sim) == exported["finalDigest"]
