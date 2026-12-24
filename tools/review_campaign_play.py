"""Ordinary-input, continuous campaign probe; not a human pacing assessment.

Starts at the greeter, carries inventory/helpers through all six chapters,
saves and reloads at every chapter result, and finishes the cast and credits.
The controller reads simulation state to choose keys; it never warps, alters
terrain, injects damage, or replaces a campaign chapter after starting.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, replace
import json
from pathlib import Path
from time import perf_counter

from omega_omarchy.physics import InputState, SOLID, TILE
from omega_omarchy.sim import GUST_INFLUENCE_TILES, GameSim, PROLOGUE_TYPE_TICKS


class CampaignPlayer:
    def __init__(self, difficulty="standard"):
        self.difficulty = difficulty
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
            if sim.installer.step == "difficulty" and sim.installer.choices.difficulty != self.difficulty:
                return InputState(up_pressed=self.difficulty == "casual", down_pressed=self.difficulty == "precise")
            # A release after each confirm also arms the Play Now screen.
            return InputState(jump_pressed=sim.tick % 2 == 0)
        if scene == "prologue":
            # Always follow the same story timing. Skipping changes the tick
            # at spawn, and consequently the phase of later encounters.
            ready = max(300, len(sim.story_copy) * PROLOGUE_TYPE_TICKS)
            return InputState(jump_pressed=sim.story_ticks >= ready)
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
            action = sim.combat.counter_for_intent(has_evidence=sim.penguins > 0) or "reason"
            return InputState(**{{"reason": "jump_pressed", "patch": "action_pressed", "demonstrate": "right_pressed",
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
            for obj in sim.entities:
                if (obj.kind == "souvenir" and obj.alive and obj.extra["slot"] % 2
                        and 0 < obj.x*TILE + 8 - sim.body.center[0] < 34 and sim.body.on_ground):
                    return InputState(right=True, jump=True, jump_pressed=True)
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

        if sim.boss_checkpoint:
            # The gate is sealed. Never aim for a retreat outside the room.
            self.retreat_x = None
        if self.retreat_x is not None:
            if sim.body.center[0] > self.retreat_x:
                hop = sim.body.on_ladder or (self.stalled > 10 and sim.body.on_ground)
                return InputState(left=True, jump=hop, jump_pressed=hop)
            self.retreat_x = None
            self.stalled = 0
        if self.stalled > 120 and not sim.body.on_ladder and self.descent is None and not sim.boss_checkpoint:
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
                feet = sim.body.feet[1]
                if sim.body.on_ground:
                    self.portal_floor = feet >= target.y * TILE - .01
                    # A drop chosen in mid-air can be blocked by a deck
                    # after landing. Replan from the actual support row.
                    if self.descent and self.stalled > 18:
                        x, _ = self.descent
                        if sim.tiles[int((feet + .01) // TILE)][x] in SOLID:
                            self.descent = None
                if not self.portal_floor:
                    if self.descent is not None:
                        x, end = self.descent
                        # A ladder stays latched at the portal's row until
                        # the player finishes descending to the actual floor.
                        if sim.body.on_ladder and feet < (target.y + 1) * TILE - .01:
                            return InputState(down=True)
                        if feet >= end * TILE - .01:
                            self.descent = None
                        else:
                            dx = x * TILE + 8 - sim.body.center[0]
                            # A clear drop can sit beyond a one-tile step.
                            # Hop onto it instead of retreating to the same ledge.
                            jump = self.stalled > 10 and abs(dx) > 4 and sim.body.on_ground
                            return InputState(right=dx > 2, left=dx < -2, jump=jump,
                                              jump_pressed=jump, down=abs(dx) < 4)
                    row = max(0, min(len(sim.tiles) - 1, int((feet + .01) // TILE)))
                    # A terminal may be below a shelf with an open side.
                    # An updraft is clear terrain but cannot serve as a drop.
                    gusts = [
                        (e.x - GUST_INFLUENCE_TILES,
                         e.x + float(e.extra["width"]) + GUST_INFLUENCE_TILES)
                        for e in sim.entities if e.kind == "wind-column" and e.extra.get("axis") != "horizontal"
                        and e.y <= target.y and e.y + float(e.extra["height"]) >= row
                    ]
                    drops = [x for x in range(max(1, int(target.x) - 24), min(len(sim.tiles[0]) - 1, int(target.x) + 2))
                             if sim.tiles[int(target.y) + 1][x] in SOLID
                             and not any(left <= x + .5 <= right for left, right in gusts)
                             and all(sim.tiles[y][x] not in SOLID and sim.tiles[y][x] not in "M^"
                                     for y in range(row, int(target.y) + 1))]
                    if drops:
                        x = min(drops, key=lambda x: abs(x * TILE + 8 - sim.body.center[0]))
                        self.descent = (x, int(target.y))
                        dx = x * TILE + 8 - sim.body.center[0]
                        return InputState(right=dx > 2, left=dx < -2)
                    ladders = []
                    for x in range(max(0, int(target.x) - 24), int(target.x) + 1):
                        end = row
                        while end <= target.y and sim.tiles[end][x] in "L+":
                            end += 1
                        if end >= row + 2:
                            ladders.append((x, end))
                    if ladders:
                        x, end = max(ladders, key=lambda entry: (entry[1], entry[0]))
                        self.descent = (x, end)
                        dx = x * TILE + 8 - sim.body.center[0]
                        return InputState(right=dx > 2, left=dx < -2, down=abs(dx) < 4)
                    return InputState(right=delta > 2, left=delta < -2, down=True)
                self.descent = None
                hop = abs(delta) > 2 and (
                    self.gap_ahead(sim) and sim.body.on_ground or self.stalled > 12 and tick % 20 == 0
                )
                return InputState(right=delta > 2, left=delta < -2, jump=hop, jump_pressed=hop)

        bosses = [e for e in sim.entities if e.alive and not e.extra.get("converted")
                  and ((e.kind == "boss" and sim._boss_arena_ready(e)) or e.extra.get("goliath_minion"))]
        if bosses:
            target = min(bosses, key=lambda e: abs(e.x * TILE - sim.body.center[0]))
            dx = (target.x + .5) * TILE - sim.body.center[0]
            if target.extra.get("goliath_minion") and sim.body.feet[1] < target.y*TILE:
                # Drop to a low proxy rather than bouncing forever above it.
                return InputState(right=dx > 3, left=dx < -3, down=True, action_pressed=True)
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


def try_parry(sim, inp):
    """Press kick when a deflectable shot enters the player's forward reach."""
    if sim.scene == "action" and not sim.combat and sim.body and not sim.attack_timer:
        if any(e.kind == "boss" and e.alive and e.extra.get("countered")
               and sim._boss_in_debate_range(e) for e in sim.entities):
            return replace(inp, interact=True)
        x, y = sim.body.feet
        if any(shot.get("kind") not in {"stamp", "beam"}
               and 0 < (shot["x"] - x) * sim.body.facing < 34
               and y - 36 < shot["y"] < y + 2 for shot in sim.enemy_projectiles):
            return replace(inp, action_pressed=True)
    return inp


def run(seed: str, destination: Path, max_ticks: int = 100_000, *, render_review: bool = False,
        parry: bool = False, difficulty: str = "standard"):
    destination.mkdir(parents=True, exist_ok=True)
    sim = GameSim.new(seed)
    sim.save_path = destination / "campaign-save.json"
    player = CampaignPlayer(difficulty)
    events, scenes, completed, inputs = [], Counter(), set(), []
    timings, retries = [], Counter()
    captures, action_ticks = [], Counter()
    if render_review:
        import pygame
        from omega_omarchy.render import Renderer

        pygame.display.init()
        pygame.display.set_mode((320, 180))
        renderer = Renderer(ensure_assets=False)
        frame_dir = destination / "frames"
        frame_dir.mkdir(exist_ok=True)
    last_scene = None
    ending_seen = credits_seen = False
    started = perf_counter()
    error = ""
    try:
        for tick in range(max_ticks):
            scenes[sim.scene] += 1
            loc = (sim.chapter_index, sim.map_index)
            if sim.scene == "action":
                action_ticks[loc] += 1
            if render_review and (
                (sim.scene == "action" and action_ticks[loc] in (1, 240, 960, 1920))
                or (sim.scene == "prologue" and sim.story_ticks == 120 and not sim.story_transition_ticks)
                or (sim.scene == "chapter-complete" and sim.chapter_complete_ready() and sim.chapter_index not in completed)
                or (sim.scene != last_scene and sim.scene in ("recovery", "ending", "credits"))
            ):
                filename = f"{tick:06d}-{loc[0] + 1}-{loc[1]}-{sim.scene}.jpg"
                frame = renderer.frame(sim)
                pygame.image.save(frame, frame_dir / filename)
                captures.append({"file": filename, "tick": tick, "chapter": loc[0],
                                 "map": loc[1], "scene": sim.scene, "size": list(frame.get_size())})
            if sim.scene != last_scene:
                event = {"tick": tick, "scene": sim.scene, "chapter": sim.chapter_index,
                         "map": sim.map_index, "bs": sim.player_bs, "score": sim.score}
                if sim.scene in ("chapter-complete", "ending"):
                    event.update(rank=sim.chapter_rank()[0], medals=sim.mastery_medals,
                                 gradePoints=sim.rank_points, job=sim.job.complete, chapterScore=sim.score - sim.chapter_start_score,
                                 bestCombo=sim.best_combo, rebuttals=sim.rebuttals, closeCalls=sim.close_calls)
                if sim.scene == "turn" and sim.combat and sim.combat.boss_id:
                    boss = next(e for e in sim.entities if e.kind == "boss" and e.extra.get("in_combat"))
                    event.update(boss=sim.combat.foe.id, openingIntent=sim.combat.foe_intent,
                                 fieldVolleys=int(boss.extra.get("ability_count") or 0))
                events.append(event)
                print(json.dumps(event), flush=True)
                last_scene = sim.scene
            if sim.scene == "ending":
                ending_seen = True
            if sim.scene == "credits" and ending_seen:
                credits_seen = True
            if sim.scene == "stage-map" and credits_seen:
                if sim.stage_map_input_lock_ticks or sim.stage_map_transition_ticks:
                    sim.step(InputState())
                    inputs.append({"keys": {}})
                    continue
                for keys in ({"turn_pressed": True}, {"item": True}):
                    sim.step(InputState(**keys))
                    inputs.append({"keys": keys})
                loaded = GameSim.new(seed)
                loaded.save_path = sim.save_path
                loaded.load_from_disk()
                if (loaded.scene != "stage-map" or loaded.chapter_bests != sim.chapter_bests
                        or loaded.chapter_medals != sim.chapter_medals or loaded.stage_cursor != sim.stage_cursor
                        or loaded.souvenirs != sim.souvenirs):
                    raise RuntimeError("post-credits passport did not survive reload")
                inputs.append({"load": True})
                sim = loaded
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
                progress = sim.progress_record()
                before = {key: progress[key] for key in
                          ("chapterIndex", "inventory", "converted", "score", "penguins", "playerBS", "pendingChapter",
                           "chapterStartScore", "chapterStartPenguins", "bestCombo",
                           "rebuttals", "closeCalls", "workshopCaches", "chapterBests", "chapterJob",
                           "chapterMedals", "appealBests")}
                # Save using the same input as the chapter-result screen.
                inp = InputState(action_pressed=True)
                sim.step(inp)
                inputs.append({"keys": {"action_pressed": True}})
                loaded = GameSim.new(seed)
                loaded.save_path = sim.save_path
                loaded.load_from_disk()
                restored = loaded.progress_record()
                after = {key: restored[key] for key in before}
                if after != before or loaded.scene != "chapter-complete" or loaded.souvenirs != sim.souvenirs:
                    raise RuntimeError(f"save continuity changed: {before} -> {after}")
                sim = loaded
                inputs.append({"load": True})
                continue
            inp = player.choose(sim)
            if parry:
                inp = try_parry(sim, inp)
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
    result = {"seed": seed, "worldIdentity": sim.identity_digest, "difficulty": difficulty,
              "souvenirs": sorted(sim.souvenirs),
              "complete": not error and credits_seen and sim.scene == "stage-map",
              "passport": {"grades": sim.chapter_bests, "medals": sim.chapter_medals},
              "savedChapters": sorted(completed), "ticks": len(inputs), "scene": sim.scene, "parry": parry,
              "chapter": sim.chapter_index, "map": sim.map_index,
              "body": asdict(sim.body) if sim.body else None, "playerBS": sim.player_bs,
              "converted": sim.converted, "inventory": sim.inventory, "scenes": dict(scenes),
              "retries": dict(retries), "events": events, "captures": captures, "error": error,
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
    if render_review:
        pygame.display.quit()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", default="omega-fixture-1")
    parser.add_argument("--difficulty", choices=("casual", "standard", "precise"), default="standard")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--render-review", action="store_true", help="Save game frames at campaign checkpoints")
    parser.add_argument("--parry", action="store_true", help="Parry incoming shots and take earned debate shortcuts")
    args = parser.parse_args()
    result = run(args.seed, args.out, render_review=args.render_review, parry=args.parry, difficulty=args.difficulty)
    raise SystemExit(not result["complete"])


if __name__ == "__main__":
    main()
