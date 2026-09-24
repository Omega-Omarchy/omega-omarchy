"""Compile reviewed mob pose sheets into registered, inexpensive runtime frames."""

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

from .mob_animation import MOBS

# Placard face corners in each 627px source cell, clockwise from upper left.
# Text remains deterministic, including the two distinct conversion messages.
SIGN_QUADS = {
    "justice-signaler": (
        ((177,57),(589,163),(546,326),(138,219)),
        ((160,54),(590,157),(547,320),(122,214)),
        ((177,59),(588,172),(547,327),(140,218)),
        ((160,62),(588,174),(541,334),(119,224)),
    ),
    "detractabot": (
        ((225,118),(527,180),(500,272),(202,214)),
        ((194,118),(506,186),(478,271),(177,213)),
        ((226,83),(527,150),(500,239),(204,181)),
        ((204,82),(524,152),(493,233),(182,172)),
    ),
}


def _sign(cell, mob, index, converted, root):
    from .assets import _official_logo_strip, _sign_font
    panel = Image.new("RGBA", (420, 180), (18, 19, 24, 255))
    draw = ImageDraw.Draw(panel)
    if mob == "justice-signaler":
        draw.rectangle((0, 0, 420, 90), fill=(179, 228, 57))
        draw.rectangle((0, 90, 420, 180), fill=(179, 228, 57) if converted else (53, 204, 223))
        draw.text((210, 2), "LINUX", font=_sign_font(75), anchor="mt", fill=(16, 22, 23))
        draw.text((210, 92), "FREEDOM" if converted else "JUSTICE", font=_sign_font(65), anchor="mt", fill=(16, 22, 23))
    else:
        logo = _official_logo_strip(root / "source/branding/omarchy-logo-official.png", (386, 68))
        panel.alpha_composite(logo, (17, 7))
        draw.text((210, 88), "4 LIFE" if converted else "SUCKS", font=_sign_font(67), anchor="mt", fill=(234, 242, 244))
    matrix, values = [], []
    for (x, y), (u, v) in zip(SIGN_QUADS[mob][index], ((0,0),(420,0),(420,180),(0,180))):
        matrix.extend(((x,y,1,0,0,0,-u*x,-u*y), (0,0,0,x,y,1,-v*x,-v*y)))
        values.extend((u,v))
    coeffs = np.linalg.solve(np.array(matrix), np.array(values))
    warped = panel.transform(cell.size, Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)
    return Image.alpha_composite(cell, warped)


def compile_mobs(root: Path):
    from .assets import _fidelity_finish, _green_detractabot_hair
    for mob in sorted(MOBS):
        source_root = root if (root / "source/mob-animation").is_dir() else Path(__file__).resolve().parents[2] / "assets"
        version = 2 if mob == "detractabot" else 1
        sheet = Image.open(source_root / "source/mob-animation" / f"{mob}-v{version}.png").convert("RGBA")
        cell_size = sheet.width // 2
        cells = [sheet.crop(((i % 2) * cell_size, (i // 2) * cell_size,
                             (i % 2 + 1) * cell_size, (i // 2 + 1) * cell_size)) for i in range(4)]
        bounds = [cell.getchannel("A").point(lambda a: 255 if a > 12 else 0).getbbox() for cell in cells]
        # One scale for the complete set, never stretch individual poses to fit.
        extent = max(max(b[2] - b[0], b[3] - b[1]) for b in bounds)
        for converted in (False, True):
            for i, (cell, box) in enumerate(zip(cells, bounds)):
                if mob in SIGN_QUADS:
                    cell = _sign(cell, mob, i, converted, source_root)
                    if mob == "detractabot" and converted:
                        cell = _green_detractabot_hair(cell)
                elif converted and mob not in {"cow", "llama"}:
                    arr = np.array(cell)
                    arr[:, :, 1] = np.minimum(255, arr[:, :, 1].astype(np.int16) + 70)
                    cell = Image.fromarray(arr)
                for fid, size in (("sixteen-bit", 28), ("high", 48), ("ultra", 80)):
                    scale = (size - 2) / extent
                    cut = cell.crop(box)
                    cut = cut.resize((max(1, round(cut.width * scale)), max(1, round(cut.height * scale))), Image.Resampling.LANCZOS)
                    out = Image.new("RGBA", (size, size))
                    at = ((size - cut.width) // 2, size - 1 - cut.height)
                    if mob == "packet-wasp":
                        # Register the thorax, not the changing wing bounds.
                        px, py = ((325,350),(325,375),(325,355),(355,365))[i]
                        at = (round(size / 2 - (px - box[0]) * scale), round(size * .60 - (py - box[1]) * scale))
                    out.alpha_composite(cut, at)
                    target = root / "fidelity" / fid / "enemies"
                    target.mkdir(parents=True, exist_ok=True)
                    suffix = "-converted" if converted else ""
                    _fidelity_finish(out, fid).save(target / f"{mob}{suffix}-frame-{i}.png")
