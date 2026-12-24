"""Check the native pygame-ce Linux wheel with a real SDL virtual gamepad.

Run in a fresh Python process. This exercises SDL events and the game input
mapping without changing the system's devices or using a physical controller.
"""

from __future__ import annotations

import ctypes
from pathlib import Path

import pygame

from omega_omarchy.accessibility import Accessibility
from omega_omarchy.app import _joystick_edges, _joystick_state, _map_keys
from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.sim import GameSim


def check(sdl, handle, pad):
    controls = Accessibility()
    previous = {}
    devices = {pad.get_instance_id(): pad}

    def read():
        nonlocal previous
        sdl.SDL_JoystickUpdate()
        edges = {(e.instance_id, e.button) for e in pygame.event.get() if e.type == pygame.JOYBUTTONDOWN}
        current = _joystick_state(devices, edges, controls)
        result = _map_keys({}, set(), _joystick_edges(current, previous), controls)
        previous = current
        return result

    def axis(value):
        if sdl.SDL_JoystickSetVirtualAxis(handle, 0, value):
            raise RuntimeError("SDL virtual axis failed")

    def button(index, value):
        if sdl.SDL_JoystickSetVirtualButton(handle, index, value):
            raise RuntimeError("SDL virtual button failed")

    read()
    axis(8000)
    assert not read().right
    axis(29500)
    assert read().right_pressed and read().right and not read().right_pressed
    axis(0)
    read()
    for value, direction in ((1, "up"), (2, "right"), (4, "down"), (8, "left")):
        sdl.SDL_JoystickSetVirtualHat(handle, 0, value)
        assert getattr(read(), direction + "_pressed")
        held = read()
        assert getattr(held, direction) and not getattr(held, direction + "_pressed")
        sdl.SDL_JoystickSetVirtualHat(handle, 0, 0)
        read()
    for index, action in ((0, "jump_pressed"), (1, "action_pressed"), (2, "interact"),
                          (3, "turn_pressed"), (5, "item"), (6, "customize"), (7, "pause")):
        button(index, 1)
        assert getattr(read(), action) and not getattr(read(), action), action
        button(index, 0)
        read()
    controls.gamepad["jump"] = "LB"
    sim = GameSim.from_play_now("omega-fixture-1")
    sim.last_input_device = "gamepad"
    start = sim.body.x
    axis(30500)
    for _ in range(12):
        sim.step(read())
    assert sim.body.x > start + 8
    button(4, 1)
    sim.step(read())
    assert sim.body.vy < 0
    button(4, 0)
    button(7, 1)
    sim.step(read())
    assert sim.scene == "pause"
    button(7, 0)
    axis(0)
    sim.step(read())
    sdl.SDL_JoystickSetVirtualHat(handle, 0, 4)
    sim.step(read())
    assert sim.pause_cursor == 1
    sdl.SDL_JoystickSetVirtualHat(handle, 0, 0)
    button(7, 1)
    sim.step(read())
    assert sim.scene == "action"

    def tap(index):
        button(index, 1)
        sim.step(read())
        button(index, 0)
        sim.step(read())

    button(7, 0)
    sim.step(read())
    sim.converted.append(CAMPAIGN_ROSTER[0].boss.id)
    sim.scene = "stage-map"
    tap(3)
    assert sim.passport
    tap(1)
    assert sim.appeal.phase == "brief"
    tap(4)  # Remapped confirm.
    assert sim.appeal.phase == "live"
    tap(7)
    assert sim.appeal.phase == "paused"
    tap(2)
    assert sim.scene == "stage-map" and sim.passport and sim.appeal is None


def main():
    if not __debug__:
        raise SystemExit("Run without Python optimization so assertions are enabled.")
    libs = Path(pygame.__file__).resolve().parents[1] / "pygame_ce.libs"
    library = next(libs.glob("libSDL2-2*.so*"), None)
    if not library:
        raise SystemExit("Requires the Linux pygame-ce wheel bundled with SDL2.")
    sdl = ctypes.CDLL(str(library))
    sdl.SDL_JoystickOpen.restype = ctypes.c_void_p
    pygame.init()
    try:
        pygame.display.set_mode((320, 180))
        slot = sdl.SDL_JoystickAttachVirtual(1, 2, 10, 1)
        if slot < 0:
            raise RuntimeError("SDL could not attach a virtual gamepad")
        handle = ctypes.c_void_p(sdl.SDL_JoystickOpen(slot))
        if not handle.value:
            raise RuntimeError("SDL could not open the virtual gamepad")
        try:
            pygame.event.pump()
            pad = pygame.joystick.Joystick(slot)
            try:
                check(sdl, handle, pad)
            finally:
                pad.quit()
        finally:
            sdl.SDL_JoystickClose(handle)
            if sdl.SDL_JoystickDetachVirtual(slot):
                raise RuntimeError("Virtual gamepad detach failed")
        print("SDL controller checks passed", pygame.get_sdl_version())
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
