"""Collect CLI results into review sheets; adopt only explicitly reviewed IDs."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil

from PIL import Image, ImageDraw, ImageFont, ImageOps
from omega_omarchy.environment_art import parallax_plane

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "assets/source/rendered/overhaul-v1"


def candidates(state_path: Path):
    prompts = json.loads((ART / "prompts.json").read_text())
    state = json.loads(state_path.read_text())
    if state["prompts"] != [record["prompt"] for record in prompts[1:]]:
        raise ValueError("Batch prompts do not match this environment brief.")
    result = {}
    pilots = sorted((ART / "pilot").glob("*.png"))
    if len(pilots) == 1:
        result[prompts[0]["id"]] = (prompts[0], pilots[0])
    for raw_index, completion in state["completed"].items():
        record = prompts[int(raw_index) + 1]
        path = Path(completion["path"])
        if not path.is_file():
            raise ValueError(f"A collected image is missing: {record['id']}")
        result[record["id"]] = (record, path)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--review-dir", type=Path, required=True)
    parser.add_argument("--accept", nargs="*", default=[])
    args = parser.parse_args()
    found = candidates(args.state)
    args.review_dir.mkdir(parents=True, exist_ok=True)
    font = ImageFont.load_default(size=18)
    for palette in sorted({r[0]["palette"] for r in found.values()}):
        items = [(r, p) for r, p in found.values() if r["palette"] == palette]
        items.sort(key=lambda pair: ("ground", "deck", "base", "far", "mid", "near").index(pair[0]["role"]))
        sheet = Image.new("RGB", (1152, 750), "#10151f")
        draw = ImageDraw.Draw(sheet)
        for index, (record, path) in enumerate(items):
            thumb = ImageOps.contain(Image.open(path).convert("RGB"), (380, 214))
            x, y = index % 3 * 384, index // 3 * 250
            sheet.paste(thumb, (x, y + 28))
            draw.text((x + 6, y + 4), record["id"], fill="#d2e4bd", font=font)
            if record["role"] in ("far", "mid", "near"):
                try:
                    plane = parallax_plane(path, (320, 180), ("far", "mid", "near").index(record["role"]) + 1)
                except ValueError as error:
                    draw.text((x + 6, 514), str(error).split(":")[0], fill="#fd9c91", font=font)
                else:
                    preview = ImageOps.contain(plane, (380, 214))
                    sheet.paste(preview, (x, 528), preview)
                    draw.text((x + 6, 504), f"{record['role']} after keying", fill="#d2e4bd", font=font)
        sheet.save(args.review_dir / f"{palette}.jpg", quality=94)
    manifest = json.loads((ART / "accepted.json").read_text()) if (ART / "accepted.json").is_file() else {
        "version": 1, "palettes": {}, "sources": {}}
    for identity in args.accept:
        if identity not in found:
            raise ValueError(f"Image is not available for acceptance: {identity}")
        record, path = found[identity]
        target = ART / "accepted" / f"{identity}-v1.png"
        target.parent.mkdir(exist_ok=True)
        if target.exists() and target.read_bytes() != path.read_bytes():
            raise FileExistsError(f"Refusing to replace a different accepted master: {identity}")
        if not target.exists():
            shutil.copyfile(path, target)
        relative = str(target.relative_to(ART))
        manifest["palettes"].setdefault(record["palette"], {})[record["role"]] = relative
        manifest["sources"][relative] = hashlib.sha256(target.read_bytes()).hexdigest()
    if args.accept:
        # Drop hashes for replaced candidate paths, retaining accepted sources only.
        used = {v for roles in manifest["palettes"].values() for v in roles.values()}
        manifest["sources"] = {k: v for k, v in manifest["sources"].items() if k in used}
        (ART / "accepted.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Available for visual review: {len(found)}/42; accepted this run: {len(args.accept)}.")


if __name__ == "__main__":
    main()
