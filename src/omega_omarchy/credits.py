"""Portable, deterministic credit timeline. No Git, network, or mixer required."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path

FPS = 60
SILENT_TAIL = 5.0
CAST_THEME_FADE_SECONDS = 2.5
ROLL_OPENING_HOLD = 3.0
# The original 7,446 logical pixels of travel set the STARRING music cue.
# Let the roster change without retiming the first ten seconds.
ROLL_OPENING_SPEED = 7446 / 429.863991
# Logical pixels per second: about ten seconds for a full screen to pass.
# A target rather than a hard cap: never omit names or shrink below the floor.
ROLL_TARGET_SPEED = 18.0
PATRON_FONT_SIZES = (8, 7.75, 7.5, 7.25, 7, 6.75, 6.5)


def scrub_distance(held_seconds: float) -> float:
    """Integrated hold travel: pause for precision, then ramp from 4x to 32x."""
    t = max(0.0, held_seconds - 0.25)
    ramp = min(t, 3.0)
    return 4 * ramp + (28 / 6) * ramp * ramp + 32 * max(0.0, t - 3)


@lru_cache(maxsize=1)
def credit_manifest() -> dict:
    return json.loads((Path(__file__).parent / "data" / "credits.json").read_text(encoding="utf-8"))


def roll_duration() -> float:
    return float(credit_manifest()["music"]["duration"]) + SILENT_TAIL


def title_duration() -> float:
    return sum(card["seconds"] for card in credit_manifest()["castCards"])


def cast_card(seconds: float) -> tuple[dict, float]:
    cards = credit_manifest()["castCards"]
    for card in cards:
        if seconds < card["seconds"]:
            return card, max(0.0, seconds)
        seconds -= card["seconds"]
    return cards[-1], float(cards[-1]["seconds"])


def roll_offset(seconds: float, height: float) -> float:
    """Hold the original cue, then blend into the speed for this roster."""
    duration = float(credit_manifest()["music"]["duration"])
    time = max(0.0, min(duration, seconds))
    # Integrate a linear speed ramp over seconds 10–20. Every frame is a
    # pure function of song time, including when scrubbing backwards.
    ramp = min(10.0, duration / 3)
    progress = max(0.0, time - ramp)
    blend = progress**2 / (2 * ramp) if progress < ramp else progress - ramp / 2
    extra = height + 105 - ROLL_OPENING_SPEED * duration
    return ROLL_OPENING_SPEED * time + extra * blend / (duration - 1.5 * ramp) - 105


def roll_opening_offset(seconds: float, height: float, start: float, join: float) -> float:
    """Hold, then smoothly join the original scroll position and velocity.

    Joining before STARRING enters keeps its existing soundtrack frame.
    """
    if seconds >= join:
        return roll_offset(seconds, height)
    hold = min(ROLL_OPENING_HOLD, join / 2)
    if seconds <= hold:
        return start
    span = join - hold
    t = (seconds - hold) / span
    end = roll_offset(join, height)
    speed = ROLL_OPENING_SPEED
    # Cubic Hermite: start at rest, arrive at the ordinary rolling speed.
    return (2 * t**3 - 3 * t**2 + 1) * start + (-2 * t**3 + 3 * t**2) * end + (t**3 - t**2) * span * speed
