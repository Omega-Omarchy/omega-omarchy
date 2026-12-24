"""Compile reviewed mob pose sheets into registered, inexpensive runtime frames."""

from fractions import Fraction
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

from .mob_animation import MOBS, SIGN_MOBS, SOURCE_FACING

# Detractabot placard corners in each 627px cell, clockwise from upper left.
# Justice Signaler now has integrated lettering in both authored source sheets.
SIGN_QUADS = {
    "detractabot": (
        ((225,118),(527,180),(500,272),(202,214)),
        ((194,118),(506,186),(478,271),(177,213)),
        ((226,83),(527,150),(500,239),(204,181)),
        ((204,82),(524,152),(493,233),(182,172)),
    ),
}

# The two colored sign faces, excluding the metal rim, clips and speakers.
# Coordinates are in each 627px source cell. Reprojecting their authored ink
# keeps Justice's integrated lettering instead of replacing it with a label.
JUSTICE_FACES = (
    (((282,122),(557,216),(536,280),(261,185)), ((257,196),(541,292),(523,357),(238,259))),
    (((224,122),(498,216),(478,281),(203,185)), ((198,196),(483,294),(462,359),(178,261))),
    (((282,75),(558,169),(538,235),(261,139)), ((257,149),(542,247),(523,313),(238,215))),
    (((222,75),(501,169),(480,235),(201,139)), ((198,149),(486,248),(463,313),(177,215))),
)


def _projective_map(destination, source):
    """Pillow's inverse mapping: destination pixel -> source texture pixel."""
    # A BLAS solve can put an exact corner just inside or outside the sign
    # depending on CPU instructions. Solve these eight equations exactly at
    # bake time, rounding once when handing the coefficients to Pillow.
    rows = []
    for (x, y), (u, v) in zip(destination, source, strict=True):
        rows.append(list(map(Fraction, (x, y, 1, 0, 0, 0, -u*x, -u*y, u))))
        rows.append(list(map(Fraction, (0, 0, 0, x, y, 1, -v*x, -v*y, v))))
    if len(rows) != 8:
        raise ValueError("A sign projection needs four corners")
    for col in range(8):
        pivot = next((i for i in range(col, 8) if rows[i][col]), None)
        if pivot is None:
            raise ValueError("Degenerate sign projection")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        divisor = rows[col][col]
        rows[col] = [n / divisor for n in rows[col]]
        for i, row in enumerate(rows):
            if i != col and (factor := row[col]):
                rows[i] = [n - factor * p for n, p in zip(row, rows[col])]
    return tuple(float(row[-1]) for row in rows)


def _readable_reverse(cell, mob, index):
    """Mirror the actor and hardware while keeping sign texture left-to-right.

    Each face stays on its reflected physical plane: its slope reverses with
    the frame, while its UV orientation does not. Bake this at source scale,
    before tier reduction; the runtime only selects another cached sprite.
    """
    reverse = cell.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    face_mask = Image.new("L", cell.size)
    faces = JUSTICE_FACES[index] if mob == "justice-signaler" else (SIGN_QUADS[mob][index],)
    for source in faces:
        destination = tuple((cell.width - 1 - source[i][0], source[i][1]) for i in (1, 0, 3, 2))
        texture = cell.transform(cell.size, Image.Transform.PERSPECTIVE,
                                 _projective_map(destination, source), Image.Resampling.BICUBIC)
        mask = Image.new("L", cell.size)
        ImageDraw.Draw(mask).polygon(destination, fill=255)
        ImageDraw.Draw(face_mask).polygon(destination, fill=255)
        reverse.paste(texture, (0, 0), mask)
    return reverse, face_mask


def _sign(cell, mob, index, converted, root):
    from .assets import _official_logo_strip, _sign_font
    panel = Image.new("RGBA", (420, 180), (18, 19, 24, 255))
    draw = ImageDraw.Draw(panel)
    logo = _official_logo_strip(root / "source/branding/omarchy-logo-official.png", (386, 68))
    panel.alpha_composite(logo, (17, 7))
    draw.text((210, 88), "4 LIFE" if converted else "SUCKS", font=_sign_font(67), anchor="mt", fill=(234, 242, 244))
    coeffs = _projective_map(SIGN_QUADS[mob][index], ((0,0),(420,0),(420,180),(0,180)))
    warped = panel.transform(cell.size, Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)
    return Image.alpha_composite(cell, warped)


def _sheet_cells(path):
    with Image.open(path) as source:
        sheet = source.convert("RGBA")
    if sheet.width != sheet.height or sheet.width % 2:
        raise ValueError(f"Expected a square 2x2 mob sheet: {path}")
    size = sheet.width // 2
    cells = [sheet.crop(((i % 2) * size, (i // 2) * size,
                        (i % 2 + 1) * size, (i // 2 + 1) * size)) for i in range(4)]
    bounds = [cell.getchannel("A").point(lambda a: 255 if a > 12 else 0).getbbox() for cell in cells]
    if any(box is None for box in bounds):
        raise ValueError(f"Empty animation cell: {path}")
    return cells, bounds


def _garden_registration(cells, bounds):
    # The jar's cap is rigid. Register that instead of the changing flame tips;
    # otherwise a longer exhaust plume lifts the entire sprite between frames.
    anchors = []
    for cell, box in zip(cells, bounds):
        cap = cell.getchannel("A").point(lambda a: 255 if a > 12 else 0)
        cap_box = cap.crop((0, box[1], cell.width, box[1] + 20)).getbbox()
        anchors.append(((cap_box[0] + cap_box[2]) / 2, box[1]))
    union = (min(b[0] - a[0] for b, a in zip(bounds, anchors)),
             min(b[1] - a[1] for b, a in zip(bounds, anchors)),
             max(b[2] - a[0] for b, a in zip(bounds, anchors)),
             max(b[3] - a[1] for b, a in zip(bounds, anchors)))
    return anchors, union


def compile_mobs(root: Path):
    from .assets import _fidelity_finish, _green_detractabot_hair
    source_root = root if (root / "source/mob-animation").is_dir() else Path(__file__).resolve().parents[2] / "assets"
    for mob in sorted(MOBS):
        version = {"garden-glitch": 3, "justice-signaler": 2, "detractabot": 2}.get(mob, 1)
        variants = [_sheet_cells(source_root / "source/mob-animation" / f"{mob}-v{version}.png")]
        variants.append(_sheet_cells(source_root / "source/mob-animation/justice-signaler-converted-v2.png")
                        if mob == "justice-signaler" else variants[0])
        # One scale for the complete set, never stretch individual poses to fit.
        extent = max(max(b[2] - b[0], b[3] - b[1]) for _, bounds in variants for b in bounds)
        if mob == "garden-glitch":
            anchors, union = _garden_registration(*variants[0])
            extent = max(union[2] - union[0], union[3] - union[1])
        for converted in (False, True):
            cells, bounds = variants[int(converted)]
            for i, (cell, box) in enumerate(zip(cells, bounds)):
                if mob in SIGN_QUADS:
                    cell = _sign(cell, mob, i, converted, source_root)
                    if mob == "detractabot" and converted:
                        cell = _green_detractabot_hair(cell)
                elif converted and mob not in {"cow", "llama", "justice-signaler"}:
                    arr = np.array(cell)
                    arr[:, :, 1] = np.minimum(255, arr[:, :, 1].astype(np.int16) + 70)
                    cell = Image.fromarray(arr)
                reverse, face_mask = _readable_reverse(cell, mob, i) if mob in SIGN_MOBS else (None, None)
                for fid, size in (("sixteen-bit", 28), ("high", 48), ("ultra", 80)):
                    scale = (size - 2) / extent
                    cut = cell.crop(box)
                    cut = cut.resize((max(1, round(cut.width * scale)), max(1, round(cut.height * scale))), Image.Resampling.LANCZOS)
                    out = Image.new("RGBA", (size, size))
                    at = ((size - cut.width) // 2, size - 1 - cut.height)
                    if mob == "garden-glitch":
                        ax, ay = anchors[i]
                        origin = ((size - (union[2] - union[0]) * scale) / 2 - union[0] * scale,
                                  (size - (union[3] - union[1]) * scale) / 2 - union[1] * scale)
                        at = (round(origin[0] + (box[0] - ax) * scale),
                              round(origin[1] + (box[1] - ay) * scale))
                    if mob == "packet-wasp":
                        # Register the thorax, not the changing wing bounds.
                        px, py = ((325,350),(325,375),(325,355),(355,365))[i]
                        at = (round(size / 2 - (px - box[0]) * scale), round(size * .60 - (py - box[1]) * scale))
                    out.alpha_composite(cut, at)
                    target = root / "fidelity" / fid / "enemies"
                    target.mkdir(parents=True, exist_ok=True)
                    suffix = "-converted" if converted else ""
                    finished = _fidelity_finish(out, fid)
                    finished.save(target / f"{mob}{suffix}-frame-{i}.png")
                    if reverse is not None:
                        reverse_box = (cell.width - box[2], box[1], cell.width - box[0], box[3])
                        reverse_cut = reverse.crop(reverse_box).resize(cut.size, Image.Resampling.LANCZOS)
                        reverse_out = Image.new("RGBA", (size, size))
                        reverse_at = (size - at[0] - cut.width, at[1])
                        reverse_out.alpha_composite(reverse_cut, reverse_at)
                        mask_out = Image.new("L", (size, size))
                        mask_out.paste(face_mask.crop(reverse_box).resize(cut.size, Image.Resampling.LANCZOS), reverse_at)
                        # Adaptive tier palettes must not change the body when
                        # a sign turns. Replace only the face; retain the exact
                        # mirrored body colors, silhouette and foot baseline.
                        mirrored = finished.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                        readable = Image.composite(_fidelity_finish(reverse_out, fid), mirrored, mask_out)
                        readable.putalpha(mirrored.getchannel("A"))
                        direction = "left" if SOURCE_FACING[mob] > 0 else "right"
                        readable.save(target / f"{mob}{suffix}-frame-{i}-{direction}.png")
                    if mob == "justice-signaler" and i == 0:
                        # Static cast portraits and non-animated consumers use
                        # the same coherent sign as the gameplay frames.
                        finished.save(target / f"{mob}{suffix}.png")
