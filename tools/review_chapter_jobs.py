"""Exercise five optional climbs per seed. Start at the ladder, then use normal controls."""

from __future__ import annotations

import argparse
import json

from omega_omarchy.physics import Body, InputState, TILE
from omega_omarchy.sim import GameSim
from review_campaign_play import CampaignPlayer


def check(seed: str) -> dict:
    sim = GameSim.from_play_now(seed)
    player = CampaignPlayer()
    climbs, debates = [], 0
    for index in (1, 2, 4):
        nodes = sim.world.chapters[index]["sideJob"]["nodes"]
        if len(nodes) != 2:
            raise RuntimeError(f"{seed} chapter {index + 1} missing job markers")
        for node in nodes:
            if node["kind"] == "clock":
                continue
            sim._load_chapter(index)
            sim._activate_map(node["map"], reset_body=True, spawn_companions=False)
            sim.scene = "action"
            x = node["ladder"]
            y = (node["y"] + 1) * TILE
            sim.body = Body(x * TILE + 3, (len(sim.tiles) - 4) * TILE - 18, 0, 0, True, 7, 0, 1)
            sim._snap_camera()
            for tick in range(2400):
                if sim.scene == "turn" or sim.combat:
                    sim.step(player.choose(sim))
                    continue
                if sim.scene != "action":
                    break
                if sim.body.feet[1] > y + .01:
                    inp = InputState(up=True)
                else:
                    dx = (node["x"] + .5) * TILE - sim.body.center[0]
                    inp = InputState(left=dx < -2, right=dx > 2,
                                     action_pressed=index == 2 and abs(dx) < 20 and not sim.attack_timer)
                sim.step(inp)
                debates += int(sim.scene == "turn")
                if sim.job.marks:
                    climbs.append(tick + 1)
                    break
            if not sim.job.marks:
                raise RuntimeError(f"{seed} chapter {index + 1} {node}: {sim.scene} at {sim.body.feet}")
    return {"seed": seed, "ticks": climbs, "debates": debates}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seeds", nargs="+")
    for name in parser.parse_args().seeds:
        print(json.dumps(check(name)), flush=True)
