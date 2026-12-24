"""Disposable workshop play sessions and bounded, deterministic input replays.

The simulation is the real GameSim. Only persistence is disabled here; physics,
combat, editing, hoists and the renderer use the ordinary game paths.
"""

from copy import deepcopy
from dataclasses import asdict, fields, replace
import json

from .canonical import sha256_json
from .campaign import CAMPAIGN_ROSTER
from .generation import SealedWorld
from .identity import GENERATOR_VERSION, WorldIdentity
from .physics import InputState
from .sim import GameSim

FORMAT = "omega-rehearsal-v1"
MAX_TICKS = 60 * 60 * 15
INPUTS = tuple(field.name for field in fields(InputState))
STATE_DECIMALS = 9


class DraftGameSim(GameSim):
    @property
    def chapter_continue_hint(self) -> str:
        return "RETURN TO THE WORKSHOP TO CHOOSE ANOTHER MAP"

    def _continue_development_chapters(self):
        self.messages.append("Return to the workshop to choose another map.")
        self.note("ui")

    def save_to_disk(self):
        self.messages.append("Draft play: saves are disabled.")

    def load_from_disk(self):
        self.messages.append("Draft play: loading saves is disabled.")

    def export_omega_code(self):
        self.messages.append("Export this draft from the workshop.")

    def _reroll_world(self):
        self.messages.append("Return to the workshop to choose another map.")


def checked_draft(record, draft):
    """Check a draft against its original geometry, including protected cells."""
    if not isinstance(record, dict) or not isinstance(draft, dict):
        raise ValueError("Expected a draft and its original map.")
    chapter = record["chapter"]
    base, rows = chapter["tiles"], draft.get("tiles")
    if (draft.get("format") != "omega-level-draft-v1"
            or draft.get("generatorVersion") != GENERATOR_VERSION
            or draft.get("baseDigest") != sha256_json(base)
            or draft.get("seed") != record.get("seed")
            or draft.get("chapterId") != chapter.get("chapterId")):
        raise ValueError("Draft identity differs from this map or generator.")
    if chapter.get("chapterId") not in {spec.id for spec in CAMPAIGN_ROSTER} or chapter.get("maps"):
        raise ValueError("Play draft supports campaign chapters with a single playfield.")
    if (not isinstance(rows, list) or len(rows) != len(base)
            or not 5 <= len(rows) <= 160 or not 8 <= len(base[0]) <= 640
            or any(not isinstance(row, str) or len(row) != len(base[0])
                   or set(row) - set(".#=L+MDBOEXSCPH^!GNWIK") for row in rows)):
        raise ValueError("Draft dimensions or tile types differ from this map.")
    for before, after in zip(base, rows):
        for old, new in zip(before, after):
            if old != new and (old in "SX!K" or new in "SX!K"):
                raise ValueError("Draft changes a protected anchor.")
    return list(rows)


def state_record(sim):
    appeal = sim.appeal
    return {"tick": sim.tick, "scene": sim.scene,
                        "passport": sim.passport, "stageCursor": sim.stage_cursor,
                        "appeal": None if not appeal else {
                            "phase": appeal.phase, "elapsed": appeal.elapsed,
                            "intermission": appeal.intermission, "recovery": appeal.recovery,
                            "remaining": appeal.remaining,
                            "seals": appeal.seals, "strikes": appeal.strikes,
                            "court": state_record(appeal.game)},
                        "body": asdict(sim.body) if sim.body else None,
                        "tiles": sim.tiles, "entities": [asdict(e) for e in sim.entities],
                        "camera": [sim.cam_x, sim.cam_y],
                        "combat": sim.combat.to_record() if sim.combat else None,
                        "battleQueue": sim.battle_queue, "battleDelay": sim.battle_delay_ticks,
                        "projectiles": sim.projectiles, "enemyProjectiles": sim.enemy_projectiles,
                        "editOps": sim.edit_ops, "raceTicks": sim.job.timer,
                        "progress": sim.progress_record()}


def state_digest(sim):
    return sha256_json(normalized_state(state_record(sim)))


def normalized_state(value):
    """Ignore sub-nanopixel native/wasm libm noise, not gameplay differences.

    This applies only to transient replay state. World/fixture/content identity
    remains byte-exact and uses the normal canonical serializer unchanged.
    """
    if isinstance(value, float):
        rounded = round(value, STATE_DECIMALS)
        return 0.0 if rounded == 0 else rounded
    if isinstance(value, dict):
        return {key: normalized_state(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalized_state(item) for item in value]
    return value


def first_state_difference(expected, actual, path=""):
    """Small, local diagnostic for a failed workshop replay."""
    if expected == actual:
        return ""
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(set(expected) | set(actual)):
            result = first_state_difference(expected.get(key), actual.get(key), f"{path}.{key}".lstrip("."))
            if result:
                return result
    elif isinstance(expected, list) and isinstance(actual, list) and len(expected) == len(actual):
        for index, (left, right) in enumerate(zip(expected, actual)):
            result = first_state_difference(left, right, f"{path}[{index}]")
            if result:
                return result
    return f"{path}: expected {str(expected)[:60]}, got {str(actual)[:60]}"


class Rehearsal:
    def __init__(self, payload):
        if not isinstance(payload, dict) or payload.get("format") != FORMAT:
            raise ValueError("Unsupported rehearsal format.")
        self.fixture = deepcopy(payload["fixture"])
        record, draft = self.fixture["record"], self.fixture["draft"]
        rows = checked_draft(record, draft)
        self.identity = sha256_json(self.fixture)
        if payload.get("fixtureDigest", self.identity) != self.identity:
            raise ValueError("Replay fixture digest does not match.")
        identity = WorldIdentity.from_record(record["worldIdentity"])
        if identity.generator_version != GENERATOR_VERSION:
            raise ValueError("Rebuild the workshop for this generator version.")
        chapter = deepcopy(record["chapter"])
        chapter["tiles"] = rows
        chapter_index = next(i for i, spec in enumerate(CAMPAIGN_ROSTER) if spec.id == chapter["chapterId"])
        chapters = deepcopy(record.get("worldChapters") or [record["chapter"]])
        if (chapter_index >= len(chapters) or chapters[chapter_index].get("chapterId") != chapter["chapterId"]
                or chapters[chapter_index].get("tiles") != record["chapter"]["tiles"]):
            raise ValueError("This campaign draft needs its original world context.")
        chapters[chapter_index] = chapter
        settings = deepcopy(record.get("settings") or {})
        settings.update(limitlessEnabled=False)
        quality = self.fixture.get("quality", settings.get("quality") or "high")
        if quality not in {"sixteen-bit", "high", "ultra"}:
            raise ValueError("Unknown draft detail setting.")
        settings["quality"] = quality
        self.sim = DraftGameSim.new(identity.seed)
        self.sim.world = SealedWorld(identity, chapters, {}, deepcopy(record.get("character") or {}), settings)
        self.sim.settings = settings
        from .presentation import apply_presentation, migrate_quality
        self.sim.quality = str(settings.get("quality") or "high")
        self.sim.settings = apply_presentation(settings, quality=self.sim.quality)
        self.sim.fidelity, self.sim.display = migrate_quality(self.sim.quality, self.sim.settings)
        self.sim._restore_audio()
        self.sim._restore_accessibility()
        self.sim._load_chapter(chapter_index)
        self.sim.scene = "action"
        start = self.fixture.get("start", "spawn")
        if start in {"hoist", "boss"}:
            self.sim.dev_warp(start)
        elif start == "construction":
            ascents = chapter.get("upperTraversal", {}).get("ascents", [])
            if not ascents:
                raise ValueError("This map has no construction ascent.")
            x, y = ascents[0]["trigger"]
            self.sim.body = replace(self.sim.body, x=x * 16 + 3, y=(y + 1) * 16 - self.sim.body.height)
            self.sim._snap_camera()
        elif start == "workshop":
            from .chapter_design import workshop_layout
            section = next((s for s in chapter["placements"] if s["route"] == "workshop"), None)
            if section is None:
                raise ValueError("This map has no workshop encounter.")
            x, y = workshop_layout(section, len(rows) - 4)["pickup"]
            self.sim.body = replace(self.sim.body, x=(x - 2) * 16, y=(y + 1) * 16 - self.sim.body.height)
            self.sim._snap_camera()
        elif start == "underpass":
            from .chapter_design import underpass_layout
            section = next((s for s in chapter["placements"] if s["route"] == "underpass"), None)
            if section is None:
                raise ValueError("This map has no underpass encounter.")
            plan = underpass_layout(section, len(rows) - 4)
            self.sim.body = replace(self.sim.body, x=(plan["roof"][0] - 3) * 16,
                                    y=plan["floor"] * 16 - self.sim.body.height)
            self.sim._snap_camera()
        elif start != "spawn":
            raise ValueError("Unknown draft starting point.")
        self.frames = []
        self.replay = payload.get("inputs")
        if self.replay is not None and (not isinstance(self.replay, list)
                or len(self.replay) > MAX_TICKS
                or any(type(mask) is not int or not 0 <= mask < (1 << len(INPUTS)) for mask in self.replay)):
            raise ValueError("Invalid replay input stream (15 minute limit).")
        self.expected = payload.get("finalDigest")
        self.expected_state = payload.get("finalState")
        self.finished = False

    def input(self, inp):
        if self.finished:
            return None
        if len(self.frames) >= MAX_TICKS or (self.replay is not None and len(self.frames) >= len(self.replay)):
            self.finished = True
            return None
        if self.replay is None and self.sim.scene == "chapter-complete" and self.sim.chapter_complete_ready():
            self.finished = True
            return None
        if self.replay is not None:
            mask = self.replay[len(self.frames)]
            inp = InputState(**{name: bool(mask & (1 << i)) for i, name in enumerate(INPUTS)})
        # The external toolbar owns pause/return; menus can load or reroll a
        # campaign and are deliberately unavailable in this disposable session.
        inp = replace(inp, pause=False)
        self.frames.append(sum(1 << i for i, name in enumerate(INPUTS) if getattr(inp, name)))
        return inp

    def export(self):
        return {"format": FORMAT, "fixture": self.fixture, "fixtureDigest": self.identity,
                "inputs": self.frames, "finalDigest": state_digest(self.sim),
                "stateDecimals": STATE_DECIMALS, "finalState": normalized_state(state_record(self.sim))}

    def browser_input(self, inp):
        from platform import window
        command = str(window.omegaDraftCommand or "")
        window.omegaDraftCommand = ""
        if command == "export":
            window.omegaDraftExport = json.dumps(self.export())
        if command == "replay":
            window.sessionStorage.setItem("omega-workshop-play", json.dumps(self.export()))
            window.location.reload()
            return None
        if bool(window.omegaDraftPaused):
            return None
        result = self.input(inp)
        if len(self.frames) % 30 == 0 or self.finished:
            status = f"{'Replay' if self.replay is not None else 'Recording'} - {len(self.frames) / 60:.1f}s - {self.sim.scene}"
            if self.finished:
                verdict = "no reference state" if self.expected is None else ("state verified" if self.expected == state_digest(self.sim) else "STATE MISMATCH")
                if verdict == "STATE MISMATCH" and isinstance(self.expected_state, dict):
                    verdict += " - " + first_state_difference(normalized_state(self.expected_state), normalized_state(state_record(self.sim)))
                status = ("Replay complete - " + verdict) if self.replay is not None else "Recording complete - export replay or return to editor"
            window.omegaDraftStatus = status
        return result


async def run_browser_rehearsal():
    from platform import window
    from .app import run_game_async
    try:
        payload = json.loads(str(window.sessionStorage.getItem("omega-workshop-play")))
        session = Rehearsal(payload)
        await run_game_async(rehearsal=session)
    except Exception as exc:
        window.omegaDraftStatus = f"Draft could not start: {exc}"
        window.omegaLoadingError()
        raise
