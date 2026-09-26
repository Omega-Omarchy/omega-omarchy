"""Pose-aware combat bounds, independent of rendering and terrain physics.

Ultra alpha is the canonical silhouette at every detail setting. Admission
warms the small PNG-bounds cache; combat only translates cached rectangles.
"""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import struct

from .presentation import CHAR_WORLD_HEIGHT, SLIDE_WORLD_DROP
from .runtime_assets import asset_dir


@dataclass(frozen=True)
class Hitbox:
    x: float
    y: float
    width: float
    height: float

    @property
    def center(self):
        return self.x + self.width / 2, self.y + self.height / 2


@lru_cache(maxsize=256)
def pose_bounds(data: bytes):
    """Visible alpha bounds in logical pixels, relative to the canvas origin."""
    from .character_pack import decode_png
    pixels = decode_png(data)
    width, height = struct.unpack(">II", data[16:24])
    left, top, right, bottom = width, height, 0, 0
    # Ignore almost-transparent antialiasing/glow, not solid hair or headwear.
    for index, alpha in enumerate(pixels[3::4]):
        if alpha >= 64:
            x, y = index % width, index // width
            left, top = min(left, x), min(top, y)
            right, bottom = max(right, x + 1), max(bottom, y + 1)
    if not right or not bottom:
        raise ValueError("Character pose has no visible silhouette.")
    scale = CHAR_WORLD_HEIGHT / height
    return tuple(value * scale for value in (left - width / 2, top - height,
                                              right - width / 2, bottom - height))


def character_profile(record, known_roots):
    """Use the same complete pack or David fallback as the sprite resolver."""
    from .character_pack import POSES, resolve_pack
    key = (str(record.get("assetPack") or ""), str(record.get("assetDigest") or ""))
    root = known_roots.get(key)
    if key[0] and root is None:
        try:
            root = resolve_pack(record)
        except (ValueError, OSError, KeyError, TypeError):
            root = None
    folder = root / "ultra" if root else asset_dir() / "fidelity/ultra/characters"
    prefix = "" if root else "david_"
    return {pose: pose_bounds((folder / f"{prefix}{pose}.png").read_bytes())
            for pose in POSES if pose.startswith("side-")}


def preload_david_bounds(assets: Path):
    from .character_pack import POSES
    for pose in POSES:
        if pose.startswith("side-"):
            path = assets / "fidelity/ultra/characters" / f"david_{pose}.png"
            if path.is_file():
                pose_bounds(path.read_bytes())
                yield


def world_hitbox(body, pose, profile):
    left, top, right, bottom = profile[pose]
    if body.facing < 0:
        left, right = -right, -left
    drop = SLIDE_WORLD_DROP if pose == "side-slide" else 0
    x, y = body.feet
    return Hitbox(x + left, y + top + drop, right - left, bottom - top)
