"""Small, allocation-light field attack drawings; no simulation decisions."""
from functools import lru_cache
import math
import pygame

from .enemy_behavior import LASERS, MUZZLES, origins


def warning(surf, entity, tick, camera, scale):
    extra = entity.extra
    if extra.get("converted") or extra.get("attack_state") != "windup":
        return
    variant = extra.get("variant")
    cx, cy = camera
    def point(x, y):
        return round((x - cx) * scale), round((y - cy) * scale)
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


@lru_cache(maxsize=6)
def _stamp(scale):
    image = pygame.Surface((22*scale, 22*scale), pygame.SRCALPHA)
    def rect(color, box):
        pygame.draw.rect(image, color, tuple(round(v*scale) for v in box))
    # Turned wooden handle, brass shoulder, dark rubber and a red ink face.
    pygame.draw.ellipse(image, (67, 35, 24), (6*scale, 0, 10*scale, 9*scale))
    pygame.draw.ellipse(image, (194, 133, 66), (7*scale, scale, 7*scale, 6*scale))
    rect((115, 68, 36), (9, 6, 4, 8))
    rect((231, 185, 96), (7, 12, 8, 3))
    rect((60, 48, 43), (1, 14, 20, 5))
    rect((192, 148, 77), (2, 14, 18, 2))
    rect((32, 26, 31), (2, 19, 18, 2))
    rect((209, 62, 71), (3, 21, 16, 1))
    return image


def attack(surf, shot, camera, scale):
    """Return whether the typed projectile was drawn (else use legacy art)."""
    kind = shot.get("kind")
    if kind not in {"beam", "wave", "ball", "stamp"}:
        return False
    sx, sy = round((shot["x"] - camera[0]) * scale), round((shot["y"] - camera[1]) * scale)
    if kind == "beam":
        end = (round((shot["end_x"] - camera[0]) * scale), round((shot["end_y"] - camera[1]) * scale))
        colors = ((70, 31, 104), (190, 99, 253), (243, 227, 255)) if shot["style"] == "core-laser" else ((21, 73, 89), (75, 227, 245), (226, 255, 251))
        for width, color in zip((5, 3, 1), colors):
            pygame.draw.line(surf, color, (sx, sy), end, max(1, width*scale))
        pygame.draw.circle(surf, colors[1], (sx, sy), 3*scale)
    elif kind == "wave":
        speed = max(.01, math.hypot(shot["vx"], shot["vy"]))
        ux, uy = shot["vx"] / speed, shot["vy"] / speed
        radius = shot["radius"] * scale
        colors = ((160, 109, 49), (240, 203, 113), (255, 244, 204)) if shot["style"] == "megaphone-wave" else ((27, 98, 124), (74, 207, 227), (202, 250, 246))
        for row, color in enumerate(colors):
            points = []
            for i in range(9):
                side = (i / 4 - 1) * radius
                forward = 2*scale*(1-(i/4-1)**2) - row*3*scale
                points.append((round(sx + ux*forward - uy*side), round(sy + uy*forward + ux*side)))
            pygame.draw.lines(surf, color, False, points, max(1, scale))
    elif kind == "ball":
        r = max(2, round(shot["radius"] * scale))
        pygame.draw.circle(surf, (21, 26, 33), (sx, sy), r)
        pygame.draw.circle(surf, (94, 112, 125), (sx, sy), max(1, r-scale), max(1, scale))
        pygame.draw.circle(surf, (220, 235, 233), (sx-scale, sy-scale), max(1, scale))
    else:
        gy = round((shot["ground_y"] - camera[1]) * scale)
        if shot.get("warning", 0):
            pygame.draw.ellipse(surf, (192, 120, 70), (sx-12*scale, gy-2*scale, 24*scale, 3*scale), max(1, scale))
            pygame.draw.line(surf, (192, 120, 70), (sx-4*scale, gy-6*scale), (sx+4*scale, gy-2*scale), max(1, scale))
            pygame.draw.line(surf, (192, 120, 70), (sx+4*scale, gy-6*scale), (sx-4*scale, gy-2*scale), max(1, scale))
        surf.blit(_stamp(scale), (sx-11*scale, sy-11*scale))
    return True
