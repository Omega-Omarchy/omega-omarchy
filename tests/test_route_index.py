"""Exact collision equivalence for the traversal checker's packed jump sweeps."""
import random

from omega_omarchy.reachability import BLOCKING, _clear_arc, _indexed_clear_arc


def test_packed_sweeps_match_cellwise_sweeps_at_boundaries_and_crossings():
    rng = random.Random(802629)
    for _ in range(30):
        width, height = rng.randint(12, 50), rng.randint(12, 40)
        rows = ["".join(rng.choices(".#=+KB", weights=[80, 5, 4, 6, 4, 1], k=width))
                for _ in range(height)]
        masks = [[sum(1 << x for x, cell in enumerate(row) if cell in glyphs) for row in rows]
                 for glyphs in (BLOCKING, "K", "+")]
        for _ in range(100):
            x, y = rng.randrange(width), rng.randrange(height)
            nx, ny = x + rng.randint(-8, 8), y + rng.randint(-6, 6)
            if nx == x and ny >= y:
                continue
            assert _clear_arc(rows, x, y, nx, ny) == _indexed_clear_arc(*masks, width, x, y, nx, ny)
