"""Offline compilation of reviewed environment masters; never imported by the game."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from .presentation import FIDELITIES, PARALLAX_LAYERS, TILE_ART_SIZE, canvas_size
from .terrain_visuals import DECK_COLUMNS, GROUND_COLUMNS, GROUND_ROWS, TRAVERSAL_MATERIALS


def accepted_sources(source_root: Path) -> dict[str, dict[str, Path]]:
    root = source_root / "overhaul-v1"
    manifest = root / "accepted.json"
    if not manifest.is_file():
        return {}
    records = json.loads(manifest.read_text())
    result = {}
    for palette, roles in records.get("palettes", {}).items():
        result[palette] = {}
        for role, relative in roles.items():
            path = (root / relative).resolve()
            if root.resolve() not in path.parents or not path.is_file():
                raise ValueError(f"Invalid environment master: {palette}/{role}")
            result[palette][role] = path
    return result


def periodic_material(image: Image.Image, *, vertical: bool = True) -> Image.Image:
    """Join opposite exterior edges without adding seams between interior cells."""
    pixels = np.asarray(image.convert("RGB"), dtype=np.float32).copy()
    for axis in ((1, 0) if vertical else (1,)):
        extent = pixels.shape[axis]
        band = max(1, extent // 32)
        for distance in range(band):
            low = [slice(None)] * 3
            high = [slice(None)] * 3
            low[axis], high[axis] = distance, extent - distance - 1
            a, b = pixels[tuple(low)].copy(), pixels[tuple(high)].copy()
            middle = (a + b) / 2
            weight = (1 - distance / band) ** 2
            pixels[tuple(low)] = a * (1 - weight) + middle * weight
            pixels[tuple(high)] = b * (1 - weight) + middle * weight
    return Image.fromarray(np.rint(pixels).clip(0, 255).astype(np.uint8)).convert("RGBA")


def ground_atlas(source: Path, cell: int) -> Image.Image:
    material = Image.open(source).convert("RGB").resize(
        (GROUND_COLUMNS * cell, GROUND_ROWS * cell), Image.Resampling.LANCZOS)
    # Lift lower midtones more than highlights, preserving recesses and the
    # hue of each chapter's material. At 128 this adds 26 levels.
    tone = [round(value + 31 * (4 * t * (1 - t)) ** 2 * (1 - t * .3))
            for value in range(256) for t in (value / 255,)]
    material = material.point(tone * 3)
    return periodic_material(material)


def deck_atlas(source: Path, cell: int, *, lip: float = 0) -> Image.Image:
    height = max(1, round(cell * .82))
    with Image.open(source) as image:
        # Some plates include scenery above the true horizontal walking lip.
        # Register that lip to the tile top and keep the clear space below.
        material = image.crop((0, round(image.height * lip), image.width, image.height))
        material = material.convert("RGB").resize((DECK_COLUMNS * cell, height), Image.Resampling.LANCZOS)
    material = periodic_material(material, vertical=False)
    # Preserve the material's color while putting a narrow highlight right at
    # the walking plane, including in the 16px tile.
    rim_height = max(1, cell // 24)
    rim = material.crop((0, 0, material.width, rim_height))
    material.paste(ImageEnhance.Brightness(rim).enhance(1.28), (0, 0))
    atlas = Image.new("RGBA", (DECK_COLUMNS * cell, cell))
    atlas.alpha_composite(material)
    return atlas


@lru_cache(maxsize=4)
def _keyed_plane(path: str, modified_ns: int) -> Image.Image:
    # Background extraction is shared by all tiers; do it once per master.
    with Image.open(path) as source:
        pixels = np.array(source.convert("RGBA"))
    if np.count_nonzero(pixels[:, :, 3] == 0) >= pixels.shape[0] * pixels.shape[1] // 20:
        return Image.fromarray(pixels)
    # These plates reserve saturated magenta for the matte, including closed
    # openings. Key those openings too while retaining darker violet metal.
    r, g, b = (pixels[:, :, i].astype(np.int16) for i in range(3))
    magenta = (np.minimum(r, b) >= 155) & (np.minimum(r, b) - g >= 84) & (np.abs(r - b) <= 92)
    pixels[magenta, 3] = 0
    return Image.fromarray(pixels)


def parallax_plane(source: Path, size: tuple[int, int], index: int) -> Image.Image:
    from .assets import _resize_rgba_premultiplied

    width, height = size
    if index == 0:
        # A modest overscan gives the deepest plane its own slow camera drift.
        with Image.open(source) as master:
            return ImageOps.fit(master.convert("RGBA"), (round(width * 1.5), height), Image.Resampling.LANCZOS)
    master = _keyed_plane(str(source), source.stat().st_mtime_ns)
    alpha = master.getchannel("A")
    bounds = alpha.getbbox()
    if bounds is None or alpha.getextrema()[0] != 0:
        raise ValueError(f"Expected a cutout with visible scenery and transparent openings: {source.name}")
    master = master.crop(bounds)
    target_h = round(height * {1: .48, 2: .68, 3: .88}[index])
    target_w = max(1, round(master.width * target_h / master.height))
    fitted = _resize_rgba_premultiplied(master, (target_w, target_h))
    # Darker, cooler scenery gives the live platforms and actors a clear edge,
    # even where the background uses the same architectural material.
    rgb = ImageEnhance.Color(fitted.convert("RGB")).enhance({1: .69, 2: .76, 3: .88}[index])
    rgb = ImageEnhance.Brightness(rgb).enhance({1: .66, 2: .70, 3: .78}[index])
    alpha = np.asarray(fitted.getchannel("A"), dtype=np.float32).copy()
    fringe = max(1, round(height / 60))
    for distance in range(min(fringe, target_w // 2)):
        alpha[:, distance] *= distance / fringe
        alpha[:, -distance - 1] *= distance / fringe
    rgb.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    strip_w = max(width + 1, target_w + round(width * .75))
    plane = Image.new("RGBA", (strip_w, height))
    anchor = {1: 0.0, 2: .5, 3: 1.0}[index]
    x = round((strip_w - target_w) * anchor)
    plane.alpha_composite(rgb, (x, height - target_h - max(1, height // 50)))
    return plane


def ladder_tile(source: Path, cell: int, half: int) -> Image.Image:
    """Extract one middle rung period from a two-ladder source atlas."""
    from .assets import _resize_rgba_premultiplied

    master = _keyed_plane(str(source), source.stat().st_mtime_ns)
    width = master.width // 2
    ladder = master.crop((half * width, 0, (half + 1) * width, master.height))
    ladder = ladder.crop(ladder.getchannel("A").point(lambda value: 255 if value >= 128 else 0).getbbox())
    alpha = np.asarray(ladder.getchannel("A"))
    middle = alpha[:, ladder.width // 4:ladder.width * 3 // 4]
    solid = (middle >= 128).mean(axis=1) > 0.65
    transitions = np.flatnonzero(np.diff(solid, prepend=False, append=False))
    rungs = (transitions[::2] + transitions[1::2]) // 2
    if len(rungs) < 3:
        raise ValueError(f"Could not isolate ladder rungs in {source.name}")
    previous, center, following = rungs[len(rungs) // 2 - 1:len(rungs) // 2 + 2]
    band = ladder.crop((0, (previous + center) // 2, ladder.width, (center + following) // 2))
    width = round(cell * .84)
    tile = Image.new("RGBA", (cell, cell))
    tile.alpha_composite(_resize_rgba_premultiplied(band, (width, cell)), ((cell - width) // 2, 0))
    return tile


def traversal_art(cell: int, material: str) -> tuple[Image.Image, Image.Image]:
    """Render a repeating rung and a full deck strip with readable silhouettes."""
    logical = 48
    timber = material == "timber"
    ladder = Image.new("RGBA", (logical, logical))
    rung = ImageDraw.Draw(ladder)
    dark, mid, light = ((51, 30, 21), (148, 93, 50), (224, 169, 97)) if timber else (
        (23, 33, 43), (99, 124, 135), (193, 217, 213))
    # Timber uses thick stiles and pegged rungs. Alloy uses narrow uprights,
    # serrated crossbars and brighter rivet heads.
    for y in (9, 33):
        rung.rounded_rectangle((7, y, 40, y + 7), radius=2, fill=dark)
        rung.rectangle((9, y + 1, 38, y + 4), fill=mid)
        rung.line((11, y + 1, 36, y + 1), fill=light, width=2)
        if not timber:
            for x in range(15, 36, 5):
                rung.line((x, y + 2, x, y + 4), fill=dark)
    for x in (7, 34 if timber else 36):
        width = 8 if timber else 6
        rung.rectangle((x - 1, 0, x + width, 47), fill=dark)
        rung.rectangle((x, 0, x + width - 2, 47), fill=mid)
        rung.line((x + 1, 0, x + 1, 47), fill=light, width=2)
        for y in (12, 36):
            rung.ellipse((x + 1, y - 2, x + 5, y + 2), fill=dark)
            rung.point((x + 2, y - 1), fill=light)

    deck = Image.new("RGBA", (logical * DECK_COLUMNS, logical))
    beam = ImageDraw.Draw(deck)
    end = deck.width - 1
    beam.rectangle((0, 0, end, 28 if timber else 25), fill=dark)
    beam.rectangle((0, 0, end, 20), fill=mid)
    beam.rectangle((0, 0, end, 3), fill=light)
    if timber:
        beam.line((0, 22, end, 22), fill=(116, 66, 39), width=3)
        for x in range(0, end, 48):
            offset = (x // 48 * 19) % 11
            beam.line((x + 6, 8 + offset, x + 29, 7 + offset, x + 38, 10 + offset), fill=(182, 124, 65), width=2)
            beam.line((x + 10, 17, x + 36, 16), fill=(115, 65, 36), width=2)
        for x in range(19, end, 72):
            beam.rectangle((x, 4, x + 4, 25), fill=dark)
            beam.point((x + 2, 8), fill=light)
    else:
        beam.rectangle((0, 7, end, 19), fill=(39, 57, 67))
        beam.line((0, 23, end, 23), fill=(129, 157, 161), width=2)
        for x in range(8, end - 22, 24):
            beam.polygon(((x, 19), (x + 7, 7), (x + 11, 7), (x + 4, 19)), fill=mid)
            beam.ellipse((x + 15, 8, x + 19, 12), fill=light)
    return (ladder.resize((cell, cell), Image.Resampling.LANCZOS),
            deck.resize((cell * DECK_COLUMNS, cell), Image.Resampling.LANCZOS))


def emit_foreground_art(root: Path, source_root: Path) -> None:
    from .assets import _fidelity_finish

    for fidelity in FIDELITIES:
        tiles = root / "fidelity" / fidelity / "tiles"
        tiles.mkdir(parents=True, exist_ok=True)
        cell = TILE_ART_SIZE[fidelity]
        for material in TRAVERSAL_MATERIALS:
            ladder, deck = traversal_art(cell, material)
            _fidelity_finish(ladder, fidelity).save(tiles / f"{material}_L.png")
            _fidelity_finish(deck, fidelity).save(tiles / f"{material}_deck-atlas.png")
    for palette, sources in accepted_sources(source_root).items():
        for fidelity in FIDELITIES:
            tiles = root / "fidelity" / fidelity / "tiles"
            tiles.mkdir(parents=True, exist_ok=True)
            cell = TILE_ART_SIZE[fidelity]
            for role, half in (("ladder-left", 0), ("ladder-right", 1)):
                if role in sources:
                    _fidelity_finish(ladder_tile(sources[role], cell, half), fidelity).save(
                        tiles / f"{palette}_L.png")
            for role, kind in (("ground", "#"), ("deck", "=")):
                if role not in sources:
                    continue
                if role == "deck":
                    lip = {"cow": .237, "garden": .067, "singularity": .028}.get(palette, 0)
                    master = deck_atlas(sources[role], cell, lip=lip)
                else:
                    master = ground_atlas(sources[role], cell)
                atlas = _fidelity_finish(master, fidelity)
                atlas.save(tiles / f"{palette}_{role}-atlas.png")
                # Editors and legacy props keep a representative standard cell.
                representative = atlas.crop((0, 0, cell, cell))
                representative.save(tiles / f"{palette}_{kind}.png")
            deck_path, ladder_path = tiles / f"{palette}_=.png", tiles / f"{palette}_L.png"
            if deck_path.is_file() and ladder_path.is_file():
                with Image.open(deck_path) as deck, Image.open(ladder_path) as ladder:
                    Image.alpha_composite(deck.convert("RGBA"), ladder.convert("RGBA")).save(
                        tiles / f"{palette}_+.png")


def emit_environment_art(root: Path, source_root: Path) -> None:
    from .assets import _fidelity_finish

    emit_foreground_art(root, source_root)
    for palette, sources in accepted_sources(source_root).items():
        for fidelity in FIDELITIES:
            for index, role in enumerate(("base", "far", "mid", "near")):
                if role not in sources or index >= PARALLAX_LAYERS[fidelity]:
                    continue
                plane = parallax_plane(sources[role], canvas_size(fidelity), index)
                if fidelity != "ultra":
                    plane = _fidelity_finish(plane, fidelity)
                directory = root / "fidelity" / fidelity / "bg" / palette
                directory.mkdir(parents=True, exist_ok=True)
                plane.save(directory / f"parallax-{index}.png")
