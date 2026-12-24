# Environment overhaul source kit

The art brief and exact image-generation prompts are in `prompts.json`.
`pilot.json` and `batch.json` are CLI-ready prompt arrays. Generation uses the
user's installed `openai-images` CLI with `gpt-image-2.5-sunburst`, `quality=max`,
and 3840×2160 PNG output. API keys and resumable account/job state are not part
of this directory.

The accepted set has six source roles for each of seven palettes:

- `ground`: a continuous structural material pattern, with detail spanning tiles.
- `deck`: a connected platform face and walkable upper lip.
- `base`: the opaque deepest environment backdrop.
- `far`, `mid`, `near`: separate architecture planes delivered with alpha or a magenta matte.

`accepted.json` is the source of truth for reviewed masters and their SHA-256
hashes. An image-generation request or completed download does not constitute
acceptance. `tools/review_generated_environments.py` builds review sheets and
copies selected masters into `accepted/`. Unaccepted outputs are not consumed
by the asset compiler.

The offline compiler in `environment_art.py` produces all three existing
resolution tiers. Ground uses a 16×9 material atlas, platforms use twelve
connected bays, and exposed terrain edges receive a readable cached bevel.
The atlas cells keep their world coordinates; they are not randomly flipped.
Fidelity, canvas dimensions, tile dimensions, collision and generated terrain
remain independent of this presentation work.

Background planes are separately keyed, fitted and positioned for depth. The
deepest plane overscans for slow horizontal drift; extracted foreground planes
retain their complete subjects and open spaces. Metadata is regenerated after
compilation so the runtime can retain its cropped/opaque blitting paths.

The 43 masters include the 42 environment plates and one 2048×1152 ladder
sheet for the Walled Garden and Cow Level. Its exact prompt is in
`traversal-props.json`. The API CLI reported 566,014 output tokens and
$8.77509 in output charges for these requests.
