import asyncio
import os
from unittest.mock import Mock

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from omega_omarchy import app, feedback
from omega_omarchy.feedback import native_report_page
from omega_omarchy.physics import InputState
from omega_omarchy.sim import GameSim


def test_native_title_gate_waits_for_confirm_and_does_not_advance_installer(monkeypatch, tmp_path):
    sim = GameSim.new('startup')
    steps, order, captured = [], [], []
    def new(*args):
        assert order == ['splash']
        return sim
    def step(inp, *, frame_seconds):
        steps.append((inp, frame_seconds))
        sim.tick += 1
    monkeypatch.setattr(sim, 'step', step)
    monkeypatch.setattr(app.GameSim, 'new', new)
    monkeypatch.setattr(app, 'show_loading', lambda window: order.append('splash'))
    monkeypatch.setattr(app, 'restore_browser_characters', lambda: None)
    audio, renderer = Mock(), Mock()
    renderer.frame.return_value = pygame.Surface(app.INTERNAL)
    monkeypatch.setattr(app, 'AudioManager', lambda **kwargs: audio)
    monkeypatch.setattr(app, 'Renderer', lambda: renderer)
    def save(payload):
        captured.append(payload)
        return native_report_page(payload, tmp_path)
    monkeypatch.setattr(feedback, 'native_report_page', save)
    monkeypatch.setattr(feedback.webbrowser, 'open', lambda uri: True)
    def key(code, **extra):
        return pygame.event.Event(pygame.KEYDOWN, key=code, unicode='', mod=0, **extra)
    batches = [[], [key(pygame.K_f)], [key(pygame.K_ESCAPE)], [],
               [key(pygame.K_RETURN, repeat=True)], [key(pygame.K_RETURN)],
               [key(pygame.K_RETURN, repeat=True)], [], [key(pygame.K_RETURN)],
               [pygame.event.Event(pygame.QUIT)]]
    index = -1
    def events():
        nonlocal index
        index += 1
        if index <= 5:
            assert sim.tick == 0
        return batches[index]
    monkeypatch.setattr(pygame.event, 'get', events)
    monkeypatch.setattr(pygame.key, 'get_pressed', lambda: {pygame.K_RETURN: index in {5, 6, 8}})
    asyncio.run(app.run_game_async(ticks=12))
    assert captured[0]['context']['screen'] == 'startup'
    assert captured[0]['context']['tick'] == 0
    assert len(steps) == audio.update.call_count == 4
    assert all(inp == InputState() for inp, _ in steps[:3])
    assert steps[0][1] == 0
    assert steps[-1][0].interact


def test_startup_headless_run_does_not_wait_for_input(monkeypatch):
    # Existing headless/QA entry points remain non-interactive.
    sim = GameSim.new('startup')
    monkeypatch.setattr(app.GameSim, 'new', lambda *args: sim)
    monkeypatch.setattr(sim, 'confirm_play_now', lambda **kwargs: None)
    monkeypatch.setattr(app, 'restore_browser_characters', lambda: None)
    renderer = Mock()
    renderer.frame.return_value = pygame.Surface(app.INTERNAL)
    monkeypatch.setattr(app, 'Renderer', lambda: renderer)
    monkeypatch.setattr(app, 'AudioManager', lambda **kwargs: Mock())
    monkeypatch.setattr(app, 'show_loading', lambda window: (_ for _ in ()).throw(AssertionError('headless splash')))
    monkeypatch.setattr(pygame.event, 'get', lambda: [])
    asyncio.run(app.run_game_async(headless=True, ticks=2))
    assert sim.tick == 2


def test_browser_title_gate_requires_a_fresh_confirmation():
    import shutil
    import subprocess
    from pathlib import Path
    import pytest
    node = shutil.which('node')
    if not node:
        pytest.skip('Node is optional for the startup-script unit harness')
    root = Path(__file__).resolve().parents[1]
    subprocess.run([node, str(root / 'tests/loading_screen_checks.cjs')], cwd=root, check=True, capture_output=True, text=True)
