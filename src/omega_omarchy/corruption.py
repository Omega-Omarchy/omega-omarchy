"""Deterministic advancing corruption; terrain and player inputs stay intact."""

from dataclasses import dataclass, replace

from .physics import EPS, MAX_RUN, SOLID, TILE, Body, overlapping_tiles

GRACE_TICKS = 20 * 60
WARNING_TICKS = 5 * 60
PICKUP_FADE_TICKS = 5 * 60
PICKUP_KINDS = frozenset({"penguin", "item", "logo"})
FRONT_SPEED = MAX_RUN / 4
NUDGE_EDGE_WIDTH = 1.0


@dataclass
class CorruptionFront:
    x: float
    limit: float
    elapsed: int = 0

    def advance(self, speed_scale: float = 1.0) -> bool:
        """Return true on the warning tick. Only active traversal calls this."""
        self.elapsed += 1
        if self.elapsed > GRACE_TICKS:
            self.x = min(self.limit, self.x + FRONT_SPEED * speed_scale)
        return self.elapsed == GRACE_TICKS - WARNING_TICKS


def safe_nudge(tiles: list[str], body: Body, front_x: float) -> Body:
    """Catch an idle player at the leading edge, never carry the interior.

    Check the swept box and the entire new footprint, including a short look
    ahead. Dynamic platforms deliberately don't qualify as continuous ground.
    """
    overlap = front_x - body.x
    if (not 0 < overlap <= NUDGE_EDGE_WIDTH or body.vx < -EPS
            or not body.on_ground or body.on_ladder
            or body.sliding or body.crouching or body.rushing or body.ladder_sliding):
        return body
    dx = min(NUDGE_EDGE_WIDTH, overlap + 0.01)
    nx = body.x + dx
    if nx < 0 or nx + body.width + 1 > len(tiles[0]) * TILE:
        return body
    if overlapping_tiles(tiles, body.x, body.y, body.width + dx, body.height,
                         glyphs=SOLID | {"M", "^"}):
        return body
    # A one-pixel margin stops before losing support rather than relying on
    # coyote time. Every tile under the feet must be safe, not just the center.
    supports = overlapping_tiles(tiles, nx, body.y + body.height + EPS,
                                 body.width + 1, 0.5)
    if not supports or any(glyph not in SOLID for _, _, glyph in supports):
        return body
    return replace(body, x=nx)


def pickup_visible(age: int, *, reduced_motion: bool = False) -> bool:
    """An accelerating blink, capped at three full flashes per second."""
    if age <= 0 or reduced_motion:
        return True
    third = PICKUP_FADE_TICKS // 3
    half_period = 30 if age < third else 20 if age < third * 2 else 10
    return (age // half_period) % 2 == 0
