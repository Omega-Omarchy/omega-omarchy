"""Record an ordinary-input construction/climb walkthrough for draft replay."""
import argparse
import json
from pathlib import Path

from omega_omarchy.canonical import sha256_json
from omega_omarchy.identity import GENERATOR_VERSION
from omega_omarchy.physics import InputState, TILE
from omega_omarchy.rehearsal import FORMAT, Rehearsal


def record_ascent(record):
    chapter = record["chapter"]
    draft = {"format": "omega-level-draft-v1", "generatorVersion": GENERATOR_VERSION,
             "seed": record["seed"], "chapterId": chapter["chapterId"],
             "baseDigest": sha256_json(chapter["tiles"]), "tiles": chapter["tiles"]}
    session = Rehearsal({"format": FORMAT, "fixture": {"record": record, "draft": draft,
                                                      "start": "construction", "quality": "high"}})
    sim = session.sim
    ascent = sim.active_upper_route["ascents"][0]
    def tick(**keys):
        sim.step(session.input(InputState(**keys)), frame_seconds=1/60)
        if len(session.frames) > 3000 or sim.scene == "turn":
            raise RuntimeError(f"Walkthrough needs a revised route at {sim.body}; scene={sim.scene}")

    while sim.scene != "edit":
        tick()
    tick(turn_pressed=True)
    for x, y in reversed(ascent["repair"]):
        for axis, target in ((0, x), (1, y)):
            while sim.edit_cursor[axis] != target:
                delta = target - sim.edit_cursor[axis]
                name = ("right" if delta > 0 else "left") if axis == 0 else ("down" if delta > 0 else "up")
                tick(**{name: True, name + "_pressed": True})
                tick()
        tick(action_pressed=True)
        tick()
    tick(jump_pressed=True)
    while sim.scene == "edit" and sim.edit_seal_job is not None:
        tick()
    while sim.scene == "flight":
        tick()
    if sim.scene != "action":
        raise RuntimeError(f"Construction was rejected: {sim.messages[-1]}")

    def walk(column, *, climb=False):
        target = column*TILE + 8
        for _ in range(200):
            delta = target - sim.body.center[0]
            if abs(delta) <= 2:
                break
            tick(left=delta < 0, right=delta > 0, up=climb)
        for _ in range(10):
            tick(up=climb)

    def climb(feet_y):
        for _ in range(900):
            if sim.body.feet[1] <= feet_y*TILE + 1e-6:
                return
            tick(up=True)
        raise RuntimeError(f"Could not climb to {feet_y}: {sim.body}")

    bx, by = ascent["base"]
    tx, ty = ascent["trigger"]
    if by < ty - 1:
        ladders = [x for x in range(max(0, tx-10), min(len(sim.tiles[0]), tx+11))
                   if all(sim.tiles[y][x] in "L+" for y in range(by+1,ty+1))]
        if not ladders:
            raise RuntimeError("This ascent needs an authored approach walkthrough.")
        ladder = min(ladders,key=lambda x: abs(x-tx)+abs(x-bx))
        walk(ladder,climb=True)
        climb(by+1)
    walk(bx,climb=True)
    gx, gy = ascent["goal"]
    climb(gy+1)
    walk(gx)
    reward = next(e for e in sim.entities if (e.x,e.y) == (gx,gy) and e.kind == "item")
    if reward.alive or not any("Your route paid off" in message for message in sim.messages):
        raise RuntimeError(f"The walk did not collect its construction reward: {sim.body}; "
                           f"reward={reward}; messages={sim.messages[-4:]}")
    for _ in range(90):
        tick()
    return session.export()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("atlas", type=Path)
    parser.add_argument("--chapter", default="walled-garden")
    parser.add_argument("--out",type=Path,default=Path(".local/construction-replay.json"))
    args = parser.parse_args()
    records = json.loads(args.atlas.read_text())["records"]
    record = next(r for r in records if r["chapter"]["chapterId"] == args.chapter)
    replay = record_ascent(record)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(replay,separators=(",",":"))+"\n")
    print(json.dumps({"path": str(args.out), "frames":len(replay["inputs"]), "digest":replay["finalDigest"]}))


if __name__ == "__main__":
    main()
