"""Render controlled fixtures for a whole-game visual review at every tier.

These are presentation fixtures, not evidence of ordinary-input completion.
The separate review_campaign_play tool exercises actual campaign progression.
"""

import argparse
from copy import deepcopy
from dataclasses import replace
from html import escape
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.seasons import ROUTES
from omega_omarchy.installer import PARODY_STEPS
from omega_omarchy.physics import TILE
from omega_omarchy.presentation import FIDELITIES
from omega_omarchy.render import Renderer
from omega_omarchy.sim import GameSim, BOSS_SETTLE_TICKS
from omega_omarchy.reachability import normalize_ladder_tiles
from omega_omarchy.zone_delta import apply_operations


def render_review(out):
    out.mkdir(parents=True, exist_ok=True)
    pygame.init()
    pygame.display.set_mode((320, 180))
    renderer = Renderer(ensure_assets=False)
    base = GameSim.from_play_now("omega-fixture-1")
    cards = []

    def capture(sim, name):
        cards.append(name)
        for fid in FIDELITIES:
            sim.set_presentation(fidelity=fid, display="clean")
            sim.installer.choices.fidelity = fid
            pygame.image.save(renderer.frame(sim), out / f"{name}-{fid}.png")

    for step in ("greeter", "input", "character", "quality", "sound", "confirm", "progress", "complete"):
        sim = GameSim.new("omega-fixture-1")
        sim.calendar = None
        sim.installer.step_index = PARODY_STEPS.index(step)
        if step in {"progress", "complete"}:
            sim.installer.world = base.world
        capture(sim, f"install-{step}")
    sim = GameSim.new()
    sim.load_slots = [("Regular campaign", Path("save.json"))]
    sim.load_slots.extend((f"{r.name}  /  {r.title}", Path(f"{r.seed}.json")) for r in ROUTES)
    capture(sim, "install-load")
    for route in ROUTES:
        sim = GameSim.new()
        sim.calendar = route
        capture(sim, f"calendar-{route.token}")
        sim = GameSim.from_play_now(route.seed)
        m, x, y = route.pair(0, sim.world.identity.difficulty)[0]
        floor = next(row for row in range(y-3, len(sim.tiles)) if sim.tiles[row][x-3] in "#=I+")
        sim.body = replace(sim.body, x=(x-3)*TILE+3, y=floor*TILE-18, on_ground=True)
        sim._snap_camera()
        capture(sim, f"hunt-{route.token}")
        sim._open_stage_map(0, transition=False)
        sim.passport = True
        capture(sim, f"passport-{route.token}")
    for beat in (1, 3, 5):
        sim = deepcopy(base)
        sim.scene, sim.story_beat, sim.story_ticks = "prologue", beat, 180
        capture(sim, f"prologue-{beat}")
    sim = deepcopy(base)
    sim._open_stage_map(0, transition=False)
    capture(sim, "route-map")
    for index, chapter in enumerate(CAMPAIGN_ROSTER):
        sim = deepcopy(base)
        sim.dev_warp(f"{chapter.id}:start")
        capture(sim, f"chapter-{index + 1}-start")
        sim.dev_warp(f"{chapter.id}:boss")
        gate = next(e for e in sim.entities if e.kind == "boss-gate")
        sim.body = replace(sim.body, x=(gate.x + 1) * TILE + 1)
        sim._tick_boss_gates()
        boss = next(e for e in sim.entities if e.kind == "boss")
        sim._begin_combat(boss, boss=True)
        capture(sim, f"chapter-{index + 1}-rpg")
        if index == 0:
            foe = replace(sim.combat.foe, trust=60, corruption=20, bs=25)
            sim.combat = replace(sim.combat, foe=foe)
            capture(sim, "chapter-1-recruit")
        sim.combat = None
        sim._begin_boss_defeat(boss, chapter.boss.id)
        for _ in range(BOSS_SETTLE_TICKS):
            sim._step_boss_defeat()
        capture(sim, f"chapter-{index + 1}-defeat")
        sim.boss_defeat = {}
        sim._advance_after_boss(chapter.boss.id)
        sim.post_boss_ticks = 180
        if sim.scene == "ending":
            sim.credits_elapsed, sim.credits_ticks = 12, 720
        capture(sim, f"chapter-{index + 1}-result")
    for style in ("ladder-repair", "stepping-stones"):
        sim = deepcopy(base)
        for index in range(len(sim.world.chapters)):
            sim._load_chapter(index)
            ascent = next((a for a in sim.active_upper_route.get("ascents", []) if a["style"] == style), None)
            if ascent:
                break
        else:
            raise RuntimeError(f"No chapter contains a {style} ascent")
        x, y = ascent["trigger"]
        sim.body = replace(sim.body, x=x*TILE+3, y=(y+1)*TILE-18)
        sim._snap_camera()
        capture(sim, f"construction-{style}")
        sim._begin_flight()
        sim._enter_edit()
        capture(sim, f"construction-{style}-edit")
        if style == "stepping-stones":
            sim.tiles = normalize_ladder_tiles(apply_operations(sim.tiles, ascent["platformRepair"]))
            sim.edit_ops = list(ascent["platformRepair"])
            sim._refresh_edit_preview()
            capture(sim, "construction-platform-solution")
    sim = deepcopy(base)
    sim._enter_recovery()
    capture(sim, "recovery")
    sim = deepcopy(base)
    for scene in ("pause", "audio-settings", "remap", "items"):
        sim.scene = scene
        capture(sim, scene)
    sim.start_credits(cinematic=True, return_scene="stage-map")
    sim.credits_elapsed = 3
    sim.credits_ticks = 180
    capture(sim, "cast-cinematic")
    sim.start_credits(return_scene="stage-map")
    for elapsed in (0, 24, 160):
        sim.credits_elapsed, sim.credits_ticks = elapsed, elapsed * 60
        capture(sim, f"credits-{elapsed}")
    pygame.quit()
    gallery = "".join(
        f'<figure><a href="{name}-high.png"><img loading="lazy" src="{name}-high.png" '
        f'data-scene="{name}" alt="{escape(name)}"></a><figcaption>{escape(name)}</figcaption></figure>'
        for name in cards
    )
    (out / "scenes.html").write_text('''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Omega · Whole-game scene review</title>
<style>
body{background:#141622;color:#e5eee9;font:16px system-ui;margin:24px}
main{max-width:1400px;margin:auto}
.gallery{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,560px),1fr));gap:20px}
figure{margin:0;background:#202434;border-radius:6px;overflow:hidden}
img{width:100%;display:block;image-rendering:pixelated}
figcaption{padding:12px;font:14px monospace;color:#bfeb88}
header{position:sticky;top:0;display:flex;flex-wrap:wrap;background:#141622;align-items:center;gap:14px;padding:14px 0}
select,input{font:inherit;padding:6px;margin-left:6px;color:inherit;background:#262a3e;border:1px solid #596077;border-radius:4px}
</style>
<main><h1>Omega Omarchy · Scene review</h1>
<p>Staged game scenes. Select a frame to inspect the original pixels.</p>
<header><label>Detail<select id="detail"><option value="sixteen-bit">16-bit</option>
<option value="high" selected>High</option><option value="ultra">Ultra</option></select></label>
<label>Scene<input id="filter" type="search" placeholder="e.g. chapter 1"></label><output></output></header>
<div class="gallery">''' + gallery + '''</div></main>
<script>
const filter = document.querySelector('#filter')
const detail = document.querySelector('#detail')
const frames = document.querySelectorAll('[data-scene]')
function refresh() {
    const query = filter.value.toLowerCase().trim().replaceAll(' ', '-')
    let count = 0
    for (const frame of frames) {
        const name = frame.dataset.scene
        frame.closest('figure').hidden = !name.includes(query)
        if (!name.includes(query)) continue
        count++
        const url = name + '-' + detail.value + '.png'
        if (frame.getAttribute('src') !== url) frame.parentElement.href = frame.src = url
    }
    document.querySelector('output').value = count + ' / ' + frames.length
}
detail.onchange = filter.oninput = refresh
refresh()
</script></html>''', encoding="utf-8")
    print(f"Rendered {len(cards)} scenes in {len(FIDELITIES)} tiers: {out / 'scenes.html'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    render_review(parser.parse_args().out)
