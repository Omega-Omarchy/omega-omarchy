"""Chapter 1's paced route grammar, independent of rendering and simulation."""

from __future__ import annotations

from typing import Any

from .rng import Stream


def _pick_fresh(options: tuple[str, ...], history: list[str], stream: Stream) -> str:
    """Prefer the least-used option, avoiding the previous two when possible."""

    candidates = [item for item in options if item not in history[-2:]]
    candidates = candidates or [item for item in options if item not in history[-1:]] or list(options)
    least = min(history.count(item) for item in candidates)
    return str(stream.choice([item for item in candidates if history.count(item) == least]))


SPIRE_TREAD = 3
SPIRE_MAX_STEPS = 4


def underpass_layout(section: dict[str, Any], floor: int) -> dict[str, Any]:
    """A low cache lane and a two-tile-high guarded roof, with clear runups."""
    center = int(section["x"]) + int(section["width"]) // 2
    # Seven tiles support the guard's existing three-tile patrol either side
    # of home. The slide keeps its low body until it clears the whole tunnel.
    return {"roof": (center - 3, center + 4), "floor": floor,
            "cache": (center, floor - 1), "sentry": (center, floor - 3)}


def workshop_layout(section, floor):
    # Keep both construction choices inside the pickup's 20-tile edit view,
    # even when generation gives this section a much wider exit/breather.
    center = int(section["x"]) + 12
    return {"gap": (center - 1, center + 2), "roof": (center - 4, center + 5),
            "floor": floor, "pickup": (int(section["x"]) + 4, floor - 2),
            "sentry": (center + 7, floor - 6)}


def spire_layout(section: dict[str, Any], floor: int) -> dict[str, Any]:
    """Stairs, hoist column, and optional shelf for one spire section.

    Stairs always rise toward the exit. The hoist stands beside the crown,
    clear of the walking line, and the shelf is a hop from the top of the ride.
    """

    x0, width = int(section["x"]), int(section["width"])
    # Keep a full landing even in a 24-tile section; tall stairs previously
    # consumed its space and left some lifts with nowhere to disembark.
    steps = min(SPIRE_MAX_STEPS, max(2, int(section["rise"])), max(2, (width - 15) // SPIRE_TREAD))
    stairs = []
    for step in range(steps):
        left = x0 + 3 + step * SPIRE_TREAD
        stairs.append((left, left + SPIRE_TREAD, step + 1))
    limit = x0 + width - 2
    hoist = None
    hoist_x = stairs[-1][1] + 2
    span = 3
    rest = floor - steps - 1
    crown = rest - (8 if section.get("beat") == "climax" else 6)
    if hoist_x + span <= limit and crown >= 3:
        hoist = {"x": hoist_x, "span": span, "rest": rest, "crown": crown}
    shelf = None
    if hoist is not None:
        shelf_left = hoist_x + span
        shelf_right = shelf_left + 5
        shelf_y = crown - 1
        if shelf_right < x0 + width - 1 and shelf_y >= 3:
            shelf = {
                "left": shelf_left,
                "right": shelf_right,
                "y": shelf_y,
                "ladder": shelf_right - 1,
            }
    return {"stairs": stairs, "hoist": hoist, "shelf": shelf}


def plan_chapter_one(
    width: int,
    sector_width: int,
    recipes: tuple[str, ...],
    motifs: tuple[str, ...],
    stream: Stream,
    *,
    include_optional: bool,
) -> list[dict[str, Any]]:
    """Partition the playable interior and assign decisions before decoration.

    Spawn and boss approaches are outside the partition. Width variation never
    creates tiny leftover sectors. A calm opening, early discovery, middle
    breather and final remix are stable; intervening challenges vary by seed.
    """

    available = width - 44
    count = max(4, min(available // 24, round(available / sector_width)))
    sizes = [available // count + (i < available % count) for i in range(count)]
    for i in range(count - 1):
        shift = stream.randint(-6, 6)
        shift = max(24 - sizes[i], min(sizes[i + 1] - 24, shift))
        sizes[i] += shift
        sizes[i + 1] -= shift

    middle = count // 2
    beats = ["arrival", "discovery"]
    history: list[str] = ["discovery"]
    for i in range(2, count - 1):
        if i == middle:
            beat = "breather"
        else:
            beat = _pick_fresh(("traversal", "encounter", "discovery"), history, stream)
            history.append(beat)
        beats.append(beat)
    beats.append("climax")

    routes = {
        "arrival": ("terraces",),
        "discovery": ("overpass", "ridge"),
        "traversal": ("stepping-stones", "ridge", "overpass", "spire"),
        "encounter": ("courtyard", "underpass"),
        "breather": ("cache-garden",),
        "climax": ("stepping-stones", "overpass", "spire"),
    }
    route_history: list[str] = []
    recipe_history: list[str] = []
    family_history: list[str] = []
    motif_history: list[str] = []
    sections: list[dict[str, Any]] = []
    introduced_hoist = False
    introduced_workshop = False
    introduced_underpass = False
    x = 20
    for i, (size, beat) in enumerate(zip(sizes, beats)):
        route = _pick_fresh(routes[beat], route_history, stream)
        first_hoist = beat == "traversal" and not introduced_hoist
        if first_hoist:
            route = "spire"
            introduced_hoist = True
        if beat == "encounter" and not introduced_workshop:
            route = "workshop"
            introduced_workshop = True
        elif beat == "encounter" and not introduced_underpass:
            route = "underpass"
            introduced_underpass = True
        route_history.append(route)
        motif = _pick_fresh(motifs, motif_history, stream)
        motif_history.append(motif)
        branch = None
        if include_optional and beat in {"discovery", "climax"}:
            families = {
                "sky-well": "tower", "twin-towers": "tower",
                "switchback": "switchback", "archive-stacks": "switchback",
            }
            fresh = tuple(recipe for recipe in recipes if families.get(recipe, "chain") not in family_history[-1:])
            # A spire owns its upper route. Stacking a generic switchback on
            # it can seal the shaft and make the lift silently disappear.
            branch = "hoist-loft" if route == "spire" else _pick_fresh(fresh or recipes, recipe_history, stream)
            recipe_history.append(branch)
            family_history.append("hoist" if branch == "hoist-loft" else families.get(branch, "chain"))
        actions = {"spire": "climb-ride-return", "workshop": "build-cover-or-jump",
                   "underpass": "slide-cache-or-confront",
                   "stepping-stones": "time-jumps", "overpass": "choose-height",
                   "ridge": "climb-descend", "courtyard": "read-crossfire",
                   "cache-garden": "rest-explore", "terraces": "learn-movement"}
        mirrored = stream.chance(0.5) if beat != "arrival" else False
        sections.append({
            "x": x,
            "width": size,
            "beat": beat,
            "route": route,
            "playerAction": actions[route],
            "recipe": branch or route,
            "branchRecipe": branch,
            "motif": motif,
            "mirrored": mirrored if route != "workshop" else False,
            "rise": 1 if beat == "arrival" else (3 if first_hoist else stream.randint(2, 4)),
        })
        x += size
    return sections


def paint_chapter_one_section(
    canvas: list[list[str]],
    section: dict[str, Any],
    floor: int,
    difficulty: str,
    *,
    include_optional: bool,
) -> dict[str, Any]:
    """Paint a connected ground challenge and, where planned, a reward loop.

    All measurements are local to a section. Main-route steps rise at most one
    tile at a time, gaps are bounded, and branch ladders rejoin on both sides.
    Mirroring changes the approach without changing seam heights.
    """

    x0, width = int(section["x"]), int(section["width"])
    center = width // 2
    mirror = bool(section["mirrored"])
    pits: list[tuple[int, int]] = []
    rewards: list[tuple[int, int]] = []

    def world_x(x: int) -> int:
        return x0 + (width - 1 - x if mirror else x)

    def put(x: int, y: int, glyph: str) -> None:
        if 0 <= x < width and 0 < y < len(canvas):
            canvas[y][world_x(x)] = glyph

    def deck(left: int, right: int, y: int) -> None:
        for x in range(left, right):
            put(x, y, "=")

    def ladder(x: int, top: int, bottom: int) -> None:
        for y in range(top, bottom + 1):
            put(x, y, "L")

    def mound(left: int, right: int, rise: int) -> None:
        for x in range(left, right):
            for y in range(floor - rise, floor):
                put(x, y, "#")

    def gap(left: int, span: int) -> None:
        for x in range(left, left + span):
            for y in range(floor, len(canvas) - 1):
                put(x, y, "M")
        ends = sorted((world_x(left), world_x(left + span - 1)))
        pits.append((ends[0], ends[1] + 1))

    def reward(x: int, y: int, glyph: str) -> None:
        put(x, y, glyph)
        rewards.append((world_x(x), y))

    route = section["route"]
    rise = int(section["rise"])
    if route == "terraces":
        mound(5, center + 3, 1)
        deck(center + 4, width - 3, floor - 4)
        if include_optional:
            reward(width - 5, floor - 5, "O")
    elif route == "ridge":
        for step in range(rise):
            mound(5 + step * 3, width - 5 - step * 3, step + 1)
        reward(center, floor - rise - 1, "C")
        if section["beat"] not in {"arrival", "breather"} and width >= 26:
            put(center + 2, floor - rise - 1, "E")
    elif route == "stepping-stones":
        span = 2 if difficulty == "casual" else 3
        gap(6, span)
        gap(width - 6 - span, span)
        deck(center - 2, center + 3, floor - 3)
        reward(center, floor - 4, "C")
        if section["beat"] not in {"arrival", "breather"}:
            put(3, floor - 1, "^")
            put(center + 2, floor - 4, "E")
    elif route == "overpass":
        gap(center - 1, 2 if difficulty == "casual" else 3)
        deck(4, width - 4, floor - 4)
        # The ladder top is the deck itself. Starting one row higher makes
        # repair invent a lip, and a branch deck above that lip seals it shut.
        ladder(5, floor - 4, floor - 1)
        ladder(width - 6, floor - 4, floor - 1)
        reward(width - 9, floor - 5, "C")
        if section["beat"] not in {"arrival", "breather"}:
            put(center, floor - 5, "E")
            if width >= 26:
                put(width - 8, floor - 5, "D")
    elif route == "courtyard":
        mound(center - 1, center + 2, 1)
        deck(4, 10, floor - 3)
        deck(width - 10, width - 4, floor - 3)
        put(7, floor - 4, "E")
        put(width - 7, floor - 1, "E")
        reward(center, floor - 2, "C")
    elif route == "workshop":
        # A short jump remains sufficient without editing. Bridging the low
        # gap lets the player stay under the canopy's projectile cover; taking
        # the upper line reaches the sentry/reward sooner but exposes the jump.
        # Keep this encounter oriented toward the exit rather than mirroring
        # its protected approach and firing platform.
        plan = workshop_layout(section, floor)
        a, b = plan["gap"]
        for x in range(a, b):
            for y in range(floor, len(canvas) - 1):
                canvas[y][x] = "M"
        pits.append((a, b))
        left, right = plan["roof"]
        for x in range(left, right):
            canvas[floor - 5][x] = "="
        px, py = plan["pickup"]
        for x in range(px - 2, px + 2):
            canvas[py + 1][x] = "="
        canvas[py][px] = "O"
        rewards.append((px, py))
        ex, ey = plan["sentry"]
        for x in range(ex - 2, ex + 2):
            canvas[ey + 1][x] = "="
        canvas[ey][ex] = "E"
        canvas[ey][ex - 1] = "C"
    elif route == "underpass":
        plan = underpass_layout(section, floor)
        left, right = plan["roof"]
        for x in range(left, right):
            canvas[floor - 2][x] = "="
        cx, cy = plan["cache"]
        canvas[cy][cx] = "C"
        rewards.append((cx, cy))
        ex, ey = plan["sentry"]
        canvas[ey][ex] = "E"
    elif route == "cache-garden":
        deck(4, 11, floor - 3)
        reward(7, floor - 4, "P")
        reward(width - 7, floor - 1, "C")
    elif route == "spire":
        # One-tile steps stay on the ordinary path and always face the exit.
        # Mirroring the other routes must not turn the crown into a wall.
        layout = spire_layout(section, floor)
        for left, right, height in layout["stairs"]:
            for x in range(left, right):
                for y in range(floor - height, floor):
                    if 0 < y < len(canvas) and 0 <= x < len(canvas[0]):
                        canvas[y][x] = "#"
        shelf = layout["shelf"] if include_optional else None
        if shelf is not None:
            for x in range(int(shelf["left"]), int(shelf["right"])):
                if 0 <= x < len(canvas[0]):
                    canvas[int(shelf["y"])][x] = "="
            ladder_x = int(shelf["ladder"])
            for y in range(int(shelf["y"]), floor):
                if 0 <= ladder_x < len(canvas[0]) and 0 < y < len(canvas):
                    canvas[y][ladder_x] = "L"
            reward_x = int(shelf["left"]) + 1
            reward_y = int(shelf["y"]) - 1
            if 0 <= reward_x < len(canvas[0]) and 0 < reward_y < len(canvas):
                canvas[reward_y][reward_x] = "O" if section["beat"] == "climax" else "C"
                rewards.append((reward_x, reward_y))
            guard_x = int(shelf["right"]) - 2
            # Teach the moving dismount before guarding it on the remix.
            # A Gremlin can reach the cab before the rider can jump off.
            if (section["beat"] == "climax" and guard_x > reward_x
                    and 0 <= guard_x < len(canvas[0]) and canvas[reward_y][guard_x] == "."):
                canvas[reward_y][guard_x] = "E"
            if section["beat"] == "climax":
                # A breakaway perch on the descent remixes the ride with a
                # kick/drop decision. The floor and return ladder stay safe.
                for x in range(int(shelf["left"]), int(shelf["right"]) - 1):
                    canvas[floor - 7][x] = "D"

    recipe = section["branchRecipe"]
    if recipe and recipe != "hoist-loft":
        # Ridges can rise four tiles. Measuring their low branch decks from
        # the valley floor put a ceiling less than one jump above a step,
        # forcing a retreat to a ladder. Keep the ground route walk/jumpable.
        branch_floor = floor - rise if route == "ridge" else floor
        # Keep early discoveries in view; reserve the tall silhouette for the
        # late remix. Three distinct shapes replace a tower in every sector.
        high = 22 if section["beat"] == "climax" else 14
        high = min(high, branch_floor - 4)
        if recipe in {"sky-well", "twin-towers"}:
            top = branch_floor - high
            deck(4, width - 4, top)
            ladder(5, top - 1, floor - 1)
            ladder(width - 6, top - 1, floor - 1)
            deck(5, center - 2, branch_floor - 5)
            reward(center + 2, top - 1, "O")
        elif recipe in {"switchback", "archive-stacks"}:
            deck(3, center + 1, branch_floor - 4)
            deck(center - 2, width - 3, branch_floor - 7)
            deck(4, center + 2, branch_floor - high)
            ladder(5, branch_floor - high - 1, floor - 1)
            ladder(width - 5, branch_floor - 8, floor - 1)
            reward(center - 2, branch_floor - high - 1, "O")
        else:
            # Short spans and a safe floor below make a horizontal reward
            # route. The bumper is a shortcut, never a completion dependency.
            for left, top in ((3, branch_floor - 3), (center - 3, branch_floor - 6), (width - 9, branch_floor - 9)):
                deck(left, left + 6, top)
                ladder(left + 1, top - 1, floor - 1)
            if recipe == "bumper-gallery":
                # Keep the bumper on top of the ridge, not buried in it.
                bumper_y = floor - 1
                while canvas[bumper_y][world_x(9)] == "#":
                    bumper_y -= 1
                put(9, bumper_y, "^")
            reward(width - 4, branch_floor - 10, "O")
        if section["beat"] == "climax" and floor >= 10:
            for x in range(center - 1, center + 2):
                wx = world_x(x)
                if canvas[floor - 8][wx] == "." and canvas[floor - 7][wx] == ".":
                    put(x, floor - 8, "D")

    # The remix introduces a paired encounter only after the final landing. No
    # enemies or breakable obstacles are scattered into gap takeoff zones.
    if section["beat"] == "climax":
        put(2 if mirror else width - 3, floor - 1, "E")
        pair_x = 5 if mirror else width - 6
        if 0 <= pair_x < width and canvas[floor - 1][world_x(pair_x)] == "." and canvas[floor][world_x(pair_x)] == "#":
            put(pair_x, floor - 1, "E")
    return {"pits": pits, "rewards": rewards}
