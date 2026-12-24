#!/usr/bin/env python3
"""Build a disposable browser encounter lab; never deploy this directory."""
import argparse
import json
from pathlib import Path
import shutil
import zipfile
from omega_omarchy.generation import generate_world
from enemy_encounter_lab import CHOICES
from omega_omarchy.web_build import open_game_archive


def build(game, out):
    out.mkdir(parents=True, exist_ok=True)
    # Copy the pygbag loader, but omit workshop controls and its draft entry.
    for path in game.iterdir():
        if path.is_file() and path.name not in {"index.html", "omega-omarchy.apk"}:
            shutil.copyfile(path, out/path.name)
    page = (game/"index.html").read_text().split('<nav id="draft-controls"')[0]
    if '<style>\nhtml,body{overflow:hidden' in page:
        page = page.split('<style>\nhtml,body{overflow:hidden')[0]
    options = ''.join(f'<option value="{c}">{c.replace("-"," ").title()}</option>' for c in CHOICES)
    page += '''<style>body{margin:0;background:#101b23;color:#dfe8d8;font:14px system-ui}#canvas{position:fixed!important;inset:110px 0 0!important;width:100vw!important;height:calc(100vh - 110px)!important;object-fit:contain;margin:0!important}#enemy-controls{position:fixed;inset:0 0 auto;z-index:9999;background:#101b23;padding:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center}button,select{background:#203b32;color:#b7e989;border:1px solid #5a7758;padding:6px}#enemy-report{font:11px monospace;width:100%;margin:0}small{width:100%}</style>
<nav id="enemy-controls" aria-label="Encounter lab"><label>Mob <select id="mob">OPTIONS</select></label><label>Detail <select id="detail"><option value="sixteen-bit">16-bit</option><option value="high">High</option><option value="ultra" selected>Ultra</option></select></label><label>Facing <select id="direction"><option value="1">Right</option><option value="-1">Left</option></select></label><label><input type="checkbox" id="cover"> Cover</label><button id="restart">Restart</button><button id="pause">Pause</button><span id="enemy-status">Loading…</span><small>Development arena · Arrows move · Z jumps · X attacks · C throws · F3 collision bounds (gold: combat, green: terrain) · Normal RPG contact applies. Click the game to focus. No saves or sharing.</small><pre id="enemy-report"></pre></nav>
<script>window.enemyChoice='cache-gremlin';window.enemyFidelity='ultra';window.enemyDirection=1;window.enemyCover=false;window.enemyRestart=0;window.enemyPaused=false;window.enemyStatus='Loading…';window.enemyReport='';
const focusGame=()=>document.getElementById('canvas').focus();
document.getElementById('mob').onchange=function(){window.enemyChoice=this.value;focusGame();};
document.getElementById('detail').onchange=function(){window.enemyFidelity=this.value;focusGame();};
document.getElementById('direction').onchange=function(){window.enemyDirection=Number(this.value);focusGame();};
document.getElementById('cover').onchange=function(){window.enemyCover=this.checked;focusGame();};
document.getElementById('restart').onclick=()=>{window.enemyRestart++;focusGame();};
document.getElementById('pause').onclick=function(){window.enemyPaused=!window.enemyPaused;this.textContent=window.enemyPaused?'Resume':'Pause';focusGame();};
setInterval(()=>{document.getElementById('enemy-status').textContent=window.enemyStatus;if(window.enemyReport){const r=JSON.parse(window.enemyReport),o=document.getElementById('enemy-report');o.textContent='Render '+r.render.medianMs+' ms (p95 '+r.render.p95Ms+') | Simulation '+r.simulation.medianMs+' ms (p95 '+r.simulation.p95Ms+') | '+r.frames+' frames';o.title=window.enemyReport;}},250);</script>'''.replace('OPTIONS', options)
    with open_game_archive(game) as (source, bootstrap), zipfile.ZipFile(out/'omega-omarchy.apk','w',zipfile.ZIP_STORED) as target:
        (out/'index.html').write_text(page.replace(bootstrap, "omega-omarchy.apk"))
        for info in source.infolist():
            if info.filename != 'assets/main.py':
                target.writestr(info,source.read(info.filename))
        target.writestr('assets/main.py', 'import asyncio\nfrom enemy_encounter_lab import run\nasyncio.run(run())\n')
        target.writestr('assets/enemy_encounter_lab.py', Path(__file__).with_name('enemy_encounter_lab.py').read_bytes())
        target.writestr('assets/enemy-lab-fixture.json',json.dumps(generate_world('enemy-lab',chapter_ids=('corrupted-install',)).to_record()))
    (out/'DEVELOPMENT-ONLY.txt').write_text('Encounter fixtures with no saves. Do not deploy.\n')
    print(out)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-build',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args(); build(args.game_build,args.out)
