"""Annual route spotlights. Only a selected seed affects the simulation."""

from dataclasses import dataclass
from datetime import date
import sys


@dataclass(frozen=True)
class Route:
    month: int
    first_day: int
    last_day: int
    name: str
    title: str
    seed: str
    token: str
    prize: str
    points: int
    color: tuple[int, int, int]
    # Each difficulty changes the terrain. These are authored landing and
    # airborne coordinates for each chapter in the 3.20 campaign layouts.
    casual: tuple[tuple[int, int, int, int], ...]
    standard: tuple[tuple[int, int, int, int], ...]
    precise: tuple[tuple[int, int, int, int], ...]

    def pair(self, chapter, difficulty):
        layouts = {"casual": self.casual, "standard": self.standard, "precise": self.precise}
        x, y, u, v = layouts[difficulty][chapter]
        # Distro Front has a gift on the first island and one on the last.
        return ((0, x, y), (3 if chapter == 2 else 0, u, v))


ROUTES = (
    Route(3, 14, 14, "Pi Day", "Irrational Desktop", "irrational-desktop",
          "pie", "manifest", 314, (123, 232, 255),
          casual=((89, 76, 263, 74), (84, 69, 262, 74), (23, 70, 77, 75),
                  (95, 72, 317, 69), (103, 87, 352, 84), (109, 74, 338, 82)),
          standard=((91, 76, 290, 72), (87, 72, 317, 65), (21, 79, 87, 76),
                    (102, 73, 339, 66), (112, 85, 370, 74), (121, 87, 362, 84)),
          precise=((88, 77, 318, 76), (96, 63, 320, 76), (23, 77, 86, 80),
                   (114, 74, 368, 67), (125, 87, 382, 70), (144, 75, 405, 84))),
    Route(10, 20, 31, "Halloween", "Ghost in the Shell Script", "ghost-in-the-shell-script",
          "pumpkin", "logic-bomb", 313, (255, 165, 73),
          casual=((77, 75, 269, 72), (86, 77, 296, 74), (28, 74, 72, 80),
                  (95, 68, 321, 65), (98, 83, 320, 64), (100, 87, 351, 68)),
          standard=((86, 72, 282, 67), (96, 69, 318, 78), (25, 79, 83, 76),
                    (106, 74, 356, 67), (107, 85, 352, 66), (112, 85, 365, 82)),
          precise=((85, 70, 306, 71), (99, 81, 331, 78), (39, 81, 85, 78),
                   (113, 74, 371, 68), (108, 87, 382, 75), (115, 85, 395, 82))),
    Route(12, 20, 31, "Christmas", "Super Key Sleigh", "super-key-sleigh",
          "present", "penguin-flock", 250, (146, 234, 158),
          casual=((76, 72, 276, 76), (84, 65, 300, 64), (33, 79, 83, 76),
                  (100, 69, 333, 62), (107, 83, 358, 79), (117, 80, 363, 82)),
          standard=((96, 76, 287, 74), (87, 64, 292, 74), (26, 79, 91, 76),
                    (106, 72, 350, 65), (108, 83, 361, 80), (114, 74, 384, 66)),
          precise=((94, 77, 314, 73), (105, 79, 327, 76), (26, 83, 83, 80),
                   (110, 72, 363, 65), (109, 87, 376, 85), (124, 87, 400, 84))),
)
BY_SEED = {route.seed: route for route in ROUTES}


def featured(today=None):
    if today is None:
        if sys.platform == "emscripten":
            # WASM's libc may be on UTC. Read the player's local calendar.
            from platform import window

            month, day = divmod(int(window.omegaLocalDate()), 100)
            today = date(2000, month, day)
        else:
            today = date.today()
    return next((r for r in ROUTES
                 if r.month == today.month and r.first_day <= today.day <= r.last_day), None)
