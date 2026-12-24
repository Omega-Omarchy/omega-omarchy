"""Record the actual defeat sequence and measure its isolated effect cost."""

import copy
from dataclasses import replace
import json
from pathlib import Path
import statistics
import time

from PIL import Image
import pygame

from omega_omarchy.physics import InputState, TILE
from omega_omarchy.presentation import FIDELITIES
from omega_omarchy.render import Renderer, save_surface
from omega_omarchy.sim import GameSim, BOSS_SETTLE_TICKS, BOSS_DEFEAT_HOLD_TICKS


def main():
    out = Path(__file__).parent
    pygame.init()
    pygame.display.set_mode((320, 180))
    base = GameSim.from_play_now("omega-fixture-1")
    base.dev_warp("singularity-core:boss")
    base.scene = "action"
    gate = next(e for e in base.entities if e.kind == "boss-gate")
    base.body = replace(base.body, x=(gate.x + 1) * TILE + 1)
    base._tick_boss_gates()
    boss = next(e for e in base.entities if e.kind == "boss")
    boss.extra["offset_y"] = -32
    base._damage_side_enemy(boss, 999)
    receipt = {}
    for fidelity in FIDELITIES:
        sim = copy.deepcopy(base)
        sim.set_presentation(fidelity=fidelity, display="clean")
        renderer = Renderer(ensure_assets=False)
        frames = []
        for tick in range(BOSS_SETTLE_TICKS + BOSS_DEFEAT_HOLD_TICKS):
            if tick % 4 == 0:
                frame = renderer.frame(sim)
                frames.append(Image.frombytes("RGB", frame.get_size(), pygame.image.tobytes(frame, "RGB")))
                if tick == BOSS_SETTLE_TICKS + 8:
                    save_surface(frame, out / f"impact-{fidelity}.png")
            sim.step(InputState())
        assert sim.scene == "chapter-complete"
        frames[0].save(out / f"defeat-{fidelity}.webp", save_all=True,
                       append_images=frames[1:], duration=67, loop=0, quality=88)
        sim.scene = "boss-defeat"
        sim.boss_defeat = {"bossId": "singularity"}
        target = pygame.Surface(frames[0].size)
        samples = []
        for tick in range(240):
            sim.boss_defeat_ticks = BOSS_SETTLE_TICKS + tick % 48
            start = time.perf_counter()
            renderer._singularity_defeat_energy(target, sim, 160 * renderer._vs, 145 * renderer._vs)
            samples.append((time.perf_counter() - start) * 1000)
        receipt[fidelity] = {"nativeEffectOnlyMedianMs": statistics.median(samples),
                             "nativeEffectOnlyP95Ms": sorted(samples)[227],
                             "plateBytes": renderer._defeat_energy.get_bytesize()
                             * renderer._defeat_energy.get_width() * renderer._defeat_energy.get_height(),
                             "transition": "chapter-complete"}
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    pygame.quit()


if __name__ == "__main__":
    main()
