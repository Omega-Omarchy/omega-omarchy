"""Write the reproducible art brief and API prompt set for the environment overhaul."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets/source/rendered/overhaul-v1"
THEMES = {
    "corrupted": "a vast abandoned computation cathedral: oxidized bronze, basalt masonry, blackened iron, bundled conduits, patinated access plates, cool cyan lamps and restrained chartreuse circuitry",
    "wilderness": "an overgrown package wilderness: mossy slate, weathered freight masonry, timber braces, tangled roots, fern-filled loading ruins, amber windows and green energy veins",
    "front": "a macro-scale computer-hardware frontier: multilayer dark teal circuit boards, copper conductors, ceramic sockets, heat-sink fins, braided cables and electric cyan indicator lights",
    "garden": "an immaculate but forbidding walled conservatory: ivory ceramic, jade glass, antique bronze joinery, architectural planters, purple wisteria and precise green status lights",
    "singularity": "an impossible gravity-engine cavern: obsidian machinery, amethyst crystal seams, curved bronze ribs, black glass, suspended machinery and restrained violet energy",
    "goliath": "a monumental authoritarian machine city: black alloy, worn red industrial armor, massive fortified server blocks, fractured basalt, precise vermilion data lights and molten-orange seams",
    "cow": "a secret enchanted night pasture: mossy fieldstone, rich soil, gnarled roots, carved wooden fence posts, warm barn lanterns, bioluminescent grasses and subtle chartreuse crystal flecks",
}
STYLE = (
    "Production art for Omega Omarchy, a side-scrolling platform adventure. "
    "Premium modeled pre-rendered game art, elaborate tangible construction and layered materials, "
    "sharp silhouette hierarchy, convincing bevels and weathering, directional cinematic lighting. "
    "Design large readable forms that retain material detail when reduced to a 960x540 game view. "
    "No characters, creatures, words, letters, numbers, logos, HUD, border, watermark or baked checkerboard. "
)


def prompts():
    result = []
    for palette, theme in THEMES.items():
        common = STYLE + "Art direction: " + theme + ". "
        for role in ("ground", "deck", "base", "far", "mid", "near"):
            if role == "ground":
                spec = (
                    "One opaque seamless structural material macrotexture, flat orthographic FRONT elevation, "
                    "filling the entire canvas edge to edge with solid load-bearing material. "
                    "Show an irregular continuous wall/cross-section with roughly eight broad material bays "
                    "across and four deep, varied large slabs, recessed mechanisms, embedded small cables, "
                    "cracks, layered stone/metal and restrained energy seams appropriate to this chapter. "
                    "Its left/right and top/bottom edges must join seamlessly. No repeating boxed tile borders, "
                    "no grids, no separate sprite cells, no perspective floor, no sky, no empty margins. "
                    "Larger structural patterns should cross where a tile boundary might fall. "
                    "Keep most values mid-dark, with narrow controlled highlights, not bright noise."
                )
            elif role == "deck":
                spec = (
                    "One opaque material strip for a continuous suspended platform, flat orthographic FRONT "
                    "elevation, filling the canvas edge to edge. The uppermost 12 percent is a continuous "
                    "clearly walkable horizontal beveled lip; below it show layered support ribs, detailed "
                    "brackets, inlaid material and wiring appropriate to this chapter. Left/right edges join "
                    "seamlessly. Continuous connected geometry without gaps or transparent padding. Eight "
                    "varied manufactured/support bays across the image. No perspective floor or scene, "
                    "no legs extending beyond the frame, no repeated bright green rails."
                )
            elif role == "base":
                spec = (
                    "A complete opaque panoramic environmental backdrop, view horizontally across a vast "
                    "side-scrolling world, with real spatial depth and several different distant architectural "
                    "landmarks. Distant backdrop only: no nearby foreground objects or playable platforms. "
                    "Large quiet shadow regions behind the middle and bottom third where the player travels; "
                    "restrained highlights near the upper third. Vary the skyline and structural rhythm across "
                    "the full width. No dominant central portal, sun, moon or repeated focal landmark. "
                    "No fake transparency. Finished detail from edge to edge."
                )
            else:
                depth = {
                    "far": "a distant continuous skyline of small complete structures, muted cool values, intricate but low-contrast silhouette",
                    "mid": "three separated groups of medium-scale structures with exposed machinery, clear dimensional support, medium contrast",
                    "near": "two separated large detailed framing structures low at the left and right, stronger material contrast, broad empty space at center",
                }[role]
                spec = (
                    "A single parallax cutout plane: " + depth + ". "
                    "Side-on architectural elevation, not a perspective landscape. Keep every structure fully "
                    "contained, grounded near the bottom, with at least five percent empty safety margin on "
                    "all four edges. No playable terrain or deck crossing the center. All empty sky and spaces "
                    "between structures are one perfectly flat pure magenta #FF00FF chroma background; "
                    "no gradients, haze, shadows, texture or reflection in the magenta. Subject materials must "
                    "contain no magenta. Do not draw a checkerboard. The plane must layer over other art "
                    "without a rectangular matte or clipped building."
                )
            result.append({"id": f"{palette}-{role}", "palette": palette, "role": role,
                           "prompt": common + spec})
    return result


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    records = prompts()
    (DEST / "prompts.json").write_text(json.dumps(records, indent=2) + "\n")
    (DEST / "pilot.json").write_text(json.dumps([records[0]["prompt"]], indent=2) + "\n")
    (DEST / "batch.json").write_text(json.dumps([r["prompt"] for r in records[1:]], indent=2) + "\n")
    print(f"Prepared {len(records)} source-image briefs, including one material pilot.")


if __name__ == "__main__":
    main()
