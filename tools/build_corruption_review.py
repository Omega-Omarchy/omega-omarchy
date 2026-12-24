#!/usr/bin/env python3
"""Make a disposable corruption-front preview from a current browser build."""

import argparse
from pathlib import Path
import shutil
import zipfile

from omega_omarchy.web_build import open_game_archive

PAUSED_START = '''from omega_omarchy.sim import GameSim
_original_warp = GameSim.dev_warp
def _review_warp(sim, target):
    result = _original_warp(sim, target)
    if target == 'corruption-boss':
        # Preview-only isolation: watch the boss and front without mob turns.
        for entity in sim.entities:
            if entity.kind == 'enemy' and not entity.extra.get('companion'):
                entity.alive = False
            elif entity.kind == 'boss':
                entity.extra['field_fight_ticks'] = 20 * 60
    if __RETRY_START__:
        from omega_omarchy.physics import InputState
        # Preview-only damage makes the fresh boss health on Retry observable.
        boss = next(entity for entity in sim.entities if entity.kind == 'boss')
        sim._damage_side_enemy(boss, float(boss.extra['max_hp']) / 2)
        sim.scene = 'action'
        sim.corruption_front.x = sim.corruption_front.limit
        sim.player_bs = 98
        sim.pit_exposure_ticks = 11
        sim.step(InputState())
    sim.paused_from = sim.scene
    sim.scene = 'pause'
    return result
GameSim.dev_warp = _review_warp
'''


def build_review(source: Path, destination: Path, warp: str = "corruption", *, retry: bool = False):
    if warp not in {"corruption", "corruption-boss"}:
        raise ValueError("Choose a Chapter 1 corruption landmark.")
    if retry and warp != "corruption-boss":
        raise ValueError("Retry review requires the boss checkpoint.")
    source, destination = source.resolve(), destination.resolve()
    if (source == destination or source in destination.parents or destination in source.parents):
        raise ValueError("Choose a separate, disposable preview directory.")
    if destination.exists():
        raise FileExistsError("Preview directory already exists; choose a new output.")
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("*.apk", "packs", "asset-index.json"))
    with open_game_archive(source) as (original, bootstrap), zipfile.ZipFile(
        destination / "omega-omarchy.apk", "w", compression=zipfile.ZIP_STORED
    ) as result:
        index = destination / "index.html"
        index.write_text(index.read_text().replace(bootstrap, "omega-omarchy.apk"))
        for info in original.infolist():
            payload = original.read(info.filename)
            if info.filename == "assets/main.py":
                entry = payload.decode()
                needle = "await run_game_async(seed="
                if entry.count(needle) != 1:
                    raise ValueError("Expected the ordinary game entry point.")
                entry = entry.replace(needle, f"await run_game_async(skip_installer=True, dev_warp={warp!r}, seed=")
                entry = entry.replace("from omega_omarchy.app import run_game_async",
                                      "from omega_omarchy.app import run_game_async\n"
                                      + PAUSED_START.replace("__RETRY_START__", repr(retry)))
                payload = entry.encode()
            result.writestr(info, payload)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--warp", choices=("corruption", "corruption-boss"), default="corruption")
    parser.add_argument("--retry", action="store_true", help="Begin after a corruption loss; Escape resumes, then Z retries.")
    args = parser.parse_args()
    print(build_review(args.game_build, args.output, args.warp, retry=args.retry))


if __name__ == "__main__":
    main()
