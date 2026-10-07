"""Workshop-only upper routes and their deterministic platform grammar."""

from __future__ import annotations

from math import ceil

from .physics import AIR_JUMP_VEL, GRAVITY, JUMP_VEL, MAX_FALL, MAX_RUN, TILE
from .rng import Streams
from .reachability import WALK_ON, normalize_ladder_tiles, reachable_from

SKYWAY_HEIGHT = 20
SKYWAY_BARRIER = 17


def _lower_start(tiles: list[str], fallback: tuple[int, int]) -> tuple[int, int]:
    # Split hardware islands enter through a network node. Starting the
    # check at their workshop would assume the very route we need to prove.
    for glyph in ("S", "N"):
        for y, row in enumerate(tiles):
            if glyph in row:
                return row.index(glyph), y
    return fallback


def arena_descent_clearance(height: int) -> int:
    """Conservative running double-jump reach from the highest deck to ground.

    Include time accelerating to terminal fall speed and three tiles for the
    player's width, initial rush momentum, and a clear landing before the gate.
    """
    drop = max(0, height - 4 - 8) * TILE
    airborne_ticks = drop / MAX_FALL + 2 * abs(JUMP_VEL + AIR_JUMP_VEL) / GRAVITY + MAX_FALL / GRAVITY
    return ceil(airborne_ticks * MAX_RUN / TILE) + 3


def add_skyway(tiles: list[str], seed: str, chapter_id: str, *, pad: bool = True,
               construction: bool = False, network_pairs: bool = True) -> tuple[list[str], dict]:
    """Reserve the top screen for an optional connected route.

    K is a one-way ceiling with no visible terrain or support from above.
    A workshop-built lift is the sole entrance, including during cannon flight.
    No required collectible or progression anchor is placed above the seal.
    """
    width = len(tiles[0])
    canvas = [list("." * width) for _ in range(SKYWAY_HEIGHT)] + [list(row) for row in tiles] if pad else [list(row) for row in tiles]
    if not pad and any(cell != "." for row in canvas[:SKYWAY_HEIGHT] for cell in row):
        raise ValueError("Skyway requires an empty upper screen.")
    rng = Streams(f"{seed}:skyway:{chapter_id}:{width}")["layout"]
    if not construction:
        canvas[SKYWAY_BARRIER] = ["K"] * width
    boss_columns = [xx for row in tiles for xx, cell in enumerate(row) if cell == "X"]
    gate_x = max(2, min(boss_columns) - 12) if boss_columns else width
    # Leave a clear descent before the arena. Tiny editor fixtures still get
    # one short route; campaign maps reserve the full approach margin.
    clearance = arena_descent_clearance(len(canvas))
    end_x = max(6, gate_x - clearance) if gate_x < width and width >= 40 else width - 3
    decks, branches = [], []
    x, index = 2, 0
    previous_shape = ""
    while x < end_x:
        span = min(rng.randint(8, 12), end_x - x)
        if span < 3:
            break
        shape = rng.choice([name for name in ("terrace", "split-deck", "high-road") if name != previous_shape])
        y = 11 if index % 2 == 0 else 12
        invisible = chapter_id == "walled-garden" and index % 3 != 0
        for xx in range(x, x + span):
            # Visible landing pads make the hidden span readable and leave a
            # safe surface from which to discover the next platform.
            canvas[y][xx] = "I" if invisible and x + 2 <= xx < x + span - 2 else "="
        decks.append({"x": x, "y": y, "width": span, "shape": shape, "invisible": invisible})
        if shape == "split-deck" and span >= 9:
            canvas[y][x + span // 2] = "."
        if shape == "high-road" and span >= 9:
            for xx in range(x + 2, x + span - 2):
                canvas[y - 3][xx] = "="
            canvas[y - 4][x + span // 2] = "C"
            branches.append({"x": x + 2, "y": y - 3, "width": span - 4})
        elif index % 3 == 1:
            canvas[y - 1][x + 1] = "C"
        previous_shape = shape
        x += span + 2
        index += 1
    # Each module begins on a solid visible pad. Lifts always arrive here,
    # including when the module's middle is an invisible platform.
    entries = [[deck["x"], deck["y"] - 1] for deck in decks]
    spec = {
        "version": 4 if construction else 3,
        "mode": "construction" if construction else "portal",
        "networkPairs": network_pairs,
        "barrierY": SKYWAY_BARRIER, "height": SKYWAY_HEIGHT,
        "approachClearanceTiles": clearance,
        "endX": end_x, "bossGateX": gate_x if boss_columns else None,
        "decks": decks, "branches": branches, "entries": entries, "lifts": [],
        "unlocked": False,
    }
    rows = ["".join(row) for row in canvas]
    if construction:
        rows, spec["ascents"] = construction_ascents(rows, spec)
    return rows, spec


def construction_ascents(tiles: list[str], spec: dict, *, _reached=None, _relocate=True,
                         _bridge=False) -> tuple[list[str], list[dict]]:
    """Hang physical access routes over workshops, leaving a buildable gap.

    Introduce a nine-tile ladder break, then alternate with taller suspended
    steps where space permits. Both a ladder and a platform solution fit the
    placement budget. Higher rest landings and tools reward the climb.
    Required pickups and existing terrain are never moved or erased.
    """
    logos = [(x, y) for y, row in enumerate(tiles) for x, cell in enumerate(row) if cell == "O"]
    if not logos:
        return tiles, []
    reached = reachable_from(tiles, _lower_start(tiles, logos[0]),
                             network_pairs=spec.get("networkPairs", True)) if _reached is None else _reached
    canvas = [list(row) for row in tiles]
    ascents = []
    for trigger in logos:
        tx, ty = trigger
        candidates = []
        for deck in spec["decks"]:
            for x in range(deck["x"] + 1, deck["x"] + deck["width"] - 1):
                if abs(x - tx) > 7 or abs(x - tx) < 3 or canvas[deck["y"]][x] != "=":
                    continue
                feet = [y for xx, y in reached if xx == x and y >= SKYWAY_HEIGHT + 3
                        and tiles[y][x] in ".L+" and tiles[y + 1][x] in WALK_ON]
                if not feet:
                    continue
                base = min(feet)
                neighbors = [(yy, abs(xx - x), xx) for xx, yy in reached
                             if abs(xx - x) <= 10 and yy + 1 < len(tiles) and tiles[yy + 1][xx] in WALK_ON]
                high, _, anchor_x = min(neighbors)
                bridge = []
                if high < base - 1:
                    if not _bridge:
                        continue
                    base = high
                    bridge = list(range(min(x, anchor_x), max(x, anchor_x) + 1))
                    if (not all(canvas[base][xx] in ".COPE" and canvas[base - 1][xx] == "."
                                and canvas[base + 1][xx] in ".=+#L" for xx in bridge)
                            or any(canvas[base + 2][xx] in "OPHCNSX" for xx in bridge)):
                        continue
                landing = base - 9
                if landing <= deck["y"] + 2 or base > ty + 3:
                    continue
                if not all(canvas[y][xx] == "." for y in range(landing - 2, landing + 1)
                           for xx in range(x - 2, x + 3)):
                    continue
                # Keep every existing entity and authored feature intact.
                if any(canvas[y][x] not in ".=I+L" for y in range(deck["y"], landing + 1)):
                    continue
                if any(abs(x - a["column"]) < 14 for a in ascents):
                    continue
                candidates.append((abs(x - tx) + abs(base - ty), x, base, landing, deck["y"], bridge))
        if not candidates:
            continue
        _, x, base, landing, top, bridge = min(candidates)
        style = "ladder-repair"
        platform_repair = []
        # A second site asks for a sequence of jumps rather than repeating
        # the same nine-cell shaft. Its highest stepping stone is authored
        # nine tiles above the base, so neither it nor the cache is reachable
        # without building. Keep a straight ladder as a valid alternative.
        if (len(ascents) % 2 and landing - 3 > top + 2 and x >= 4 and x + 4 < len(canvas[0])
                # The offset stone extends four columns beyond the shaft.
                # Check its full approach radius, not only the ladder's, so
                # a higher neighboring terrace cannot bypass construction.
                and not any(yy < base-1 and abs(xx-x) <= 14
                            and tiles[yy+1][xx] in WALK_ON for xx, yy in reached)
                and all(canvas[y][xx] == "." for y in range(landing - 5, base - 1)
                        for xx in range(x - 4, x + 5))):
            style = "stepping-stones"
            landing -= 3
            for xx in range(x + 2, x + 5):
                canvas[base - 8][xx] = "="
            platform_repair = [
                {"op": "place", "x": xx, "y": yy, "tile": "="}
                for left, yy in ((x - 4, base - 2), (x, base - 5))
                for xx in range(left, left + 3)
            ]
        for xx in bridge:
            if canvas[base + 1][xx] == ".":
                canvas[base + 1][xx] = "="
            elif canvas[base + 1][xx] == "L":
                canvas[base + 1][xx] = "+"
        if bridge and base < ty - 8:
            nearby = [xx for xx in bridge if 3 <= abs(xx - x) <= 7 and canvas[base][xx] == "."
                      and canvas[base + 1][xx] == "="
                      and not any(canvas[yy][xxx] in "L+OPH" for yy in range(base - 2, base + 1)
                                  for xxx in range(max(0, xx - 2), min(len(canvas[0]), xx + 3)))]
            if nearby:
                nx = min(nearby, key=lambda xx: abs(xx - tx))
                canvas[ty][tx], canvas[base][nx] = ".", "O"
                trigger = (nx, base)
        for y in range(top, landing + 1):
            canvas[y][x] = "L"
        rests = []
        for y in range(landing, top + 3, -8):
            if all(canvas[y][xx] in ".L" for xx in range(x - 2, x + 3)):
                for xx in range(x - 2, x + 3):
                    canvas[y][xx] = "L" if xx == x else "="
                if canvas[y - 1][x + 2] == ".":
                    canvas[y - 1][x + 2] = "C"
                rests.append([x + 2, y - 1])
        ascents.append({"trigger": list(trigger), "column": x, "base": [x, base],
                        "style": style, "platformRepair": platform_repair,
                        "goal": [x + 2, landing - 1], "landings": rests,
                        "repair": [[x, y] for y in range(landing + 1, base + 1)]})
    if not ascents and _relocate:
        rows, routes = construction_ascents(tiles, spec, _reached=reached, _relocate=False, _bridge=True)
        if routes:
            return rows, routes
        # Small hardware islands can put their only workshop under a taller
        # neighboring tower. Relocate that trigger onto an existing reachable
        # terrace instead of supplying an entrance that a jump can bypass.
        old_x, old_y = logos[0]
        options = sorted((abs(x - old_x) + abs(y - old_y), x, y)
                         for x, y in reached if 5 <= x < spec["endX"] - 5 and y > SKYWAY_HEIGHT + 3
                         and tiles[y][x] == "." and tiles[y + 1][x] in "=+#"
                         and not any(tiles[yy][xx] in "L+OPH" for yy in range(y - 2, y + 1)
                                     for xx in range(x - 2, x + 3)))
        tried = []
        for _, x, y in options:
            if any(abs(x - px) < 5 and abs(y - py) < 4 for px, py in tried):
                continue
            tried.append((x, y))
            trial = [list(row) for row in tiles]
            trial[old_y][old_x], trial[y][x] = ".", "O"
            if trial[y + 1][x] == "#":
                trial[y + 1][x] = "="
            rows, routes = construction_ascents(["".join(row) for row in trial], spec,
                                                _reached=reached, _relocate=False, _bridge=True)
            if routes:
                return rows, routes
            if len(tried) >= 12:
                break
    return normalize_ladder_tiles(["".join(row) for row in canvas]), ascents


def upper_route_report(tiles: list[str], spec: dict) -> dict:
    entries = [tuple(point) for point in spec.get("entries", [])]
    if not entries:
        return {"ok": False, "errors": ["upper-route-missing-landing"]}
    reached = reachable_from(tiles, entries[0], network_pairs=spec.get("networkPairs", True))
    missing = [list(point) for point in entries if point not in reached]
    rewards = [(x, y) for y, row in enumerate(tiles[:int(spec["barrierY"])]) for x, cell in enumerate(row) if cell == "C"]
    errors = [f"upper-landing-unreachable:{x}:{y}" for x, y in missing]
    errors += [f"upper-reward-unreachable:{x}:{y}" for x, y in rewards if (x, y) not in reached]
    if spec.get("mode") == "construction" and not spec.get("unlocked"):
        ascents = spec.get("ascents", [])
        if not ascents:
            errors.append("upper-construction-missing-ascent")
        else:
            spawn = _lower_start(tiles, tuple(ascents[0]["trigger"]))
            lower = reachable_from(tiles, spawn, network_pairs=spec.get("networkPairs", True))
            if any(point in lower for point in entries):
                errors.append("upper-route-already-reachable")
            errors += [f"construction-base-unreachable:{a['column']}" for a in ascents if tuple(a["base"]) not in lower]
            errors += [f"workshop-unreachable:{x}:{y}" for y, row in enumerate(tiles)
                       for x, cell in enumerate(row) if cell == "O" and (x, y) not in lower]
    return {"ok": not errors,
            "errors": errors,
            "reachableCount": len(reached), "landings": len(entries)}


def garden_invisible_platforms(tiles: list[str]) -> list[str]:
    """Hide short optional mid-level spans while retaining ladder landings."""
    result = list(tiles)
    floor = len(tiles) - 4
    changed = 0
    for y in range(max(SKYWAY_HEIGHT + 3, floor - 24), floor - 5):
        for x in range(20, len(tiles[0]) - 22):
            if changed >= 18:
                return result
            if tiles[y][x:x + 3] != "===" or result[y][x - 1] == "I":
                continue
            if any(cell in "L+OPH" for row in tiles[y - 2:y + 3] for cell in row[x - 2:x + 5]):
                continue
            result[y] = result[y][:x] + "III" + result[y][x + 3:]
            changed += 3
    return result
