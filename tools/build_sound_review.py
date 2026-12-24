"""Build a small listening page from the game's actual committed effect files."""
from pathlib import Path
import argparse
import json
import shutil


ROOT = Path(__file__).resolve().parents[1]
GROUPS = {
    "Platformer movement and discoveries": ["jump", "double-jump", "land", "collect", "logo", "cow-reveal"],
    "Action, machinery and warnings": ["enemy-alert", "laser-charge", "laser-fire", "voice-wave", "cannon", "bomb", "hit", "damage", "block-break", "portal"],
    "RPG allies and victories": ["convert", "boss-defeat"],
    "Menus": ["ui", "ui-confirm"],
}


def build(out: Path) -> Path:
    audio_root = ROOT / "assets/audio"
    manifest = json.loads((audio_root / "audio-manifest.json").read_text())
    cues = {key: value for key, value in manifest["cues"].items() if value["kind"] == "sfx"}
    out.mkdir(parents=True, exist_ok=True)
    for cue in cues.values():
        for relative in cue["files"].values():
            target = out / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(audio_root / relative, target)
    payload = json.dumps({"cues": cues, "groups": GROUPS}).replace("<", "\\u003c")
    html = '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Omega Omarchy · Sound review</title>
<style>
body{background:#14151e;color:#c0caf5;font:16px/1.6 system-ui;margin:0;padding:32px;max-width:1050px;margin-inline:auto}
h1{color:#9ece6a;margin-bottom:0}h2{font-size:21px;color:#7dcfff;margin-top:32px}p{max-width:820px}
label,select,button{font:inherit}select,button{background:#262a3b;color:#c0caf5;border:1px solid #515a74;border-radius:8px;padding:9px 13px}
button{cursor:pointer}button:hover,button:focus-visible{border-color:#9ece6a;color:#9ece6a}.cues{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:9px}
.cues button{text-align:left}small{display:block;color:#a0a6bd;font-size:12px}audio{width:min(500px,100%);display:block;margin:16px 0}
.controls{position:sticky;top:0;background:#14151efa;padding:12px 0;z-index:2}#now{color:#e0af68;min-height:26px}a{color:#9ece6a}
</style>
<h1>Omega Omarchy · Sound review</h1>
<p>Original cues shaped around the playful platforming, punchy action, and musical rewards of classic console games. These are the game's actual effects, at their in-game default gain. Music is being developed separately in CatchyTune.</p>
<div class="controls"><label for="tier">Audio quality </label><select id="tier"><option value="ultra">Ultra</option><option value="high">High</option><option value="sixteen-bit">16-bit</option></select>
<button id="stop">Stop</button><audio id="preview" controls preload="none"></audio><div id="now" role="status">Choose an effect or play a family.</div></div>
<main id="families"></main><p><a href="../play/?review=6">Play the updated game</a> · F10 during play jumps to the Cow Level for testing.</p>
<script>
const data=__DATA__, player=document.getElementById('preview'), tier=document.getElementById('tier'), now=document.getElementById('now');
let queue=[], timer;
function stop(){clearTimeout(timer);queue=[];player.pause();player.currentTime=0;}
function play(id){const cue=data.cues[id];player.src=cue.files[tier.value];player.volume=.8*(cue.bus==='ui'?.75:.8)*cue.gain;now.textContent=cue.caption+' · '+tier.options[tier.selectedIndex].text;player.play().catch(()=>{now.textContent='Press play to hear this effect.';});}
function next(){if(queue.length)play(queue.shift());}
player.addEventListener('ended',()=>{timer=setTimeout(next,400);});
document.getElementById('stop').onclick=()=>{stop();now.textContent='Stopped.';};tier.onchange=()=>{stop();now.textContent='Quality changed. Choose an effect.';};
for(const [title,ids] of Object.entries(data.groups)){const section=document.createElement('section'),heading=document.createElement('h2'),all=document.createElement('button'),grid=document.createElement('div');heading.textContent=title;all.textContent='Play this family';all.onclick=()=>{stop();queue=[...ids];next();};grid.className='cues';
for(const id of ids){const button=document.createElement('button'),small=document.createElement('small');button.textContent=data.cues[id].caption;small.textContent=id;button.append(small);button.onclick=()=>{stop();play(id);};grid.append(button);}
section.append(heading,all,grid);document.getElementById('families').append(section);}
</script></html>'''.replace("__DATA__", payload)
    target = out / "index.html"
    target.write_text(html)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist/sound-review")
    print(build(parser.parse_args().out))
