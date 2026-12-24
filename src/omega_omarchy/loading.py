"""Small startup artwork, available before the renderer or world is prepared."""
from __future__ import annotations

import pygame

from .runtime_assets import BRONZE, asset_dir


def loading_frame(size: tuple[int, int], *, ready: bool = False) -> pygame.Surface:
    surface = pygame.Surface(size)
    surface.fill((14, 14, 20))
    width, height = size
    unit = min(width / 320, height / 180)
    root = asset_dir() / 'ui'
    font = pygame.font.Font(str(root / 'DejaVuSansMono.ttf'), max(10, round(5 * unit)))
    label_font = pygame.font.Font(str(root / 'DejaVuSansMono-Bold.ttf'), max(10, round(8 * unit)))
    logo = pygame.image.load(str(root / 'omarchy-wordmark.png'))
    logo = pygame.transform.scale(logo, (round(196 * unit), round(46 * unit)))
    x, y = (width - logo.get_width()) // 2, round(height / 2 - 31 * unit)
    surface.blit(logo, (x, y))
    label = label_font.render('OMEGA', True, BRONZE)
    label_x, label_y = x + round(4 * unit), y - round(9 * unit)
    surface.blit(label, (label_x, label_y))
    pygame.draw.line(surface, (125, 207, 255),
                     (label_x, label_y + round(8 * unit)),
                     (label_x + label.get_width(), label_y + round(8 * unit)), max(1, round(unit)))
    message = 'PRESS ENTER TO CONTINUE' if ready else 'Loading Omega Omarchy...'
    text = font.render(message, True, (185, 242, 124))
    surface.blit(text, ((width - text.get_width()) // 2, round(height / 2 + 30 * unit)))
    if ready:
        hint = font.render('Gamepad: confirm  /  F: feedback', True, (156, 169, 175))
        surface.blit(hint, ((width - hint.get_width()) // 2, round(height / 2 + 44 * unit)))
    else:
        # Indeterminate blocks: do not pretend asset setup has a percentage.
        for index in range(7):
            color = (185, 242, 124) if index == 3 else (56, 70, 48)
            pygame.draw.rect(surface, color, (round(width / 2 + (index - 3.5) * 6 * unit),
                                             round(height / 2 + 44 * unit), round(4 * unit), max(1, round(2 * unit))))
    return surface


def show_loading(window: pygame.Surface) -> None:
    window.blit(loading_frame(window.get_size()), (0, 0))
    pygame.display.flip()
    pygame.event.pump()
