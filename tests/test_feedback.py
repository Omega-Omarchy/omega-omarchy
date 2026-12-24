"""Feedback captures a useful location without advancing or exposing the save."""
import asyncio
import json
import os
from types import SimpleNamespace
from unittest.mock import Mock

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame
import pytest

from omega_omarchy import app, feedback
from omega_omarchy.feedback import FeedbackSession, capture_context, native_report_page, shortcut_requested
from omega_omarchy.identity import WorldIdentity
from omega_omarchy.installer import PARODY_STEPS
from omega_omarchy.physics import Body, InputState
from omega_omarchy.sim import GameSim


def test_f_does_not_steal_character_text_or_remapped_controls():
    sim = GameSim.new('feedback')
    assert shortcut_requested(sim, pygame.K_f)
    assert not shortcut_requested(sim, pygame.K_g)
    sim.installer.step_index = PARODY_STEPS.index('character')
    assert not shortcut_requested(sim, pygame.K_f)
    assert shortcut_requested(sim, pygame.K_f, pygame.KMOD_CTRL)
    sim.scene = 'remap'
    sim.remap_waiting = True
    assert not shortcut_requested(sim, pygame.K_f)
    assert shortcut_requested(sim, pygame.K_f, pygame.KMOD_GUI)
    sim.remap_waiting = False
    sim.scene = 'action'
    sim.accessibility.remap('jump', 'F')
    assert not shortcut_requested(sim, pygame.K_f)
    assert shortcut_requested(sim, pygame.K_f, pygame.KMOD_CTRL)


def test_report_marks_world_tile_and_edited_terrain_without_serializing_save(monkeypatch):
    sim = GameSim.new('feedback')
    identity = WorldIdentity('reported-seed', '3.18.0', '1.0.0', ('core',), 'content-hash', 'normal', 'default')
    chapter = {'chapterId': 'corrupted-install', 'maps': [{'id': 'workshop'}]}
    sim.world = SimpleNamespace(identity=identity, chapters=[chapter])
    sim.body = Body(80, 96, 0, 0, True, 0, 0, 1)
    sim.tiles = ['....', '####']
    sim.scene = 'edit'
    sim.edit_cursor = (3, 4)
    sim.edit_ops = [{'private': 'do-not-serialize'}]
    sim.settings['name'] = 'Private Test Name'
    sim.settings['token'] = 'do-not-serialize'
    monkeypatch.setattr(feedback, 'revision', lambda: 'build123')
    record = capture_context(sim, rehearsal=True)
    assert record['seed'] == 'reported-seed'
    assert record['world'] == identity.digest()
    assert record['map'] == 'workshop'
    assert record['editCursor'] == [3, 4] and record['pendingEdits'] == 1
    assert record['draft'] and record['build'] == 'build123'
    assert len(record['player']['tile']) == 2 and 'terrain' in record
    assert 'Private Test Name' not in json.dumps(record)
    assert 'do-not-serialize' not in json.dumps(record)
    sim.tiles[0] = '.#..'
    assert capture_context(sim)['terrain'] != record['terrain']
    sim.scene, sim.paused_from = 'pause', 'action'
    assert capture_context(sim)['scene'] == 'action'
    chapter.pop('maps')
    assert capture_context(sim)['map'] == 'corrupted-install-main'
    sim.map_index = sim.secret_map_index = 1
    assert capture_context(sim)['map'] == 'cow-level'


def test_native_page_escapes_script_content_and_includes_no_remote_upload(tmp_path):
    payload = {'context': {'seed': '</script><script>alert(1)</script>', 'capturedUTC': '2026-10-09'}, 'screenshot': ''}
    page = native_report_page(payload, tmp_path)
    source = page.read_text()
    assert payload['context']['seed'] not in source
    assert '\\u003c/script>' in source
    assert '/*OMEGA_INITIAL*/ null' not in source
    assert 'issues/new' in source
    assert 'fetch(' not in source and 'XMLHttpRequest' not in source
    assert native_report_page(payload, tmp_path) == page


def test_session_stops_audio_and_excludes_report_time_from_installer(monkeypatch, tmp_path):
    pygame.init()
    sim = GameSim.new('feedback')
    sim.installer.realtime = True
    sim.installer._started_at = 50
    timer = iter([100.0, 145.0])
    monkeypatch.setattr(feedback.time, 'perf_counter', lambda: next(timer))
    monkeypatch.setattr(feedback, 'native_report_page', lambda payload: native_report_page(payload, tmp_path))
    monkeypatch.setattr(feedback.webbrowser, 'open', lambda url: True)
    pause = Mock()
    monkeypatch.setattr(FeedbackSession, '_pause_audio', staticmethod(pause))
    session = FeedbackSession()
    session.open(sim, pygame.Surface((320, 180)))
    assert session.active and session.payload['screenshot'].startswith('data:image/png;base64,')
    assert session.display_frame() is session.display_frame()
    session.close()
    assert pause.call_args_list[0].args == (True,)
    assert pause.call_args_list[1].args == (False,)
    assert sim.installer._started_at == 95
    assert session.reset_clock and session.release_inputs
    assert session.filter_input(InputState(jump=True, jump_pressed=True)) == InputState()
    assert session.filter_input(InputState()) == InputState()
    assert session.filter_input(InputState(jump_pressed=True)).jump_pressed


def test_pause_menu_requests_feedback_without_changing_scene():
    sim = GameSim.new('feedback')
    sim.scene = 'pause'
    sim.pause_cursor = sim.pause_rows().index('feedback')
    sim._step_pause(InputState(jump_pressed=True))
    assert sim.feedback_requested and sim.scene == 'pause'


@pytest.mark.parametrize('scene', ['installer', 'prologue', 'stage-map', 'action', 'turn', 'edit', 'boss-defeat', 'credits', 'ending', 'pause'])
def test_application_freezes_every_scene_and_swallows_form_keys(monkeypatch, tmp_path, scene):
    sim = GameSim.new('feedback')
    sim.scene = scene
    steps = []
    def step(inp, *, frame_seconds):
        steps.append((inp, frame_seconds))
        sim.tick += 1
    monkeypatch.setattr(sim, 'step', step)
    monkeypatch.setattr(app.GameSim, 'new', lambda *args: sim)
    audio = Mock()
    renderer = Mock()
    renderer.frame.return_value = pygame.Surface(app.INTERNAL)
    monkeypatch.setattr(app, 'AudioManager', lambda **kwargs: audio)
    monkeypatch.setattr(app, 'Renderer', lambda: renderer)
    monkeypatch.setattr(app, 'restore_browser_characters', lambda: None)
    monkeypatch.setattr(feedback, 'native_report_page', lambda payload: native_report_page(payload, tmp_path))
    monkeypatch.setattr(feedback.webbrowser, 'open', lambda url: True)
    def key(code, **extra):
        return pygame.event.Event(pygame.KEYDOWN, key=code, unicode='', mod=0, **extra)
    batches = [[], [key(pygame.K_f)], [key(pygame.K_z), key(pygame.K_F11)],
               [key(pygame.K_f, repeat=True)], [key(pygame.K_ESCAPE)], [], [],
               [key(pygame.K_z)], [pygame.event.Event(pygame.QUIT)]]
    frame = -1
    paused_ticks = []
    def events():
        nonlocal frame
        frame += 1
        if 2 <= frame <= 4:
            paused_ticks.append(sim.tick)
        return batches[frame]
    monkeypatch.setattr(pygame.event, 'get', events)
    monkeypatch.setattr(pygame.key, 'get_pressed', lambda: {pygame.K_z: frame in {4, 5, 7}})
    asyncio.run(app.run_game_async(ticks=10, startup_screen=False))
    assert paused_ticks == [1, 1, 1]
    assert sim.scene == scene  # F11/Space/Escape did not skip or leave the scene.
    assert len(steps) == audio.update.call_count == 5
    assert renderer.frame.call_count == 6  # one extra snapshot on F, no redraws while paused
    assert steps[1][1] == 0  # no wall-clock catch-up after reporting
    assert all(inp == InputState() for inp, _ in steps[:-1])
    assert steps[-1][0].jump_pressed


def test_feedback_form_encodes_draft_and_downloads_without_automatic_submission():
    import shutil
    import subprocess
    from pathlib import Path
    node = shutil.which('node')
    if not node:
        pytest.skip('Node is optional for the browser form unit harness')
    root = Path(__file__).resolve().parents[1]
    subprocess.run([node, str(root / 'tests/feedback_form_checks.cjs')], cwd=root, check=True, capture_output=True, text=True)


@pytest.mark.parametrize('scene', ['prologue', 'credits', 'edit', 'turn'])
def test_context_records_scene_specific_followup_positions(scene):
    sim = GameSim.new('feedback')
    sim.scene = scene
    sim.story_beat, sim.story_ticks = 2, 88
    sim.credits_elapsed = 73.625
    sim.edit_cursor = (18, 40)
    if scene == 'turn':
        sim.combat = SimpleNamespace(foe=SimpleNamespace(id='bureaucrat'), mode='turn', round_index=4, foe_intent='stamp')
    record = capture_context(sim)
    expected = {'prologue': ('storyBeat', 2), 'credits': ('creditsSeconds', 73.625),
                'edit': ('editCursor', [18, 40]), 'turn': ('combat', {'foe':'bureaucrat','mode':'turn','round':4,'intent':'stamp'})}
    key, value = expected[scene]
    assert record[key] == value
