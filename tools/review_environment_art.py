"""Capture consistent environment comparisons without changing gameplay state."""

import argparse
import json
from pathlib import Path
import statistics
from time import perf_counter

import pygame
from PIL import Image

from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.physics import TILE
from omega_omarchy.presentation import FIDELITIES
from omega_omarchy.render import INTERNAL, Renderer
from omega_omarchy.sim import GameSim


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--assets", type=Path, help="Use a different runtime art tree for a matched comparison")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    pygame.init()
    pygame.display.set_mode((320, 180))
    sim = GameSim.from_play_now("omega-fixture-1")
    receipt = {"world": sim.world.seal_digest(), "scenes": []}
    for target in [f"{s.id}:boss" for s in CAMPAIGN_ROSTER] + ["corrupted-install:cow"]:
        sim.dev_warp(target)
        palette = sim.active_palette
        renderer = Renderer(ensure_assets=False)
        if args.assets is not None:
            renderer.root = args.assets
        camera_x, camera_y = sim.cam_x, sim.cam_y
        for fidelity in FIDELITIES:
            sim.set_presentation(fidelity=fidelity, display="clean")
            sim.cam_x, sim.cam_y = camera_x, camera_y
            frame = renderer.frame(sim)
            image = Image.frombytes("RGB", frame.get_size(), pygame.image.tobytes(frame, "RGB"))
            filename = f"{palette}-{fidelity}.jpg"
            image.save(args.out / filename, quality=94)
            samples = []
            for _ in range(12):
                start = perf_counter()
                renderer.frame(sim)
                samples.append((perf_counter() - start) * 1000)
            max_x = max(0, len(sim.tiles[0]) * TILE - INTERNAL[0])
            moving = []
            for tick in range(40):
                sim.cam_x = max(0, min(max_x, camera_x - 50 + tick * 1.9))
                start = perf_counter()
                renderer.frame(sim)
                moving.append((perf_counter() - start) * 1000)
            receipt["scenes"].append({"target": target, "palette": palette,
                                      "fidelity": fidelity, "file": filename,
                                      "size": list(frame.get_size()),
                                      "nativeMedianMs": statistics.median(samples),
                                      "nativeMaxMs": max(samples),
                                      "nativeScrollMedianMs": statistics.median(moving),
                                      "nativeScrollP95Ms": sorted(moving)[37]})
    (args.out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    pygame.quit()
    print(f"Captured {len(receipt['scenes'])} environment views.")


if __name__ == "__main__":
    main()
