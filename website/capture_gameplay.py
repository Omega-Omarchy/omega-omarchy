"""Capture the campaign, debate and seasonal routes in each presentation tier."""

from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
import sys

import pygame
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from omega_omarchy.physics import InputState, SOLID, TILE, step_body
from omega_omarchy.presentation import FIDELITIES
from omega_omarchy.render import Renderer
from omega_omarchy.seasons import ROUTES
from omega_omarchy.sim import GameSim


def beside(sim, landmark, distance):
    x, y = int(landmark.x), int(landmark.y)
    candidates = [(abs(tx - (x - distance))*2 + abs(ty - y - 1), tx, ty)
                  for ty in range(2, len(sim.tiles)) for tx in range(x - 7, x - 1)
                  if sim.tiles[ty][tx] in "#="
                  and all(sim.tiles[row][tx] not in SOLID for row in (ty - 2, ty - 1))]
    _, tx, ty = min(candidates)
    sim.body = replace(sim.body, x=tx*TILE + 3, y=ty*TILE - sim.body.height - 2,
                       vx=0, vy=0, on_ground=False, on_ladder=False, facing=1)
    for _ in range(30):
        sim.body = step_body(sim.body, InputState(), sim.tiles)
    assert sim.body.on_ground and sim.body.vy == 0
    assert abs(sim.body.feet[1] - ty*TILE) < .001
    sim.tick = 90
    sim._snap_camera()


def capture(out: Path) -> None:
    pygame.init()
    pygame.display.set_mode((320, 180))
    renderer = Renderer(ensure_assets=False)
    out.mkdir(parents=True, exist_ok=True)

    def record(sim, name):
        for fidelity in FIDELITIES:
            sim.set_presentation(fidelity=fidelity, display="clean")
            frame = renderer.frame(sim)
            image = Image.frombytes("RGB", frame.get_size(), pygame.image.tobytes(frame, "RGB"))
            image.save(out / f"{name}-{fidelity}.webp", lossless=True, method=6)

    sim = GameSim.from_play_now("omega-fixture-1")
    beside(sim, next(e for e in sim.entities if e.extra.get("warden")), 6)
    # Include the vault roof and the entire guard above the pit.
    sim.cam_y -= 34
    sim.cam_x += 28
    record(sim, "gameplay")
    sim.dev_warp("corrupted-install:boss")
    gate = next(e for e in sim.entities if e.kind == "boss-gate")
    sim.body = replace(sim.body, x=(gate.x + 1)*TILE + 1)
    sim._tick_boss_gates()
    sim._begin_combat(next(e for e in sim.entities if e.kind == "boss"), boss=True)
    record(sim, "battle")
    for route in ROUTES:
        sim = GameSim.from_play_now(route.seed)
        beside(sim, next(e for e in sim.entities if e.kind == "souvenir"), 3)
        record(sim, route.token)
    pygame.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "website/assets")
    capture(parser.parse_args().out)
