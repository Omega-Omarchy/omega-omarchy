"""Optional side jobs. The sealed map owns locations, the save owns progress."""

from __future__ import annotations

from dataclasses import dataclass, field

from .physics import SOLID, TILE


@dataclass(frozen=True)
class Brief:
    title: str
    instruction: str
    payoff: str
    goal: int


JOBS = (
    Brief("Root Access", "Open the Warden's vault and take the cache", "Access granted. Please deny everything.", 1),
    Brief("Dependency Tree", "Climb for both amber packages", "Both versions work. Inform neither maintainer.", 2),
    Brief("Peer to Peer", "Kick a blue switch on each middle island", "The factions agree on a protocol.", 2),
    Brief("Glass Act", "Land on three different hidden bridges", "Transparency enabled. Legal is furious.", 3),
    Brief("Race Condition", "Hold up at the clock. Race to the flag", "You finished before the future loaded.", 1),
    Brief("Freedom of Choice", "Pick two · parry twice, loot vault, take workshop cache",
          "Preferences restored. Goliath has muted you.", 2),
)

# A previously sealed layout may not contain the new physical landmarks.
# Keep a winnable optional objective without regenerating any of its terrain.
LEGACY_JOB = Brief("Hot Fix", "Parry two incoming shots", "Compatibility restored. No reboot required.", 2)
RACE_TICKS = 300
FORMATIONS = {
    1: ("consensus-crier", "linker-drone"),
    2: ("firewall-sentinel", "linker-drone"),
    4: ("void-orbiter", "packet-wasp"),
    5: ("firewall-sentinel", "void-orbiter"),
}


def _towers(tiles):
    """Find real ladder landings with a clear side step and a flat approach."""
    floor = len(tiles) - 4
    for x in range(14, len(tiles[0]) - 16):
        if tiles[floor][x] != "#" or tiles[floor - 1][x] not in "L+":
            continue
        for y in range(floor - 1, max(2, floor - 15), -1):
            if tiles[y][x] not in "L+":
                break
            # Up stops at the lower of two consecutive crossings. It is
            # safe to step out from there on the side with headroom.
            if tiles[y][x] != "+" or floor - y < 4 or tiles[y + 1][x] == "+":
                continue
            for dx in (3, -3, 2, -2, 1, -1):
                target = x + dx
                route = range(min(x, target), max(x, target) + 1)
                if (tiles[y - 1][target] == "." and tiles[y][target] == "="
                        and all(tiles[y][c] in "=+" and (c == x or tiles[y - 1][c] in ".L")
                                and tiles[y - 2][c] not in SOLID for c in route)):
                    yield x, target, y - 1
                    break


def _formation(tiles, target, *, belt=False):
    """Place one pair on an open stretch, away from authored mobs and edges."""
    floor = len(tiles) - 4
    width = len(tiles[0])
    candidates = []
    for x in range(17, width - 23):
        if (tiles[floor][x - 3:x + 5] != "#" * 8
                or any(tiles[y][x - 3:x + 5] != "." * 8 for y in range(floor - 4, floor))
                or "E" in tiles[floor - 1][x - 7:x + 8]):
            continue
        candidates.append(x)
    if not candidates:
        return None
    x = min(candidates, key=lambda n: abs(n - target))
    return {"x": x, "y": floor - 1, "belt": belt}


def plan_job(index, tiles, islands):
    """Overlay interactions without carving or blocking a single route cell."""
    nodes, guards = [], []

    def guard(rows, island, target, belt=False):
        pair = _formation(rows, target, belt=belt)
        if pair:
            guards.append({"map": island, **pair})

    def node(island, x, y, kind, approach):
        nodes.append({"map": island, "x": x, "y": y, "kind": kind, "ladder": approach})

    width = len(tiles[0])
    if index in (1, 4):
        towers = list(_towers(tiles))
        for fraction in ((.28, .65) if index == 1 else (.53,)):
            if not towers:
                break
            x, tx, ty = min(towers, key=lambda t: (abs(t[0] - width * fraction), t[2]))
            towers = [t for t in towers if abs(x - t[0]) >= 15]
            if index == 1:
                node(0, tx, ty, "package", x)
            else:
                node(0, x, len(tiles) - 5, "clock", x)
                node(0, tx, ty, "flag", x)
        if nodes:
            guard(tiles, 0, nodes[0]["x"] + 8)
    elif index == 2:
        for island in (1, 2):
            if island >= len(islands) - 1:
                continue
            rows = islands[island]["tiles"]
            tower = min(_towers(rows), key=lambda t: abs(t[0] - len(rows[0]) * .55), default=None)
            if tower:
                x, tx, ty = tower
                node(island, tx, ty, "switch", x)
            if not guards:
                guard(rows, island, len(rows[0]) * .4, belt=True)
    elif index == 5:
        guard(tiles, 0, width * .64, belt=True)
    return {"nodes": nodes, "guards": guards}


@dataclass
class JobProgress:
    marks: set[str] = field(default_factory=set)
    built: bool = False
    vault: bool = False
    complete: bool = False
    boss_read: int = 0
    boss_pressure: bool = False
    # These timers belong only to live field play. Saves restart at a safe
    # spawn, so a player always gets a fresh attempt at the clock.
    timer: int = 0
    hint: str = ""
    legacy: bool = False
    banner: int = 0

    def record(self):
        return {"marks": sorted(self.marks), "built": self.built, "vault": self.vault,
                "bossRead": self.boss_read, "bossPressure": self.boss_pressure, "complete": self.complete}

    @classmethod
    def restore(cls, data):
        if not isinstance(data, dict):
            return cls()
        marks = data.get("marks")
        read = data.get("bossRead")
        return cls(marks={m for m in marks[:3] if isinstance(m, str) and len(m) < 32}
                   if isinstance(marks, list) else set(),
                   built=data.get("built") is True, vault=data.get("vault") is True,
                   complete=data.get("complete") is True,
                   boss_read=max(0, min(99, read)) if type(read) is int else 0,
                   boss_pressure=data.get("bossPressure") is True)

    def count(self, chapter, parries):
        if self.legacy:
            return min(parries, LEGACY_JOB.goal)
        if chapter == 0:
            return int(self.vault)
        if chapter == 5:
            return min(2, int(self.vault) + int(self.built) + int(parries >= 2))
        return len(self.marks)

    def medals(self, parries, dodges):
        return tuple(label for label, won in (
            ("REFLEX", parries >= 2 or dodges >= 4),
            ("BUILD", self.built),
            ("JOB", self.complete),
            ("RESOLVE", self.boss_read >= 3 or self.boss_pressure),
        ) if won)

    def glass_landing(self, tiles, body):
        if not body.on_ground:
            return
        x, y = (int((n + .01) // TILE) for n in body.feet)
        if not (0 <= y < len(tiles) and 0 <= x < len(tiles[y]) and tiles[y][x] == "I"):
            return
        while x and tiles[y][x - 1] == "I":
            x -= 1
        self.marks.add(f"{x},{y}")
