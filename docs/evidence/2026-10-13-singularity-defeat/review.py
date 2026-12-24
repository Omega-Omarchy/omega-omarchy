"""Render Singularity's real defeat scene at every detail tier (headless)."""

from pathlib import Path
from dataclasses import replace
import json

import pygame

from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.physics import InputState, TILE
from omega_omarchy.presentation import FIDELITIES
from omega_omarchy.render import Renderer, save_surface
from omega_omarchy.sim import GameSim, BOSS_SETTLE_TICKS


def main():
    out = Path(__file__).parent
    pygame.init()
    pygame.display.set_mode((320, 180))
    sim = GameSim.from_play_now("omega-fixture-1")
    sim.dev_warp("singularity-core:boss")
    sim.scene = "action"
    gate = next(e for e in sim.entities if e.kind == "boss-gate")
    sim.body = replace(sim.body, x=(gate.x + 1) * TILE + 1)
    sim._tick_boss_gates()
    boss = next(e for e in sim.entities if e.kind == "boss")
    sim._damage_side_enemy(boss, 999)
    assert sim.scene == "boss-defeat"
    for _ in range(BOSS_SETTLE_TICKS):
        sim.step(InputState())
    assert not boss.extra.get("defeat_settling")
    renderer = Renderer(ensure_assets=False)
    receipt = {"scene": sim.scene, "boss": CAMPAIGN_ROSTER[sim.chapter_index].boss.id,
               "world": sim.world.seal_digest(), "frames": []}
    for fidelity in FIDELITIES:
        sim.set_presentation(fidelity=fidelity, display="clean")
        frame = renderer.frame(sim)
        name = f"defeat-scene-{fidelity}.png"
        save_surface(frame, out / name)
        receipt["frames"].append({"fidelity": fidelity, "file": name,
                                  "size": list(frame.get_size())})
    (out / "render-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    pygame.quit()


if __name__ == "__main__":
    main()
