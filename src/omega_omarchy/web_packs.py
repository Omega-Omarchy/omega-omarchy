"""Load browser campaign archives before the simulation enters their scenes."""

from hashlib import file_digest
import json
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile

from .campaign import CAMPAIGN_ROSTER

PACK_MANIFEST = "campaign-packs.json"
PACK_LABELS = {chapter.palette: chapter.name for chapter in CAMPAIGN_ROSTER}
PACK_LABELS["cow"] = "the Cow Level"


def required_packs(sim):
    scene = sim.scene
    if scene == "ending":
        return (f"cast-{sim.audio_fidelity}", "credits-roll")
    if scene in {"credits", "chapter-credits"}:
        return ("credits-roll",)
    if sim.world is None or scene in {"installer", "prologue", "stage-map", "oligarchy"}:
        return ()
    if scene == "appeal":
        return (sim.appeal.game.active_palette,)
    if scene == "level-intro":
        return (CAMPAIGN_ROSTER[sim.level_intro_target].palette,)
    palette = sim.active_palette
    if palette == "cow" and 0 <= sim.secret_return_map < len(sim.chapter_map_palettes):
        return (palette, sim.chapter_map_palettes[sim.secret_return_map])
    return (palette,)


def unpack_verified(source, root: Path, digest: str) -> None:
    if file_digest(source, "sha256").hexdigest() != digest:
        raise ValueError("Campaign archive checksum mismatch")
    source.seek(0)
    with ZipFile(source) as archive:
        for member in archive.namelist():
            path = PurePosixPath(member)
            if not path.parts or path.parts[0] != "assets" or ".." in path.parts or "\\" in member:
                raise ValueError("Invalid campaign archive path")
        archive.extractall(root)


class BrowserPacks:
    def __init__(self, records, root, download, lookup, show):
        self.records = records
        self.root = root
        self.download = download
        self.lookup = lookup
        self.show = show
        self.loaded = set()
        self.pending = set()
        self.failed = set()
        self.blocked = False
        self.status = ("", False)

    @classmethod
    def from_browser(cls):
        import platform

        root = Path(__file__).resolve().parent.parent
        manifest = root / "omega_omarchy" / PACK_MANIFEST
        if not manifest.is_file():
            return None
        return cls(json.loads(manifest.read_text(encoding="utf-8")), root,
                   platform.window.omegaDownloadPack, platform.window.omegaDownloadState,
                   platform.window.omegaPackStatus)

    def _temp(self, key):
        return self.root / f".omega-download-{key}.zip"

    def _mount(self, key):
        temp = self._temp(key)
        try:
            with temp.open("rb") as source:
                unpack_verified(source, self.root, self.records[key]["sha256"])
        except (BadZipFile, OSError, ValueError, RuntimeError) as exc:
            print(f"[omega-web] {key} pack failed: {exc!r}")
            self.failed.add(key)
        else:
            self.loaded.add(key)
        finally:
            temp.unlink(missing_ok=True)

    def poll(self, sim, *, retry=False):
        for key in tuple(self.pending):
            state = int(self.lookup(key))
            if state == 0:
                continue
            self.pending.remove(key)
            if state > 0:
                self._mount(key)
            else:
                self.failed.add(key)
        missing = [key for key in dict.fromkeys(required_packs(sim))
                   if key in self.records and key not in self.loaded]
        failed = None
        for key in missing:
            if key in self.pending:
                continue
            if key in self.failed and not retry:
                failed = key
                continue
            self.download(key, self.records[key]["file"], str(self._temp(key)), key in self.failed)
            self.pending.add(key)
            self.failed.discard(key)
        self.blocked = bool(missing)
        key = failed or (missing[0] if missing else "")
        label = PACK_LABELS.get(key, "the credits" if key else "")
        status = (label, failed is not None)
        if self.status != status:
            self.status = status
            self.show(*status)
        return self.blocked
