"""Pixel ornaments for the calendar, the field and completed passports."""

from functools import lru_cache
from math import cos, sin

import pygame

# One ink outline, three shade ramps and a warm foil highlight.
INK = {"#": "121526", "g": "16635b", "G": "49bd85", "+": "b6ff9a", "y": "ffbd44",
       "*": "fff1a8", "w": "fffbee", "r": "942346", "R": "e83c53", "s": "ff8276",
       "o": "ab4623", "O": "f67726", "a": "3954aa", "b": "49b7de", "c": "a4f7ff"}
PIXELS = {
    "present": (
        "....###..###....",
        "...#y*w##w*y#...",
        "...#y##**##y#...",
        "....#yy**yy#....",
        ".##############.",
        "#ssssss**ssssRR#",
        "#RRRRRy**yRRRRr#",
        "#rrrrryyyorrrrr#",
        ".#gGGGoyyogggg#.",
        ".#G+GGy**yGGgg#.",
        ".#G+GGy**yGGgg#.",
        ".#GGGGy**yGGgg#.",
        ".#gGGGy**yGggg#.",
        ".#ggggyyyygggg#.",
        "..############..",
    ),
    "pumpkin": (
        "........###.....",
        "......##g+#.....",
        ".....#G+G##.....",
        "..###ogGgo####..",
        ".#OyOyyOyyOyOo#.",
        "#OyOOOyyyOOOyOo#",
        "#yO##OOyO##OOOo#",
        "#O#**#OO#**#OOo#",
        "#OOyyOOoOyyOOoo#",
        "#OoOOO###OOOOoo#",
        "#Oo#O##*##O#Ooo#",
        ".#o#*******#oo#.",
        ".#oo#**#**#ooo#.",
        "..#ooo###oooo#..",
        "...##########...",
    ),
    "pie": (
        ".....#...#......",
        "....c...c..c....",
        ".....c...c..c...",
        "....########....",
        "..##y**y**yy##..",
        ".#yyrRRyyRrryy#.",
        "#yy***yyy***yyy#",
        "#*rRyyrRRyyRrry#",
        "#yyyy**yy**yyyy#",
        ".#OOOOOOOOOOOo#.",
        ".#ccccccccccbb#.",
        "..#bwwbbbbaaa#..",
        "...#aabbbaaa#...",
        "....########....",
    ),
}


@lru_cache(maxsize=12)
def token(name, scale):
    sprite = pygame.Surface((16, 16), pygame.SRCALPHA)
    for y, row in enumerate(PIXELS[name]):
        for x, ink in enumerate(row):
            if ink != ".":
                sprite.set_at((x, y), pygame.Color("#" + INK[ink]))
    return pygame.transform.scale(sprite, (16*scale, 16*scale))


def sparkle(surf, x, y, s, tint, r=1):
    surf.fill(tint, (x-r*s, y, (r*2+1)*s, s))
    surf.fill(tint, (x, y-r*s, s, (r*2+1)*s))
    surf.fill((255, 255, 244), (x, y, s, s))


def field_token(surf, route, x, y, s, tick):
    t = tick * .055
    surf.blit(token(route.token, s), (x, y + round(s * sin(t))))
    for i in range(2):
        u = t + i * 3.14
        sparkle(surf, x + round(s*(8 + cos(u)*10)), y + round(s*(7 + sin(u)*8)), s, route.color)


def atmosphere(surf, route, s, tick, *, title=False):
    """Draw only a handful of pixels behind the playfield."""
    if route.token == "pie":
        for i in range(3 if title else 1):
            phase = i * 1.047
            for j in range(26):
                a = j * .242 + tick * .005
                x, y = 133 * sin(a), 20 * cos(a)
                px = round(160 + x*cos(phase) - y*sin(phase))
                py = round((65 if title else 53) + (x*sin(phase) + y*cos(phase)) * .42)
                surf.fill((87, 150, 176) if j % 7 else route.color, (px*s, py*s, s, s))
        return
    snow = route.token == "present"
    for i in range(66 if title else 23):
        x = (i * 97 + round(6*sin(i + tick * .019))) % 320
        y = (i * 73 + (1 if snow else -1)*tick // (3 + i%5)) % 180
        if title and 50 < x < 270 and y > 27:
            continue
        color = ((206, 239, 255) if snow else (255, 179, 80)) if i%3 else (89, 121, 160) if snow else (184, 87, 39)
        if title and i % 9 == 1:
            sparkle(surf, x*s, y*s, s, color)
        else:
            surf.fill(color, (x*s, y*s, s, s))


def garland(surf, route, s, tick):
    atmosphere(surf, route, s, tick, title=True)
    if route.token == "present":
        bulbs = [(244, 105, 112), (159, 231, 152), (113, 207, 251), (255, 202, 88)]
        for x in range(321):
            y = round(6 + 12*abs(sin(x * 3.141593 / 80)))
            surf.fill((39, 90, 71), (x*s, y*s, s, 2*s))
            if x%10 == 5:
                color = bulbs[(x//10) % 4]
                surf.fill(color, ((x-1)*s, (y+2)*s, 3*s, 3*s))
                surf.fill((255, 255, 214), (x*s, (y+3)*s, s, s))
                if (tick//15 + x//10) % 7 == 0:
                    sparkle(surf, x*s, (y+3)*s, s, color, 2)
    elif route.token == "pumpkin":
        pygame.draw.circle(surf, (255, 202, 102), (265*s, 26*s), 15*s)
        pygame.draw.circle(surf, surf.get_at((158*s, 16*s)), (259*s, 21*s), 14*s)
        for i in range(7):
            x, y = (12 + (i*37 + tick//4)%279)*s, (15+i%3*7)*s
            wing = (2 if (i + tick//12)%2 else -2)*s
            pygame.draw.lines(surf, (167, 129, 193), False,
                              [(x-5*s, y+wing), (x-2*s, y), (x, y+s), (x+2*s, y), (x+5*s, y+wing)], s)
    for x in (31, 273):
        field_token(surf, route, x*s, 52*s, s, tick)
