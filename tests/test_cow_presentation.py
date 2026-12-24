import pygame
import pytest

from omega_omarchy.physics import InputState
from omega_omarchy.render import Renderer
from omega_omarchy.sim import COW_REVEAL_TICKS, GameSim


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.display.set_mode((960, 540))


def test_cow_entry_announces_once_and_pause_does_not_use_up_the_announcement():
    sim = GameSim.from_play_now()
    sim.sfx.clear()
    sim._enter_secret_level()
    assert sim.cow_reveal_ticks == COW_REVEAL_TICKS
    assert sim.sfx == ['cow-reveal']
    sim.step(InputState(pause=True))
    for _ in range(12): sim.step(InputState())
    assert sim.cow_reveal_ticks == COW_REVEAL_TICKS
    sim.step(InputState(pause=True))
    sim.step(InputState())
    assert sim.cow_reveal_ticks == COW_REVEAL_TICKS - 1
    sim._leave_secret_level()
    assert sim.cow_reveal_ticks == 0 and sim.sfx[-1] == 'portal'


def test_exit_window_uses_return_location_and_reuses_cached_art():
    sim = GameSim.from_play_now()
    sim._enter_secret_level()
    renderer = Renderer()
    renderer.frame(sim)
    door = renderer._fid_fit(sim, 'items/omega-door.png', (104, 156))
    before = [list(rows) for rows in sim.chapter_map_tiles]
    tick, body = sim.tick, sim.body
    image = renderer._cow_exit_door(sim, door)
    assert image is renderer._cow_exit_door(sim, door)
    assert pygame.image.tobytes(image, 'RGBA') != pygame.image.tobytes(door, 'RGBA')
    assert image.get_at((10, 20)) == door.get_at((10, 20))  # Frame is preserved.
    sim.secret_return_position = (sim.secret_return_position[0] + 120, sim.secret_return_position[1])
    other = renderer._cow_exit_door(sim, door)
    assert pygame.image.tobytes(other, 'RGBA') != pygame.image.tobytes(image, 'RGBA')
    assert sim.chapter_map_tiles == before and sim.tick == tick and sim.body == body


def test_reduced_motion_title_does_not_flash_or_move():
    sim = GameSim.from_play_now()
    sim._enter_secret_level()
    sim.accessibility.reduced_motion = True
    renderer = Renderer()
    renderer.frame(sim)
    frames = []
    for elapsed in (0, 20, 60, 150):
        sim.cow_reveal_ticks = COW_REVEAL_TICKS - elapsed
        surface = pygame.Surface((renderer._iw, renderer._ih))
        surface.fill((0, 0, 0))
        renderer._cow_reveal(surface, sim)
        frames.append(pygame.image.tobytes(surface, 'RGB'))
    assert len(set(frames)) == 1
