"""Bounded field effects for charges, impacts and route hazards."""

from functools import lru_cache
import math

import pygame

from .enemy_behavior import STAMP_IMPACT_TICKS, STAMP_WARNING_TICKS
from .traversal_challenges import (
    CROSSWIND_ACTIVE, CROSSWIND_PERIOD, CROSSWIND_WARNING,
    CRUMBLE_HOLD, PHASE_GHOST, PHASE_PERIOD, PHASE_SOLID, PHASE_WARNING,
    PULSE_PERIOD, PULSE_WARNING, SPARK_PERIOD, SPARK_WARNING,
    crosswind_state, phase_state, pulse_bounds, pulse_state, spark_state,
)


_PROJECTILE_ART = {
    # Shadow, body, highlight, silhouette facing right about (12, 8).
    "version-volley": ((18, 55, 41), (75, 162, 96), (219, 253, 148),
                       ((8, 5), (13, 5), (17, 8), (13, 11), (8, 11), (10, 8))),
    "banner-wave": ((81, 23, 31), (208, 66, 58), (255, 218, 133),
                    ((5, 4), (14, 4), (18, 6), (16, 11), (8, 11), (10, 7))),
    "lock-pulse": ((18, 45, 81), (82, 167, 226), (214, 247, 255),
                   ((8, 8), (11, 4), (15, 4), (17, 8), (15, 12), (11, 12))),
    "gravity-shard": ((59, 30, 92), (157, 94, 218), (249, 217, 255),
                      ((7, 8), (11, 3), (17, 6), (16, 10), (13, 13))),
    "argument-storm": ((87, 16, 27), (221, 55, 71), (255, 202, 171),
                       ((5, 8), (11, 4), (19, 8), (11, 12))),
    "malware-fish": ((44, 29, 75), (167, 101, 208), (248, 222, 251),
                     ((5, 4), (9, 7), (13, 5), (17, 6), (19, 8), (16, 11), (12, 11), (9, 9), (5, 12))),
    "rubber-stamp": ((69, 22, 27), (192, 60, 49), (255, 210, 133), ()),
    "generic": ((26, 57, 81), (85, 169, 198), (216, 253, 250),
                ((8, 6), (13, 5), (17, 8), (13, 11), (8, 10))),
}


def _poly(surf, scale, color, points):
    pygame.draw.polygon(surf, color, [(round(x * scale), round(y * scale)) for x, y in points])


def _rect(surf, scale, color, box):
    pygame.draw.rect(surf, color, tuple(round(value * scale) for value in box))


@lru_cache(maxsize=128)
def _pellet(scale, style, direction):
    shadow, body, light, outline = _PROJECTILE_ART[style]
    image = pygame.Surface((24 * scale, 16 * scale), pygame.SRCALPHA)
    _poly(image, scale, (*body, 88), ((0, 8), (11, 4), (16, 8), (11, 12)))
    _poly(image, scale, shadow, outline)
    _poly(image, scale, body, ((8, 8), (12, 5), (16, 6), (17, 8), (13, 11)))
    _poly(image, scale, light, ((10, 8), (13, 6), (15, 7), (14, 9)))
    if style == "malware-fish":
        _rect(image, scale, light, (16, 7, 1, 1))
    elif style == "banner-wave":
        _poly(image, scale, light, ((9, 5), (14, 5), (17, 7), (13, 7)))
    elif style == "version-volley":
        _rect(image, scale, light, (11, 9, 4, .65))
    return pygame.transform.rotate(image, -direction * 22.5) if direction else image


def boss_projectile(surf, shot, camera, scale):
    x, y = (round((shot[axis] - camera[i]) * scale) for i, axis in enumerate(("x", "y")))
    if not (-20 * scale <= x < surf.get_width() + 20 * scale
            and -20 * scale <= y < surf.get_height() + 20 * scale):
        return
    style = shot.get("style")
    if style not in _PROJECTILE_ART or style == "rubber-stamp":
        style = "generic"
    direction = round(math.atan2(shot["vy"], shot["vx"]) * 8 / math.pi) % 16
    image = _pellet(scale, style, direction)
    surf.blit(image, image.get_rect(center=(x, y)))


@lru_cache(maxsize=48)
def _ribbon(scale, style, recoil, step, flip):
    _, body, light, _ = _PROJECTILE_ART[style]
    image = pygame.Surface((26 * scale, 39 * scale), pygame.SRCALPHA)
    opacity = 224 - step * 27 if recoil else 125 + step * 27
    # A broad, tapered brush stroke with a hot edge and a shorter echo.
    _poly(image, scale, (*body, opacity // 3),
          ((3, 1), (12, 5), (20, 12), (24, 23), (20, 32), (10, 38), (16, 28), (16, 17), (11, 9)))
    _poly(image, scale, (*body, opacity),
          ((4, 4), (13, 8), (19, 16), (21, 23), (18, 31), (12, 35), (16, 28), (17, 21), (14, 14)))
    _poly(image, scale, (*light, opacity),
          ((6, 6), (14, 11), (19, 20), (19, 25), (15, 31), (17, 23), (15, 16)))
    _poly(image, scale, (*light, opacity // 2),
          ((2, 12), (9, 16), (12, 22), (11, 28), (9, 22), (6, 17)))
    if flip:
        image = pygame.transform.flip(image, True, False)
    return image


def boss_energy(surf, center, width, scale, windup, release, style, facing, reduced):
    """Frame the silhouette with its attack colors, then push the trails outward."""
    cx, cy = center
    style = style if style in _PROJECTILE_ART else "generic"
    recoil = not windup
    step = 1 if reduced else (min(3, (16 - release) // 4) if recoil else min(3, (24 - windup) // 6))
    spread = 0 if reduced else (step * 3 if recoil else 5 - step * 2)
    span = width // 2 + (6 + spread) * scale
    for direction in (-1, 1):
        image = _ribbon(scale, style, recoil, step, direction < 0)
        height = cy + direction * facing * 7 * scale
        surf.blit(image, image.get_rect(center=(cx + direction * span, height)))


@lru_cache(maxsize=27)
def _bomb_bloom(scale, frame, reduced):
    image = pygame.Surface((64 * scale, 64 * scale), pygame.SRCALPHA)
    opacity = 215 - frame * 20 if not reduced else 138
    radius = 25 if reduced else min(28, 6 + frame * 3.3)
    core = (32 * scale, 32 * scale)
    pygame.draw.circle(image, (22, 124, 120, opacity // 3), core, round(radius * scale))
    for offset, color, weight in ((0, (47, 170, 151), 2), (1.6, (168, 245, 206), 1)):
        extent = round((radius - offset) * scale)
        pygame.draw.circle(image, (*color, opacity), core, extent, weight * scale)
    if not reduced:
        for index in range(8):
            angle = index * math.tau / 8 + .15
            distance = radius * (.72 if index % 2 else 1.05)
            x, y = 32 + math.cos(angle) * distance, 32 + math.sin(angle) * distance
            _poly(image, scale, (255, 219, 151, opacity),
                  ((x-2, y), (x, y-1.4), (x+2, y), (x, y+1.4)))
    return image


def bomb_burst(surf, sx, sy, age, scale, reduced):
    if 0 <= age < 18:
        image = _bomb_bloom(scale, 0 if reduced else age // 2, reduced)
        surf.blit(image, image.get_rect(center=(sx, sy)))


@lru_cache(maxsize=9)
def _stamp_sprite(scale, fall):
    # Supersample the beveled edges at the two higher fidelities. At 16-bit
    # the same painted forms snap directly to the logical pixel grid.
    unit = scale if scale == 1 else 2 * scale
    image = pygame.Surface((28 * unit, 43 * unit), pygame.SRCALPHA)
    def polygon(color, points):
        _poly(image, unit, color, points)

    def rect(color, box):
        _rect(image, unit, color, box)

    if fall:
        for x, width, height in ((5, 2.2, 6), (14, 5, 9), (22, 2.7, 7)):
            top = 19 - height * fall
            polygon((230, 128, 75, 60), ((x, top), (x + width, 28), (x, 31), (x - width, 28)))
            polygon((255, 205, 130, 128), ((x, top + 4), (x + .8, 27), (x - .8, 25)))

    # Lacquered wood, turned grip and a brass ferrule.
    polygon((43, 22, 20), ((6, 19), (5, 16), (7, 13), (11, 12), (18, 12), (22, 14),
                           (23, 17), (21, 20), (17, 22), (16, 28), (19, 31), (9, 31), (12, 28), (11, 22)))
    polygon((114, 51, 30), ((6, 16), (9, 13), (17, 13), (21, 15), (21, 18),
                            (17, 20), (15, 24), (15, 28), (12, 29), (12, 22), (8, 20)))
    polygon((204, 117, 62), ((7, 16), (11, 13.5), (17, 14), (20, 16), (16, 15.5), (10, 16), (8, 18)))
    polygon((241, 167, 94), ((9, 15), (12, 14), (16, 14.5), (11, 15.5)))
    polygon((75, 31, 22), ((9, 18), (14, 18), (19, 17), (17, 20), (12, 21)))
    polygon((176, 93, 48), ((11, 20), (13, 21), (13.5, 26), (12.5, 28)))
    polygon((88, 52, 31), ((11, 27), (17, 27), (20, 31), (8, 31)))
    polygon((224, 177, 101), ((11, 27), (16, 27), (17, 28.5), (10, 29)))
    rect((255, 221, 148), (11, 28, 5, .8))

    # Red finished plate with cast end caps and a dark, inked rubber face.
    polygon((50, 20, 24), ((2, 33), (7, 30), (23, 30), (26, 33), (25, 40),
                           (22, 42), (5, 42), (2, 40)))
    polygon((186, 54, 40), ((3, 33), (7, 31), (23, 31), (25, 33), (23, 35), (5, 35)))
    polygon((244, 108, 74), ((3, 33), (8, 31), (22, 31), (24, 32), (7, 32.5)))
    polygon((130, 29, 33), ((3, 34), (25, 34), (25, 38), (23, 39), (4, 39), (3, 38)))
    polygon((198, 55, 45), ((4, 35), (22, 35), (22, 37), (4, 38)))
    polygon((39, 23, 29), ((4, 39), (24, 39), (22, 42), (6, 42)))
    rect((210, 45, 54), (6, 41, 16, 1))
    for x in (5, 22):
        rect((255, 194, 113), (x, 35, 1.2, 1.2))
    for x, width in ((8, 1), (10, 2), (13, 1.4), (15, 2), (18, 2)):
        rect((255, 179, 151), (x, 36, width, .75))
    return image if unit == scale else pygame.transform.smoothscale(image, (28 * scale, 43 * scale))


@lru_cache(maxsize=24)
def _stamp_target(scale, lit, falling):
    plate = pygame.Surface((32 * scale, 13 * scale), pygame.SRCALPHA)
    warning = (255, 107, 78) if falling else (255, 196, 101)
    _poly(plate, scale, (69, 23, 21, 180), ((6, 4), (26, 4), (31, 11), (1, 11)))
    _poly(plate, scale, (204, 94, 54, 112), ((6, 5), (26, 5), (29, 10), (3, 10)))
    for x in (5, 10, 15, 20, 25):
        _poly(plate, scale, (255, 158, 84, 95), ((x, 9), (x+2, 6), (x+3, 6), (x+1, 9)))
    # Registration corners frame the dangerous twenty pixels, even after release.
    for edge in (6, 26):
        direction = 1 if edge == 6 else -1
        corners = ((edge + 5 * direction, 1), (edge, 1), (edge, 10), (edge + 5 * direction, 10))
        pygame.draw.lines(plate, (44, 14, 18, 255), False,
                          [(x * scale, y * scale) for x, y in corners], 2 * scale)
        pygame.draw.lines(plate, (*warning, 255), False, [(x * scale, y * scale) for x, y in corners], scale)
    for i in range(3):
        _rect(plate, scale, warning if i < lit else (73, 31, 24), (11 + 4 * i, 2, 2, 2))
    return plate


def stamp_hand_pose(volley, tick):
    if volley is not None:
        for _, delay in volley.launches:
            beat = tick - volley.tick - delay
            if 0 <= beat < 5:
                return "release"
            if -3 <= beat < 0:
                return "raise"
    return ""


def empty_stamp_hand(image):
    """Compose the release cel over the accepted raised-hand art at its fitted size."""
    image = image.copy()
    scale = image.get_height() / 128
    # Remove the angled plate and dark handle from the raised pose, then
    # restore the cuff and fingers where those parts covered the forearm.
    _poly(image, scale, (0, 0, 0, 0),
          ((12, 12), (18, 10), (28, 16), (32, 13), (41, 9), (42, 22),
           (43, 27), (38, 33), (34, 36), (22, 28), (12, 22)))
    _poly(image, scale, (102, 74, 27),
          ((24, 24), (29, 21), (37, 22), (40, 27), (36, 36), (31, 40), (26, 33)))
    _poly(image, scale, (157, 118, 49), ((24, 25), (27, 24), (31, 28), (30, 34), (33, 39), (28, 35)))
    _poly(image, scale, (74, 49, 29), ((33, 27), (37, 25), (39, 27), (35, 34), (32, 36)))
    _poly(image, scale, (142, 68, 37),
          ((25, 19), (25, 12), (29, 10), (31, 7), (34, 7), (36, 10), (38, 9), (42, 12),
           (41, 18), (37, 24), (32, 25), (28, 23)))
    _poly(image, scale, (242, 161, 99), ((26, 13), (30, 12), (32, 8), (34, 9), (33, 14),
                                        (37, 11), (39, 13), (37, 18), (33, 21), (28, 20)))
    _poly(image, scale, (255, 213, 155), ((28, 14), (31, 12), (33, 9), (33, 13), (31, 17), (28, 17)))
    return image


@lru_cache(maxsize=30)
def _toss_stamp(scale, frame, facing):
    image = _stamp_sprite(scale, 0).subsurface((0, 11 * scale, 28 * scale, 32 * scale))
    growth = (.44, .62, .78, .92, 1.0)[frame]
    if frame < 4:
        size = (round(image.get_width() * growth), round(image.get_height() * growth))
        resize = pygame.transform.scale if scale == 1 else pygame.transform.smoothscale
        image = resize(image, size)
    return pygame.transform.rotate(image, facing * (120 - frame * 30))


def stamp(surf, shot, camera, scale, reduced, volley):
    warning = max(0, int(shot.get("warning", 0)))
    delay = next((delay for column, delay in volley.launches if column == shot["x"]), 0) if volley else 0
    total = STAMP_WARNING_TICKS + delay
    x = round((shot["x"] - camera[0]) * scale)
    y = round((shot["y"] - camera[1]) * scale)
    ground = round((shot["ground_y"] - camera[1]) * scale)
    # The floor stays marked during descent. Each Carbon Copy lane progresses
    # independently, and its countdown is useful in Reduced Motion too.
    lit = 3 - min(2, max(0, (warning * 3 - 1) // total))
    target = _stamp_target(scale, lit, not warning)
    surf.blit(target, target.get_rect(midbottom=(x, ground + 2 * scale)))
    if volley is not None and warning and not reduced:
        elapsed = total - warning - delay
        if elapsed < 0:
            return
        if elapsed < 15:
            travel = elapsed / 15
            start_x, start_y = ((world - offset) * scale for world, offset in zip(volley.origin, camera))
            peak = 18 * scale * 4 * travel * (1 - travel)
            center = (round(start_x + (x - start_x) * travel),
                      round(start_y + (y - 5 * scale - start_y) * travel - peak))
            image = _toss_stamp(scale, min(4, elapsed // 3), volley.facing)
            surf.blit(image, image.get_rect(center=center))
            return
    fall = 0 if warning or reduced else min(2, int(shot.get("vy", 0) // 2))
    image = _stamp_sprite(scale, fall)
    contact = y + round(shot["radius"] * scale)
    surf.blit(image, image.get_rect(midbottom=(x, contact)))


@lru_cache(maxsize=36)
def _ink_impact(scale, frame, reduced):
    image = pygame.Surface((54 * scale, 24 * scale), pygame.SRCALPHA)
    alpha = 238 - frame * 18 if not reduced else 160
    _poly(image, scale, (82, 18, 27, alpha), ((10, 20), (44, 20), (49, 23), (5, 23)))
    _poly(image, scale, (213, 56, 60, alpha), ((15, 20), (39, 20), (42, 22), (12, 22)))
    _rect(image, scale, (255, 135, 97, alpha), (20, 20, 14, 1))
    if not reduced:
        for i in range(6):
            speed = 1.0 + (i % 3) * .6
            dx = (1 if i % 2 else -1) * (8 + speed * frame * 1.3)
            y = 19 - (.6 + (i % 4) * .4) * frame * (6 - frame * .48)
            _poly(image, scale, (255, 174 - i * 10, 81, alpha),
                  ((27+dx-1.6, y), (27+dx, y-1), (27+dx+2, y), (27+dx, y+1.1)))
    return image


def stamp_impact(surf, sx, sy, age, scale, reduced):
    if 0 <= age < STAMP_IMPACT_TICKS:
        image = _ink_impact(scale, 0 if reduced else age // 3, reduced)
        surf.blit(image, image.get_rect(midbottom=(sx, sy + 2 * scale)))


def relay(surf, entity, camera, scale, reduced):
    x, y, width, height = pulse_bounds(entity.x, entity.y)
    sx, sy = round((x - camera[0]) * scale), round((y - camera[1]) * scale)
    base = sy + height * scale
    pygame.draw.rect(surf, (27, 38, 45), (sx - 3 * scale, base - 3 * scale, 14 * scale, 5 * scale))
    color = (98, 167, 162)
    clock = entity.extra["clock"]
    state = pulse_state(clock)
    if state == "warning":
        color = (239, 179, 76)
        steps = 1 + 4 * (clock - PULSE_PERIOD + PULSE_WARNING) // PULSE_WARNING
        for index in range(steps):
            yy = base - (5 + index * 4) * scale
            pygame.draw.line(surf, color, (sx + 2 * scale, yy), (sx + 5 * scale, yy), scale)
    elif state == "active":
        color = (255, 205, 99)
        sway = 0 if reduced else (clock // 3) % 3 - 1
        points = [(sx + (4 + (sway if n % 2 else 0) + (-2 if n % 2 else 1)) * scale,
                   sy + n * height * scale // 4) for n in range(5)]
        pygame.draw.rect(surf, (174, 91, 42), (sx, sy, width * scale, height * scale), scale)
        pygame.draw.lines(surf, (247, 146, 56), False, points, 3 * scale)
        pygame.draw.lines(surf, (255, 241, 177), False, points, scale)
    pygame.draw.line(surf, color, (sx - 2 * scale, base - 3 * scale), (sx + 9 * scale, base - 3 * scale), scale)


def crumble_marks(surf, x, y, scale, strain, down):
    if down:
        color = (119, 154, 151) if down <= 25 else (113, 83, 63)
        for left in (0, 27):
            pygame.draw.rect(surf, color, (x + left * scale, y, 5 * scale, 2 * scale), scale)
        return
    # A visible seam and amber brackets identify the unstable deck before
    # the crack branches and its support indicators go dark.
    for left in (0, 28):
        pygame.draw.rect(surf, (213, 152, 69), (x + left * scale, y, 4 * scale, 2 * scale))
    offset = 2 if strain > CRUMBLE_HOLD // 2 else 0
    points = [(x + a * scale, y + b * scale) for a, b in ((16, 0), (14, 2), (17 + offset, 4), (15, 7))]
    pygame.draw.lines(surf, (44, 27, 30), False, points, scale)
    if offset:
        pygame.draw.line(surf, (241, 153, 65), points[2], (x + 21 * scale, y + 6 * scale), scale)


_KICK_ARC_PALETTES = {
    "reason": ((24, 86, 114), (82, 214, 242), (226, 255, 252)),
    "patch-strike": ((132, 54, 24), (242, 166, 60), (255, 245, 188)),
    "fork-pulse": ((26, 92, 52), (144, 218, 96), (236, 255, 198)),
}


@lru_cache(maxsize=96)
def _kick_arc_surface(scale, style, step, facing, parry):
    shadow, body, light = _KICK_ARC_PALETTES.get(style, _KICK_ARC_PALETTES["reason"])
    image = pygame.Surface((42 * scale, 28 * scale), pygame.SRCALPHA)
    opacity = max(70, 232 - step * 44)
    reach = 8 + step * 3
    if style == "patch-strike":
        # Heavy compact impact burst.
        _poly(image, scale, (*shadow, opacity // 2),
              ((8, 8), (18 + step * 2, 4), (28 + step * 2, 14), (18 + step * 2, 24), (8, 20), (14, 14)))
        _poly(image, scale, (*body, opacity),
              ((11, 9), (20 + step * 2, 6), (26 + step * 2, 14), (20 + step * 2, 22), (11, 19), (16, 14)))
        _poly(image, scale, (*light, opacity),
              ((15, 11), (22 + step * 2, 10), (25 + step * 2, 14), (22 + step * 2, 18), (15, 17)))
    elif style == "fork-pulse":
        # Twin diverging blades spanning wider reach.
        for dy in (-5, 5):
            _poly(image, scale, (*shadow, opacity // 2),
                  ((6, 14 + dy), (18 + reach // 2, 10 + dy), (28 + reach // 2, 13 + dy), (17 + reach // 2, 16 + dy)))
            _poly(image, scale, (*body, opacity),
                  ((9, 14 + dy), (20 + reach // 2, 11 + dy), (27 + reach // 2, 13 + dy), (19 + reach // 2, 15 + dy)))
            _poly(image, scale, (*light, opacity),
                  ((13, 14 + dy), (22 + reach // 2, 12 + dy), (26 + reach // 2, 13 + dy), (21 + reach // 2, 14 + dy)))
    else:
        # Sweeping Reason crescent wave.
        _poly(image, scale, (*shadow, opacity // 2),
              ((6, 5), (16 + reach // 2, 5), (26 + reach // 2, 14), (16 + reach // 2, 23), (6, 23), (15 + reach // 2, 14)))
        _poly(image, scale, (*body, opacity),
              ((9, 6), (17 + reach // 2, 7), (25 + reach // 2, 14), (17 + reach // 2, 21), (9, 22), (17 + reach // 2, 14)))
        _poly(image, scale, (*light, opacity),
              ((13, 8), (19 + reach // 2, 9), (24 + reach // 2, 14), (19 + reach // 2, 19), (13, 20), (19 + reach // 2, 14)))
    if parry:
        center = (20 * scale, 14 * scale)
        r = (8 + step * 2) * scale
        pygame.draw.circle(image, (125, 249, 255, opacity), center, r, max(1, 2 * scale))
        pygame.draw.circle(image, (240, 255, 255, opacity), center, max(1, r - 2 * scale), max(1, scale))
    if facing < 0:
        image = pygame.transform.flip(image, True, False)
    return image


def kick_arc(surf, arc, camera, scale, reduced):
    age = int(arc.get("age", 0))
    life = int(arc.get("life", 8))
    if not (0 <= age < life):
        return
    step = 1 if reduced else min(3, age // 2)
    style = str(arc.get("style") or "reason")
    facing = -1 if int(arc.get("facing", 1)) < 0 else 1
    parry = bool(arc.get("parry"))
    image = _kick_arc_surface(scale, style, step, facing, parry)
    sx = round((float(arc["x"]) - camera[0]) * scale)
    sy = round((float(arc["y"]) - camera[1]) * scale)
    surf.blit(image, image.get_rect(center=(sx, sy)))


def enemy_resolve_bar(surf, center_x, top_y, hp, max_hp, scale):
    """Draw a compact field resolve meter above damaged, unconverted enemies."""

    if max_hp <= 0 or hp <= 0 or hp >= max_hp:
        return
    width = 18 * scale
    height = 3 * scale
    left = round(center_x - width / 2)
    top = round(top_y - 5 * scale)
    pygame.draw.rect(surf, (10, 14, 22), (left - scale, top - scale, width + 2 * scale, height + 2 * scale))
    ratio = max(0.0, min(1.0, hp / max_hp))
    fill_w = max(scale, round(width * ratio))
    color = (158, 206, 106) if ratio <= 0.35 else ((232, 176, 64) if ratio <= 0.7 else (247, 118, 142))
    pygame.draw.rect(surf, color, (left, top, fill_w, height))


def boss_heated_aura(surf, center, width, height, tick, scale, reduced):
    """Draw crisp crimson/amber escalation sparks framing a boss under 50% HP."""

    cx, cy = center
    rx = width // 2 + 3 * scale
    ry = height // 2 + 2 * scale
    count = 4 if reduced else 6
    phase = 0.0 if reduced else tick * 0.14
    for i in range(count):
        angle = phase + i * math.tau / count
        px = round(cx + math.cos(angle) * rx)
        py = round(cy + math.sin(angle) * ry * 0.75)
        r = (2 if i % 2 == 0 else 1) * scale
        color = (255, 118, 92) if i % 2 == 0 else (255, 214, 112)
        pygame.draw.polygon(surf, color, ((px - r, py), (px, py - r), (px + r, py), (px, py + r)))


def phase_platform_draw(surf, entity, camera, scale, reduced):
    """Draw a clocked phasing platform with a 3-pip state telegraph."""
    width = int(entity.extra.get("width") or 3) * 16 * scale
    height = 6 * scale
    sx = round((entity.x * 16 - camera[0]) * scale)
    sy = round((entity.y * 16 - camera[1]) * scale)
    clock = int(entity.extra.get("clock") or 0) % PHASE_PERIOD
    state = phase_state(clock)
    if state == "ghost":
        # Dashed outline + refill countdown pip so landing timing is readable.
        dash = 5 * scale
        for ox in range(0, width - 2 * scale, dash * 2):
            pygame.draw.line(surf, (92, 134, 152), (sx + ox, sy), (sx + min(width, ox + dash), sy), max(1, scale))
            pygame.draw.line(surf, (66, 98, 114), (sx + ox, sy + height), (sx + min(width, ox + dash), sy + height), max(1, scale))
        ghost_age = clock - (PHASE_SOLID + PHASE_WARNING)
        lit = 1 + min(2, max(0, ghost_age * 3 // max(1, PHASE_GHOST)))
        for i in range(3):
            px = sx + width // 2 + (i - 1) * 6 * scale
            color = (125, 207, 255) if i < lit else (42, 54, 68)
            pygame.draw.rect(surf, color, (px - scale, sy + 2 * scale, 2 * scale, 2 * scale))
        return
    if state == "warning":
        blink = not reduced and (clock // 3) % 2 == 0
        fill = (168, 108, 38) if blink else (78, 52, 26)
        edge = (255, 212, 108)
        rem = PHASE_SOLID + PHASE_WARNING - clock
        lit = max(1, min(3, (rem * 3 + PHASE_WARNING - 1) // PHASE_WARNING))
    else:
        fill = (28, 72, 92)
        edge = (92, 224, 240)
        lit = 3
    pygame.draw.rect(surf, fill, (sx, sy, width, height))
    pygame.draw.rect(surf, edge, (sx, sy, width, height), max(1, scale))
    pygame.draw.line(surf, (226, 255, 252), (sx + scale, sy + scale), (sx + width - 2 * scale, sy + scale), max(1, scale))
    for i in range(3):
        px = sx + width // 2 + (i - 1) * 6 * scale
        color = edge if i < lit else (34, 42, 54)
        pygame.draw.rect(surf, color, (px - scale, sy + 2 * scale, 2 * scale, 2 * scale))


def conveyor_deck_draw(surf, entity, camera, tick, scale, reduced):
    """Draw a data-bus belt strip with animated directional chevrons."""
    width = int(entity.extra.get("width") or 4) * 16 * scale
    height = 5 * scale
    sx = round((entity.x * 16 - camera[0]) * scale)
    sy = round((entity.y * 16 - camera[1]) * scale)
    direction = -1 if int(entity.extra.get("dir") or 1) < 0 else 1
    pygame.draw.rect(surf, (22, 30, 42), (sx, sy, width, height))
    pygame.draw.rect(surf, (78, 166, 198), (sx, sy, width, height), max(1, scale))
    step = 10 * scale
    shift = 0 if reduced else ((tick * direction) % 10) * scale
    chevron_color = (242, 194, 86) if direction > 0 else (125, 232, 245)
    for ox in range(-step, width + step, step):
        cx = sx + ox + shift
        if cx < sx + 3 * scale or cx > sx + width - 3 * scale:
            continue
        tip = cx + direction * 2 * scale
        back = cx - direction * 2 * scale
        pygame.draw.lines(surf, chevron_color, False,
                          ((back, sy + scale), (tip, sy + height // 2), (back, sy + height - scale)), max(1, scale))


def spark_emitter_draw(surf, entity, camera, scale, reduced):
    """Draw a ceiling-mounted glitch-spark nozzle with charge warning."""
    sx = round((entity.x * 16 - camera[0]) * scale)
    sy = round(((entity.y + 1) * 16 - camera[1]) * scale)
    clock = int(entity.extra.get("clock") or 0) % SPARK_PERIOD
    state = spark_state(clock)
    # Strut anchors the nozzle cleanly to thin overpass decks as well as thick `#` ceilings.
    pygame.draw.rect(surf, (46, 56, 68), (sx + 6 * scale, sy - 9 * scale, 4 * scale, 8 * scale))
    pygame.draw.rect(surf, (38, 44, 56), (sx + 3 * scale, sy - 2 * scale, 10 * scale, 4 * scale))
    pygame.draw.rect(surf, (152, 118, 66), (sx + 5 * scale, sy + 1 * scale, 6 * scale, 3 * scale))
    if state == "warning":
        progress = (clock - (SPARK_PERIOD - SPARK_WARNING)) / max(1, SPARK_WARNING)
        r = max(1, round((1.5 + progress * 2.5) * scale))
        color = (255, 226, 118) if (reduced or (clock // 2) % 2 == 0) else (125, 249, 255)
        pygame.draw.circle(surf, color, (sx + 8 * scale, sy + 5 * scale), r)
        pygame.draw.line(surf, (238, 186, 82), (sx + 8 * scale, sy + 6 * scale), (sx + 8 * scale, sy + 14 * scale), max(1, scale))
    else:
        pygame.draw.rect(surf, (92, 178, 188), (sx + 7 * scale, sy + 2 * scale, 2 * scale, 2 * scale))


def crosswind_draw(surf, entity, camera, tick, scale, reduced):
    """Draw horizontal pulsed crosswind streaks."""
    sx = round((entity.x * 16 - camera[0]) * scale)
    sy = round((entity.y * 16 - camera[1]) * scale)
    w = round(float(entity.extra.get("width") or 10.0) * 16 * scale)
    h = round(float(entity.extra.get("height") or 4.0) * 16 * scale)
    period = int(entity.extra.get("period") or CROSSWIND_PERIOD)
    active = int(entity.extra.get("activeTicks") or CROSSWIND_ACTIVE)
    warning = int(entity.extra.get("warningTicks") or CROSSWIND_WARNING)
    clock = (tick + int(entity.extra.get("phase") or 0)) % max(1, period)
    state = crosswind_state(clock, period=period, active=active, warning=warning)
    if state == "idle":
        return
    direction = -1 if int(entity.extra.get("dir") or 1) < 0 else 1
    color = (242, 194, 96) if state == "warning" else (140, 236, 255)
    lanes = 3 if state == "warning" else 5
    for lane in range(lanes):
        ly = sy + round((lane + 0.5) * h / lanes)
        length = (10 if state == "warning" else 18) * scale
        speed = 0 if reduced else (3 if state == "warning" else 7)
        offset = ((tick * speed * direction + lane * 37) % max(1, w))
        x0 = sx + offset
        x1 = x0 + direction * length
        x0 = max(sx, min(sx + w, x0))
        x1 = max(sx, min(sx + w, x1))
        if abs(x1 - x0) >= 2 * scale:
            pygame.draw.line(surf, color, (x0, ly), (x1, ly), max(1, scale))
            tip = x1
            pygame.draw.line(surf, color, (tip, ly), (tip - direction * 3 * scale, ly - 2 * scale), max(1, scale))
            pygame.draw.line(surf, color, (tip, ly), (tip - direction * 3 * scale, ly + 2 * scale), max(1, scale))


@lru_cache(maxsize=3)
def vault_lock(scale):
    """A small brass escutcheon on the shutter, distinct from a ladder."""
    badge = pygame.Surface((16 * scale, 16 * scale), pygame.SRCALPHA)

    def plate(color, x, y, w, h, radius=1):
        pygame.draw.rect(badge, color, (x * scale, y * scale, w * scale, h * scale),
                         border_radius=radius * scale)

    dark = (31, 23, 32)
    plate(dark, 3, 1, 10, 11, 4)
    plate((255, 228, 151), 4, 2, 8, 9, 3)
    plate(dark, 6, 4, 4, 6, 2)
    plate(dark, 1, 6, 14, 10, 2)
    plate((167, 84, 35), 2, 7, 12, 8)
    plate((247, 178, 64), 2, 7, 12, 6)
    plate((255, 239, 178), 3, 7, 10, 1)
    plate(dark, 6, 9, 4, 3)
    plate(dark, 7, 10, 2, 4)
    return badge


@lru_cache(maxsize=12)
def _sentinel_guard(scale, facing, flash):
    """Trace the protected side of the sprite, leaving the shield art visible."""
    guard = pygame.Surface((8 * scale, 24 * scale), pygame.SRCALPHA)
    rim = [(6, 1), (2, 5), (1, 9), (1, 15), (2, 19), (6, 23)]
    points = [(x * scale, y * scale) for x, y in rim]
    pygame.draw.polygon(guard, (255, 182, 63, 144 if flash else 54), points)
    pygame.draw.lines(guard, (88, 41, 29), False, points, 2 * scale)
    pygame.draw.lines(guard, (255, 255, 227) if flash else (255, 180, 67), False, points, scale)
    for y in (5, 12, 19):
        pygame.draw.circle(guard, (255, 245, 173), (2 * scale, y * scale), scale)
    return guard if facing < 0 else pygame.transform.flip(guard, True, False)


def firewall_shield_bar(surf, entity, center, scale, reduced):
    facing = -1 if int(entity.extra.get("dir") or -1) < 0 else 1
    flash = not reduced and int(entity.extra.get("shield_flash") or 0) > 0
    guard = _sentinel_guard(scale, facing, flash)
    surf.blit(guard, guard.get_rect(center=(center[0] + facing * 9 * scale, center[1])))


def linker_tether_beam(surf, start, end, tick, scale, reduced):
    """Draw a glowing support tether linking a Linker Drone to a shielded ally."""
    pygame.draw.line(surf, (24, 108, 102), start, end, max(2, 3 * scale))
    pygame.draw.line(surf, (108, 242, 214), start, end, max(1, scale))
    if not reduced:
        t = (tick % 24) / 24.0
        px = round(start[0] + (end[0] - start[0]) * t)
        py = round(start[1] + (end[1] - start[1]) * t)
        pygame.draw.circle(surf, (232, 255, 248), (px, py), max(1, 2 * scale))
    pygame.draw.circle(surf, (108, 242, 214), end, 9 * scale, max(1, scale))


@lru_cache(maxsize=96)
def job_marker(kind, scale, frame, claimed):
    """A 16-pixel field icon with a small animated status light."""
    art = pygame.Surface((20, 20), pygame.SRCALPHA)
    ink, steel, white = (10, 13, 28), (78, 93, 128), (240, 251, 252)
    cyan, amber, green = (99, 226, 255), (255, 184, 62), (158, 231, 96)
    light = green if claimed else (amber if kind == "package" else cyan)

    def rect(color, x, y, w, h):
        pygame.draw.rect(art, color, (x, y, w, h))

    def poly(color, *points):
        pygame.draw.polygon(art, color, points)

    pygame.draw.ellipse(art, (5, 7, 16, 160), (2, 15, 16, 4))
    if claimed:
        rect(ink, 3, 14, 14, 4)
        rect(green, 4, 15, 12, 1)
        poly(green, (5, 8), (8, 11), (14, 5), (16, 7), (8, 14), (3, 10))
    elif kind == "package":
        poly(ink, (1, 6), (10, 2), (18, 6), (18, 14), (10, 18), (1, 14))
        poly((192, 93, 35), (2, 7), (9, 10), (9, 16), (2, 13))
        poly((130, 60, 36), (10, 10), (17, 7), (17, 13), (10, 16))
        poly(amber, (2, 6), (10, 3), (17, 6), (10, 9))
        poly((255, 238, 164), (5, 5), (8, 4), (15, 7), (12, 8))
        rect(amber, 12, 8, 3, 4)
        rect(white, 3, 10, 4, 2)
    elif kind == "switch":
        rect(ink, 2, 5, 16, 13)
        rect(steel, 3, 6, 14, 10)
        rect(ink, 4, 7, 12, 7)
        rect(cyan, 5, 8, 5, 5)
        rect(white, 5, 8, 5, 1)
        rect((39, 128, 208), 5, 12, 5, 2)
        for x in (5, 8, 11, 14):
            rect(light, x, 15, 1, 2)
    elif kind == "clock":
        rect(ink, 7, 1, 6, 4)
        rect(white, 8, 2, 4, 2)
        for r, color in ((8, ink), (7, cyan), (6, ink)):
            pygame.draw.circle(art, color, (10, 10), r)
        rect(white, 9, 5, 2, 6)
        pygame.draw.line(art, amber, (10, 10), ((14, 10), (10, 14), (6, 10), (10, 6))[frame], 2)
    else:
        rect(ink, 3, 2, 4, 16)
        rect(white, 4, 3, 2, 14)
        rect(ink, 6, 3, 12, 10)
        for y in range(3):
            for x in range(5):
                if (x + y) % 2 == 0:
                    rect(cyan if y == 2 else white, 7 + 2*x, 4 + 3*y, 2, 3)
    if not claimed:
        rect(light, 3 + frame * 3, 18, 5, 1)
    return pygame.transform.scale(art, (20 * scale, 20 * scale))
