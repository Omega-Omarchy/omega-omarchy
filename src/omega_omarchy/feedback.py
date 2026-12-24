"""Explicit, player-reviewed feedback; no background reporting or save uploads."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import webbrowser

import pygame

from . import __version__
from .physics import TILE, InputState
from .release import revision
from .runtime_assets import asset_dir
from .save import user_data_dir


def shortcut_requested(sim, key: int, modifiers: int = 0) -> bool:
    if key != pygame.K_f:
        return False
    if modifiers & (pygame.KMOD_CTRL | pygame.KMOD_GUI):
        return True
    # Typing a name and capturing a binding must still accept the letter F.
    if sim.scene == "installer" and sim.installer.step == "character":
        return False
    if sim.scene == "remap" and sim.remap_waiting:
        return False
    bindings = (*sim.accessibility.keyboard.values(), *sim.accessibility.keyboard_alternates.values())
    return not any(str(value).casefold() == "f" for value in bindings)


def capture_context(sim, *, rehearsal=False) -> dict:
    """Allowlisted game state only: no names, filesystem paths or full saves."""
    if sim.scene == "appeal":
        appeal = sim.appeal
        result = capture_context(appeal.game, rehearsal=rehearsal)
        result.update(screen="appeal", scene="appeal", map="appeals-court",
                      phase=appeal.phase, seals=appeal.seals, strikes=appeal.strikes,
                      pattern=appeal.decision if appeal.intermission else appeal.pattern.name,
                      responseTicks=appeal.remaining)
        result.pop("mapIndex", None)
        return result
    context = {
        "version": __version__, "build": revision() or "unknown",
        "runtime": "browser" if sys.platform == "emscripten" else "native",
        "capturedUTC": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "screen": sim.scene, "scene": sim.paused_from if sim.scene == "pause" else sim.scene,
        "tick": sim.tick, "draft": bool(rehearsal),
        "detail": sim.fidelity, "display": sim.display,
    }
    if sim.scene == "installer":
        context["installationStep"] = sim.installer.step
        context["seed"] = sim.installer.choices.seed
        if sim.load_slots:
            context["screen"] = "load-save"
        elif sim.calendar and sim.installer.step == "greeter":
            context["calendar"] = sim.calendar.name
    elif sim.scene == "stage-map":
        context.update(screen="passport" if sim.passport else sim.scene, selectedRoute=sim.stage_cursor)
    if sim.world is not None:
        identity = sim.world.identity
        context.update(seed=identity.seed, world=identity.digest(),
                       generator=identity.generator_version, content=identity.content_digest,
                       difficulty=identity.difficulty, movementProfile=identity.accessibility_profile,
                       contentPacks=list(identity.content_pack_ids),
                       chapter=sim.chapter.get("chapterId", ""), chapterIndex=sim.chapter_index,
                       mapIndex=sim.map_index)
        maps = sim.chapter.get("maps") or [{"id": f"{context['chapter']}-main"}]
        if sim.season:
            context.update(event=sim.season.name, souvenirs=sorted(sim.souvenirs))
        if sim.map_index in sim.rest_stops:
            context["restStop"] = list(sim.rest_stops[sim.map_index])
        if sim.map_index == sim.secret_map_index and sim.secret_map_index >= 0:
            context["map"] = "cow-level"
        elif 0 <= sim.map_index < len(maps):
            context["map"] = maps[sim.map_index].get("id", str(sim.map_index))
    if sim.body is not None:
        x, y = sim.body.center
        context["player"] = {"x": round(x, 2), "y": round(y, 2),
                             "tile": [int(x // TILE), int(y // TILE)], "bs": sim.player_bs}
    if sim.tiles:
        context["terrain"] = hashlib.sha256("\n".join(sim.tiles).encode()).hexdigest()
    if sim.scene == "edit":
        context["editCursor"] = list(sim.edit_cursor)
        context["pendingEdits"] = len(sim.edit_ops)
    if sim.combat is not None:
        context["combat"] = {"foe": sim.combat.foe.id, "mode": sim.combat.mode,
                             "round": sim.combat.round_index, "intent": sim.combat.foe_intent}
    if context["scene"] == "prologue":
        context["storyBeat"] = sim.story_beat
        context["storyTicks"] = sim.story_ticks
    if context["scene"] in {"ending", "credits", "chapter-credits"}:
        context["creditsSeconds"] = round(sim.credits_elapsed, 3)
    return context


def screenshot_data(frame) -> str:
    if frame is None:
        return ""
    output = io.BytesIO()
    pygame.image.save(frame, output, "snapshot.png")
    return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def native_report_page(payload: dict, directory: Path | None = None) -> Path:
    folder = directory if directory is not None else user_data_dir() / "feedback"
    folder.mkdir(parents=True, exist_ok=True)
    # Fixed local page avoids accumulating screenshots/seed records on every F.
    path = folder / "current-report.html"
    encoded = json.dumps(payload, ensure_ascii=True).replace("<", "\\u003c")
    source = (asset_dir() / "ui" / "feedback.html").read_text()
    font = base64.b64encode((asset_dir() / "ui" / "DejaVuSansMono.ttf").read_bytes()).decode("ascii")
    source = source.replace('url("feedback-font.ttf")', f'url("data:font/ttf;base64,{font}")')
    source = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Omega Omarchy feedback</title><body style="background:#151923">' + source + '</body></html>'
    path.write_text(source.replace("/*OMEGA_INITIAL*/ null", encoded), encoding="utf-8")
    return path


class FeedbackSession:
    """Application overlay: simulation and its save format never enter a new scene."""

    def __init__(self):
        self.active = False
        self.release_inputs = False
        self.frame = None
        self.payload = None
        self.page = None
        self.notice = ""
        self.reset_clock = False
        self.overlay = None
        self.installer = None
        self.opened_at = 0.0

    def open(self, sim, frame, *, rehearsal=False, screen=None):
        if self.active:
            return
        self.payload = {"context": capture_context(sim, rehearsal=rehearsal),
                        "screenshot": screenshot_data(frame)}
        if screen is not None:
            self.payload["context"]["screen"] = screen
        self.frame = frame.copy() if frame is not None else None
        self.overlay = None
        self.active = True
        self.installer = sim.installer if sim.scene == "installer" else None
        self.opened_at = time.perf_counter()
        self._pause_audio(True)
        if sys.platform == "emscripten":
            from platform import window
            window.omegaFeedbackOpen = json.dumps(self.payload)
        else:
            self.reopen()

    def reopen(self):
        if self.payload is not None:
            try:
                self.page = native_report_page(self.payload)
                opened = webbrowser.open(self.page.as_uri())
                self.notice = "Feedback opened in your browser." if opened else "Open the local feedback page in your browser."
            except (OSError, webbrowser.Error):
                self.notice = "Could not open feedback. Press Enter to try again."
            self.overlay = None

    def close(self):
        if self.active:
            self.active = False
            self.release_inputs = True
            self.reset_clock = True
            if self.installer is not None:
                self.installer.exclude_paused_time(time.perf_counter() - self.opened_at)
            self._pause_audio(False)

    def filter_input(self, inp, *, held_confirm=False):
        # A key held in the form must be released before it controls the game.
        if self.release_inputs:
            if not held_confirm and not any(vars(inp).values()):
                self.release_inputs = False
            return InputState()
        return inp

    def display_frame(self):
        if sys.platform == "emscripten" or self.frame is None:
            return self.frame
        if self.overlay is None:
            self.overlay = self.frame.copy()
            width, height = self.overlay.get_size()
            shade = pygame.Surface((width, height), pygame.SRCALPHA)
            shade.fill((5, 8, 16, 225))
            self.overlay.blit(shade, (0, 0))
            font = pygame.font.Font(str(asset_dir() / "ui" / "DejaVuSansMono.ttf"), max(7, height // 27))
            lines = ("YOUR PLACE IS MARKED", self.notice,
                     "F / Escape: return to game", "Enter: reopen feedback")
            for index, line in enumerate(lines):
                text = font.render(line, True, (184, 221, 149))
                self.overlay.blit(text, ((width - text.get_width()) // 2, height // 2 + (index - 2) * font.get_linesize() * 2))
        return self.overlay

    def poll(self):
        if sys.platform == "emscripten" and self.active:
            from platform import window
            if window.omegaFeedbackResume:
                window.omegaFeedbackResume = False
                self.close()

    @staticmethod
    def _pause_audio(pause):
        if sys.platform == "emscripten":
            from platform import window

            if window.omegaEffectsAvailable:
                window.omegaEffects.pause(pause)
        if pygame.mixer.get_init():
            if pause:
                pygame.mixer.pause()
                pygame.mixer.music.pause()
            else:
                pygame.mixer.unpause()
                pygame.mixer.music.unpause()
