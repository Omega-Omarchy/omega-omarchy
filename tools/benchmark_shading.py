"""Compare uniform shading against a saved renderer, natively or in the browser.

Native runs deliberately enable the browser blend path for pixel coverage.
Both renderers see the same state; timing excludes simulation, pixel comparisons,
audio and display presentation. Never deploy this diagnostic entry point.
"""
import argparse
import asyncio
from copy import deepcopy
import json
from pathlib import Path
import sys
from time import perf_counter

import pygame

from benchmark_boss_combat import load_fixture, metrics, pixel_difference
from benchmark_render import reference_renderer
from omega_omarchy.physics import InputState
from omega_omarchy.render import Renderer


class PerPixelShadingRenderer(Renderer):
    """The pre-optimization fill path, with all other rendering held constant."""

    def _solid_overlay(self, size, color):
        key = (size, color)
        overlay = self._solid_overlay_cache.get(key)
        if overlay is None:
            overlay = pygame.Surface(size, pygame.SRCALPHA)
            overlay.fill(color)
            if len(self._solid_overlay_cache) >= 24:
                self._solid_overlay_cache.clear()
            self._solid_overlay_cache[key] = overlay
        return overlay


async def compare(reference=PerPixelShadingRenderer, *, fixture=None, frames=60, emit=print):
    pygame.init()
    pygame.display.set_mode((960, 540))
    baseline = load_fixture(fixture)
    rows = []
    for scene in ("field", "rpg-idle", "rpg-acting", "edit"):
        for fidelity in ("sixteen-bit", "high", "ultra"):
            sim = deepcopy(baseline)
            sim.scene = "action"
            sim.dev_warp("boss" if scene != "edit" else "edit")
            sim.fidelity = fidelity
            sim.settings["fidelity"] = fidelity
            sim.display = "clean"
            sim.flash_ticks = 0
            if scene.startswith("rpg"):
                sim._begin_combat(next(e for e in sim.entities if e.kind == "boss"), boss=True)
                if scene == "rpg-acting":
                    sim.step(InputState(jump_pressed=True))
            elif scene == "edit":
                sim._begin_flight()
                sim._enter_edit()
            renderers = [reference(ensure_assets=False), Renderer(ensure_assets=False)]
            renderers[1]._use_surface_alpha_flash = True
            for renderer in renderers:
                renderer.frame(sim)  # populate presentation-only memo fields
            times = [[], []]
            difference = 0
            # Advance only inputs/timing owned by this fixture. Render calls
            # must leave the entire simulation, including camera, unchanged.
            for frame in range(frames + 12):
                sim.step(InputState())
                expected = deepcopy(sim.__dict__)
                images = [None, None]
                for index in ((0, 1) if frame % 2 == 0 else (1, 0)):
                    start = perf_counter()
                    surface = renderers[index].frame(sim)
                    elapsed = (perf_counter() - start)*1000
                    images[index] = surface.copy()
                    if frame >= 12:
                        times[index].append(elapsed)
                # Renderer reads camera_target but must not advance gameplay.
                assert sim.__dict__ == expected, (scene, fidelity, frame, "state changed")
                difference = max(difference, pixel_difference(*images, 2))
                await asyncio.sleep(0)
            before, after = metrics(times[0]), metrics(times[1])
            row = dict(scene=scene, fidelity=fidelity, frames=frames,
                       maxChannelDifference=difference, gameplayUnchanged=True,
                       before=before, after=after,
                       improvementPercent=round(100*(1-after["medianMs"]/before["medianMs"]), 1))
            rows.append(row)
            emit(json.dumps(row))
    return dict(platform=sys.platform, pygame=pygame.version.ver,
                sdl=pygame.get_sdl_version(), results=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, help="Optional compatible saved renderer; defaults to the old fill path")
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=60)
    args = parser.parse_args()
    if args.frames < 20:
        parser.error("Use at least 20 measured frames")
    reference = reference_renderer(args.reference) if args.reference else PerPixelShadingRenderer
    result = asyncio.run(compare(reference, fixture=args.fixture, frames=args.frames))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
