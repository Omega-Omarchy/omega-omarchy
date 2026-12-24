"""Small, allocation-light field attack drawings; no simulation decisions."""
from functools import lru_cache
import math
import pygame

from .enemy_behavior import LASERS, MUZZLES, origins
from .field_effects import stamp


@lru_cache(maxsize=32)
def _thruster_plume(scale, beat, heading):
    plume = pygame.Surface((54 * scale, 24 * scale), pygame.SRCALPHA)
    tip = 4 + beat * 4
    # Twin jets roll into the same cyan-and-cream flame used by the
    # Glitch's thrusters. Rotate about the base so it follows its dive.
    for y in (9, 15):
        for color, points in (
            ((26, 110, 156, 110), ((tip, y), (18, y-3), (27, y-2), (27, y+2), (18, y+3))),
            ((81, 218, 234, 195), ((tip + 5, y), (22, y-2), (27, y-1), (27, y+1), (19, y+1))),
            ((244, 255, 208, 235), ((18, y), (24, y-1), (27, y), (24, y+1))),
        ):
            pygame.draw.polygon(plume, color, [(x * scale, py * scale) for x, py in points])
    return pygame.transform.rotate(plume, -heading * 22.5) if heading else plume


def mob_trail(surf, entity, center, scale, reduced):
    extra = entity.extra
    if (reduced or extra.get("variant") != "garden-glitch"
            or extra.get("attack_state") != "active" or extra.get("converted")):
        return
    dx, dy = extra["charge_dx"], extra["charge_dy"]
    heading = round(math.atan2(dy, dx) * 8 / math.pi) % 16
    plume = _thruster_plume(scale, (int(extra["attack_ticks"]) // 3) % 3, heading)
    nozzle = (round(center[0] - dx * 7 * scale), round(center[1] - dy * 7 * scale))
    surf.blit(plume, plume.get_rect(center=nozzle))


def warning(surf, entity, tick, camera, scale, reduced=False):
    extra = entity.extra
    if extra.get("converted"):
        return
    variant = extra.get("variant")
    cx, cy = camera
    def point(x, y):
        return round((x - cx) * scale), round((y - cy) * scale)
    if variant == "lint-launcher" and extra.get("attack_state") == "active":
        age = 10 - int(extra["attack_ticks"])
        if 0 <= age < 7 and not reduced:
            x, y = origins(entity, tick)[0]
            direction = int(extra.get("attack_facing") or 1)
            flare = _cannon_flash(scale, age // 2, direction)
            surf.blit(flare, flare.get_rect(center=point(x + 4 * direction, y)))
    if extra.get("attack_state") != "windup":
        return
    if variant in LASERS:
        color = (178, 126, 206) if variant == "goliath-fragment" else (111, 189, 192)
        for x, y, ex, ey in extra.get("attack_rays", ()):
            # Dashed, narrow and muted throughout preparation; the active beam
            # has an unmistakable solid core. No full-screen glow allocation.
            for i in range(0, 24, 2):
                a, b = i / 24, (i + 1) / 24
                pygame.draw.line(surf, color, point(x + (ex-x)*a, y + (ey-y)*a),
                                 point(x + (ex-x)*b, y + (ey-y)*b), max(1, scale))
    if variant in MUZZLES:
        elapsed = extra.get("attack_duration", 1) - extra.get("attack_ticks", 0)
        radius = (2 + min(3, elapsed // 10)) * scale
        for x, y in origins(entity, tick):
            pygame.draw.circle(surf, (236, 195, 100), point(x, y), radius, max(1, scale))
    elif variant in {"cache-gremlin", "packet-wasp", "garden-glitch"}:
        x = entity.x * 16 + 8 + float(extra.get("offset_x", 0))
        y = entity.y * 16 - (15 if variant == "garden-glitch" else 10)
        # Three separated alert rays stay legible in either facing and avoid
        # mistaking the old chevron for a movement prompt. No flashing needed.
        rays = (((-4, -1), (-7, -5)), ((0, -3), (0, -8)), ((4, -1), (7, -5)))
        if y - 8 < cy + 30:
            # High fliers can otherwise hide the entire warning behind the
            # HUD. Put the same three-ray fan beside the body in that case.
            side = -int(extra.get("attack_facing") or 1)
            if not cx + 3 < x + side * 25 < cx + 317:
                side = -side
            x += side * 16
            y = max(cy + 37, entity.y * 16 + 4)
            rays = (((side*2, -4), (side*6, -7)), ((side*4, 0), (side*9, 0)),
                    ((side*2, 4), (side*6, 7)))
        for a, b in rays:
            pygame.draw.line(surf, (238, 191, 82), point(x+a[0], y+a[1]),
                             point(x+b[0], y+b[1]), max(1, scale))


@lru_cache(maxsize=24)
def _cannon_flash(scale, frame, direction):
    image = pygame.Surface((24 * scale, 16 * scale), pygame.SRCALPHA)
    # The flame cools into smoke over the recovery cel.
    hot = 200 - frame * 56
    for color, points in (
        ((109, 84, 69, 135), ((5, 6), (13 + frame * 2, 3), (21, 6), (20, 11), (12, 13), (5, 10))),
        ((244, 130, 59, hot), ((4, 8), (10, 4), (15, 6), (20, 7), (15, 10), (10, 12))),
        ((255, 232, 152, hot), ((4, 8), (10, 6), (16, 8), (10, 10))),
    ):
        pygame.draw.polygon(image, color, [(x * scale, y * scale) for x, y in points])
    return image if direction > 0 else pygame.transform.flip(image, True, False)


@lru_cache(maxsize=6)
def _cannonball(scale, radius):
    size = 2 * radius * scale + 2
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    center = size // 2
    r = radius * scale
    for dx, dy, fraction, color in (
        (0, 0, 1, (17, 19, 27)),
        (-.08, -.07, .86, (55, 62, 70)),
        (-.24, -.24, .59, (90, 107, 115)),
        (-.38, -.38, .33, (155, 175, 174)),
        (-.48, -.46, .13, (246, 237, 190)),
    ):
        pygame.draw.circle(image, color, (center + round(dx * r), center + round(dy * r)),
                           max(1, round(r * fraction)))
    return image


def attack(surf, shot, camera, scale, reduced=False, volley=None):
    """Return whether the typed projectile was drawn (else use legacy art)."""
    kind = shot.get("kind")
    if kind not in {"beam", "wave", "ball", "stamp", "spark"}:
        return False
    if kind == "stamp":
        stamp(surf, shot, camera, scale, reduced, volley)
        return True
    sx, sy = round((shot["x"] - camera[0]) * scale), round((shot["y"] - camera[1]) * scale)
    if kind == "spark":
        r = max(2, round(shot.get("radius", 3.5) * scale))
        pygame.draw.polygon(surf, (28, 92, 118), ((sx - r - scale, sy), (sx, sy - r - 2 * scale), (sx + r + scale, sy), (sx, sy + r + scale)))
        pygame.draw.polygon(surf, (255, 198, 76), ((sx - r, sy), (sx, sy - r), (sx + r, sy), (sx, sy + r)))
        pygame.draw.circle(surf, (232, 255, 252), (sx, sy), max(1, r // 2))
        if not reduced:
            pygame.draw.line(surf, (125, 249, 255), (sx, sy - r), (sx, sy - r - 5 * scale), max(1, scale))
        return True
    if kind == "beam":
        end = (round((shot["end_x"] - camera[0]) * scale), round((shot["end_y"] - camera[1]) * scale))
        colors = ((70, 31, 104), (190, 99, 253), (243, 227, 255)) if shot["style"] == "core-laser" else ((21, 73, 89), (75, 227, 245), (226, 255, 251))
        for width, color in zip((6, 3, 1), colors):
            pygame.draw.line(surf, color, (sx, sy), end, max(1, width*scale))
        for x, y, radius in ((sx, sy, 4), (*end, 3)):
            # The emitter and the end point read as hot facets instead of a
            # floating dot. The dashed warning still looks distinct.
            for color, r in ((colors[0], radius), (colors[2], radius - 2)):
                r *= scale
                pygame.draw.polygon(surf, color, ((x-r, y), (x, y-r), (x+r, y), (x, y+r)))
    elif kind == "wave":
        speed = max(.01, math.hypot(shot["vx"], shot["vy"]))
        ux, uy = shot["vx"] / speed, shot["vy"] / speed
        radius = shot["radius"] * scale
        style = shot.get("style")
        if style == "megaphone-wave":
            colors = ((160, 109, 49), (240, 203, 113), (255, 244, 204))
        elif style == "heckle-wave":
            colors = ((148, 42, 46), (246, 114, 96), (255, 224, 184))
        elif style == "link-pulse":
            colors = ((24, 112, 88), (94, 232, 186), (222, 255, 244))
        else:
            colors = ((27, 98, 124), (74, 207, 227), (202, 250, 246))
        for row, color in enumerate(colors):
            points = []
            for i in range(9):
                t = i / 4 - 1
                side = t * radius * (1 - row * .10)
                forward = 3 * scale * (1 - t * t) - row * 3 * scale
                points.append((round(sx + ux*forward - uy*side), round(sy + uy*forward + ux*side)))
            pygame.draw.lines(surf, colors[0], False, points, 2 * scale)
            pygame.draw.lines(surf, color if row else colors[1], False, points, scale)
            if not row:
                pygame.draw.lines(surf, colors[2], False, points[2:7], max(1, scale // 2))
    elif shot.get("style") == "firewall-bolt":
        r = max(2, round(shot.get("radius", 3.5) * scale))
        pygame.draw.circle(surf, (124, 42, 22), (sx, sy), r + 2 * scale)
        pygame.draw.circle(surf, (250, 152, 54), (sx, sy), r)
        pygame.draw.circle(surf, (255, 244, 194), (sx, sy), max(1, r // 2))
    else:
        image = _cannonball(scale, round(shot["radius"]))
        surf.blit(image, image.get_rect(center=(sx, sy)))
    return True
