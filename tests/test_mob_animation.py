from pathlib import Path

from PIL import Image
import pytest

from omega_omarchy.mob_animation import MOBS, mob_pose, mob_rel
from omega_omarchy.sim import ENEMY_BEHAVIORS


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
    assert mob_pose(variant, 0, extra=ally.extra, acting=False) == 0
    if redirect:
        assert not sim.enemy_projectiles
    for _ in range(12):
        sim._tick_companions()
    assert mob_pose(variant, 0, extra=ally.extra) != 3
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
    before = deepcopy(sim.entities)
    renderer = Renderer(ensure_assets=False)
    def no_rotate(*args, **kwargs):
        raise AssertionError("Authored mob frames must not be rotated")
    monkeypatch.setattr(pygame.transform, "rotate", no_rotate)
    for tick in range(40):
        sim.tick = tick
        renderer.frame(sim)
    cache_keys = set(renderer._actor_transform_cache)
    for tick in range(40, 80):
        sim.tick = tick
        renderer.frame(sim)
    assert set(renderer._actor_transform_cache) == cache_keys
    assert len(cache_keys) <= len(MOBS) * 4
    assert sim.entities == before
    pygame.quit()
