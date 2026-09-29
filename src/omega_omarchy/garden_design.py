"""Hanging-garden routes: climbs, suspended courts and hidden canopy paths."""
from __future__ import annotations

from .chapter_design import plan_chapter_one


def plan_garden(width, sector_width, stream, *, include_optional):
    sections = plan_chapter_one(width, sector_width, ("switchback",), ("garden",),
                                stream, include_optional=False)
    shapes = ("vine-stair", "suspended-court", "split-canopy", "glass-bridge")
    previous = ""
    for index, section in enumerate(sections):
        # Rise toward a high central canopy, then descend toward the boss.
        # Heights teach a route; widths and branch shapes vary by seed.
        phase = index / max(1, len(sections) - 1)
        rise = round((1 - abs(phase * 2 - 1)) * 24) + 4
        choices = [shape for shape in shapes if shape != previous]
        shape = "vine-stair" if index == 0 else stream.choice(choices)
        section.update(route=shape, recipe=shape, branchRecipe=None, rise=rise,
                       playerAction="climb-cross-discover", mirrored=False,
                       workshop=include_optional and index in {len(sections) // 3, 2 * len(sections) // 3})
        previous = shape
    return sections


def paint_garden_section(canvas, section, floor, difficulty, *, include_optional):
    x0, width = section["x"], section["width"]
    x1, y = x0 + width, floor - section["rise"]
    shape = section["route"]
    center = x0 + width // 2

    def put(x, yy, tile):
        if 0 <= yy < len(canvas) and 0 <= x < len(canvas[0]):
            canvas[yy][x] = tile

    def deck(left, right, yy, *, hidden=False):
        for x in range(left, right):
            put(x, yy, "I" if hidden and left + 2 <= x < right - 2 else "=")

    def vine(x, top, bottom):
        for yy in range(top, bottom + 1):
            put(x, yy, "L")

    # Wide root beds allow a missed jump to be recovered by climbing back up.
    # Corruption sits only under the central span, never under the vines.
    pits = []
    if section["rise"] >= 12:
        left, right = x0 + 8, x1 - 7
        for xx in range(left, right):
            for yy in range(floor, len(canvas) - 1):
                put(xx, yy, "M")
        pits.append((left, right))
    deck(x0, center - 1, y)
    deck(center + 1, x1, y)
    # Both ends meet the ground, so any fall has a visible return route.
    # Neighboring sections overlap vertically at these broad landings.
    vine(x0 + 2, y, floor - 1)
    vine(x1 - 3, y, floor - 1)
    if shape == "vine-stair":
        for i in range(3):
            deck(center - 3 + i * 3, center + i * 3, y - 3 - i * 3)
        vine(center + 4, y - 9, y - 1)
    elif shape == "suspended-court":
        deck(center - 4, center + 5, y - 7)
        vine(center - 3, y - 7, y - 1)
        put(center + 2, y - 8, "C")
    elif shape == "split-canopy":
        deck(center - 7, center + 7, y - 6)
        vine(center - 6, y - 6, y - 1)
        vine(center + 6, y - 6, y - 1)
        put(center, y - 7, "C")
    else:
        # Visible pads frame the hidden bridge. It is an optional higher lane;
        # the lower crossing always follows ordinary jumping rules.
        deck(center - 7, center + 7, y - 6, hidden=True)
        vine(center - 6, y - 6, y - 1)
        vine(center + 6, y - 6, y - 1)
        put(center, y - 7, "C")
    if section["workshop"]:
        put(x0 + 6, y - 1, "O")
    else:
        put(x0 + 6, y - 1, "P" if section["beat"] in {"discovery", "breather", "climax"} else "C")
    if section["beat"] not in {"arrival", "breather"}:
        put(x1 - 6, y - 1, "E")
    return {"pits": pits}
