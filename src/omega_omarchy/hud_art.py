"""Cached, resolution-native artwork for the field HUD."""
from functools import lru_cache

import pygame
from pygame import Rect, Surface

HEADER_HEIGHT = 29
METER_WIDTH, METER_HEIGHT = 9, 63
METER_STEPS, METER_PITCH = 15, 4

METAL_RIM = (117, 132, 137)
METAL_EDGE = (24, 29, 36)
BRASS_LIGHT = (190, 155, 99)
ITEM_LIGHT = (140, 163, 217)
ACTION_LIGHT = (107, 180, 172)


def _mix(a: tuple, b: tuple, t: float) -> tuple:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _bevel_field(surface: Surface, rect: Rect, colors: tuple, corner: int = 0) -> None:
    """Fill a chamfered surface with three vertical color stops."""
    for y in range(rect.height):
        progress = 2 * y / max(1, rect.height - 1)
        color = _mix(colors[0], colors[1], progress) if progress <= 1 else _mix(
            colors[1], colors[2], progress - 1)
        inset = max(0, corner - min(y, rect.height - 1 - y))
        surface.fill(color, (rect.x + inset, rect.y + y, rect.width - 2 * inset, 1))


def _well(surface: Surface, rect: Rect, scale: int, rim: tuple, colors: tuple) -> None:
    _bevel_field(surface, rect, (rim, _mix(rim, METAL_EDGE, .45), METAL_EDGE), 3 * scale)
    inside = rect.inflate(-2 * scale, -2 * scale)
    _bevel_field(surface, inside, colors, 2 * scale)


@lru_cache(maxsize=3)
def header_chassis(scale: int, width: int) -> Surface:
    """Bake the complete opaque header once per graphics tier."""
    header = Surface((width, HEADER_HEIGHT * scale))

    def rect(x: int, y: int, w: int, h: int) -> Rect:
        return Rect(x * scale, y * scale, w * scale, h * scale)

    _bevel_field(header, header.get_rect(), ((60, 72, 81), (25, 33, 44), (12, 17, 25)))
    header.fill(METAL_EDGE, rect(0, 0, 320, 1))
    header.fill((103, 123, 126), rect(0, 1, 320, 1))
    header.fill((40, 55, 62), rect(0, 26, 320, 1))
    header.fill((10, 14, 19), rect(0, 27, 320, 2))

    _well(header, rect(3, 3, 73, 22), scale, BRASS_LIGHT,
          ((33, 45, 50), (15, 24, 32), (7, 14, 20)))
    _well(header, rect(79, 3, 107, 22), scale, METAL_RIM,
          ((30, 43, 51), (16, 26, 36), (10, 16, 24)))
    header.fill((64, 78, 80), rect(144, 7, 1, 14))
    header.fill((10, 16, 25), rect(145, 7, 1, 14))

    _well(header, rect(190, 3, 62, 22), scale, ITEM_LIGHT,
          ((73, 86, 121), (37, 49, 77), (15, 21, 40)))
    _well(header, rect(255, 3, 62, 22), scale, ACTION_LIGHT,
          ((55, 88, 93), (25, 56, 63), (11, 27, 37)))
    for x in (194, 259):
        _well(header, rect(x, 7, 15, 14), scale, METAL_RIM,
              ((23, 30, 40), (14, 21, 30), (7, 13, 20)))
    _well(header, rect(239, 6, 8, 16), scale, ITEM_LIGHT,
          ((12, 18, 32), (15, 21, 35), (25, 34, 51)))
    for x, width_, color in ((7, 45, (138, 180, 119)), (192, 58, ITEM_LIGHT), (257, 58, ACTION_LIGHT)):
        header.fill(color, rect(x, 27, width_, 1))
    for x in (306, 309, 312):
        header.fill((44, 86, 93), rect(x, 11, 1, 6))
        header.fill((80, 123, 132), rect(x, 11, 1, 1))
    return header


@lru_cache(maxsize=9)
def meter_chassis(scale: int, signal: tuple[int, int, int]) -> tuple[Surface, Surface]:
    """Bake recessed cells and their lit versions for clip-based fills."""
    size = (METER_WIDTH * scale, METER_HEIGHT * scale)
    empty = Surface(size, pygame.SRCALPHA)
    frame_tone = _mix(METAL_RIM, signal, .25)
    _well(empty, empty.get_rect(), scale, frame_tone,
          ((19, 25, 34), (9, 14, 23), (17, 23, 32)))
    lit = empty.copy()
    for step in range(METER_STEPS):
        y = (METER_HEIGHT - 1 - (step + 1) * METER_PITCH) * scale
        cell = Rect(2 * scale, y, 5 * scale, 3 * scale)
        empty.fill((35, 38, 50), cell)
        empty.fill((54, 58, 69), (cell.x, cell.y, cell.width, scale))
        color = _mix(_mix(signal, (27, 20, 32), .24), signal, step / (METER_STEPS - 1))
        _bevel_field(lit, cell, (_mix(color, (255, 238, 227), .34), color,
                                _mix(color, (39, 19, 28), .25)))
    return empty, lit


@lru_cache(maxsize=3)
def footer_chassis(scale: int, width: int) -> Surface:
    panel = Surface((width, 14 * scale))
    _bevel_field(panel, panel.get_rect(), ((38, 49, 59), (15, 23, 33), (9, 14, 21)))
    panel.fill((89, 124, 123), (0, 0, width, scale))
    return panel


@lru_cache(maxsize=6)
def meter_label_plate(scale: int, width: int) -> Surface:
    plate = Surface((width * scale, 7 * scale), pygame.SRCALPHA)
    _bevel_field(plate, plate.get_rect(), ((33, 44, 55), (15, 22, 31), (8, 13, 20)), scale)
    return plate


@lru_cache(maxsize=9)
def battle_meter_chassis(scale: int, width: int, signal: tuple[int, int, int]) -> tuple[Surface, Surface]:
    """A horizontal version of the recessed field telemetry."""
    empty = Surface((width * scale, 6 * scale), pygame.SRCALPHA)
    _bevel_field(empty, empty.get_rect(), ((88, 102, 112), (48, 61, 73), METAL_EDGE), scale)
    inside = empty.get_rect().inflate(-2 * scale, -2 * scale)
    _bevel_field(empty, inside, ((12, 16, 24), (29, 35, 45), (40, 46, 54)))
    lit = empty.copy()
    _bevel_field(lit, inside, (_mix(signal, (255, 239, 225), .30), signal,
                               _mix(signal, (35, 24, 35), .33)))
    for x in range(8 * scale, inside.right - 2 * scale, 8 * scale):
        empty.fill((15, 20, 28), (x, inside.y + scale, scale, 2 * scale))
        lit.fill(_mix(signal, (24, 28, 34), .33), (x, inside.y + scale, scale, 2 * scale))
    return empty, lit


@lru_cache(maxsize=36)
def medal_art(mark: str, scale: int, earned: bool) -> Surface:
    """Mint a 10-unit enamel pin. The silhouette also identifies its category."""
    colors = {"REFLEX": (124, 210, 251), "BUILD": (237, 176, 93), "JOB": (182, 149, 249),
              "RESOLVE": (157, 215, 103), "SEAL": (157, 215, 103), "STRIKE": (254, 113, 134)}
    icons = {
        "REFLEX": [(5, 2), (7, 2), (5, 4), (7, 4), (4, 8), (4, 6), (3, 6)],
        "BUILD": [(2, 6), (4, 6), (4, 4), (6, 4), (6, 2), (7, 2), (7, 7), (2, 7)],
        "JOB": [(3, 2), (5, 2), (5, 4), (7, 4), (7, 7), (3, 7)],
        "RESOLVE": [(5, 2), (7, 3), (7, 5), (5, 8), (3, 5), (3, 3)],
        "SEAL": [(2, 5), (3, 4), (4, 5), (7, 2), (8, 3), (4, 7)],
        "STRIKE": [(3, 2), (5, 4), (7, 2), (8, 3), (6, 5), (8, 7),
                   (7, 8), (5, 6), (3, 8), (2, 7), (4, 5), (2, 3)],
    }
    pin = Surface((10 * scale, 10 * scale), pygame.SRCALPHA)
    tint = colors[mark]
    base = tint if earned else (74, 81, 100)
    stops = ((_mix(tint, (255, 255, 255), .65), tint, _mix(tint, METAL_EDGE, .45))
             if earned else ((17, 21, 30), (25, 30, 40), (33, 38, 51)))
    _well(pin, pin.get_rect(), scale, base, stops)
    if earned or mark not in ("SEAL", "STRIKE"):
        ink = (19, 22, 32) if earned else base
        pygame.draw.polygon(pin, ink, [(x * scale, y * scale) for x, y in icons[mark]])
        if mark == "JOB":
            pin.fill(base, (4 * scale, 5 * scale, scale * 2, scale))
    return pin
