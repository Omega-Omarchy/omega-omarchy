"""Create an isolated, accelerated browser check from a native input trace.

Serve the output on a separate loopback port. Never publish the review copy.
Only its entry point and the input trace differ from the player archive.
"""

import argparse
from itertools import groupby
import json
from pathlib import Path
import shutil
import zipfile

from omega_omarchy.web_build import _publish_archive, _store_web_archive


REPLAY = '''import asyncio
import json
from pathlib import Path
from platform import window
import pygame

from omega_omarchy.physics import InputState
from omega_omarchy.render import Renderer
from omega_omarchy.sim import GameSim
from omega_omarchy.web_packs import BrowserPacks


async def run():
    pygame.init()
    screen = pygame.display.set_mode((960, 540))
    renderer = Renderer(ensure_assets=False)
    packs = BrowserPacks.from_browser()
    trace = json.loads(Path("review.json").read_text())
    save = Path("review-only.json")
    sim = GameSim.new(trace["seed"])
    sim.save_path = save
    window.omegaLoadingDismiss()
    font = pygame.font.Font(None, 30)
    seen = set()
    last = None
    frame = 0
    loads = 0

    def present(label):
        window.document.title = label
        pygame.draw.rect(screen, (10, 10, 25), (0, 492, 960, 48))
        screen.blit(font.render(label, True, (173, 235, 143)), (16, 504))
        pygame.display.flip()

    for count, record in trace["runs"]:
        keys = InputState(**record.get("keys", {}))
        for _ in range(count):
            if record.get("load"):
                sim = GameSim.new(trace["seed"])
                sim.save_path = save
                sim.load_from_disk()
                assert sim.world and sim.scene in ("stage-map", "chapter-complete"), sim.messages[-1]
                loads += 1
            else:
                sim.step(keys)
            sim.sfx.clear()
            frame += 1
            while packs.poll(sim):
                if packs.failed:
                    raise ValueError(str(packs.failed))
                await asyncio.sleep(0)
            key = sim.scene, sim.chapter_index, sim.map_index
            if sim.scene == "action":
                seen.add(sim.chapter_index)
            if key != last or frame % 900 == 0:
                image = renderer.frame(sim)
                pygame.transform.scale(image, screen.get_size(), screen)
                present(f"Review  /  {frame}  /  {sim.chapter_index+1}  /  {sim.scene}  /  {len(packs.loaded)} packs")
                last = key
                await asyncio.sleep(0)
            elif frame % 100 == 0:
                pygame.event.pump()
                await asyncio.sleep(0)
    assert len(seen) == loads == 6 and sim.scene == "stage-map"
    assert len(sim.chapter_bests) == 6 and sim.chapter_bests == trace["grades"]
    assert sorted(sim.souvenirs) == trace["souvenirs"]
    assert sim.identity_digest == trace["identity"]
    sim.passport = True
    pygame.transform.scale(renderer.frame(sim), screen.get_size(), screen)
    present(f"PASS  /  6 chapters  /  {loads} loads  /  {len(packs.loaded)} packs  /  {frame} inputs  /  {len(sim.souvenirs)} finds")


async def main():
    try:
        await run()
    except Exception:
        import traceback
        window.omegaLoadingDismiss()
        window.document.title = "FAIL  /  " + traceback.format_exc()[-260:]
        window.console.error(traceback.format_exc())
    while True:
        pygame.event.pump()
        await asyncio.sleep(0)


asyncio.run(main())
'''


def build(game, trace_dir, out):
    result = json.loads((trace_dir / "result.json").read_text())
    inputs = json.loads((trace_dir / "inputs.json").read_text())
    if not result["complete"] or inputs["seed"] != result["seed"]:
        raise ValueError("Use a completed review_campaign_play run")
    trace = {"seed": inputs["seed"], "grades": result["passport"]["grades"],
             "identity": result["worldIdentity"], "souvenirs": result.get("souvenirs", []),
             "runs": [[len(list(run)), item] for item, run in groupby(inputs["inputs"])]}
    if out.resolve().is_relative_to(game.resolve()):
        raise ValueError("Use a separate review directory")
    shutil.copytree(game, out)
    catalog = out / "asset-index.json"
    index = json.loads(catalog.read_text())
    old = index["bootstrap"]["file"]
    archive = out / old
    temp = out / "replay.apk"
    with zipfile.ZipFile(archive) as source, zipfile.ZipFile(temp, "w") as dest:
        for entry in source.infolist():
            if entry.filename != "assets/main.py":
                dest.writestr(entry, source.read(entry))
        dest.writestr("assets/main.py", REPLAY)
        dest.writestr("assets/review.json", json.dumps(trace, separators=(",", ":")))
    _store_web_archive(temp)
    index["bootstrap"] = _publish_archive(temp, out / "packs", "review")
    archive.unlink()
    catalog.write_text(json.dumps(index))
    launcher = out / "index.html"
    launcher.write_text(launcher.read_text().replace(old, index["bootstrap"]["file"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("game", "trace", "out"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    build(args.game, args.trace, args.out)
