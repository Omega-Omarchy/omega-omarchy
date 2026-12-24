#!/usr/bin/env python3
"""Make a separate local WebAssembly renderer comparison from a game build."""

import argparse
import json
import os
from pathlib import Path
import shutil
import zipfile

from omega_omarchy.web_build import open_game_archive


WEB_MAIN = '''import asyncio, json, traceback
from pathlib import Path
from platform import window
import pygame

async def main():
    output = window.document.getElementById('omega-render-report')
    if hasattr(window, 'omegaLoadingDismiss'):
        window.omegaLoadingDismiss()
    lines = ['Running baseline/current renderer comparison in WebAssembly...']
    def emit(line):
        lines.append(line)
        output.textContent = '\\n'.join(lines)
    try:
        if __SUITE__ == 'shading':
            from benchmark_shading import compare, PerPixelShadingRenderer as ReferenceRenderer
            options = {}
        elif __SUITE__ == 'boss':
            from benchmark_boss_combat import compare
            options = {}
        else:
            from benchmark_render import compare
            options = {'suite': __SUITE__}
        if __SUITE__ != 'shading' or __HAS_REFERENCE__:
            from omega_omarchy._render_reference import Renderer as ReferenceRenderer
        report = await compare(ReferenceRenderer, frames=__FRAMES__,
            fixture=Path(__file__).parent / 'benchmark-fixture.json', emit=emit, **options)
        output.textContent = 'COMPLETE\\n' + json.dumps(report)
    except Exception:
        output.textContent = 'FAILED\\n' + traceback.format_exc()
    while True:
        await asyncio.sleep(1)

asyncio.run(main())
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-build", type=Path, required=True)
    parser.add_argument("--reference", type=Path, help="Required except for the shading suite")
    parser.add_argument("--output", type=Path, required=True, help="A new local directory; never deploy it")
    parser.add_argument("--frames", type=int, help="Default: 360 for boss replays, 60 otherwise")
    parser.add_argument("--suite", choices=("gameplay", "story", "effects", "boss", "shading"), default="gameplay")
    args = parser.parse_args()
    if args.reference is None and args.suite != "shading":
        parser.error("--reference is required for this suite")
    if args.frames is None:
        args.frames = 360 if args.suite == "boss" else 60
    minimum = 120 if args.suite == "boss" else 20
    if args.frames < minimum:
        parser.error(f"Use at least {minimum} frames for this suite")
    if args.output.exists():
        parser.error("Output already exists; choose a new benchmark directory")
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    from omega_omarchy.sim import GameSim

    if args.suite == "boss":
        from benchmark_boss_combat import load_fixture
        fixture = load_fixture().save_record()
    else:
        fixture = GameSim.from_play_now().save_record()
    reference = args.reference.read_bytes() if args.reference else None
    runner = Path(__file__).with_name("benchmark_render.py").read_bytes()
    with open_game_archive(args.game_build) as (source, bootstrap):
        entry = "assets/main.py"
        if entry not in source.namelist():
            parser.error("Expected the Omega pygbag archive layout")
        shutil.copytree(args.game_build, args.output, ignore=shutil.ignore_patterns("*.apk", "packs", "asset-index.json"))
        index = args.output / "index.html"
        index.write_text(index.read_text().replace(bootstrap, "omega-omarchy.apk"))
        with zipfile.ZipFile(args.output / "omega-omarchy.apk", "w", compression=zipfile.ZIP_STORED) as output:
            for info in source.infolist():
                if info.filename != entry:
                    output.writestr(info, source.read(info.filename))
            output.writestr(entry, WEB_MAIN.replace("__FRAMES__", str(args.frames)).replace("__SUITE__", repr(args.suite)).replace("__HAS_REFERENCE__", repr(reference is not None)))
            output.writestr("assets/benchmark_render.py", runner)
            if args.suite in {"boss", "shading"}:
                output.writestr("assets/benchmark_boss_combat.py", Path(__file__).with_name("benchmark_boss_combat.py").read_bytes())
            if args.suite == "shading":
                output.writestr("assets/benchmark_shading.py", Path(__file__).with_name("benchmark_shading.py").read_bytes())
            if reference is not None:
                output.writestr("assets/omega_omarchy/_render_reference.py", reference)
            output.writestr("assets/benchmark-fixture.json", json.dumps(fixture))
    with (args.output / "index.html").open("a") as page:
        page.write('<pre id="omega-render-report" style="position:fixed;inset:0;z-index:99999;'
                   'overflow:auto;background:#111;color:#b5df90;padding:20px;font:12px monospace;'
                   'white-space:pre-wrap">Loading renderer benchmark...</pre>')
    print(f"Serve {args.output} locally. Results appear as JSON after COMPLETE; do not publish this build.")


if __name__ == "__main__":
    main()
