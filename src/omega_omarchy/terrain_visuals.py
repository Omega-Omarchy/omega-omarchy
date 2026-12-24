"""World-aligned terrain patterns; presentation only, with no physics state."""

from functools import lru_cache

TOP, RIGHT, BOTTOM, LEFT = 1, 2, 4, 8
# Keep one material repeat nearly as wide as the 320px logical viewport.
# The ground grid also retains the 16:9 master aspect ratio.
GROUND_COLUMNS, GROUND_ROWS, DECK_COLUMNS = 16, 9, 12
TIMBER_PALETTES = frozenset({"wilderness", "garden", "cow"})
TRAVERSAL_MATERIALS = ("timber", "alloy")


def traversal_material(palette: str) -> str:
    return "timber" if palette in TIMBER_PALETTES else "alloy"


def ground_edges(rows: list[str], x: int, y: int) -> int:
    return _row_edges(rows[y - 1] if y else "", rows[y],
                      rows[y + 1] if y + 1 < len(rows) else "", x)


@lru_cache(maxsize=4096)
def _row_edges(above: str, current: str, below: str, x: int) -> int:
    # Immutable row values make edits invalidate neighboring exposure masks
    # naturally, while ordinary frames reuse the same four adjacency checks.
    mask = 0
    if x >= len(above) or above[x] != "#":
        mask |= TOP
    if x + 1 >= len(current) or current[x + 1] != "#":
        mask |= RIGHT
    if x >= len(below) or below[x] != "#":
        mask |= BOTTOM
    if x == 0 or current[x - 1] != "#":
        mask |= LEFT
    return mask


def atlas_cell(kind: str, x: int, y: int) -> tuple[int, int]:
    return (x % GROUND_COLUMNS, y % GROUND_ROWS) if kind == "#" else (x % DECK_COLUMNS, 0)
