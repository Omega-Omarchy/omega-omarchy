#!/usr/bin/env python3
"""Build a local comparison gallery for every compiled mob pose and detail tier."""
from pathlib import Path
import argparse
import json
import shutil

from omega_omarchy.mob_animation import MOBS
from omega_omarchy.runtime_assets import asset_dir


def build_gallery(destination):
    destination.mkdir(parents=True, exist_ok=True)
    for fid in ("sixteen-bit", "high", "ultra"):
        target = destination / fid
        target.mkdir(exist_ok=True)
        for mob in MOBS:
            for suffix in ("", "-converted"):
                for i in range(4):
                    name = f"{mob}{suffix}-frame-{i}.png"
                    shutil.copyfile(asset_dir() / "fidelity" / fid / "enemies" / name, target / name)
    template = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Omega · Mob animation review</title>
<style>body{font:16px Arial,sans-serif;background:#111c26;color:#e5eee9;margin:32px}h1{font-size:28px;margin-bottom:8px}p{color:#a2b5b1}header{position:sticky;top:0;background:#111c26;padding:12px 0;z-index:2}label{margin-right:18px}select,button{background:#23383b;color:#b4e77a;border:1px solid #55715b;padding:8px;border-radius:5px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,450px),1fr));gap:14px}article{background:#192935;border:1px solid #36514c;border-radius:10px;padding:16px}h2{text-transform:capitalize;font-size:17px}article img{image-rendering:pixelated;width:0;min-width:0;flex:1;aspect-ratio:1;object-fit:contain}.poses{display:flex;gap:6px;align-items:end}.live{background:#253a40;border-radius:6px;padding:4px}.caption{font-size:12px;color:#9bacb5;display:flex;gap:34px;padding-left:100px}</style>
<h1>Omega Omarchy · Mob animation</h1><p>Four authored poses per mob. The large tile cycles through movement and action poses; the four stills show each source frame.</p><header><label>Detail <select id="quality"><option value="sixteen-bit">16-bit</option><option value="high">High</option><option value="ultra" selected>Ultra</option></select></label><label><input type="checkbox" id="converted"> Converted</label><button id="pause">Pause</button></header><main></main>
<script>const mobs=MOB_IDS;let playing=true,frame=0;const sequence=[0,1,0,2,0,3,3,0];
for(const mob of mobs){const article=document.createElement('article');const title=document.createElement('h2');title.textContent=mob.replaceAll('-',' ');article.append(title);const poses=document.createElement('div');poses.className='poses';for(let i=-1;i<4;i++){const image=document.createElement('img');image.dataset.mob=mob;image.dataset.frame=i;image.alt=i<0?'Animated '+mob:mob+' pose '+i;if(i<0)image.className='live';poses.append(image);}article.append(poses);document.querySelector('main').append(article);}
function draw(){const tier=document.querySelector('#quality').value,suffix=document.querySelector('#converted').checked?'-converted':'';for(const img of document.images){const pose=Number(img.dataset.frame);const src=tier+'/'+img.dataset.mob+suffix+'-frame-'+(pose<0?sequence[frame]:pose)+'.png';if(img.getAttribute('src')!==src)img.src=src;}}
document.querySelector('#quality').onchange=draw;document.querySelector('#converted').onchange=draw;document.querySelector('#pause').onclick=function(){playing=!playing;this.textContent=playing?'Pause':'Play';};setInterval(()=>{if(playing){frame=(frame+1)%sequence.length;draw();}},160);draw();</script></html>'''
    (destination / "index.html").write_text(template.replace("MOB_IDS", json.dumps(sorted(MOBS))), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(".local/mob-animation"))
    build_gallery(parser.parse_args().out)
