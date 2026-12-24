from omega_omarchy.audio import AudioManager
from omega_omarchy.physics import InputState
from omega_omarchy.sim import Entity, GameSim
from test_enemy_behaviors import arena, tick, until
from types import SimpleNamespace


def mixer(monkeypatch):
    """Two effect slots make exhaustion and ownership observable without audio."""
    manager = AudioManager(enabled=False)
    manager.available = manager.unlocked = True
    monkeypatch.setattr(manager, '_apply_music_volume', lambda: None)
    class Channel:
        sound = None
        volume = 1
        def get_busy(self): return self.sound is not None
        def get_sound(self): return self.sound
        def play(self, sound): self.sound = sound
        def stop(self): self.sound = None
        def set_volume(self, volume): self.volume = volume
    channels = [Channel(), Channel()]
    class Sound:
        def set_volume(self, value): pass
        def play(self):
            channel = next((c for c in channels if not c.get_busy()), None)
            if channel: channel.play(self)
            return channel
    sounds = {cue: Sound() for cue in manager.manifest['cues']}
    monkeypatch.setattr(manager, '_sound', sounds.get)
    return manager, channels, sounds


def test_damage_can_replace_landing_but_quiet_cues_cannot_steal_warnings(monkeypatch):
    manager, channels, sounds = mixer(monkeypatch)
    assert manager.play('land') and manager.play('laser-charge')
    assert manager.play('damage')
    assert [c.sound for c in channels] == [sounds['damage'], sounds['laser-charge']]
    assert not manager.play('land')
    manager.apply_settings({'audio': {'muted': True}})
    assert all(c.volume == 0 for c in channels)


def test_recycled_music_channel_is_not_stolen_or_turned_down(monkeypatch):
    manager, channels, sounds = mixer(monkeypatch)
    assert manager.play('land') and manager.play('collect')
    music = object()
    channels[0].play(music)  # SDL has reused that slot for the cast soundtrack.
    channels[0].volume = .6
    assert manager.play('damage')
    assert channels[0].sound is music and channels[0].volume == .6
    assert channels[1].sound is sounds['damage']


def test_busy_frame_deduplicates_effects_and_observes_cooldown(monkeypatch):
    manager, channels, sounds = mixer(monkeypatch)
    settings = {'audioFidelity': 'ultra'}
    manager.update(scene='action', in_combat=False, settings=settings, cues=['block-break'] * 12)
    assert sum(c.sound is sounds['block-break'] for c in channels) == 1
    for c in channels: c.stop()
    manager.update(scene='action', in_combat=False, settings=settings, cues=['block-break'], frame_seconds=.01)
    assert not any(c.get_busy() for c in channels)
    manager.update(scene='action', in_combat=False, settings=settings, cues=['block-break'], frame_seconds=.1)
    assert any(c.sound is sounds['block-break'] for c in channels)


def test_browser_effects_start_without_sdl_decode_or_duplicate_fallback(monkeypatch):
    manager, channels, sounds = mixer(monkeypatch)
    calls = []
    manager._browser_effects = SimpleNamespace(
        configure=lambda *args: calls.append(('configure', args)),
        play=lambda *args: calls.append(('play', args)) or 1,
    )
    manager.update(scene='action', in_combat=False, settings={'audioFidelity': 'high'}, cues=['jump'])
    assert calls[-1][0] == 'play' and calls[-1][1][:2] == ('jump', 'high')
    assert not any(c.get_busy() for c in channels)
    assert not manager.sounds
    manager._browser_effects.play = lambda *args: 0
    assert not manager.play('damage')
    assert not any(c.get_busy() for c in channels)
    manager._browser_effects.play = lambda *args: -1
    assert manager.play('damage')
    assert channels[0].sound is sounds['damage']


def test_browser_effect_script():
    import shutil
    import subprocess
    import pytest
    if not shutil.which('node'):
        pytest.skip('Node is unavailable')
    subprocess.run(['node', 'tests/effects_checks.cjs'], check=True)


def test_attack_cues_follow_windup_and_firing_once_per_volley():
    for variant, fired in [('goliath-fragment', 'laser-fire'), ('void-orbiter', 'laser-fire'),
                           ('consensus-crier', 'voice-wave'), ('lint-launcher', 'cannon')]:
        sim, actor = arena(variant)
        tick(sim, False)
        warning = 'laser-charge' if 'laser' in fired else 'enemy-alert'
        assert sim.sfx == [warning]
        until(sim, lambda: bool(sim.enemy_projectiles), shots=False)
        assert sim.sfx.count(fired) == 1


def test_block_damage_and_jump_events_are_distinct():
    fixture, _actor = arena('cache-gremlin')
    sim = GameSim.from_play_now()
    sim.tiles, sim.body = fixture.tiles, fixture.body
    sim.entities = []
    sim.sfx.clear()
    block = Entity('block', 2, 9, extra={'payload': 'empty'})
    sim._trigger_block(block)
    assert sim.sfx == ['block-break']
    sim.sfx.clear()
    sim._penalize_score(20, 'test impact')
    assert sim.sfx == ['damage']
    sim.sfx.clear()
    sim.step(InputState(jump=True, jump_pressed=True))
    assert 'jump' in sim.sfx
    sim.sfx.clear()
    sim.step(InputState())
    sim.step(InputState(jump=True, jump_pressed=True))
    assert 'double-jump' in sim.sfx
