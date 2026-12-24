"""Optional, deterministic challenges built from an existing map's geometry."""

from itertools import groupby

from .physics import SOLID, TILE

PULSE_PERIOD = 156
PULSE_WARNING = 34
PULSE_ACTIVE = 22
PULSE_HEIGHT = 20
CRUMBLE_HOLD = 27
CRUMBLE_RETURN = 126

PHASE_SOLID = 108
PHASE_WARNING = 30
PHASE_GHOST = 72
PHASE_PERIOD = PHASE_SOLID + PHASE_WARNING + PHASE_GHOST

SPARK_PERIOD = 168
SPARK_WARNING = 32
CONVEYOR_SPEED = 0.65

CROSSWIND_PERIOD = 210
CROSSWIND_WARNING = 32
CROSSWIND_ACTIVE = 90

# Chapter-signature mix of environmental threats and special platforms.
CHAPTER_SIGNATURES: dict[str, dict[str, int]] = {
    "corrupted-install": {"elevated_relays": 1, "conveyors": 2, "phase_decks": 0, "spark_emitters": 2, "garden_crumble": 0},
    "package-wilderness": {"elevated_relays": 1, "conveyors": 0, "phase_decks": 2, "spark_emitters": 1, "garden_crumble": 0},
    "distro-front": {"elevated_relays": 1, "conveyors": 2, "phase_decks": 1, "spark_emitters": 1, "garden_crumble": 0},
    "walled-garden": {"elevated_relays": 1, "conveyors": 0, "phase_decks": 3, "spark_emitters": 3, "garden_crumble": 2},
    "singularity-core": {"elevated_relays": 2, "conveyors": 1, "phase_decks": 3, "spark_emitters": 2, "garden_crumble": 0},
    "goliath-amalgam": {"elevated_relays": 2, "conveyors": 2, "phase_decks": 3, "spark_emitters": 3, "garden_crumble": 0},
}


def challenge_specs(tiles: list[str], *, chapter_id: str | None = None):
    """Leave the sealed routes intact and keep spawn, portals, and bosses clear."""
    if len(tiles) < 4 or len(tiles[0]) < 55:
        return
    height, width = len(tiles), len(tiles[0])
    floor = max(range(3, height), key=lambda y: sum(
        floor_tile in "#M" and above in ".SPEBCOX" for floor_tile, above in zip(tiles[y], tiles[y - 1])))
    row = tiles[floor]
    used_spans: list[tuple[int, int, int]] = []  # (x0, x1, y)

    def clear_of_used(x0: int, x1: int, y: int, *, pad_x: int = 4, pad_y: int = 3) -> bool:
        return not any(
            x0 - pad_x < ux1 and x1 + pad_x > ux0 and abs(y - uy) <= pad_y
            for ux0, ux1, uy in used_spans
        )

    candidates = [x for x in range(20, width - 26) if row[x - 2:x + 3] == "#####"
                  and all(tiles[y][x - 2:x + 3] == "....." for y in range(floor - 3, floor))]
    for fraction in (.28, .66):
        if not candidates:
            break
        x = min(candidates, key=lambda value: (abs(value - width * fraction), value))
        yield "pulse-trap", x, floor, {"clock": (x * 7) % PULSE_PERIOD}
        used_spans.append((x - 1, x + 2, floor))
        candidates = [other for other in candidates if abs(other - x) >= 24]

    gaps = []
    start = 0
    for glyph, cells in groupby(row):
        end = start + sum(1 for _ in cells)
        if (glyph == "M" and 20 <= start < end <= width - 25 and 3 <= end - start <= 6
                and row[start - 1] == row[end] == "#"):
            x = (start + end - 2) // 2
            if all(tiles[y][x:x + 2] == ".." for y in range(floor - 3, floor)):
                gaps.append(x)
        start = end
    for fraction in (.38, .75):
        if not gaps:
            break
        x = min(gaps, key=lambda value: (abs(value - width * fraction), value))
        yield "crumble-platform", x, floor - 1, {"width": 2}
        used_spans.append((x, x + 2, floor - 1))
        gaps = [other for other in gaps if abs(other - x) >= 26]

    if not chapter_id:
        return

    sig = CHAPTER_SIGNATURES.get(chapter_id, CHAPTER_SIGNATURES["corrupted-install"])

    # Wider crumble footholds over broad garden corruption beds.
    if sig["garden_crumble"]:
        wide_gaps = []
        start = 0
        for glyph, cells in groupby(row):
            end = start + sum(1 for _ in cells)
            if glyph == "M" and 22 <= start < end <= width - 26 and end - start >= 7:
                x = (start + end - 2) // 2
                if all(tiles[y][x:x + 2] == ".." for y in range(floor - 3, floor)):
                    wide_gaps.append(x)
            start = end
        for index in range(sig["garden_crumble"]):
            if not wide_gaps:
                break
            target_x = width * ((index + 1) / (sig["garden_crumble"] + 1))
            x = min(wide_gaps, key=lambda value: (abs(value - target_x), value))
            if clear_of_used(x, x + 2, floor - 1):
                yield "crumble-platform", x, floor - 1, {"width": 2}
                used_spans.append((x, x + 2, floor - 1))
            wide_gaps = [other for other in wide_gaps if abs(other - x) >= 28]

    # Elevated pulse relays on upper decks (`=` runs clear of ladders/pickups).
    if sig["elevated_relays"]:
        deck_relays = [
            (x, y)
            for y in range(max(4, floor - 24), floor - 3)
            for x in range(24, width - 28)
            if tiles[y][x - 2:x + 3] == "====="
            and all(tiles[yy][x - 1:x + 2] == "..." for yy in range(y - 3, y))
        ]
        for index in range(sig["elevated_relays"]):
            avail = [(x, y) for x, y in deck_relays if clear_of_used(x - 1, x + 2, y)]
            if not avail:
                break
            target_x = width * ((index + 1) / (sig["elevated_relays"] + 1))
            x, y = min(avail, key=lambda p: (abs(p[0] - target_x), p[1], p[0]))
            yield "pulse-trap", x, y, {"clock": (x * 11 + y * 5) % PULSE_PERIOD}
            used_spans.append((x - 1, x + 2, y))
            deck_relays = [(ox, oy) for ox, oy in deck_relays if abs(ox - x) >= 24]

    # Conveyor / data-bus decks on open ground stretches.
    if sig["conveyors"]:
        belt_w = 4
        belt_candidates = [
            x
            for x in range(28, width - 32 - belt_w)
            if row[x - 1:x + belt_w + 1] == "#" * (belt_w + 2)
            and all(tiles[y][x - 1:x + belt_w + 1] == "." * (belt_w + 2) for y in range(floor - 3, floor))
        ]
        for index in range(sig["conveyors"]):
            avail = [x for x in belt_candidates if clear_of_used(x, x + belt_w, floor, pad_x=6)]
            if not avail:
                break
            target_x = width * (0.34 if index == 0 else (0.72 if index == 1 else 0.52))
            x = min(avail, key=lambda value: (abs(value - target_x), value))
            direction = 1 if (index + x) % 2 == 0 else -1
            yield "conveyor-deck", x, floor, {"width": belt_w, "dir": direction, "speed": CONVEYOR_SPEED}
            used_spans.append((x, x + belt_w, floor))
            belt_candidates = [other for other in belt_candidates if abs(other - x) >= 28]

    # Phasing / clocked platforms in open elevated air lanes beside existing decks.
    if sig["phase_decks"]:
        phase_w = 3
        phase_candidates = [
            (x, y)
            for y in range(max(6, floor - 18), floor - 4)
            for x in range(26, width - 30 - phase_w)
            if all(tiles[yy][x - 1:x + phase_w + 1] == "." * (phase_w + 2) for yy in range(y - 2, y + 2))
            and any(
                tiles[y + dy][nx] in {"=", "#"}
                for dy in (-1, 0, 1, 2)
                for nx in (x - 3, x - 2, x + phase_w + 1, x + phase_w + 2)
                if 0 <= y + dy < height and 0 <= nx < width
            )
        ]
        for index in range(sig["phase_decks"]):
            avail = [(x, y) for x, y in phase_candidates if clear_of_used(x, x + phase_w, y, pad_x=6, pad_y=4)]
            if not avail:
                break
            target_x = width * ((index + 1) / (sig["phase_decks"] + 1))
            x, y = min(avail, key=lambda p: (abs(p[0] - target_x), abs(p[1] - (floor - 8)), p[0]))
            yield "phase-platform", x, y, {"width": phase_w, "clock": (x * 13 + index * 47) % PHASE_PERIOD}
            used_spans.append((x, x + phase_w, y))
            phase_candidates = [(ox, oy) for ox, oy in phase_candidates if abs(ox - x) >= 24]

    # Overhead glitch-spark drip emitters mounted under elevated ceilings/overhangs.
    if sig["spark_emitters"]:
        emitter_candidates = [
            (x, y)
            for y in range(max(4, floor - 18), floor - 3)
            for x in range(26, width - 28)
            if tiles[y][x] in {"=", "#"}
            and all(tiles[yy][x] == "." for yy in range(y + 1, min(floor, y + 5)))
            and tiles[floor][x] in {"#", "M"}
        ]
        for index in range(sig["spark_emitters"]):
            avail = [(x, y) for x, y in emitter_candidates if clear_of_used(x - 1, x + 2, y, pad_x=8, pad_y=2)]
            if not avail:
                break
            target_x = width * ((index + 1) / (sig["spark_emitters"] + 1))
            x, y = min(avail, key=lambda p: (abs(p[0] - target_x), -p[1], p[0]))
            yield "spark-emitter", x, y, {"clock": (x * 9 + y * 3) % SPARK_PERIOD}
            used_spans.append((x - 1, x + 2, y))
            emitter_candidates = [(ox, oy) for ox, oy in emitter_candidates if abs(ox - x) >= 24]


def pulse_state(clock: int) -> str:
    if clock < PULSE_ACTIVE:
        return "active"
    if clock >= PULSE_PERIOD - PULSE_WARNING:
        return "warning"
    return "idle"


def phase_state(clock: int) -> str:
    slot = clock % PHASE_PERIOD
    if slot < PHASE_SOLID:
        return "solid"
    if slot < PHASE_SOLID + PHASE_WARNING:
        return "warning"
    return "ghost"


def spark_state(clock: int) -> str:
    slot = clock % SPARK_PERIOD
    if slot >= SPARK_PERIOD - SPARK_WARNING:
        return "warning"
    return "idle"


def crosswind_state(clock: int, *, period: int = CROSSWIND_PERIOD, active: int = CROSSWIND_ACTIVE, warning: int = CROSSWIND_WARNING) -> str:
    slot = clock % max(1, period)
    if slot < active:
        return "active"
    if slot >= period - warning:
        return "warning"
    return "idle"


def supported(tiles: list[str], kind: str, x: int, y: int, width: int = 2) -> bool:
    """An edit that intersects a challenge or changes its support retires it."""
    if not (0 <= y < len(tiles) and 0 <= x < len(tiles[0])):
        return False
    if kind == "pulse-trap":
        return y >= 2 and tiles[y][x] in {"#", "="} and all(tiles[row][x] == "." for row in (y - 1, y - 2))
    if kind == "crumble-platform":
        return y + 1 < len(tiles) and x + 2 <= len(tiles[0]) and tiles[y][x:x + 2] == ".." and tiles[y + 1][x:x + 2] == "MM"
    if kind == "conveyor-deck":
        span = max(2, int(width))
        return y >= 2 and x + span <= len(tiles[0]) and all(tiles[y][xx] in {"#", "="} for xx in range(x, x + span)) and all(tiles[y - 1][xx] == "." for xx in range(x, x + span))
    if kind == "phase-platform":
        span = max(2, int(width))
        return y >= 1 and x + span <= len(tiles[0]) and all(tiles[y][xx] == "." for xx in range(x, x + span))
    if kind == "spark-emitter":
        return y + 2 < len(tiles) and tiles[y][x] in {"#", "="} and tiles[y + 1][x] == "." and tiles[y + 2][x] == "."
    return False


def pulse_bounds(x: float, y: float) -> tuple[float, float, float, float]:
    return x * TILE + 4, y * TILE - PULSE_HEIGHT, 8, PULSE_HEIGHT
