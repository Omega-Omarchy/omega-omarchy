from pathlib import Path

from PIL import Image
import pytest

from omega_omarchy.mob_animation import MOBS, SIGN_MOBS, SOURCE_FACING, mob_facing, mob_flip, mob_pose, mob_rel
from omega_omarchy.sim import ENEMY_BEHAVIORS


def test_placard_projection_rounds_only_the_final_coefficients():
    from omega_omarchy.mob_art import _projective_map

    # The bottom of this trapezoid is exactly two thirds as wide as its top.
    panel = ((0, 0), (420, 0), (420, 180), (0, 180))
    corners = ((0, 0), (3, 0), (2, 2), (0, 2))
    expected = (140, 0, 0, 0, 60, 0, 0, -1/6)
    for order in ((0, 1, 2, 3), (2, 3, 0, 1), (1, 0, 3, 2)):
        assert _projective_map([corners[i] for i in order], [panel[i] for i in order]) == expected
    with pytest.raises(ValueError, match="Degenerate"):
        _projective_map([(0, 0)] * 4, panel)


def test_all_current_mobs_have_distinct_transparent_frames_at_every_tier():
    assert set(ENEMY_BEHAVIORS) <= MOBS
    root = Path(__file__).resolve().parents[1] / "assets/fidelity"
    for mob in MOBS:
        for fidelity, size in (("sixteen-bit", 28), ("high", 48), ("ultra", 80)):
            for converted in (False, True):
                frames = [Image.open(root / fidelity / f"enemies/{mob}{'-converted' if converted else ''}-frame-{i}.png") for i in range(4)]
                assert all(im.size == (size, size) and im.mode == "RGBA" for im in frames)
                assert len({im.tobytes() for im in frames}) == 4
                assert all(im.getchannel("A").getextrema() == (0, 255) for im in frames)
                if mob in {"cow", "llama"}:
                    assert all(im.tobytes() == Image.open(root / fidelity / f"enemies/{mob}-frame-{i}.png").tobytes() for i, im in enumerate(frames))


@pytest.mark.parametrize("mob", sorted(MOBS))
def test_rpg_mobs_only_animate_during_their_own_action(mob):
    assert {mob_pose(mob, t, acting=False) for t in range(120)} == {0}
    assert {mob_pose(mob, t, acting=True) for t in range(120)} == {1, 3}
    assert len({mob_pose(mob, t) for t in range(120)}) == 3


def test_frame_selection_is_read_only_and_tracks_action():
    extra = {"behavior": "jump", "offset_y": -4, "home": 12}
    assert mob_pose("cache-gremlin", 10, extra=extra) == 3
    assert extra == {"behavior": "jump", "offset_y": -4, "home": 12}
    assert mob_rel("legacy-pack-mob", 10) == "enemies/legacy-pack-mob.png"


def test_recovering_wasp_keeps_beating_its_wings_as_it_climbs():
    extra = {"behavior": "fly", "attack_state": "recover"}
    assert {mob_pose("packet-wasp", t, extra=extra) for t in range(30)} == {0, 1, 2}
    assert mob_pose("packet-wasp", 10, extra=extra, acting=False) == 0


def test_garden_charge_uses_cached_centered_rotations_in_both_facings(monkeypatch):
    import os
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    from copy import deepcopy
    from omega_omarchy.generation import generate_world
    from omega_omarchy.render import Renderer
    from omega_omarchy.sim import Entity, GameSim
    pygame.init(); pygame.display.set_mode((960,540))
    sim = GameSim.new("garden-lean")
    sim.world = generate_world("garden-lean", chapter_ids=("corrupted-install",))
    sim._load_chapter(0); sim.scene = "action"
    actor = Entity("enemy",sim.body.x/16+2,sim.body.y/16-1,
                   extra={"variant":"garden-glitch", "behavior":"fly", "attack_state":"windup",
                          "attack_duration":30, "attack_ticks":30, "attack_facing":1})
    sim.entities = [actor]
    renderer = Renderer(ensure_assets=False)
    rotations = []
    original = pygame.transform.rotate
    def rotate(image,angle):
        rotations.append(angle)
        return original(image,angle)
    monkeypatch.setattr(pygame.transform,"rotate",rotate)
    for repeat in range(2):
        for direction in (-1,1):
            actor.extra["attack_facing"] = direction
            for tick in range(31):
                sim.tick = tick
                actor.extra["attack_ticks"] = 30-tick
                before = deepcopy(actor)
                renderer.frame(sim)
                assert actor == before
        if repeat == 0:
            count = len(rotations)
    assert set(rotations) == {15,30,45} and len(rotations) == count
    assert count <= 3*3*2
    pygame.quit()


@pytest.mark.parametrize("variant,redirect", [("justice-signaler", False), ("detractabot", False),
                                             ("detractabot", True), ("cow", False), ("llama", False)])
def test_companion_attack_pose_follows_an_actual_assist_then_releases(variant, redirect):
    from omega_omarchy.physics import Body
    from omega_omarchy.sim import Entity, GameSim
    sim = GameSim.new("companion-animation")
    sim.body = Body(32, 46, 0, 0, True, 7, 0, 1)
    ally = Entity("enemy", 4, 3, extra={"variant": variant, "companion": True,
                  "converted": True, "assist_cooldown": 1, "behavior": "jump",
                  "offset_y": -8, "cooldown": 82})
    target = Entity("enemy", 7, 3, extra={"variant": "cache-gremlin", "hp": 2})
    sim.entities = [ally, target]
    if redirect:
        sim.enemy_projectiles = [{"x": 72, "y": 54, "vx": -2, "vy": 0, "life": 30}]
    # A converted enemy's old jump and shot state cannot freeze its pose.
    assert mob_pose(variant, 0, extra=ally.extra) != 3
    sim._tick_companions()
    assert len(sim.projectiles) == 1 and sim.projectiles[0]["ally"]
    assert mob_pose(variant, 0, extra=ally.extra) == 3
    assert mob_facing(variant, ally.extra) == 1, "face the assisted target, even while following left"
    assert mob_pose(variant, 0, extra=ally.extra, acting=False) == 0
    if redirect:
        assert not sim.enemy_projectiles
    for _ in range(12):
        sim._tick_companions()
    assert mob_pose(variant, 0, extra=ally.extra) != 3
    assert mob_facing(variant, ally.extra) == -1
    assert len(sim.projectiles) == 1


def test_garden_flames_change_without_displacing_the_rigid_jar():
    import numpy as np
    root = Path(__file__).resolve().parents[1] / "assets/fidelity"
    for fidelity, size in (("sixteen-bit", 28), ("high", 48), ("ultra", 80)):
        frames = [np.array(Image.open(root / fidelity / f"enemies/garden-glitch-frame-{i}.png")) for i in range(4)]
        # This region is below the bronze pods, so differences must be exhaust.
        flames = [p[round(size * .76):] for p in frames]
        assert len({p.tobytes() for p in flames}) == 4
        cap_tops = []
        for pixels in frames:
            opaque = pixels[:, :, 3] > 128
            cap_tops.append(np.where(opaque)[0].min())
        assert max(cap_tops) - min(cap_tops) <= 1


def test_justice_static_portraits_share_the_rebuilt_neutral_signs():
    root = Path(__file__).resolve().parents[1] / "assets/fidelity"
    for fidelity in ("sixteen-bit", "high", "ultra"):
        for suffix in ("", "-converted"):
            stem = root / fidelity / f"enemies/justice-signaler{suffix}"
            assert stem.with_suffix(".png").read_bytes() == Path(f"{stem}-frame-0.png").read_bytes()


def test_world_mob_frames_reuse_fits_without_morphing_or_mutating_actors(monkeypatch):
    import os
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    from copy import deepcopy
    from omega_omarchy.generation import generate_world
    from omega_omarchy.render import Renderer
    from omega_omarchy.sim import Entity, GameSim

    pygame.init()
    pygame.display.set_mode((960, 540))
    sim = GameSim.new("mob-render")
    sim.world = generate_world("mob-render", chapter_ids=("corrupted-install",))
    sim._load_chapter(0)
    sim.scene = "action"
    floor = len(sim.tiles) - 4
    sim.entities = [Entity("enemy", 6 + i, floor - 1, extra={"variant": mob, "home": i, "behavior": "fly"}) for i, mob in enumerate(sorted(MOBS))]
    renderer = Renderer(ensure_assets=False)
    def no_rotate(*args, **kwargs):
        raise AssertionError("Authored mob frames must not be rotated")
    monkeypatch.setattr(pygame.transform, "rotate", no_rotate)
    flips = []
    original_flip = pygame.transform.flip
    def count_flip(*args, **kwargs):
        flips.append(1)
        return original_flip(*args, **kwargs)
    monkeypatch.setattr(pygame.transform, "flip", count_flip)
    for repetition in range(2):
        for direction in (-1, 1):
            for entity in sim.entities:
                entity.extra["dir"] = direction
            before = deepcopy(sim.entities)
            for tick in range(40):
                sim.tick = tick
                renderer.frame(sim)
            assert sim.entities == before
        if repetition == 0:
            cache_keys, flip_count = set(renderer._actor_transform_cache), len(flips)
    assert set(renderer._actor_transform_cache) == cache_keys
    assert len(cache_keys) <= len(MOBS) * 8
    assert flip_count > 0 and len(flips) == flip_count, "turns must reuse cached transforms"
    pygame.quit()


def test_both_sign_directions_preserve_the_actor_registration_at_every_tier():
    import numpy as np
    root = Path(__file__).resolve().parents[1] / "assets/fidelity"
    for mob in SIGN_MOBS:
        direction = -SOURCE_FACING[mob]
        assert not mob_flip(mob, direction), "the lettering-safe frame must never be flipped again"
        for tier, size in (("sixteen-bit", 28), ("high", 48), ("ultra", 80)):
            for converted in (False, True):
                for tick in (0, 10, 30, 12):
                    args = dict(converted=converted, acting=True if tick == 12 else None)
                    native = Image.open(root / tier / mob_rel(mob, tick, facing=SOURCE_FACING[mob], **args))
                    reverse = Image.open(root / tier / mob_rel(mob, tick, facing=direction, **args))
                    mirror = native.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                    assert reverse.size == native.size == (size, size)
                    assert reverse.getchannel("A").tobytes() == mirror.getchannel("A").tobytes()
                    assert reverse.tobytes() != mirror.tobytes(), "the sign must retain readable text"
                    assert np.array_equal(np.array(reverse)[int(size * .7):], np.array(mirror)[int(size * .7):])


@pytest.mark.parametrize("variant", sorted(MOBS))
def test_source_facing_and_requested_world_directions(variant):
    assert not mob_flip(variant, SOURCE_FACING[variant])
    for direction in (-1, 1):
        assert mob_facing(variant, {"dir": direction}) == direction
        assert mob_flip(variant, direction) == (variant not in SIGN_MOBS and direction != SOURCE_FACING[variant])


def test_patrol_turn_changes_the_displayed_direction_without_extra_movement():
    from omega_omarchy.sim import Entity, GameSim
    sim = GameSim.new("patrol-facing")
    sim.tiles = [".........." for _ in range(6)]
    actor = Entity("enemy", 6, 3, extra={"home": 3, "dir": 1, "variant": "cow"})
    sim.entities = [actor]
    sim._patrol_enemies()
    assert actor.x == 6 and mob_facing("cow", actor.extra) == -1
    sim._patrol_enemies()
    assert actor.x == 5 and mob_facing("cow", actor.extra) == -1


@pytest.mark.parametrize("direction", [-1, 1])
@pytest.mark.parametrize("behavior,variant", [("shoot", "dogma-sprite")])
def test_shooter_faces_its_shot_then_returns_to_patrol_direction(direction, behavior, variant):
    from omega_omarchy.physics import Body
    from omega_omarchy.sim import Entity, GameSim
    sim = GameSim.new("shot-facing")
    sim.body = Body((6 + direction * 3) * 16, 46, 0, 0, True, 7, 0, 1)
    actor = Entity("enemy", 6, 3, extra={"variant": variant, "behavior": behavior,
                                        "dir": -direction, "cooldown": 1})
    sim.entities = [actor]
    sim._tick_enemy_behaviors()
    assert sim.enemy_projectiles[0]["vx"] * direction > 0
    assert mob_facing(variant, actor.extra) == direction
    assert actor.extra["dir"] == -direction, "aiming cannot reverse the patrol"
    for _ in range(14):
        sim._tick_enemy_behaviors()
    assert mob_facing(variant, actor.extra) == -direction


def test_companion_turns_with_following_and_faces_the_player_direction_at_rest():
    from dataclasses import replace
    from omega_omarchy.physics import Body
    from omega_omarchy.sim import Entity, GameSim
    sim = GameSim.new("follow-facing")
    sim.body = Body(160, 46, 0, 0, True, 7, 0, 1)
    ally = Entity("enemy", 4, 3, extra={"variant": "justice-signaler", "companion": True,
                                        "converted": True, "assist_cooldown": 999})
    sim.entities = [ally]
    sim._tick_companions()
    assert mob_facing("justice-signaler", ally.extra) == 1
    sim.body = replace(sim.body, x=0, facing=-1)
    sim._tick_companions()
    assert mob_facing("justice-signaler", ally.extra) == -1
    ally.x = sim.body.center[0] / 16 + 1.45
    ally.extra["dir"] = 1
    sim._tick_companions()
    assert mob_facing("justice-signaler", ally.extra) == -1


def test_rpg_mobs_face_the_opposing_formation_in_idle_and_action(monkeypatch):
    import os
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    from omega_omarchy.generation import generate_world
    from omega_omarchy.render import Renderer
    from omega_omarchy.sim import Entity, GameSim

    pygame.init()
    pygame.display.set_mode((960, 540))
    sim = GameSim.new("rpg-facing")
    sim.world = generate_world("rpg-facing", chapter_ids=("corrupted-install",))
    sim._load_chapter(0)
    sim.converted = ["justice-signaler", "detractabot"]
    renderer = Renderer(ensure_assets=False)
    shown = {}
    blit = renderer._battle_actor_blit

    def record(surf, state, sprite, xy, actor):
        shown[actor] = sprite
        return blit(surf, state, sprite, xy, actor)

    monkeypatch.setattr(renderer, "_battle_actor_blit", record)
    for foe in ("cow", "detractabot"):
        sim.combat = None
        sim._begin_combat(Entity("enemy", 6, 3, extra={"variant": foe}), boss=False)
        for active in ("", "foe", "justice-signaler", "detractabot"):
            sim.tick = 12
            sim.battle_actor = active
            sim.battle_delay_ticks = 10 if active else 0
            sim.battle_stage_ticks = 20
            shown.clear()
            renderer.frame(sim)
            assert {"foe", "justice-signaler", "detractabot"} <= shown.keys()
            for actor, variant, converted, reverse_suffix, flip in (
                ("foe", foe, False, "-left" if foe == "detractabot" else "", foe == "cow"),
                ("justice-signaler", "justice-signaler", True, "-right", False),
                ("detractabot", "detractabot", True, "", False),
            ):
                pose = 3 if actor == active else 0
                rel = f"enemies/{variant}{'-converted' if converted else ''}-frame-{pose}{reverse_suffix}.png"
                expected = renderer._fit(renderer._fid(sim, rel), shown[actor].get_size())
                if flip:
                    expected = pygame.transform.flip(expected, True, False)
                assert pygame.image.tobytes(shown[actor], "RGBA") == pygame.image.tobytes(expected, "RGBA")
    pygame.quit()
