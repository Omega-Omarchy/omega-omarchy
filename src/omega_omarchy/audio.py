"""Tier-independent settings and the semantic runtime audio mixer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

import pygame

from .runtime_assets import asset_dir
from .score import score_level


AUDIO_FIDELITIES = ("sixteen-bit", "high", "ultra")
AUDIO_SETTING_ROWS = (
    "quality",
    "master",
    "music",
    "effects",
    "ui",
    "mute",
    "captions",
    "back",
)
DEFAULT_AUDIO = {
    "masterVolume": 0.80,
    "musicVolume": 0.65,
    "effectsVolume": 0.80,
    "uiVolume": 0.75,
    "muted": False,
    "captions": False,
}
AUDIO_CAPTIONS = {
    "ui": "Menu selection",
    "logo": "Omega signal",
    "jump": "Jump",
    "collect": "Item collected",
    "convert": "Opponent converted",
    "hit": "Impact",
    "bomb": "Logic Bomb thrown",
    "ui-confirm": "Menu confirmed",
    "double-jump": "Double jump",
    "land": "Landed",
    "block-break": "Block broken",
    "damage": "Player hurt",
    "enemy-alert": "Enemy preparing to attack",
    "laser-charge": "Laser charging",
    "laser-fire": "Laser fired",
    "voice-wave": "Voice wave fired",
    "cannon": "Cannon fired",
    "portal": "Portal transfer",
    "cow-reveal": "Secret Cow Level!",
    "boss-defeat": "Boss defeated",
}


def cycle_audio_fidelity(current: str, delta: int) -> str:
    if current not in AUDIO_FIDELITIES:
        current = "ultra"
    return AUDIO_FIDELITIES[(AUDIO_FIDELITIES.index(current) + delta) % len(AUDIO_FIDELITIES)]


def normalize_audio_settings(
    settings: Mapping[str, Any] | None,
    *,
    legacy_fidelity: str | None = None,
) -> dict[str, Any]:
    """Return settings with bounded audio values and one-time legacy migration.

    Old saves inherit their visual fidelity once. Once ``audioFidelity`` exists,
    subsequent visual changes cannot alter the sound selection.
    """

    normalized = dict(settings or {})
    audio_fidelity = str(normalized.get("audioFidelity") or legacy_fidelity or "ultra")
    if audio_fidelity not in AUDIO_FIDELITIES:
        audio_fidelity = legacy_fidelity if legacy_fidelity in AUDIO_FIDELITIES else "ultra"
    normalized["audioFidelity"] = audio_fidelity
    provided = normalized.get("audio")
    audio = dict(provided) if isinstance(provided, Mapping) else {}
    for key, default in DEFAULT_AUDIO.items():
        value = audio.get(key, default)
        if key in {"muted", "captions"}:
            audio[key] = bool(value)
        else:
            try:
                numeric = float(value)
            except (TypeError, ValueError):
                numeric = float(default)
            audio[key] = round(max(0.0, min(1.0, numeric)), 2)
    normalized["audio"] = audio
    return normalized


class AudioManager:
    """Resolve semantic cues into the selected tier without touching gameplay.

    Music is streamed through pygame's music channel, keeping the four-minute
    Ultra track out of decoded RAM. Effects are small and loaded per tier.
    Every public method fails closed when a host has no audio device.
    """

    def __init__(
        self,
        root: Path | None = None,
        *,
        browser: bool = False,
        enabled: bool = True,
    ) -> None:
        self.root = Path(root) if root is not None else asset_dir() / "audio"
        self.browser = browser
        self.unlocked = not browser
        self.available = False
        self.manifest: dict[str, Any] = {}
        self.score: dict[str, dict[str, Any]] = {}
        self._score_level = 1.0
        self._web_score_volume = None
        self.fidelity = "ultra"
        self.settings = normalize_audio_settings({})
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self._effect_preload_attempts: set[str] = set()
        self.active: list[tuple[str, pygame.mixer.Channel, pygame.mixer.Sound]] = []
        self._effect_clock = 0.0
        self._last_effect: dict[str, float] = {}
        self.music_cue = ""
        self.music_path: Path | None = None
        self.music_start_offset = 0.0
        self._music_fading = False
        self._deferred_music = ""
        self._theme_channel: pygame.mixer.Channel | None = None
        self._need_roll_preload = False
        self._roll_preloaded = False
        self._credit_scrub_direction = 0
        self._credit_seek_elapsed = 0.0
        self._credit_seek_pending = False
        self._credit_cast_stream = False
        self._credit_seek_unsupported: set[str] = set()
        self.error = ""
        self._last_settings_ref: Mapping[str, Any] | None = None
        self._last_normalized_settings: dict[str, Any] | None = None
        self._browser_effects = None
        self._browser_effect_settings = None
        if browser and enabled:
            try:
                from platform import window

                if window.omegaEffectsAvailable:
                    self._browser_effects = window.omegaEffects
            except (ImportError, AttributeError):
                pass
        try:
            self.manifest = json.loads((self.root / "audio-manifest.json").read_text(encoding="utf-8"))
            # Shared stereo recordings are independent of the tiered effects and
            # credits build. A missing optional bank must not silence those.
            try:
                catalog = json.loads((self.root / "score.json").read_text(encoding="utf-8"))
                for key, track in catalog.items():
                    self.score[key] = {
                        **track, "kind": "music", "bus": "music", "files": {"ultra": track["file"]},
                    }
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                self.score.clear()
            if enabled:
                if pygame.mixer.get_init() is None:
                    pygame.mixer.init(frequency=44_100, size=-16, channels=2, buffer=768)
                self.available = pygame.mixer.get_init() is not None
        except (OSError, ValueError, pygame.error) as exc:
            self.error = str(exc)
            self.available = False

    def unlock(self) -> None:
        """Allow playback after a browser/user gesture."""

        self.unlocked = True
        if self._browser_effects is not None:
            self._browser_effects.unlock()

    def _cue(self, cue_id: str) -> dict[str, Any] | None:
        if cue_id in self.score:
            return self.score[cue_id]
        cues = self.manifest.get("cues")
        if not isinstance(cues, dict):
            return None
        cue = cues.get(cue_id)
        return cue if isinstance(cue, dict) else None

    def cue_path(self, cue_id: str, fidelity: str | None = None) -> Path | None:
        cue = self._cue(cue_id)
        if cue is None:
            return None
        files = cue.get("files")
        if not isinstance(files, dict):
            return None
        tier = fidelity if fidelity in AUDIO_FIDELITIES else self.fidelity
        if self.browser and cue_id == "credits-roll":
            # The ultra roll is a 13MB decode that stalls WebAssembly on skip.
            candidates = (
                files.get("sixteen-bit"),
                files.get("high"),
                files.get(tier),
                files.get("ultra"),
            )
        else:
            candidates = (files.get(tier), files.get("ultra"), files.get("high"), files.get("sixteen-bit"))
        for relative in dict.fromkeys(candidates):
            if not isinstance(relative, str):
                continue
            path = self.root / relative
            if path.is_file():
                return path
        return None

    def apply_settings(self, settings: Mapping[str, Any]) -> None:
        # update() calls this every frame with the same settings object far
        # more often than a player actually changes a slider; skip redoing
        # the dict copies and per-key rounding when nothing has changed.
        # Holding the reference (not just its id) keeps this safe even if a
        # since-freed object's id were otherwise reused.
        if settings is self._last_settings_ref:
            normalized = self._last_normalized_settings
        else:
            normalized = normalize_audio_settings(settings)
            self._last_settings_ref = settings
            self._last_normalized_settings = normalized
        next_fidelity = str(normalized["audioFidelity"])
        changed = next_fidelity != self.fidelity
        self.settings = normalized
        self.fidelity = next_fidelity
        if changed:
            self.sounds.clear()
            self._effect_preload_attempts.clear()
            if self.music_cue and self.music_cue not in self.score:
                self._play_music(self.music_cue, preserve_position=True)
        self._apply_music_volume()
        self._refresh_effect_voices()
        if self._browser_effects is not None:
            levels = (self.fidelity, self._bus_volume("sfx"), self._bus_volume("ui"))
            if levels != self._browser_effect_settings:
                self._browser_effects.configure(*levels)
                self._browser_effect_settings = levels

    def _refresh_effect_voices(self) -> None:
        # Keep ownership with the Sound, since SDL recycles Channel objects.
        # An old cue must never claim a new sound or the cast's music channel.
        self.active = [(cue, channel, sound) for cue, channel, sound in self.active
                       if channel.get_busy() and channel.get_sound() == sound]
        for cue_id, channel, _sound in self.active:
            cue = self._cue(cue_id) or {}
            channel.set_volume(max(0, min(1, self._bus_volume(str(cue.get("bus") or "sfx")) * float(cue.get("gain", 1)))))

    def _bus_volume(self, bus: str) -> float:
        audio = self.settings["audio"]
        if audio["muted"]:
            return 0.0
        bus_key = {"music": "musicVolume", "ui": "uiVolume"}.get(bus, "effectsVolume")
        return float(audio["masterVolume"]) * float(audio[bus_key])

    def _apply_music_volume(self) -> None:
        if not self.available:
            return
        cue = self._cue(self.music_cue) or {}
        volume = max(0.0, min(1.0, self._bus_volume("music") * float(cue.get("gain", 1.0))))
        if self.music_cue in self.score:
            volume *= self._score_level
            if self._browser_effects is not None:
                if volume != self._web_score_volume:
                    self._browser_effects.scoreVolume(volume)
                    self._web_score_volume = volume
                return
        try:
            pygame.mixer.music.set_volume(volume)
        except pygame.error:
            self.available = False
            return
        if self._theme_channel is not None and not self._music_fading:
            try:
                self._theme_channel.set_volume(volume)
            except pygame.error:
                pass

    def _sound(self, cue_id: str) -> pygame.mixer.Sound | None:
        if cue_id in self.sounds:
            return self.sounds[cue_id]
        path = self.cue_path(cue_id)
        if path is None:
            return None
        try:
            sound = pygame.mixer.Sound(str(path))
        except pygame.error:
            return None
        self.sounds[cue_id] = sound
        return sound

    def play(self, cue_id: str) -> bool:
        if not self.available or not self.unlocked or bool(self.settings["audio"]["muted"]):
            return False
        cue = self._cue(cue_id)
        if cue is None or cue.get("kind") != "sfx":
            return False
        volume = self._bus_volume(str(cue.get("bus") or "sfx")) * float(cue.get("gain", 1))
        if volume <= 0:
            return False
        cooldown = float(cue.get("cooldownMs", 0)) / 1000
        if self._effect_clock - self._last_effect.get(cue_id, -1000) < cooldown:
            return False
        if self._browser_effects is not None:
            result = int(self._browser_effects.play(cue_id, self.fidelity, volume))
            if result >= 0:
                if result:
                    self._last_effect[cue_id] = self._effect_clock
                return bool(result)
        self._refresh_effect_voices()
        if sum(name == cue_id for name, _channel, _sound in self.active) >= int(cue.get("maxVoices", 1)):
            return False
        sound = self._sound(cue_id)
        if sound is None:
            return False
        sound.set_volume(1)
        channel = sound.play()
        if channel is None:
            # Never force SDL to steal an arbitrary voice (possibly music).
            # Only a lower-priority effect owned by this manager may yield.
            quieter = [(index, entry) for index, entry in enumerate(self.active)
                       if int((self._cue(entry[0]) or {}).get("priority", 0)) < int(cue.get("priority", 0))]
            if quieter:
                index, (_name, channel, _sound) = min(quieter, key=lambda pair: int((self._cue(pair[1][0]) or {}).get("priority", 0)))
                channel.stop()
                channel.play(sound)
                self.active.pop(index)
        if channel is None:
            return False
        channel.set_volume(max(0, min(1, volume)))
        self.active.append((cue_id, channel, sound))
        self._last_effect[cue_id] = self._effect_clock
        return True

    def _preload_next_effect(self) -> None:
        """Decode one short effect during menus; never preload long music here."""
        if not self.available:
            return
        if self._browser_effects is not None:
            return  # Its selected-tier buffers decode asynchronously during loading.
        cues = self.manifest.get("cues")
        if not isinstance(cues, dict):
            return
        for cue_id, cue in cues.items():
            if (not isinstance(cue, dict) or cue.get("kind") != "sfx"
                    or cue_id in self.sounds or cue_id in self._effect_preload_attempts):
                continue
            self._effect_preload_attempts.add(cue_id)
            self._sound(cue_id)
            return

    def _stop_theme_channel(self, *, fade_ms: int = 0) -> None:
        channel = self._theme_channel
        if channel is None:
            return
        try:
            if fade_ms > 0:
                # Still fading: keep tracking the channel so a later hard
                # stop (scene transition, next cue) can actually reach it
                # instead of finding a reference we cleared too early.
                channel.fadeout(fade_ms)
                return
            channel.stop()
        except pygame.error:
            pass
        self._theme_channel = None

    def _play_cast_theme(self, path: Path, cue: dict[str, Any]) -> bool:
        """Play Make It Come Alive as a Sound so the roll can preload on music."""

        sound = self._sound("credits-theme")
        if sound is None:
            return False
        self._stop_theme_channel()
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass
        volume = max(0.0, min(1.0, self._bus_volume("music") * float(cue.get("gain", 1.0))))
        try:
            sound.set_volume(volume)
            channel = sound.play()
        except pygame.error:
            return False
        if channel is None:
            return False
        self._theme_channel = channel
        self._credit_cast_stream = False
        self.music_cue = "credits-theme"
        self.music_start_offset = 0.0
        self.music_path = path
        self._need_roll_preload = True
        self._roll_preloaded = False
        self._music_fading = False
        self._deferred_music = ""
        return True

    def _preload_credit_roll(self) -> None:
        path = self.cue_path("credits-roll")
        if path is None:
            self._need_roll_preload = False
            return
        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.load(str(path))
            self._roll_preloaded = True
        except pygame.error as exc:
            self.error = str(exc)
            self._roll_preloaded = False
        self._need_roll_preload = False

    def _play_preloaded_roll(self) -> bool:
        if not self._roll_preloaded:
            return False
        self._stop_theme_channel()
        try:
            pygame.mixer.music.play(loops=0, fade_ms=0)
        except (TypeError, pygame.error):
            try:
                pygame.mixer.music.play(loops=0)
            except pygame.error:
                self._roll_preloaded = False
                return False
        self.music_cue = "credits-roll"
        self.music_start_offset = 0.0
        self.music_path = self.cue_path("credits-roll")
        self._music_fading = False
        self._deferred_music = ""
        self._apply_music_volume()
        return True

    def _play_music(self, cue_id: str, *, preserve_position: bool = False) -> bool:
        if not self.available or not self.unlocked:
            return False
        if self._browser_effects is not None:
            if cue_id in self.score:
                track = self.score[cue_id]
                if self.music_cue and self.music_cue not in self.score:
                    self._stop_music(fade_ms=0)
                self.music_cue = cue_id
                self._web_score_volume = None
                self._apply_music_volume()
                self._browser_effects.score(track["file"], track["sha256"], track["loop"])
                return True
            if self.music_cue in self.score:
                self._stop_music(fade_ms=0)
        path = self.cue_path(cue_id)
        cue = self._cue(cue_id)
        if path is None or cue is None or cue.get("kind") != "music":
            return False
        position = 0.0
        if preserve_position:
            try:
                position = max(
                    0.0,
                    self.music_start_offset + pygame.mixer.music.get_pos() / 1000.0,
                )
            except pygame.error:
                position = 0.0
        try:
            if cue_id == "credits-theme" and self._play_cast_theme(path, cue):
                return True
            if cue_id == "credits-roll" and self._play_preloaded_roll():
                return True
            # SDL_mixer can abort if load() runs while fadeout() is still
            # draining the previous stream (F11/F12 or skip-to-roll).
            try:
                pygame.mixer.music.stop()
            except pygame.error:
                pass
            self._stop_theme_channel()
            self._music_fading = False
            self._roll_preloaded = False
            pygame.mixer.music.load(str(path))
            kwargs: dict[str, Any] = {
                "loops": -1 if bool(cue.get("loop", True)) else 0,
                "fade_ms": 0 if cue_id == "credits-roll" else 45 if cue_id in self.score else 260,
            }
            durations = cue.get("durations") or {}
            duration = float(durations.get(self.fidelity, 0.0)) if isinstance(durations, dict) else 0.0
            if preserve_position and position > 0.05 and duration > 0.2:
                kwargs["start"] = position % duration
            try:
                pygame.mixer.music.play(**kwargs)
            except (TypeError, pygame.error):
                kwargs.pop("start", None)
                pygame.mixer.music.play(**kwargs)
            self.music_start_offset = float(kwargs.get("start", 0.0))
            self.music_cue = cue_id
            self.music_path = path
            self._music_fading = False
            self._apply_music_volume()
            return True
        except pygame.error as exc:
            self.error = str(exc)
            return False

    def _desired_music(self, scene: str, *, in_combat: bool) -> str | None:
        if scene in {"pause", "audio-settings", "items", "remap", "customize", "reroll-confirm"}:
            if self.music_cue == "credits-roll":
                return None
            return self.music_cue or None
        table = self.manifest.get("sceneMusic")
        if isinstance(table, dict):
            value = table.get(scene)
            if isinstance(value, str):
                return value
        return None

    def _stop_music(self, *, fade_ms: int = 260) -> None:
        if self.music_cue in self.score and self._browser_effects is not None:
            self._browser_effects.stopScore()
        elif self.available and self.unlocked:
            try:
                if fade_ms > 0 and not self._music_fading:
                    pygame.mixer.music.fadeout(fade_ms)
                    self._music_fading = True
                else:
                    pygame.mixer.music.stop()
                    self._music_fading = False
            except pygame.error:
                self._music_fading = False
        self._stop_theme_channel(fade_ms=fade_ms if self.music_cue == "credits-theme" else 0)
        self.music_cue = ""
        self.music_path = None
        self.music_start_offset = 0.0
        self._credit_cast_stream = False
        if fade_ms <= 0:
            self._music_fading = False
            self._deferred_music = ""

    def _seek_credit_music(self, position: float) -> bool:
        """Seek the existing Ogg stream; audible slices preview the scrub point.

        The cast normally uses a Sound to leave the roll's stream preloaded.
        On its first scrub only, exchange that channel for a seekable stream.
        Never decode or retain a second full PCM copy for reverse playback.
        """
        if self.music_path is None:
            return False
        key = str(self.music_path)
        if key in self._credit_seek_unsupported:
            return False
        cue = self._cue(self.music_cue) or {}
        duration = float((cue.get("durations") or {}).get(self.fidelity, 0))
        position = max(0.0, position)
        try:
            if self._theme_channel is not None:
                self._stop_theme_channel()
                pygame.mixer.music.stop()
                pygame.mixer.music.load(key)
                self._credit_cast_stream = True
                self._need_roll_preload = self._roll_preloaded = False
            if duration and position >= duration:
                pygame.mixer.music.stop()  # preserve the roll's silent tail
            elif self._music_fading or not pygame.mixer.music.get_busy():
                pygame.mixer.music.play(loops=0, start=position, fade_ms=12)
            else:
                pygame.mixer.music.set_pos(position)
            # get_pos counts time since play(), not time since set_pos().
            self.music_start_offset = position - max(0.0, pygame.mixer.music.get_pos() / 1000)
            self._music_fading = False
            self._apply_music_volume()
            return True
        except (pygame.error, NotImplementedError, TypeError, OSError) as exc:
            self.error = str(exc)
            self._credit_seek_unsupported.add(key)
            return False

    def _sync_credit_scrub(self, position: float | None, direction: int, dt: float) -> None:
        if position is None:
            self._credit_scrub_direction = 0
            self._credit_seek_pending = False
            self._credit_seek_elapsed = 0.0
            return
        changed = direction != self._credit_scrub_direction
        self._credit_seek_pending |= bool(direction or self._credit_scrub_direction)
        self._credit_scrub_direction = direction
        self._credit_seek_elapsed += max(0.0, dt)
        if not self.available or not self.unlocked or self.music_cue not in {"credits-theme", "credits-roll"}:
            return
        if self._credit_seek_pending and (changed or not direction or self._credit_seek_elapsed >= .125):
            # Eight audible previews per second while holding; a direction
            # change or release seeks immediately to the precise visual time.
            self._seek_credit_music(position)
            self._credit_seek_pending = False
            self._credit_seek_elapsed = 0.0
        if self._credit_cast_stream and self.music_cue == "credits-theme":
            from .credits import CAST_THEME_FADE_SECONDS, title_duration
            gain = 1.0 if direction else min(1.0, max(0.0, title_duration() - position) / CAST_THEME_FADE_SECONDS)
            cue = self._cue(self.music_cue) or {}
            # The stream replacement keeps the original end-of-cast fade,
            # and rewinding restores its volume without a blocking fadeout.
            try:
                pygame.mixer.music.set_volume(self._bus_volume("music") * float(cue.get("gain", 1)) * gain)
            except pygame.error:
                self.available = False

    def update(
        self,
        *,
        scene: str,
        in_combat: bool,
        settings: Mapping[str, Any],
        cues: list[str] | tuple[str, ...] = (),
        score: str | None = None,
        music_fade_ms: int | None = None,
        credit_position: float | None = None,
        credit_scrub_direction: int = 0,
        frame_seconds: float = 1 / 60,
    ) -> None:
        self._effect_clock += max(0, frame_seconds)
        self._score_level = score_level(scene, in_combat)
        self.apply_settings(settings)
        if self._need_roll_preload and scene == "ending" and self.unlocked:
            self._preload_credit_roll()
        desired = score if score in self.score else self._desired_music(scene, in_combat=in_combat)
        if desired != "credits-roll" and desired != self._deferred_music:
            self._deferred_music = ""
        if (
            music_fade_ms
            and desired == self.music_cue == "credits-theme"
            and self.available
            and self.unlocked
            and not self._music_fading
            and not credit_scrub_direction
            and not self._credit_scrub_direction
            and not self._credit_cast_stream
        ):
            self._stop_theme_channel(fade_ms=max(1, int(music_fade_ms)))
            self._music_fading = True
        if desired is None and self.music_cue:
            self._stop_music()
        elif desired is not None and desired != self.music_cue and self.unlocked:
            if desired == "credits-roll" and self._roll_preloaded:
                if not self._play_music(desired):
                    self.music_cue = desired
                    self._deferred_music = ""
            elif desired == "credits-roll" and self._deferred_music != desired:
                # Decode Super Key Love on the frame after the roll is on screen
                # when it was not preloaded during the cast cards.
                self._stop_music(fade_ms=0)
                self._deferred_music = desired
            elif not self._play_music(desired):
                # Record the silent choice so a bad/missing stream does not
                # trigger an exception and filesystem probe every frame.
                if self.music_cue:
                    self._stop_music(fade_ms=0)
                self.music_cue = desired
                self._deferred_music = ""
            else:
                self._deferred_music = ""
        self._sync_credit_scrub(credit_position, credit_scrub_direction, frame_seconds)
        # Resolve a burst once, important information first; a cannon breaking
        # twelve blocks should not produce twelve identical transients.
        ordered = sorted(dict.fromkeys(cues), key=lambda cue: int((self._cue(str(cue)) or {}).get("priority", 0)), reverse=True)
        for cue_id in ordered:
            self.play(str(cue_id))
        if scene in {"installer", "prologue", "stage-map", "level-intro", "pause", "audio-settings"}:
            self._preload_next_effect()

    def shutdown(self) -> None:
        if self._browser_effects is not None:
            self._browser_effects.stop()
        if not self.available:
            return
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass
