"""Renderer-only timings for a pit scene with an absent/half/full corruption wall."""
import asyncio
import json
from time import perf_counter

import pygame
from omega_omarchy.corruption import GRACE_TICKS
from omega_omarchy.sim import GameSim
from omega_omarchy.render import Renderer


def median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    return (ordered[middle] + ordered[~middle]) / 2


async def measure(emit):
    pygame.init()
    pygame.display.set_mode((960, 540))
    sim = GameSim.from_play_now()
    sim.dev_warp('corruption')
    sim._snap_camera()
    renderer = Renderer(ensure_assets=False)
    report = []
    for fidelity in ('sixteen-bit', 'high', 'ultra'):
        sim.fidelity = sim.quality = fidelity
        sim.display = 'clean'
        sim.settings.update(quality=fidelity, fidelity=fidelity)
        for fill in (0, 160, 320):
            sim.corruption_front.elapsed = GRACE_TICKS + 1
            sim.corruption_front.x = sim.cam_x + fill if fill else -1
            for _ in range(12):
                renderer.frame(sim)
                await asyncio.sleep(0)
            times = []
            for tick in range(90):
                sim.tick = tick
                start = perf_counter()
                renderer.frame(sim)
                times.append((perf_counter() - start) * 1000)
                await asyncio.sleep(0)
            entry = {'fidelity': fidelity, 'wallWidth': fill,
                     'medianMs': round(median(times), 3),
                     'p95Ms': round(sorted(times)[85], 3)}
            report.append(entry)
            emit(json.dumps(entry))
    return report
