# Omega Omarchy environment overhaul

The game uses new parallax art, terrain and deck materials for Corrupted
Install, Package Wilderness, Distro Front, Walled Garden, Singularity, Goliath
and the Cow Level. Native and workshop builds cover the entire campaign. The
standard browser build covers Chapter 1 and the Cow Level.

The [accepted source manifest](../../../assets/source/rendered/overhaul-v1/accepted.json)
records 43 masters and checksums. They include the 4K pilot and 41 completed
batch results, plus a separate 2048×1152 ladder sheet. I used the installed
OpenAI Images CLI for all generation. Its receipts report 566,014 output
tokens and $8.77509 in output charges. Total input charges are unknown.
The [exact prompts](../../../assets/source/rendered/overhaul-v1/prompts.json)
and [ladder prompt](../../../assets/source/rendered/overhaul-v1/traversal-props.json)
are alongside the sources.

Ground patterns span sixteen tiles horizontally. Fixed decks, lift cabs,
ladder crossings, and the Cow Level return portal use matching materials.
The walkable lip of each deck sits at the top of its tile. Background planes
are graded by depth to keep playable surfaces distinct from the scenery.
The Walled Garden and Cow Level use new ladders. Boss gates use textured
rails and retain their state indicator.

## Review evidence

- [Before](before-scroll/receipt.json) and [after](final-scroll/receipt.json)
  contain matched captures and renderer measurements across all seven
  areas and three graphics settings. Both use the same renderer and world
  fixture. Canvas sizes are 320×180, 640×360 and 960×540. Ultra scroll
  medians were 1.79–2.70 ms before and 2.34–2.83 ms after in this native
  sample. The maximum scene p95 was 4.64 ms in the final run. These are
  warm render times on one host.
- [Campaign result](campaign/result.json) records an automated input
  play-through from the installation through the full prologue, six
  chapters, Goliath, cast and credits. It returned to the map with 73,851
  input/load records, five successful chapter-result save/reloads and one
  Walled Garden recovery. [Inputs](campaign/inputs.json) and
  [rendered captures](campaign/frames/) are retained for reproduction.
- Browser keyboard play verified [Chapter 1](browser-chapter-one.jpg),
  [landing on a raised deck](browser-new-platform.jpg) and the
  [Cow Level](browser-cow.jpg). The Cow Level was opened with the
  development shortcut. The final bundle removed duplicate legacy atlas
  copies. [Package verification](web-package.json) records its size and
  confirms that production artwork matches the tested runtime assets.
- [Asset and runtime suite](final-tests.txt) passed 141 checks.
  [Final runtime rerun](final-runtime-tests.txt) passed 110 overlapping
  checks after the final packaging change. The compiled-art audit checked
  all 105 parallax layers and material atlases for tier sizes and alpha.

Local preview on port 8865 at `/environment-overhaul-final/`.
