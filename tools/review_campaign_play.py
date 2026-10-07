"""Ordinary-input, continuous campaign probe; not a human pacing assessment.

Starts at the greeter, carries inventory/helpers through all six chapters,
saves and reloads at every chapter result, and finishes the cast and credits.
The controller reads simulation state to choose keys; it never warps, alters
terrain, injects damage, or replaces a campaign chapter after starting.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
from time import perf_counter

from omega_omarchy.physics import InputState, SOLID, TILE
from omega_omarchy.sim import GameSim, INTENT_COUNTERS


class CampaignPlayer:
    def __init__(self):
        self.location = None
        self.stalled = 0
        self.last_x = 0
        self.ladder_target = None
        self.garden_section = 0
        self.garden_climbing = False
        self.descent = None
        self.retreat_x = None
        self.portal_floor = False

    def gap_ahead(self, sim):
        col = int(sim.body.center[0] // TILE)
        feet = int((sim.body.feet[1] + 1) // TILE)
        rows = sim.tiles
        for x in range(col + 1, min(len(rows[0]), col + 4)):
            if not any(0 <= y < len(rows) and rows[y][x] in "#=+IBDL"
                       for y in (feet - 1, feet, feet + 1)):
                return True
        return False

    def choose(self, sim):
        scene = sim.scene
        if scene == "installer":
            # A release after each confirm also arms the Play Now screen.
            return InputState(jump_pressed=sim.tick % 2 == 0)
        if scene == "prologue":
            return InputState(turn=True)
        if scene == "stage-map":
            return InputState(jump_pressed=True)
        if scene == "chapter-complete":
            return InputState(turn_pressed=True)
        if scene == "oligarchy":
            return InputState(interact=True)
        if scene == "recovery":
            self.stalled = 0
            return InputState(jump_pressed=True)
        if scene == "edit":
            return InputState(interact=True)
        if scene != "action" and scene != "turn":
            return InputState()
        if scene == "turn":
            if sim.battle_queue or sim.battle_delay_ticks or sim.combat is None:
                return InputState()
            if sim.combat.foe_ready_to_recruit:
                return InputState(interact=True)
            action = INTENT_COUNTERS.get(sim.combat.foe_intent, "reason")
            if action == "demonstrate" and not (sim.penguins or "provenance-pass" in sim.converted):
                action = "reason"
            return InputState(**{{"reason": "jump_pressed", "demonstrate": "right_pressed",
                                  "fork": "left_pressed"}[action]: True})
        if sim.combat is not None:
            return (InputState(turn_pressed=True) if sim.combat.foe_ready_to_recruit
                    else InputState(action_pressed=True))

        location = (sim.chapter_index, sim.map_index)
        if location != self.location:
            self.location = location
            self.stalled = 0
            self.ladder_target = None
            self.garden_section = 0
            self.garden_climbing = False
            self.descent = None
            self.retreat_x = None
            self.portal_floor = False
        self.stalled = self.stalled + 1 if abs(sim.body.x - self.last_x) < .1 else 0
        self.last_x = sim.body.x
        tick = sim.tick
        hop = not sim.body.on_ground or self.gap_ahead(sim) or tick % 18 == 0
        inp = InputState(right=True, jump=hop, jump_pressed=hop)

        # Follow the hanging gardens through their authored climbing routes.
        if sim.chapter_index == 3 and self.garden_section < len(sim.chapter["placements"]):
            section = sim.chapter["placements"][self.garden_section]
            dx = (section["x"] + 2) * TILE + 8 - sim.body.center[0]
            top = (len(sim.tiles) - 4 - section["rise"]) * TILE
            if abs(dx) <= 2:
                self.garden_climbing = True
            if self.garden_climbing:
                if sim.body.feet[1] <= top + .01:
                    self.garden_section += 1
                    self.garden_climbing = False
                    self.stalled = 0
                return InputState(up=True)
            hop = self.gap_ahead(sim) and sim.body.on_ground or self.stalled > 20 and tick % 20 == 0
            return InputState(right=dx > 0, left=dx < 0, jump=hop, jump_pressed=hop,
                              up=sim.body.on_ladder)

        if self.retreat_x is not None:
            if sim.body.center[0] > self.retreat_x:
                return InputState(left=True, jump=sim.body.on_ladder, jump_pressed=sim.body.on_ladder)
            self.retreat_x = None
            self.stalled = 0
        if self.stalled > 120 and not sim.body.on_ladder:
            # A one-tile step beneath a roof can require approaching from
            # above. Back out into headroom before taking another run at it.
            col = int(sim.body.center[0] // TILE)
            row = int(sim.body.feet[1] // TILE)
            clear = [x for x in range(max(1, col-14), col)
                     if all(sim.tiles[y][x] not in SOLID
                            for y in range(max(0, row-6), row))]
            if clear:
                self.retreat_x = max(clear)*TILE
                return InputState(left=True)
        if 30 < self.stalled % 90 < 55:
            inp = InputState(right=True, down=True, down_pressed=self.stalled % 10 == 0)
        portals = [e for e in sim.entities if e.kind == "network"
                   and e.extra.get("targetMap", -1) > sim.map_index]
        if portals:
            target = min(portals, key=lambda e: abs(e.x * TILE - sim.body.center[0]))
            delta = target.x * TILE + 8 - sim.body.center[0]
            if abs(delta) < 260 or self.descent is not None:
                if sim.body.feet[1] >= target.y*TILE - .01:
                    self.portal_floor = True
                if not self.portal_floor:
                    if self.descent is not None:
                        x, ladder = self.descent
                        dx = x * TILE + 8 - sim.body.center[0]
                        return InputState(right=dx > 2, left=dx < -2,
                                          down=ladder and abs(dx) < 4)
                    row = max(0, min(len(sim.tiles) - 1, int(sim.body.feet[1] // TILE)))
                    descents = [x for x in range(max(0, int(target.x) - 24), int(target.x) + 1)
                                if all(sim.tiles[y][x] in "L+" for y in range(row, int(target.y) + 1))]
                    if descents:
                        x = min(descents, key=lambda x: abs(x * TILE + 8 - sim.body.center[0]))
                        self.descent = (x, True)
                        dx = x * TILE + 8 - sim.body.center[0]
                        return InputState(right=dx > 2, left=dx < -2, down=abs(dx) < 4,
                                          jump_pressed=abs(dx) < 4 and tick % 25 == 0)
                    # A terminal may be below a shelf with an open side.
                    # Walk off that edge instead of holding Down on a solid
                    # deck directly above the terminal forever.
                    drops = [x for x in range(max(1, int(target.x) - 24), min(len(sim.tiles[0]) - 1, int(target.x) + 2))
                             if sim.tiles[int(target.y) + 1][x] in SOLID
                             and all(sim.tiles[y][x] not in SOLID and sim.tiles[y][x] not in "M^"
                                     for y in range(row, int(target.y) + 1))]
                    if drops:
                        x = min(drops, key=lambda x: abs(x * TILE + 8 - sim.body.center[0]))
                        self.descent = (x, False)
                        dx = x * TILE + 8 - sim.body.center[0]
                        return InputState(right=dx > 2, left=dx < -2)
                    return InputState(right=delta > 2, left=delta < -2, down=True)
                self.descent = None
                hop = (sim.body.on_ladder or self.gap_ahead(sim) and sim.body.on_ground
                       or self.stalled > 12 and tick % 20 == 0)
                return InputState(right=delta > 2, left=delta < -2, jump=hop, jump_pressed=hop)

        bosses = [e for e in sim.entities if e.alive and not e.extra.get("converted")
                  and ((e.kind == "boss" and sim._boss_arena_ready(e)) or e.extra.get("goliath_minion"))]
        if bosses:
            target = min(bosses, key=lambda e: abs(e.x * TILE - sim.body.center[0]))
            dx = (target.x + .5) * TILE - sim.body.center[0]
            return InputState(right=dx > 3, left=dx < -3, jump=hop, jump_pressed=hop)

        row = max(1, min(len(sim.tiles) - 1, int(sim.body.feet[1] // TILE)))
        col = int(sim.body.center[0] // TILE)
        if self.stalled > 45 and self.ladder_target is None:
            ladders = [x for x in range(max(0, col - 8), col + 1) if sim.tiles[row - 1][x] in "L+"]
            if ladders:
                lx = max(ladders)
                crossings = [y for y in range(max(1, row - 12), row - 1) if sim.tiles[y][lx] == "+"]
                if crossings:
                    self.ladder_target = (lx, max(crossings))
        if self.ladder_target is not None:
            lx, ly = self.ladder_target
            dx = lx * TILE + 8 - sim.body.center[0]
            if sim.body.feet[1] <= ly * TILE + .01:
                self.ladder_target = None
                self.stalled = 0
            else:
                return InputState(right=dx > 2, left=dx < -2, up=abs(dx) < 4)
        return inp


def run(seed: str, destination: Path, max_ticks: int = 100_000):
    destination.mkdir(parents=True, exist_ok=True)
    sim = GameSim.new(seed)
    sim.save_path = destination / "campaign-save.json"
    player = CampaignPlayer()
    events, scenes, completed, inputs = [], Counter(), set(), []
    timings, retries = [], Counter()
    last_scene = None
    ending_seen = credits_seen = False
    started = perf_counter()
    error = ""
    try:
        for tick in range(max_ticks):
            scenes[sim.scene] += 1
            if sim.scene != last_scene:
                event = {"tick": tick, "scene": sim.scene, "chapter": sim.chapter_index,
                         "map": sim.map_index, "bs": sim.player_bs, "score": sim.score}
                events.append(event)
                print(json.dumps(event), flush=True)
                last_scene = sim.scene
            if sim.scene == "ending":
                ending_seen = True
            if sim.scene == "credits" and ending_seen:
                credits_seen = True
            if sim.scene == "stage-map" and credits_seen:
                break
            if sim.scene == "recovery":
                retries[sim.chapter_index] += 1
                if retries[sim.chapter_index] > 4:
                    raise RuntimeError("controller exceeded four retries in this chapter")
            if sim.scene == "chapter-complete" and sim.chapter_index not in completed:
                if not sim.chapter_complete_ready():
                    sim.step(InputState())
                    inputs.append({"keys": {}})
                    continue
                completed.add(sim.chapter_index)
                before = {key: sim.progress_record()[key] for key in
                          ("chapterIndex", "inventory", "converted", "score", "penguins", "playerBS", "pendingChapter")}
                # Save using the same input as the chapter-result screen.
                inp = InputState(action_pressed=True)
                sim.step(inp)
                inputs.append({"keys": {"action_pressed": True}})
                loaded = GameSim.new(seed)
                loaded.save_path = sim.save_path
                loaded.load_from_disk()
                after = {key: loaded.progress_record()[key] for key in before}
                if after != before or loaded.scene != "chapter-complete":
                    raise RuntimeError(f"save continuity changed: {before} -> {after}")
                sim = loaded
                inputs.append({"load": True})
                continue
            inp = player.choose(sim)
            inputs.append({"keys": {k: v for k, v in asdict(inp).items() if v}})
            step_start = perf_counter()
            sim.step(inp)
            timings.append((perf_counter() - step_start) * 1000)
            if player.stalled > 1800:
                raise RuntimeError("controller stalled; inspect terrain and input logic before changing game")
        else:
            error = "tick budget exhausted"
    except (AssertionError, RuntimeError) as exc:
        error = str(exc)
    result = {"seed": seed, "worldIdentity": sim.identity_digest, "complete": credits_seen and sim.scene == "stage-map",
              "savedChapters": sorted(completed), "ticks": len(inputs), "scene": sim.scene,
              "chapter": sim.chapter_index, "map": sim.map_index,
              "body": asdict(sim.body) if sim.body else None, "playerBS": sim.player_bs,
              "converted": sim.converted, "inventory": sim.inventory, "scenes": dict(scenes),
              "retries": dict(retries), "events": events, "error": error,
              "messages": sim.messages[-5:], "seconds": round(perf_counter() - started, 2),
              "stepP99Ms": sorted(timings)[int(len(timings) * .99)] if timings else 0,
              "stepMaxMs": max(timings, default=0)}
    if error and sim.body:
        col, row = int(sim.body.center[0] // TILE), int(sim.body.feet[1] // TILE)
        result["terrain"] = [{"y": y, "left": max(0, col - 16), "tiles": line[max(0, col - 16):col + 17]}
                             for y, line in enumerate(sim.tiles) if row - 10 <= y <= row + 5]
        result["portals"] = [{"x": e.x, "y": e.y, "target": e.extra.get("targetMap")}
                             for e in sim.entities if e.kind == "network"]
    (destination / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    (destination / "inputs.json").write_text(json.dumps({"seed": seed, "inputs": inputs}, separators=(",", ":")) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "events"}), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", default="omega-fixture-1")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.seed, args.out)
    raise SystemExit(not result["complete"])


if __name__ == "__main__":
    main()
