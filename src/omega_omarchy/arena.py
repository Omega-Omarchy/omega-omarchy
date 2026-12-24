"""Arena choreography. Counts refer to releases, never render frames."""

from __future__ import annotations

from dataclasses import dataclass
import math

from .physics import TILE


@dataclass(frozen=True)
class Pattern:
    name: str
    hint: str


# The player gets a warning before each change of rhythm. The second beat
# counters the obvious response to the first. Skilled play can cut in early.
PROGRAMS = {
    "rubber-stamp": (
        Pattern("Filed", "Leave the red seal"),
        Pattern("Forwarded", "Reverse your run"),
        Pattern("Carbon copy", "Stay between the seals"),
    ),
    "version-volley": (
        Pattern("Version conflict", "Kick back a branch"),
        Pattern("Missing dependency", "Slip through the gap"),
        Pattern("Pinned version", "Dodge the tight burst"),
    ),
    "banner-wave": (
        Pattern("Party line", "Jump the low flags"),
        Pattern("Split ticket", "Parry the low flag"),
        Pattern("High office", "Slide under the flags"),
    ),
    "lock-pulse": (
        Pattern("Lock screen", "Watch the spokes"),
        Pattern("Garden wall", "Jump the low pair"),
        Pattern("Skeleton key", "Find the wider gap"),
    ),
    "gravity-shard": (
        Pattern("Attraction", "Lead the shards away"),
        Pattern("Event horizon", "Cross the split"),
        Pattern("Escape velocity", "Keep moving"),
    ),
    "malware-fish": (
        Pattern("Phishing", "Kick a fish back"),
        Pattern("Deep dive", "Jump the shoal"),
        Pattern("Flying fish", "Duck under the crest"),
    ),
    "argument-storm": (
        Pattern("One true way", "Parry the fan"),
        Pattern("Echo chamber", "Watch the rebound"),
        Pattern("Forced consensus", "Move across the fan"),
    ),
}

EARLY_PRESSURE = 5
JOB_FOCUS = 18


def beat(extra):
    return int(extra.get("ability_count", 0)) % 3


def current_pattern(extra):
    program = PROGRAMS.get(extra.get("ability"))
    if program is None:
        return None
    # Keep the name of a committed pattern through its follow-through.
    index = beat(extra)
    if not extra.get("ability_windup") and extra.get("ability_count"):
        index -= 1
    return program[index]


def debate_ready(extra, *, manual, assist=False):
    """An intentional shortcut doesn't force a player out of a field combo."""
    if manual and assist:
        return True
    if manual and (extra.get("countered") or extra.get("field_damage", 0) >= EARLY_PRESSURE):
        return True
    # A stand-alone encounter without an arena gate has no opening sequence.
    required = extra.get("opening_length", 0)
    if extra.get("opening_attack") or extra.get("ability_count", 0) < required:
        return False
    return manual or extra.get("field_fight_ticks", 0) <= 0


def stamp_columns(player_x, velocity, facing, index):
    if index == 2:
        return player_x - 24, player_x + 24
    if index == 1:
        direction = (1 if velocity > 0 else -1) if abs(velocity) > .3 else facing
        return (player_x + direction * 26,)
    return (player_x,)


def fire_pattern(emit, ability, index, start, target, ground, phase):
    """Emit from the moving actor. All waves use the usual field collisions."""
    ex, ey = start
    dx, dy = target[0] - ex, target[1] - ey
    distance = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / distance, dy / distance
    direction = -1 if dx < 0 else 1

    def fan(angles, speed, *, homing=False, life=120, increment=0.0):
        for n, angle in enumerate(angles):
            c, s = math.cos(angle), math.sin(angle)
            v = speed + n * increment
            emit(ex, ey, (ux * c - uy * s) * v, (ux * s + uy * c) * v, life=life, homing=homing)

    def lanes(heights, speed):
        for n, height in enumerate(heights):
            emit(ex - direction * n * 5, ground - height, direction * (speed - .28 * n), 0.0, life=96)

    if ability == "version-volley":
        if index == 1:
            fan((-.58, -.38, .38, .58), 2.9)
        elif index == 2:
            fan((-.10, 0, .10), 2.3, increment=.45)
        else:
            fan((-.36, -.18, 0, .18, .36), 2.75)
    elif ability == "banner-wave":
        lanes(((5, 12), (5, 45), (31, 38))[index], 3.65)
    elif ability == "lock-pulse":
        if index == 1:
            lanes((6, 15), 3.1)
            lanes((58, 66), 2.4)
        else:
            count = 6 if index == 2 else 8
            for n in range(count):
                angle = math.tau * n / count + (math.pi / 6 if index == 2 else phase * .15)
                emit(ex, ey, math.cos(angle) * 2.35, math.sin(angle) * 2.35, life=105)
    elif ability == "gravity-shard":
        if index == 1:
            fan((-.72, .72), 2.35, homing=True, life=95)
            fan((0,), 3.5, life=80)
        else:
            fan((-.34, 0, .34) if index == 2 else (-.20, .20), 2.55, homing=index == 0, life=134)
    elif ability == "malware-fish":
        if index == 0:
            for n, vertical in enumerate((-.42, 0, .42)):
                emit(ex, ey - n * 3, ux * 3, uy * 2 + vertical, life=118)
        else:
            lanes((5, 9, 14) if index == 1 else (30, 38, 46), 3.7)
    elif index == 1:
        # Fire away from the player as well. The sealed gate and back wall
        # are part of the pattern, using the ordinary ricochet rule.
        for sign in (-1, 1):
            for slope in (-.46, .26):
                emit(ex, ey, sign * 3.55, slope, life=138)
    else:
        count = 5 if index == 2 else 7
        for n in range(count):
            angle = (n - count // 2) * (.10 if index == 2 else .19)
            fan((angle,), 2.8 + (n % 2) * .45, life=135)
