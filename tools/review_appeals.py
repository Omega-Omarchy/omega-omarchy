"""Test the six optional appeals from a completed campaign save using only inputs.

Run review_campaign_play.py first. Leave that save untouched. Each opponent
must beat an idle player, then lose to a player reading the actual attack.
"""
import argparse
import json
from pathlib import Path

import pygame

from omega_omarchy.appeals import BREAK_TICKS
from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.physics import InputState, TILE
from omega_omarchy.presentation import FIDELITIES
from omega_omarchy.render import Renderer
from omega_omarchy.sim import GameSim


def respond(court):
    """Keep some space, then close in when the wave launches."""
    game = court.game
    x, y = game.body.center
    distance = (court.boss.x + .5) * TILE - x
    incoming = any(
        p.get("kind") != "stamp" and 0 < (p["x"]-x)*game.body.facing < 29 and -22 < p["y"]-y < 10
        for p in game.enemy_projectiles
    )
    move = distance - 75
    if court.recovery:
        move = distance
        if (court.boss.extra["ability"] == "rubber-stamp" and court.pattern.name != "Filed"
                and not court.can_kick):
            move = 0
    kick = (court.can_kick and abs(distance) < 28) or incoming
    return InputState(left=move < -6, right=move > 6, action_pressed=kick and not game.attack_timer)


def run(save, out, detail):
    pygame.init()
    pygame.display.set_mode((320, 180))
    renderer = Renderer(ensure_assets=False)
    out.mkdir(exist_ok=True, parents=True)
    sim = GameSim.new("unused")
    sim.save_path = save
    sim.load_from_disk()
    assert sim.scene == "stage-map" and all(c.boss.id in sim.converted for c in CAMPAIGN_ROSTER)
    sim.fidelity = detail
    sim.save_path = out / "passport-save.json"
    while sim.stage_map_input_lock_ticks or sim.stage_map_transition_ticks:
        sim.step(InputState())

    def capture(name):
        pygame.image.save(renderer.frame(sim), out / f"{name}.png")

    sim.step(InputState(turn_pressed=True))
    assert sim.passport
    results = []
    for index, chapter in enumerate(CAMPAIGN_ROSTER):
        while sim.stage_cursor != index:
            sim.step(InputState(down_pressed=True))
        before = sim.progress_record()
        sim.step(InputState(action_pressed=True))
        assert sim.scene == "appeal"
        if index == 0:
            capture("brief")
        for idle in (True, False):
            sim.step(InputState(jump_pressed=True))
            court = sim.appeal
            decisions, patterns = [], []
            for _ in range(1500):
                if court.phase != "live":
                    break
                if not idle:
                    if court.recovery == 1:
                        patterns.append(court.pattern.name)
                    if court.recovery == 13 and not decisions:
                        capture(f"{index+1}-wave")
                    if court.can_kick and court.remaining == court.window and len(decisions) == 2:
                        capture(f"{index+1}-kick")
                sim.step(InputState() if idle else respond(court))
                if court.intermission == BREAK_TICKS:
                    decisions.append(court.decision)
            assert court.phase == ("lost" if idle else "won"), (index, idle, decisions, court.phase)
            if not idle:
                results.append(dict(chapter=chapter.id, ticks=court.elapsed, strikes=court.strikes,
                                    decisions=decisions, patterns=patterns))
                capture(f"{index+1}-won")
        sim.step(InputState(interact=True))
        after = sim.progress_record()
        for key in before.keys() | after.keys():
            if key != "appealBests":
                assert before[key] == after[key], (index, key, before[key], after[key])
    capture("passport")
    sim.step(InputState(item=True))
    sim.step(InputState(turn_pressed=True))
    capture("map")
    restored = GameSim.new("unused")
    restored.save_path = sim.save_path
    restored.load_from_disk()
    assert restored.appeal_bests == sim.appeal_bests and len(sim.appeal_bests) == 6
    assert restored.stage_cursor == sim.stage_cursor and restored.scene == "stage-map"
    (out / "matches.json").write_text(json.dumps(results, indent=2) + "\n")
    print(detail, "passed", [(r["chapter"], r["strikes"]) for r in results])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--detail", choices=FIDELITIES, default="ultra")
    args = parser.parse_args()
    run(args.save, args.out, args.detail)
