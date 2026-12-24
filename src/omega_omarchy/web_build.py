"""Stage and package the authoritative pygame game for WebAssembly."""

from __future__ import annotations

import os
import base64
from contextlib import contextmanager
from hashlib import file_digest
import json
from html import escape
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryFile
import time
import zipfile

from . import DEFAULT_PLAY_SEED
from .campaign import CAMPAIGN_ROSTER
from .runtime_assets import asset_dir
from .terrain_visuals import TRAVERSAL_MATERIALS
from .web_packs import PACK_MANIFEST

ROOT = Path(__file__).resolve().parents[2]
RUNTIME_ASSET_DIRS = ("audio", "bosses", "characters", "items", "tiles", "ui", "character-packs", "character-creation")
WEB_BACKGROUNDS = (*dict.fromkeys(chapter.palette for chapter in CAMPAIGN_ROSTER), "cow")
WEB_ASSET_INDEX = "asset-index.json"
CHARACTER_CONTROLS = '''
<style>
html,body{overflow:hidden!important;min-height:100vh}
#canvas{position:fixed!important;inset:0!important;margin:auto!important;width:100vw!important;height:100vh!important;object-fit:contain;background:#000}
html.omega-character-setup:not(.omega-character-tools-hidden){overflow-y:auto!important}
html.omega-character-setup:not(.omega-character-tools-hidden) body{overflow-y:visible!important;overflow-x:clip!important}
html.omega-character-setup #canvas{position:absolute!important}
#character-tools{display:none;position:absolute;top:100vh;left:0;right:0;z-index:10;box-sizing:border-box}
html.omega-character-setup:not(.omega-character-tools-hidden) #character-tools{display:block}
#character-tools-close{position:absolute;top:8px;right:10px;width:32px;height:32px;border:0;border-radius:8px;background:#2a2e3f;color:#c0caf5;font:22px/1 system-ui;cursor:pointer}
#character-tools-close:hover{background:#414868}
</style>
<section id="character-tools" aria-label="Custom characters" style="max-width:850px;margin:20px auto;padding:18px;text-align:left;font:16px system-ui;color:#c0caf5;background:#1a1b26;border:1px solid #414868;border-radius:12px">
<button type="button" id="character-tools-close" aria-label="Hide custom character tools">×</button>
<strong>Make the protagonist yours.</strong>
<p>Choose David, The Omarch King, or The Omarch Queen during setup. For a custom character, give the agent kit to your image-capable agent, then import its finished ZIP.</p>
<a href="character-agent-kit.zip" download style="color:#9ece6a">Download agent kit</a>
<label style="margin-left:24px;color:#7dcfff">Import character ZIP <input id="character-import" type="file" accept=".zip,application/zip" style="display:block;margin-top:12px"></label>
<p id="character-import-status" role="status">Imports stay in this browser. Keep a copy of your ZIP.</p>
</section>
<script>
// Returning focus to play restores its full viewport after using import tools.
// SDL captures wheel/keyboard scrolling, so the canvas itself must restore it.
const gameCanvas = document.getElementById('canvas');
gameCanvas.addEventListener('focus', () => window.scrollTo(0, 0));
gameCanvas.addEventListener('pointerdown', () => window.scrollTo(0, 0));
// Let SDL receive the credit shortcuts instead of browser fullscreen/devtools.
window.addEventListener('keydown', (event) => {
  if (document.activeElement === gameCanvas && (event.key === 'F11' || event.key === 'F12')) {
    event.preventDefault();
  }
}, {capture: true});
window.omegaLocalDate = () => {
  const day = new Date();
  return (day.getMonth() + 1) * 100 + day.getDate();
};
window.omegaCharacterImport = '';
window.omegaCharacterImportStatus = '';
(function () {
  const tools = document.getElementById('character-tools');
  const close = document.getElementById('character-tools-close');
  window.omegaCharacterTools = mode => {
    const root = document.documentElement;
    root.classList.toggle('omega-character-setup', mode > 0);
    root.classList.remove('omega-character-tools-hidden');
    if (mode === 2) tools.scrollIntoView({block: 'end'});
    else window.scrollTo(0, 0);
  };
  close.addEventListener('click', () => {
    document.documentElement.classList.add('omega-character-tools-hidden');
    window.scrollTo(0, 0);
    if (gameCanvas) gameCanvas.focus();
  });
})();
document.getElementById('character-import').addEventListener('change', function () {
  const file = this.files[0];
  if (!file) return;
  if (file.size > 4194304) { window.omegaCharacterImportStatus = 'Choose a character ZIP under 4 MiB.'; return; }
  window.omegaCharacterImportStatus = 'Reading character ZIP…';
  const reader = new FileReader();
  reader.onload = () => {
    window.omegaCharacterImport = String(reader.result).split(',')[1];
    window.omegaCharacterImportStatus = 'Validating character; start the game if it has not loaded yet…';
  };
  reader.onerror = () => { window.omegaCharacterImportStatus = 'Could not read the ZIP.'; };
  reader.readAsDataURL(file);
  this.value = '';
});
setInterval(() => {
  if (window.omegaCharacterImportStatus) document.getElementById('character-import-status').textContent = window.omegaCharacterImportStatus;
}, 250);
</script>
'''
WEB_MAIN = '''"""Omega Omarchy WebAssembly entry point; generated by ./scripts/omega web."""

import asyncio
import pygame  # pygbag preloader marker; runtime code also imports pygame

from omega_omarchy.app import run_game_async


async def main():
    try:
        await run_game_async(seed=__SEED__)
    except Exception:
        import traceback
        from platform import window
        window.console.error(traceback.format_exc())
        window.omegaLoadingError()
        window.omegaCharacterImportStatus = "The game could not start. Reload the page; the browser console has details."
        raise


asyncio.run(main())
'''


def _replace_directory(dest: Path) -> None:
    resolved = dest.resolve()
    protected = {Path("/"), Path.home().resolve(), ROOT.resolve(), ROOT.parent.resolve()}
    if resolved in protected or dest.is_symlink():
        raise ValueError(f"refusing to replace unsafe web output directory: {dest}")
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)


def _replace_required(source: str, old: str, new: str, *, label: str) -> str:
    if old not in source:
        raise RuntimeError(f"pygbag launcher changed: missing {label}")
    return source.replace(old, new, 1)


def stage_web(stage: Path, *, seed: str = DEFAULT_PLAY_SEED, character_packs: tuple[Path, ...] = (), rehearsal: bool = False) -> Path:
    """Stage all campaign runtime assets without the source masters."""

    stage = Path(stage)
    _replace_directory(stage)
    package_source = ROOT / "src" / "omega_omarchy"
    shutil.copytree(
        package_source,
        stage / "omega_omarchy",
        ignore=shutil.ignore_patterns(
            "level_editor.py",
            "__pycache__",
            "*.pyc",
            "assets.py",
            "environment_art.py",
            "character_build.py",
            "refinement_art.py",
            "mob_art.py",
            "audio_build.py",
            "credits_build.py",
            "chiptune.py",
            "music_diagnostic.py",
            "spritekit.py",
            "cli.py",
            "web_build.py",
            "__main__.py",
        ),
    )
    try:
        revision = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = "unknown"
    (stage / "omega_omarchy" / "_build_revision.py").write_text(
        f'REVISION = "{revision}"\n',
        encoding="utf-8",
    )
    runtime_assets = stage / "assets"
    runtime_assets.mkdir()
    source_assets = asset_dir()
    for name in RUNTIME_ASSET_DIRS:
        shutil.copytree(source_assets / name, runtime_assets / name)
    # Only the small score index goes inside the bootstrap. Browsers fetch
    # individual recordings alongside the effects, as their scenes start.
    shutil.rmtree(runtime_assets / "audio" / "score")
    from .character_pack import validate_pack as validate_character

    for pack in character_packs:
        record = validate_character(pack)
        target = runtime_assets / "character-packs" / record["id"]
        if target.exists():
            raise ValueError(f"Character id already bundled: {record['id']}")
        target.mkdir()
        for relative in ["manifest.json", *record["files"]]:
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pack / relative, destination)
    playable_materials = set(WEB_BACKGROUNDS).union(TRAVERSAL_MATERIALS)

    def outside_playable_atlases(_directory, filenames):
        return {
            name for name in filenames
            if name.endswith("-atlas.png") and name.partition("_")[0] not in playable_materials
        }

    for fidelity in ("sixteen-bit", "high", "ultra"):
        source_fidelity = source_assets / "fidelity" / fidelity
        dest_fidelity = runtime_assets / "fidelity" / fidelity
        for name in ("bosses", "characters", "effects", "enemies", "items", "ui"):
            shutil.copytree(source_fidelity / name, dest_fidelity / name)
        shutil.copytree(source_fidelity / "tiles", dest_fidelity / "tiles",
                        ignore=outside_playable_atlases)
        for palette in WEB_BACKGROUNDS:
            shutil.copytree(
                source_fidelity / "bg" / palette,
                dest_fidelity / "bg" / palette,
            )
    icon = source_assets / "ui" / "omega-omarchy-icon-256.png"
    shutil.copyfile(icon, stage / "favicon.png")
    entry = WEB_MAIN.replace("__SEED__", repr(str(seed)))
    if rehearsal:
        entry = entry.replace("from omega_omarchy.app import run_game_async", "from omega_omarchy.rehearsal import run_browser_rehearsal")
        entry = entry.replace(f"await run_game_async(seed={str(seed)!r})", "await run_browser_rehearsal()")
    (stage / "main.py").write_text(entry, encoding="utf-8")
    return stage


def _normalize_mtimes(root: Path) -> None:
    """Keep the packaged archive stable across contributor machines."""

    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "1704067200"))
    for path in sorted(root.rglob("*")):
        if path.is_file():
            os.utime(path, (epoch, epoch))


def _archive_timestamp() -> tuple[int, int, int, int, int, int]:
    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "1704067200"))
    return time.gmtime(epoch)[:6]


def _encode_web_audio(stage: Path) -> None:
    """Install browser-safe Ogg cues and reject accidental source masters."""

    dest = stage / "assets" / "audio"
    source_audio = asset_dir() / "audio"
    ffmpeg = None
    for source in sorted(dest.glob("*.wav")):
        target = source.with_suffix(".ogg")
        committed = source_audio / target.name
        if committed.is_file():
            shutil.copyfile(committed, target)
            source.unlink()
            continue
        if ffmpeg is None:
            ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:
            raise RuntimeError("web packaging requires ffmpeg for browser-safe audio")
        process = subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(source),
                "-map_metadata",
                "-1",
                "-fflags",
                "+bitexact",
                "-flags:a",
                "+bitexact",
                "-codec:a",
                "libvorbis",
                "-q:a",
                "5",
                str(target),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if process.returncode:
            raise RuntimeError(f"could not encode {source.name}: {process.stderr.strip()}")
        source.unlink()
    # Tiered runtime files are committed Oggs. Never let a new source/master
    # format quietly inflate or break the browser package.
    forbidden = sorted(
        path for path in dest.rglob("*") if path.is_file() and path.suffix.lower() in {".wav", ".flac", ".mp4"}
    )
    if forbidden:
        names = ", ".join(path.relative_to(dest).as_posix() for path in forbidden[:5])
        raise RuntimeError(f"browser audio contains non-runtime masters: {names}")


def _store_web_archive(apk: Path) -> None:
    """Rewrite the pygbag archive as a stored ZIP with stable metadata.

    PNG and Ogg assets barely shrink under a second compression pass, while
    inflating hundreds of entries in CPython/WebAssembly can stall startup.
    Rebuilding ZipInfo (instead of copying pygbag's) keeps the bytes stable
    across encoder hosts so ``git diff -- assets dist/web`` can pass in CI.
    """

    stamp = _archive_timestamp()
    replacement = apk.with_suffix(".stored.apk")
    with zipfile.ZipFile(apk, "r") as source, zipfile.ZipFile(
        replacement, "w", compression=zipfile.ZIP_STORED
    ) as target:
        for member in sorted(source.infolist(), key=lambda item: item.filename):
            payload = source.read(member.filename)
            info = zipfile.ZipInfo(filename=member.filename, date_time=stamp)
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            directory = member.is_dir() or member.filename.endswith("/")
            info.external_attr = (0o755 if directory else 0o644) << 16
            target.writestr(info, payload)
    replacement.replace(apk)


def _publish_archive(path: Path, packs: Path, key: str) -> dict:
    with path.open("rb") as source:
        digest = file_digest(source, "sha256").hexdigest()
    target = packs / f"{key}-{digest}.zip"
    shutil.move(path, target)
    return {"file": f"packs/{target.name}", "sha256": digest, "bytes": target.stat().st_size}


@contextmanager
def open_game_archive(game: Path):
    """Flatten a production build for local diagnostic entry points."""
    index = game / WEB_ASSET_INDEX
    if not index.is_file():
        with zipfile.ZipFile(game / "omega-omarchy.apk") as source:
            yield source, "omega-omarchy.apk"
        return
    records = json.loads(index.read_text(encoding="utf-8"))
    bootstrap = records["bootstrap"]["file"]
    with TemporaryFile() as merged:
        with zipfile.ZipFile(merged, "w", zipfile.ZIP_STORED) as output:
            with zipfile.ZipFile(game / bootstrap) as source:
                for member in source.namelist():
                    if member != f"assets/omega_omarchy/{PACK_MANIFEST}":
                        output.writestr(member, source.read(member))
            for record in records["packs"].values():
                with zipfile.ZipFile(game / record["file"]) as source:
                    for member in source.namelist():
                        output.writestr(f"assets/{member}", source.read(member))
        with zipfile.ZipFile(merged) as source:
            yield source, bootstrap


def _split_campaign_assets(stage: Path, packs: Path) -> dict:
    packs.mkdir(parents=True, exist_ok=True)
    assets = stage / "assets"
    groups = {}
    for palette in WEB_BACKGROUNDS[1:]:
        groups[palette] = [*sorted((assets / "tiles").glob(f"{palette}_*"))]
        for fidelity in ("sixteen-bit", "high", "ultra"):
            tier = assets / "fidelity" / fidelity
            groups[palette].extend((tier / "bg" / palette).glob("*"))
            groups[palette].extend((tier / "tiles").glob(f"{palette}_*"))
    for fidelity in ("sixteen-bit", "high", "ultra"):
        music = assets / "audio" / fidelity / "music"
        groups[f"cast-{fidelity}"] = [music / "credits-theme.ogg"]
        # Web AudioManager already uses the smaller roll stream on all tiers.
        if fidelity == "sixteen-bit":
            groups["credits-roll"] = [music / "credits-roll.ogg"]
        else:
            (music / "credits-roll.ogg").unlink()
    records = {}
    for key, files in groups.items():
        temporary = packs / f"{key}.tmp"
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_STORED) as archive:
            for path in sorted(files):
                info = zipfile.ZipInfo(path.relative_to(stage).as_posix(), _archive_timestamp())
                info.external_attr = 0o644 << 16
                archive.writestr(info, path.read_bytes())
                path.unlink()
        records[key] = _publish_archive(temporary, packs, key)
    (stage / "omega_omarchy" / PACK_MANIFEST).write_text(json.dumps(records, sort_keys=True), encoding="utf-8")
    return records


def _repair_pygbag_launcher(built: Path, bootstrap: str = "omega-omarchy.apk") -> None:
    """Pin BrowserFS, select the fast stored archive, and theme startup.

    pygbag 0.9.3's default template refers to a BrowserFS URL that currently
    returns 404. Loading the pinned compatible script before pythons.js avoids
    the upstream startup stall and keeps the workaround visible and removable.
    """

    vendor = ROOT / "vendor" / "browserfs-1.4.3"
    shutil.copyfile(vendor / "browserfs.min.js", built / "browserfs.min.js")
    shutil.copyfile(vendor / "LICENSE", built / "BROWSERFS-LICENSE.txt")
    index = built / "index.html"
    html = index.read_text(encoding="utf-8")
    # A touch-primary device (no attached mouse/trackpad) can't play; sending
    # it into the ~60MB WebAssembly download just to hit unplayable input is
    # worse than not starting at all. This runs before anything else on the
    # page, including BrowserFS, so the redirect wins the race with pygbag's
    # loader script. The landing page shows the actual explanation.
    mobile_gate = (
        "<script>if (matchMedia('(hover: none) and (pointer: coarse)').matches"
        " || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent))"
        " location.replace('/?nomobile=1');</script>\n"
    )
    early_loader = mobile_gate + '<script src="browserfs.min.js"></script>\n'
    if not html.startswith(early_loader):
        html = early_loader + html
    html, browserfs_replacements = re.subn(
        r'<script src="https://pygame-web\.github\.io/[^\"]+/browserfs\.min\.js"></script>',
        "<!-- BrowserFS is pinned and loaded before the WebAssembly runtime. -->",
        html,
    )
    if browserfs_replacements != 1:
        raise RuntimeError("pygbag launcher changed: expected one BrowserFS reference")
    html = _replace_required(
        html,
        "if platform.window.location.host.find('.itch.zone')>0:",
        "if True:  # the build replaces this with a stored ZIP",
        label="archive selection",
    )
    html = _replace_required(
        html, "appdir.mkdir()", "appdir.mkdir(exist_ok=True)", label="app directory creation"
    )
    html = _replace_required(
        html,
        "    # unpack filesystem from compressed archive into work dir",
        '    platform.window.console.log("[omega-web] unpack start")\n\n'
        "    # unpack filesystem from compressed archive into work dir",
        label="unpack milestone",
    )
    html = _replace_required(
        html,
        "    # preloader will change to work dir and prepend it to sys.path",
        '    platform.window.console.log("[omega-web] unpack complete")\n\n'
        "    # preloader will change to work dir and prepend it to sys.path",
        label="preloader call",
    )
    html = _replace_required(
        html,
        "    # wait preloading complete : that includes images and wasm compilation of bundled modules",
        '    platform.window.console.log("[omega-web] preloader started")\n\n'
        "    # wait preloading complete : that includes images and wasm compilation of bundled modules",
        label="preloader wait",
    )
    html = _replace_required(
        html,
        "    await shell.source(main, callback=ui_callback)",
        '    platform.window.console.log("[omega-web] application start")\n'
        "    import aio.pep0723\n"
        '    await aio.pep0723.pip_install("pygame")\n'
        '    platform.window.console.log("[omega-web] pygame ready")\n'
        '    namespace = {"__name__": "__main__", "__file__": str(main)}\n'
        '    exec(compile(main.read_text(), str(main), "exec"), namespace)',
        label="application loader",
    )
    html = html.replace('#7f7f7f', '#0e0e14').replace(
        "background-color:powderblue;", "background-color:#0e0e14;"
    )
    html = html.replace(
        "background: green;\n            color: blue;",
        "background: #1a1b26;\n            color: #b9f27c;\n            border: 1px solid #9ece6a;",
    )
    from .release import release_label

    splash = (asset_dir() / "ui" / "loading.html").read_text(encoding="utf-8")
    logo = base64.b64encode((asset_dir() / "ui" / "omarchy-wordmark.png").read_bytes()).decode("ascii")
    splash = splash.replace("__OMEGA_WORDMARK__", "data:image/png;base64," + logo)
    splash = splash.replace("__OMEGA_BUILD__", escape(release_label()))
    html = _replace_required(
        html, '<div id="infobox">Loading, please wait ...</div>', splash,
        label="branded startup screen",
    )
    # The default template hides its banner as soon as the async app is
    # scheduled. Keep ours until assets are ready AND the player confirms.
    html = _replace_required(
        html, '    platform.window.infobox.style.display = "none"',
        '    # The game owns the startup screen and its continue prompt.',
        label="startup handoff",
    )
    html = html.replace(
        "platform.window.infobox.innerText = ",
        '(document.getElementById("infobox-msg") or platform.window.infobox).innerText = ',
    )
    html = html.replace('f"installing {pkg}"', '"Getting things ready..."')
    index.write_text(html.replace("omega-omarchy.apk", bootstrap), encoding="utf-8")
    tarball = built / "omega-omarchy.tar.gz"
    if tarball.exists():
        tarball.unlink()


def build_web(dest: Path, *, seed: str = DEFAULT_PLAY_SEED, character_packs: tuple[Path, ...] = (),
              rehearsal: bool = False, stage_dir: Path | None = None) -> Path:
    """Build the game, or a development-only player for disposable drafts."""

    from .credits_build import build_credits

    dest = Path(dest)
    stage = Path(stage_dir) if stage_dir is not None else ROOT / "build" / "web-stage" / "omega-omarchy"
    stage_web(stage, seed=seed, character_packs=character_packs, rehearsal=rehearsal)
    build_credits(target=stage / "omega_omarchy/data/credits.json")
    _encode_web_audio(stage)
    packs = stage / "build" / "campaign-packs"
    catalog = {} if rehearsal else _split_campaign_assets(stage, packs)
    _normalize_mtimes(stage)
    command = [
        sys.executable,
        "-m",
        "pygbag",
        "--build",
        "--no_opt",
        "--ume_block",
        "0",
        "--can_close",
        "1" if rehearsal else "0",
        "--width",
        "1280",
        "--height",
        "720",
        "--app_name",
        "Omega Omarchy",
        "--package",
        "org.omarchy.omega",
        "--title",
        "Omega Omarchy",
        "--icon",
        str(stage / "favicon.png"),
        str(stage),
    ]
    try:
        process = subprocess.run(
            command, cwd=ROOT, check=False, capture_output=True, text=True
        )
        if process.returncode:
            detail = (process.stdout + process.stderr)[-6000:]
            raise RuntimeError(detail.strip())
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(
            "web packaging failed; install requirements/ci.txt and retry ./scripts/omega web"
        ) from exc
    built = stage / "build" / "web"
    if not (built / "index.html").is_file() or not (built / "omega-omarchy.apk").is_file():
        raise RuntimeError("pygbag did not produce the expected web application")
    archive = built / "omega-omarchy.apk"
    _store_web_archive(archive)
    if rehearsal:
        _repair_pygbag_launcher(built)
    else:
        shutil.move(packs, built / "packs")
        bootstrap = _publish_archive(archive, built / "packs", "bootstrap")
        (built / WEB_ASSET_INDEX).write_text(
            json.dumps({"bootstrap": bootstrap, "packs": catalog}, sort_keys=True) + "\n", encoding="utf-8",
        )
        _repair_pygbag_launcher(built, bootstrap["file"])
    _replace_directory(dest)
    shutil.copytree(built, dest, dirs_exist_ok=True)
    shutil.copyfile(asset_dir() / "character-creation/agent-kit.zip", dest / "character-agent-kit.zip")
    shutil.copyfile(asset_dir() / "ui" / "DejaVuSansMono.ttf", dest / "feedback-font.ttf")
    shutil.copyfile(asset_dir() / "ui" / "DEJAVU-LICENSE.txt", dest / "feedback-font-LICENSE.txt")
    _install_web_effects(dest)
    _install_web_score(dest)
    with (dest / "index.html").open("a", encoding="utf-8") as page:
        page.write((ROOT / "tools/level-editor/play-controls.html").read_text() if rehearsal else CHARACTER_CONTROLS)
        page.write((asset_dir() / "ui" / "feedback.html").read_text())
        if not rehearsal:
            page.write((asset_dir() / "ui" / "pack-loading.html").read_text())
    shutil.copyfile(stage / "favicon.png", dest / "omega-omarchy-icon.png")
    (dest / "README.txt").write_text(
        ("DEVELOPMENT ONLY: workshop draft player. Do not deploy this directory.\n" if rehearsal
         else "Omega Omarchy browser alpha: the authoritative simulation and renderer.\n") +
        "Serve this directory over HTTP; opening index.html as a file will not work.\n" +
        ("It contains all campaign art for draft play.\n" if rehearsal else
         "Chapter 1 is bundled. Later chapters, the Cow Level and ending music load on demand.\n") +
        "The launcher downloads the pinned pygbag 0.9.3 WebAssembly runtime.\n",
        encoding="utf-8",
    )
    return dest


def _install_web_score(dest: Path) -> None:
    audio = asset_dir() / "audio"
    catalog = json.loads((audio / "score.json").read_text(encoding="utf-8"))
    for track in catalog.values():
        source = audio / track["file"]
        with source.open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        if digest != track["sha256"]:
            raise ValueError(f"Stale score digest for {source.name}")
        target = dest / "audio" / track["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target.with_stem(f"{target.stem}-{digest}"))


def _install_web_effects(dest: Path) -> None:
    """Expose the small effect bank to Web Audio before the WASM game starts."""
    audio = asset_dir() / "audio"
    manifest = json.loads((audio / "audio-manifest.json").read_text())
    effects = {key: value for key, value in manifest["cues"].items() if value["kind"] == "sfx"}
    for cue in effects.values():
        for relative in cue["files"].values():
            target = dest / "audio" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(audio / relative, target)
    (dest / "effects.json").write_text(json.dumps(effects, sort_keys=True), encoding="utf-8")
    shutil.copyfile(asset_dir() / "ui" / "effects.js", dest / "effects.js")
    # A cached pre-score bridge has no scoreVolume() or score(). Couple the
    # script URL to its contents so a newly loaded game gets the matching API.
    with (dest / "effects.js").open("rb") as script:
        revision = file_digest(script, "sha256").hexdigest()[:16]
    with (dest / "index.html").open("a", encoding="utf-8") as page:
        page.write(f'\n<script src="effects.js?v={revision}"></script>\n')
