#!/usr/bin/env python3
"""Replay Chapter 1 combat against two renderers, natively or in WebAssembly.

Timings exclude presentation and pixel/state checks. Only the simulation is
advanced once per pair; both renderers receive the same state and camera.
Never ship this diagnostic entry point as the playable web game.
"""

from __future__ import annotations

import argparse
import asyncio
import copy
from dataclasses import replace
import json
import math
from pathlib import Path
import sys
import time

import pygame

from benchmark_render import median, reference_renderer
from omega_omarchy.generation import generate_world
from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.physics import InputState, TILE
from omega_omarchy.render import Renderer
from omega_omarchy.sim import GameSim


def metrics(values):
    return {"medianMs": round(median(values), 3),
            "p95Ms": round(sorted(values)[math.ceil(len(values) * .95) - 1], 3)}


def load_fixture(path=None):
    sim = GameSim.new("omega-fixture-1")
    if path:
        sim.save_path = Path(path)
        if sys.platform == "emscripten":
            from platform import window
            from omega_omarchy.save import WEB_STORAGE_PREFIX, write_save
            write_save(sim.save_path, json.loads(sim.save_path.read_text()))
            try:
                sim.load_from_disk()
            finally:
                window.localStorage.removeItem(WEB_STORAGE_PREFIX + sim.save_path.name)
        else:
            sim.load_from_disk()
        if sim.world is None:
            raise RuntimeError(f"Fixture did not load: {sim.messages}")
    else:
        sim.world = generate_world("omega-fixture-1", chapter_ids=("corrupted-install",), force_logo=True)
        sim._load_chapter(0)
    return sim


def gameplay_state(sim):
    # Include transient combat state as well as the serializable progress.
    return (sim.progress_record(), sim.body, sim.entities, sim.tiles, sim.combat,
            sim.battle_queue, sim.particles, sim.floaters, sim.projectiles,
            sim.enemy_projectiles, sim.sfx, sim.flash_ticks, sim.flash_kind)


def pixel_difference(before, after, tolerance):
    if pygame.image.tobytes(before, "RGB") == pygame.image.tobytes(after, "RGB"):
        return 0
    for difference in range(1, tolerance + 1):
        equal = pygame.transform.threshold(None, before, None,
            (difference, difference, difference, 255), set_behavior=0, search_surf=after)
        if equal == before.get_width() * before.get_height():
            return difference
    raise AssertionError(f"Pixels differ by more than {tolerance} RGB units")


async def check_scenery(reference, *, fixture=None, emit=print):
    """Check every palette while scrolling/climbing and hitting the cache."""
    pygame.init()
    pygame.display.set_mode((960, 540))
    sim = load_fixture(fixture)
    sim.scene = "action"
    sim.dev_warp("boss")
    sim.flash_ticks = 0
    results = []
    for fidelity in ("sixteen-bit", "high", "ultra"):
        sim.fidelity = fidelity
        sim.settings["fidelity"] = fidelity
        for palette in sorted({chapter.palette for chapter in CAMPAIGN_ROSTER} | {"cow"}):
            sim.chapter_map_palettes[sim.map_index] = palette
            renderers = [reference(ensure_assets=False), Renderer(ensure_assets=False)]
            differences = []
            for progress in (0, .3, .7, 1):
                for height in (0, .5):
                    camera = ((len(sim.tiles[0]) * TILE - 320) * progress,
                              (len(sim.tiles) * TILE - 180) * (1 - height))
                    sim.camera_target = lambda: camera
                    # The third repetition exercises the settled-scene cache.
                    for _ in range(3):
                        images = []
                        for renderer in renderers:
                            sim.cam_x, sim.cam_y = camera
                            images.append(renderer.frame(sim).copy())
                        differences.append(pixel_difference(*images, 2 if sys.platform == "emscripten" else 0))
                        await asyncio.sleep(0)
            row = dict(fidelity=fidelity, palette=palette, pixelPairs=len(differences),
                       maxChannelDifference=max(differences))
            results.append(row)
            emit(json.dumps(row))
    return dict(platform=sys.platform, results=results)


async def compare(reference, *, fixture=None, frames=360, emit=print):
    pygame.init()
    pygame.display.set_mode((960, 540))
    baseline = load_fixture(fixture)
    results = []
    for scenario in ("field-dodge", "field-items", "rpg-turn"):
        for fidelity in ("sixteen-bit", "high", "ultra"):
            sim = copy.deepcopy(baseline)
            sim.scene = "action"
            sim.dev_warp("boss")
            sim.fidelity = fidelity
            sim.settings["fidelity"] = fidelity
            boss = next(e for e in sim.entities if e.kind == "boss")
            sim.body = replace(sim.body, x=boss.x * TILE - 150)
            sim.cam_x, sim.cam_y = sim.camera_target()
            sim.inventory = ["patch-cable"]
            sim.selected_item = 0
            renderers = [reference(ensure_assets=False), Renderer(ensure_assets=False)]
            timings = [[], []]
            cold = [None, None]
            updates = []
            buckets = {name: [[], []] for name in ("ability", "projectiles", "flash", "moving-camera", "settled-camera")}
            maximum_shots = 0
            checked = 0
            max_difference = 0
            previous_camera = None
            count = min(frames, 180) if scenario == "rpg-turn" else frames
            for frame in range(count):
                pygame.event.get()
                distance = boss.x * TILE - sim.body.x
                if scenario == "rpg-turn":
                    if frame == 1:
                        sim._begin_combat(boss, boss=True)
                    inp = InputState(action_pressed=frame == 40)
                else:
                    inp = InputState(right=distance > 155, left=distance < 140,
                                     jump_pressed=frame % 72 == 30, jump=30 <= frame % 72 < 40,
                                     item=scenario == "field-items" and frame % 60 == 40)
                started = time.perf_counter()
                sim.step(inp)
                update_ms = (time.perf_counter() - started) * 1000
                expected_scene = "turn" if scenario == "rpg-turn" and frame >= 1 else "action"
                assert sim.scene == expected_scene, (scenario, frame, sim.scene)
                camera = (sim.cam_x, sim.cam_y)
                state_before = copy.deepcopy(gameplay_state(sim))
                images, cameras = [None, None], [None, None]
                elapsed = [None, None]
                for index in ((0, 1) if frame % 2 == 0 else (1, 0)):
                    sim.cam_x, sim.cam_y = camera
                    started = time.perf_counter()
                    surface = renderers[index].frame(sim)
                    elapsed[index] = (time.perf_counter() - started) * 1000
                    images[index] = surface.copy()
                    cameras[index] = (sim.cam_x, sim.cam_y)
                    assert gameplay_state(sim) == state_before, (scenario, fidelity, frame, index)
                max_difference = max(max_difference, pixel_difference(*images, 2 if sys.platform == "emscripten" else 0))
                assert cameras[0] == cameras[1], (scenario, fidelity, frame, "camera")
                checked += 1
                maximum_shots = max(maximum_shots, len(sim.enemy_projectiles) + len(sim.projectiles))
                if frame == 0:
                    cold = elapsed
                if frame >= 24:
                    updates.append(update_ms)
                    active = ["settled-camera" if cameras[0] == previous_camera else "moving-camera"]
                    if boss.extra.get("ability_flash", 0):
                        active.append("ability")
                    if sim.enemy_projectiles or sim.projectiles:
                        active.append("projectiles")
                    if sim.flash_ticks and sim.scene == "action":
                        active.append("flash")
                    for index in range(2):
                        timings[index].append(elapsed[index])
                        for name in active:
                            buckets[name][index].append(elapsed[index])
                previous_camera = cameras[0]
                sim.sfx.clear()
                if frame % 90 == 0:
                    emit(f"{scenario}/{fidelity}: {frame}/{count}")
                await asyncio.sleep(0)
            row = dict(scenario=scenario, fidelity=fidelity, frames=len(timings[0]),
                       pixelPairs=checked, pixelsEqual=max_difference == 0, maxChannelDifference=max_difference,
                       cameraEqual=True, gameplayUnchanged=True,
                       maxProjectiles=maximum_shots, update=metrics(updates),
                       before=dict(metrics(timings[0]), coldMs=round(cold[0], 3)),
                       after=dict(metrics(timings[1]), coldMs=round(cold[1], 3)),
                       buckets={name: dict(frames=len(a), before=metrics(a), after=metrics(b))
                                for name, (a, b) in buckets.items() if a})
            row["improvementPercent"] = round(100 * (1 - median(timings[1]) / median(timings[0])), 1)
            results.append(row)
            emit(json.dumps(row))
    return dict(platform=sys.platform, python=sys.version.split()[0], pygame=pygame.version.ver,
                sdl=pygame.get_sdl_version(), seed=baseline.world.identity.seed,
                mapSize=[len(sim.tiles[0]), len(sim.tiles)], results=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--frames", type=int, default=360)
    parser.add_argument("--scenery", action="store_true", help="Check palette/camera/cache coverage instead of timing fights")
    args = parser.parse_args()
    if args.frames < 120:
        parser.error("Use at least 120 frames to include a boss ability cycle.")
    if args.scenery:
        report = asyncio.run(check_scenery(reference_renderer(args.reference), fixture=args.fixture))
    else:
        report = asyncio.run(compare(reference_renderer(args.reference), fixture=args.fixture, frames=args.frames))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    pygame.quit()


if __name__ == "__main__":
    main()
