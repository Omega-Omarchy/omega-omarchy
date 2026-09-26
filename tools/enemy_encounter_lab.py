"""Development-only encounter fixtures using the real simulation and renderer."""
import asyncio
from copy import deepcopy
from dataclasses import replace
import json
import math
from pathlib import Path
import time

from omega_omarchy.generation import SealedWorld
from omega_omarchy.identity import WorldIdentity
from omega_omarchy.mob_animation import MOBS
from omega_omarchy.physics import Body, InputState
from omega_omarchy.presentation import apply_presentation
from omega_omarchy.rehearsal import DraftGameSim
from omega_omarchy.sim import ENEMY_BEHAVIORS, Entity

CHOICES = tuple(sorted(MOBS)) + ("package-bureaucrat",)


def make_arena(record, variant, fidelity="ultra", direction=1, cover=False):
    if variant not in CHOICES:
        raise ValueError("Unknown encounter")
    sim = DraftGameSim.new("enemy-lab")
    sim.world = SealedWorld(WorldIdentity.from_record(record["identity"]),
        deepcopy(record["chapters"]), {}, deepcopy(record["character"]), deepcopy(record["settings"]))
    sim.settings = apply_presentation(sim.world.settings, quality=fidelity)
    sim.settings.update(fidelity=fidelity, limitlessEnabled=False)
    sim.fidelity, sim.quality, sim.display = fidelity, fidelity, "clean-pixel"
    sim._restore_accessibility()
    sim._load_chapter(0)
    rows = ["."*20 for _ in range(10)] + ["#"*20 for _ in range(3)]
    if cover:
        for y in (7,8,9):
            rows[y] = rows[y][:11] + "#" + rows[y][12:]
    sim.tiles, sim.original_tiles = rows, list(rows)
    sim.body = Body(253 if direction > 0 else 57, 142, 0, 0, True, 7, 0, -direction)
    x = 7 if direction > 0 else 12
    if variant == "package-bureaucrat":
        actor = Entity("boss", x, 9, extra={"boss":variant, "hp":20, "max_hp":20,
                         "home_x":x, "home_y":9, "ability_cooldown":45, "field_fight_ticks":99999})
    else:
        behavior, hp = ENEMY_BEHAVIORS[variant]
        actor = Entity("enemy", x, 9, extra={"variant":variant, "behavior":behavior,
                         "hp":hp, "max_hp":hp, "home":x, "dir":direction, "cooldown":45})
    sim.entities = [actor]
    sim.chapter_map_tiles, sim.chapter_map_originals = [rows], [list(rows)]
    sim.chapter_map_entities, sim.chapter_map_upper = [sim.entities], [{}]
    sim.map_index, sim.secret_map_index = 0, -1
    sim.checkpoint = (int(sim.body.x/16),9)
    sim.scene = "action"
    sim.score = 10000
    sim.inventory = ["patch-cable", "logic-bomb"]
    sim.cam_x, sim.cam_y = sim.camera_target()
    return sim


def metrics(values):
    values = sorted(values)
    return {"medianMs":round(values[len(values)//2],3), "p95Ms":round(values[math.ceil(len(values)*.95)-1],3)}


async def run():
    import pygame
    from platform import window
    from omega_omarchy.app import _map_keys
    from omega_omarchy.render import Renderer
    record = json.loads(Path("enemy-lab-fixture.json").read_text())
    pygame.init()
    pygame.display.set_mode((1280,720))
    pygame.display.set_caption("Omega Omarchy · Encounter lab")
    renderer = Renderer(ensure_assets=False)
    key = None
    sim = None
    update_times, render_times, active_times = [], [], []
    clock = pygame.time.Clock()
    while True:
        request = (str(window.enemyChoice), str(window.enemyFidelity), int(window.enemyDirection),
                   bool(window.enemyCover), int(window.enemyRestart))
        if request != key:
            sim = make_arena(record, *request[:4])
            key = request
            update_times, render_times, active_times = [], [], []
        just = set()
        for event in pygame.event.get():
            if event.type == pygame.KEYDOWN:
                just.add(event.key)
                if event.key == pygame.K_F3:
                    sim.debug_hitboxes = not sim.debug_hitboxes
        if not bool(window.enemyPaused):
            inp = _map_keys(pygame.key.get_pressed(), just, {}, sim.accessibility)
            start = time.perf_counter()
            sim.step(replace(inp, pause=False, customize=False))
            update_ms = (time.perf_counter()-start)*1000
            start = time.perf_counter()
            frame = renderer.frame(sim)
            render_ms = (time.perf_counter()-start)*1000
            screen = pygame.display.get_surface()
            if screen.get_size() != frame.get_size():
                screen = pygame.display.set_mode(frame.get_size())
            screen.blit(frame,(0,0)); pygame.display.flip()
            if sim.tick > 24:
                update_times.append(update_ms); render_times.append(render_ms)
                if sim.enemy_projectiles:
                    active_times.append(render_ms)
            if sim.tick % 60 == 0:
                state = sim.entities[0].extra.get("attack_state", "patrol")
                window.enemyStatus = f"{sim.scene} | {state} | {len(sim.enemy_projectiles)} attacks"
                if render_times:
                    window.enemyReport = json.dumps({"variant":request[0],"fidelity":request[1],
                        "frames":len(render_times), "simulation":metrics(update_times),
                        "render":metrics(render_times), "activeRender":metrics(active_times) if active_times else None})
            if len(render_times) > 1800:
                update_times, render_times, active_times = [], [], []
        clock.tick(60)
        await asyncio.sleep(0)
