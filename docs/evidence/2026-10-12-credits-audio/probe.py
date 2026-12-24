"""Disposable browser instrumentation; injected after imports in assets/main.py."""

import json
import pygame
from omega_omarchy.audio import AudioManager

_original_audio_update = AudioManager.update
_original_play_music = AudioManager._play_music


def _probe_play_music(manager, cue, **kwargs):
    path = manager.cue_path(cue)
    result = _original_play_music(manager, cue, **kwargs)
    manager._probe_attempt = {"cue": cue, "path": str(path), "result": result}
    return result


def _probe_audio_update(manager, **kwargs):
    result = _original_audio_update(manager, **kwargs)
    if manager._effect_clock < getattr(manager, "_probe_due", -1):
        return result
    manager._probe_due = manager._effect_clock + .25
    snapshot = {"scene": kwargs["scene"], "available": manager.available,
                "unlocked": manager.unlocked, "fidelity": manager.fidelity,
                "cue": manager.music_cue, "deferred": manager._deferred_music,
                "error": manager.error, "settings": manager.settings.get("audio"),
                "attempt": getattr(manager, "_probe_attempt", None)}
    try:
        snapshot.update(mixer=pygame.mixer.get_init(), busy=pygame.mixer.music.get_busy(),
                        position=pygame.mixer.music.get_pos(), volume=pygame.mixer.music.get_volume())
    except Exception as exc:
        snapshot["probe_error"] = str(exc)
    from platform import window
    window.document.getElementById("omega-music-probe").innerText = json.dumps(snapshot, indent=2)
    return result


AudioManager._play_music = _probe_play_music
AudioManager.update = _probe_audio_update
