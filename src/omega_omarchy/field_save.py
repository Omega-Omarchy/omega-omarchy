"""Small, optional recovery journal on top of the sealed chapter."""

from .corruption import PICKUP_KINDS
from .physics import Body, SOLID, TILE

# Blocks, unlike OMEGA letters, aren't already handled by the campaign.
SPENT = PICKUP_KINDS | {"block", "gate"}


def landing(rows, entities, x, floor):
    """Stand upright on permanent ground. Never reopen behind a boss lock."""
    if not (type(x) is int and type(floor) is int and 0 < x < len(rows[0]) - 1
            and 2 <= floor < len(rows) and rows[floor][x] in "#=I"
            and all(rows[y][x] not in SOLID | {"^", "M"} for y in (floor-1, floor-2))):
        return None
    for e in entities:
        if e.kind == "boss-gate" and x >= e.x - 1:
            return None
        if (e.kind in ("network", "skyway-lift", "enemy", "logo", "boss", "omega-door")
                and e.alive and abs(e.x - x) < 2 and abs(e.y + 1 - floor) < 3):
            return None
    return Body(x*TILE + 3, floor*TILE - 18, 0, 0, True, 0, 0, 1)


def grounded_cell(sim):
    b = sim.body
    if not b or not b.on_ground or b.on_ladder or b.sliding or b.crouching or sim.cannon_loaded:
        return None
    fx, fy = b.feet
    x, row = int(fx // TILE), round(fy / TILE)
    if abs(fy - row*TILE) < .01 and landing(sim.tiles, sim.entities, x, row):
        return x, row
    return None


def journal(sim):
    spent = [[i, e.kind, int(e.x), int(e.y)]
             for i, entities in enumerate(sim.chapter_map_entities) for e in entities
             if not e.alive and e.kind in SPENT and not e.extra.get("corruption_lost")]
    cracks = []
    for i, rows in enumerate(sim.chapter_map_tiles):
        if i == sim.map_index and sim.editing:
            rows = sim.original_tiles
        for y, (old, new) in enumerate(zip(sim.chapter_map_originals[i], rows)):
            if old != new and "D" in old:
                cracks.extend([i, x, y] for x, tile in enumerate(old) if tile == "D" and new[x] == ".")
    cells = dict(sim.rest_stops)
    scene = sim.paused_from if sim.scene == "pause" else sim.scene
    if scene == "action" and not sim.combat and not sim.boss_checkpoint:
        here = grounded_cell(sim)
        if here:
            cells[sim.map_index] = here
    return {"spent": spent, "cracks": cracks, "landings": [[i, *xy] for i, xy in cells.items()]}


def restore(sim, data):
    if not isinstance(data, dict):
        return

    def entries(name, length):
        raw = data.get(name)
        for row in raw if isinstance(raw, list) else ():
            if (isinstance(row, list) and len(row) == length
                    and all(type(v) is int for v in (row[0], *row[-2:]))
                    and 0 <= row[0] < len(sim.chapter_map_tiles)):
                tiles = sim.chapter_map_tiles[row[0]]
                if 0 <= row[-1] < len(tiles) and 0 <= row[-2] < len(tiles[0]):
                    yield row

    def clear(i, x, y, glyph):
        rows = sim.chapter_map_tiles[i]
        if rows[y][x] == glyph:
            rows[y] = rows[y][:x] + "." + rows[y][x+1:]

    spent = {tuple(row) for row in entries("spent", 4) if isinstance(row[1], str) and row[1] in SPENT}
    for i, entities in enumerate(sim.chapter_map_entities):
        opened = set()
        for e in entities:
            if (i, e.kind, e.x, e.y) in spent:
                e.alive = False
                if e.kind == "block":
                    clear(i, int(e.x), int(e.y), "B")
                elif e.kind == "gate":
                    e.extra["open"] = True
                    clear(i, int(e.x), int(e.y), "G")
                    opened.add((e.x, e.y))
        # The Warden guards the column immediately to its right. A redeemed
        # guard should not fight again while the same vault stands open.
        for e in entities:
            if e.extra.get("warden") and (e.x + 1, e.y) in opened:
                e.extra.update(converted=True, hp=0, in_combat=False)
    for i, x, y in entries("cracks", 3):
        clear(i, x, y, "D")
    for i, x, y in entries("landings", 3):
        if landing(sim.chapter_map_tiles[i], sim.chapter_map_entities[i], x, y):
            sim.rest_stops[i] = (x, y)
