"""Exercise the disposable damaged-boss loss preview through real Retry input."""

import json
from pathlib import Path
import runpy

import pygame

from omega_omarchy.physics import InputState
from omega_omarchy.render import Renderer, save_surface
from omega_omarchy.sim import GameSim


def main():
    out = Path(__file__).parent
    preview = runpy.run_path("tools/build_corruption_review.py")
    exec(preview["PAUSED_START"].replace("__RETRY_START__", "True"), {})
    pygame.init()
    pygame.display.set_mode((320, 180))
    sim = GameSim.from_play_now("omega-fixture-1")
    sim.dev_warp("corruption-boss")
    boss = next(entity for entity in sim.entities if entity.kind == "boss")
    maximum = boss.extra["max_hp"]
    assert sim.scene == "pause" and sim.paused_from == "recovery"
    assert boss.extra["hp"] == maximum / 2
    sim.scene = sim.paused_from
    renderer = Renderer(ensure_assets=False)
    sim.set_presentation(fidelity="ultra", display="clean")
    save_surface(renderer.frame(sim), out / "damaged-loss.png")
    sim.step(InputState(jump_pressed=True))
    assert sim.scene == "action" and boss.extra["hp"] == maximum
    assert boss.extra["field_damage"] == 0 and sim.player_bs == 0
    gate = next(entity for entity in sim.entities if entity.kind == "boss-gate")
    for _ in range(100):
        sim.step(InputState(right=True))
        if gate.extra["state"] != "open":
            break
    assert gate.extra["state"] != "open" and sim.scene == "action"
    save_surface(renderer.frame(sim), out / "full-health-reentry.png")
    sim._begin_combat(boss, boss=True)
    assert not any("Field pressure carries over" in line for line in sim.combat.log)
    receipt = {"boss": boss.extra["boss"], "beforeHp": maximum / 2,
               "afterHp": boss.extra["hp"], "maximumHp": maximum,
               "fieldDamageAfter": boss.extra["field_damage"],
               "reentry": gate.extra["state"], "freshRpgEncounter": True}
    (out / "preview-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    pygame.quit()


if __name__ == "__main__":
    main()
