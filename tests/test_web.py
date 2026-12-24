from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import pytest

from omega_omarchy.web_build import (
    CHARACTER_CONTROLS,
    _encode_web_audio,
    _repair_pygbag_launcher,
    _store_web_archive,
    _replace_directory,
    _split_campaign_assets,
    stage_web,
    _install_web_effects,
    _install_web_score,
)
from omega_omarchy.web_packs import BrowserPacks, PACK_MANIFEST, required_packs, unpack_verified


def test_web_character_tools_can_be_dismissed():
    assert 'id="character-tools-close"' in CHARACTER_CONTROLS
    assert "omega-character-tools-hidden" in CHARACTER_CONTROLS
    assert "Hide custom character tools" in CHARACTER_CONTROLS
    assert "window.omegaCharacterTools" in CHARACTER_CONTROLS
    assert "toggle('omega-character-setup', mode > 0)" in CHARACTER_CONTROLS
    assert "omega-character-setup #canvas{position:absolute" in CHARACTER_CONTROLS
    assert "tools.scrollIntoView" in CHARACTER_CONTROLS
    assert "100vh + 340px" not in CHARACTER_CONTROLS


def test_web_effect_bank_has_all_tiers_without_external_music(tmp_path):
    import json
    (tmp_path / 'index.html').write_text('<html></html>')
    _install_web_effects(tmp_path)
    cues = json.loads((tmp_path / 'effects.json').read_text())
    assert len(cues) == 20 and all(cue['kind'] == 'sfx' for cue in cues.values())
    assert len(list((tmp_path / 'audio').rglob('*.ogg'))) == 60
    assert not list((tmp_path / 'audio').rglob('music'))
    assert (tmp_path / 'effects.js').is_file()
    revision = sha256((tmp_path / "effects.js").read_bytes()).hexdigest()[:16]
    assert f'src="effects.js?v={revision}"' in (tmp_path / "index.html").read_text()


def test_web_output_replacement_refuses_repository_root():
    from omega_omarchy.web_build import ROOT

    with pytest.raises(ValueError, match="unsafe web output"):
        _replace_directory(ROOT)


def test_production_split_keeps_chapter_one_and_hashes_deferred_assets(tmp_path):
    stage = stage_web(tmp_path / "omega-omarchy")
    packs = tmp_path / "packs"
    score = json.loads((stage / "assets/audio/score.json").read_text())
    assert not (stage / "assets/audio/score").exists()
    _install_web_score(tmp_path)
    for track in score.values():
        path = tmp_path / "audio" / track["file"]
        external = path.with_stem(f"{path.stem}-{track['sha256']}")
        assert sha256(external.read_bytes()).hexdigest() == track["sha256"]
    catalog = _split_campaign_assets(stage, packs)
    assert set(catalog) == {"cow", "wilderness", "front", "garden", "singularity", "goliath",
                            "credits-roll", "cast-sixteen-bit", "cast-high", "cast-ultra"}
    assert json.loads((stage / "omega_omarchy" / PACK_MANIFEST).read_text()) == catalog
    assert (stage / "assets/fidelity/ultra/bg/corrupted/parallax-0.png").is_file()
    assert not (stage / "assets/fidelity/ultra/bg/goliath/parallax-0.png").exists()
    assert not list((stage / "assets/audio").glob("*/music/credits-*.ogg"))
    for record in catalog.values():
        archive = tmp_path / record["file"]
        data = archive.read_bytes()
        assert record["bytes"] == len(data)
        assert record["sha256"] == sha256(data).hexdigest()
        assert archive.name.endswith(f"-{record['sha256']}.zip")
    with ZipFile(tmp_path / catalog["goliath"]["file"]) as archive:
        assert "assets/fidelity/ultra/bg/goliath/parallax-0.png" in archive.namelist()


def test_only_the_selected_scene_requests_packs():
    sim = SimpleNamespace(scene="stage-map", world=object(), active_palette="corrupted",
                          level_intro_target=3, audio_fidelity="high")
    assert required_packs(sim) == ()
    sim.scene = "level-intro"
    assert required_packs(sim) == ("garden",)
    sim.scene = "ending"
    assert required_packs(sim) == ("cast-high", "credits-roll")
    sim.scene = "chapter-credits"
    assert required_packs(sim) == ("credits-roll",)
    sim.scene, sim.active_palette = "action", "cow"
    sim.secret_return_map, sim.chapter_map_palettes = 0, ["wilderness", "cow"]
    assert required_packs(sim) == ("cow", "wilderness")


def test_pack_download_can_retry_and_reuses_a_mounted_chapter(tmp_path):
    payload = BytesIO()
    with ZipFile(payload, "w") as archive:
        archive.writestr("assets/fidelity/ultra/bg/garden/parallax-0.png", b"garden")
    data = payload.getvalue()
    statuses, requests, states = [], [], {}

    def download(key, url, path, retry):
        requests.append((url, retry))
        states[key] = 1 if retry else -1
        if retry:
            Path(path).write_bytes(data)

    sim = SimpleNamespace(scene="level-intro", world=object(), level_intro_target=3)
    record = {"file": "packs/test.zip", "sha256": sha256(data).hexdigest()}
    packs = BrowserPacks({"garden": record}, tmp_path, download, states.get, lambda *status: statuses.append(status))
    assert packs.poll(sim)
    assert packs.poll(sim) and statuses[-1][1]
    assert packs.poll(sim, retry=True)
    assert not packs.poll(sim)
    assert not packs.poll(sim)
    assert requests == [("packs/test.zip", False), ("packs/test.zip", True)]
    assert (tmp_path / "assets/fidelity/ultra/bg/garden/parallax-0.png").read_bytes() == b"garden"
    assert statuses[-1] == ("", False)


def test_pack_rejects_wrong_hash_before_extracting(tmp_path):
    payload = BytesIO()
    with ZipFile(payload, "w") as archive:
        archive.writestr("assets/should-not-exist", b"wrong bytes")
    payload.seek(0)
    with pytest.raises(ValueError, match="checksum mismatch"):
        unpack_verified(payload, tmp_path, "0" * 64)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("rehearsal", [False, True])
def test_web_stage_contains_authoritative_runtime_and_bounded_art(tmp_path, rehearsal):
    stage = stage_web(tmp_path / "omega-omarchy", seed="browser-seed", rehearsal=rehearsal)
    source = (stage / "main.py").read_text(encoding="utf-8")

    if rehearsal:
        assert "await run_browser_rehearsal()" in source
        assert "await run_game_async(" not in source
    else:
        assert "await run_game_async(seed='browser-seed')" in source
        assert "run_browser_rehearsal" not in source
    assert "import pygame" in source
    assert (stage / "omega_omarchy" / "sim.py").is_file()
    assert (stage / "omega_omarchy" / "render.py").is_file()
    assert (stage / "omega_omarchy" / "feedback.py").is_file()
    assert (stage / "assets/ui/feedback.html").is_file()
    assert (stage / "assets/ui/social/goliath-profile.png").is_file()
    assert not (stage / "omega_omarchy" / "assets.py").exists()
    assert not (stage / "omega_omarchy" / "mob_art.py").exists()
    assert (stage / "omega_omarchy" / "mob_animation.py").is_file()
    assert not (stage / "omega_omarchy" / "character_build.py").exists()
    assert (stage / "omega_omarchy" / "character_pack.py").is_file()
    assert (stage / "assets/character-creation/agent-kit.zip").is_file()
    for character in ("omarch-king", "omarch-queen", "gingerbread-man"):
        assert (stage / "assets/character-packs" / character / "manifest.json").is_file()
        assert (stage / "assets/character-packs" / character / "ultra/prologue-transfer.png").is_file()
    assert not (stage / "omega_omarchy" / "audio_build.py").exists()
    assert not (stage / "omega_omarchy" / "credits_build.py").exists()
    assert (stage / "omega_omarchy/data/credits.json").is_file()
    assert (stage / "assets/ui/credits/credits-sans.otf").is_file()
    for name in ("DejaVuSansMono.ttf", "DejaVuSansMono-Bold.ttf", "DEJAVU-LICENSE.txt"):
        assert (stage / "assets/ui" / name).is_file()
    assert (stage / "assets/audio/ultra/music/credits-roll.ogg").is_file()
    assert not (stage / "omega_omarchy" / "music_diagnostic.py").exists()
    assert not (stage / "assets" / "source").exists()
    assert (stage / "assets" / "audio" / "audio-manifest.json").is_file()
    for fidelity in ("sixteen-bit", "high", "ultra"):
        assert (stage / "assets/fidelity" / fidelity / "enemies/cache-gremlin-frame-3.png").is_file()
        backgrounds = stage / "assets" / "fidelity" / fidelity / "bg"
        assert {path.name for path in backgrounds.iterdir()} == {
            "corrupted", "cow", "wilderness", "front", "garden", "singularity", "goliath"
        }
        assert all((backgrounds / palette / "parallax-0.png").is_file()
                   for palette in ("wilderness", "front", "garden", "singularity", "goliath"))
        tiles = backgrounds.with_name("tiles")
        for role in ("ground", "deck"):
            expected = {path.name for path in backgrounds.iterdir()}
            if role == "deck":
                expected.update(("timber", "alloy"))
            assert {path.name.partition("_")[0] for path in tiles.glob(f"*_{role}-atlas.png")} == expected
        assert all((tiles / f"{material}_L.png").is_file() for material in ("timber", "alloy"))


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is a web-build prerequisite")
def test_web_audio_is_transcoded_to_browser_safe_ogg(tmp_path):
    stage = stage_web(tmp_path / "omega-omarchy")
    _encode_web_audio(stage)
    audio = stage / "assets" / "audio"

    assert not list(audio.rglob("*.wav"))
    assert not list(audio.rglob("*.flac"))
    encoded = sorted(audio.rglob("*.ogg"))
    assert encoded
    assert all(path.read_bytes().startswith(b"OggS") for path in encoded)
    for fidelity in ("sixteen-bit", "high", "ultra"):
        assert (audio / fidelity / "music" / "credits-theme.ogg").is_file()


def test_launcher_workarounds_are_explicit_and_archive_is_stored(tmp_path):
    built = tmp_path / "web"
    built.mkdir()
    (built / "index.html").write_text(
        '<html><script src="https://pygame-web.github.io/cdn/0.9.3//browserfs.min.js"></script>\n'
        "appdir.mkdir()\n"
        "    # unpack filesystem from compressed archive into work dir\n"
        "    if platform.window.location.host.find('.itch.zone')>0:\n"
        "    # preloader will change to work dir and prepend it to sys.path\n"
        "    # wait preloading complete : that includes images and wasm compilation of bundled modules\n"
        "    await shell.source(main, callback=ui_callback)\n"
        '    platform.window.infobox.style.display = "none"\n'
        "        platform.window.infobox.innerText = msg\n"
        "#7f7f7f background-color:powderblue;\n"
        "position: fixed; /* center relative to viewport */\n"
        "background: green;\n            color: blue;\n"
        '    infobox.style.left = left + "px";\n'
        '    infobox.style.top = top + "px";\n'
        '<div id="infobox">Loading, please wait ...</div>\n'
        "</html>",
        encoding="utf-8",
    )
    apk = built / "omega-omarchy.apk"
    with ZipFile(apk, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("assets/main.py", "print('ok')")
    (built / "omega-omarchy.tar.gz").write_bytes(b"redundant")

    _store_web_archive(apk)
    _repair_pygbag_launcher(built)

    with ZipFile(apk) as archive:
        entries = archive.infolist()
        assert {entry.compress_type for entry in entries} == {ZIP_STORED}
        assert {entry.date_time for entry in entries} == {(2024, 1, 1, 0, 0, 0)}
        assert {entry.create_system for entry in entries} == {3}
    html = (built / "index.html").read_text(encoding="utf-8")
    assert html.startswith("<script>if (matchMedia('(hover: none) and (pointer: coarse)')")
    assert 'location.replace(\'/?nomobile=1\');</script>\n<script src="browserfs.min.js"></script>' in html
    assert "github.io/cdn/0.9.3//browserfs.min.js" not in html
    assert 'await aio.pep0723.pip_install("pygame")' in html
    assert "exec(compile(main.read_text()" in html
    assert "if True:  # the build replaces this with a stored ZIP" in html
    assert 'id="infobox-build"' in html
    assert "Omega Omarchy" in html
    assert "Loading Omega Omarchy..." in html
    assert "Press Enter to continue" in html
    assert 'src="data:image/png;base64,' in html
    assert "__OMEGA_WORDMARK__" not in html
    assert 'platform.window.infobox.style.display = "none"' not in html
    assert "omegaLoadingReady" in html and "omegaLoadingDismiss" in html
    assert '(document.getElementById("infobox-msg") or platform.window.infobox).innerText' in html
    assert "inset:0!important" in html
    assert "prefers-reduced-motion:reduce" in html
    assert not (built / "omega-omarchy.tar.gz").exists()
    assert (built / "browserfs.min.js").stat().st_size > 200_000
    assert (built / "BROWSERFS-LICENSE.txt").is_file()
