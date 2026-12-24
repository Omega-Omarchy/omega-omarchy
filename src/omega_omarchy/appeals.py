"""Appeals Court. Disposable field matches against previously converted bosses."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from . import arena
from .campaign import CAMPAIGN_ROSTER
from .physics import Body, InputState, TILE

if TYPE_CHECKING:
    from .sim import Entity, GameSim


# A seal for a successful argument, a strike for a hit or a missed response.
TO_WIN = 3
BREAK_TICKS = 54

RULINGS = {
    "package-bureaucrat": "Form 404. Objection not found.",
    "dependency-hydra": "All objections resolved recursively.",
    "distro-commander": "Motion carried. Party forked.",
    "garden-gatekeeper": "The court grants root access.",
    "singularity": "Even precedent cannot escape.",
    "goliath": "One choice permitted. Yours.",
}


@dataclass
class Appeal:
    game: GameSim
    boss: Entity
    phase: str = "brief"
    seals: int = 0
    strikes: int = 0
    elapsed: int = 0
    recovery: int = 0
    remaining: int = 0
    intermission: int = 0
    decision: str = ""
    new_best: bool = False

    @classmethod
    def open(cls, parent: GameSim) -> Appeal:
        """Reuse the campaign's movement, attack and collision code on a clean court."""
        index = parent.stage_cursor
        spec = CAMPAIGN_ROSTER[index]
        game = type(parent)(
            installer=parent.installer, world=parent.world, scene="action",
            chapter_index=index, chapter_map_palettes=[spec.palette],
            settings=dict(parent.settings), quality=parent.quality, fidelity=parent.fidelity,
            display=parent.display, accessibility=parent.accessibility, inventory=[],
            last_input_device=parent.last_input_device,
        )
        # A single camera-width room keeps both actors in sight. No campaign
        # pickups, workshop edits, companions or equipment cross this boundary.
        walls = "#" + "." * 18 + "#"
        game.tiles = [walls] * 8 + ["#" + "." * 15 + "X..#"] + ["#" * 20] * 3
        game.original_tiles = list(game.tiles)
        game.body = Body(4 * TILE + 3, 9 * TILE - 18, 0, 0, True, 7, 0, 1)
        boss = next(e for e in game._entities_for_map(game.tiles, {}, {}, index) if e.kind == "boss")
        boss.extra.update(appeal=True, arena_ready=True)
        game.entities = [boss]
        game._snap_camera()
        return cls(game, boss)

    @property
    def chapter(self):
        return CAMPAIGN_ROSTER[self.game.chapter_index]

    @property
    def pattern(self):
        extra = self.boss.extra
        program = arena.PROGRAMS[extra["ability"]]
        index = (self.seals + self.strikes) % len(program)
        return program[index]

    @property
    def window(self):
        assist = self.game.accessibility.precision_assist or self.game.settings.get("precisionAssist")
        return 54 if assist else 36

    @property
    def can_kick(self):
        return self.remaining > 0

    @property
    def best_key(self):
        return self.chapter.id

    @property
    def ruling(self):
        return RULINGS[self.chapter.boss.id]

    def _serve(self):
        number = self.seals + self.strikes
        # The penguin files first. Goliath takes over the appeal personally.
        if number == 1 and self.chapter.boss.id == "goliath":
            self.game._start_goliath_duel(self.boss)
        self.boss.extra.update(ability_count=number, ability_cooldown=84 - 8 * number,
                               ability_windup=0, opening_attack=False, opening_length=0,
                               countered=False, counter_open=False, kick_landed=False)
        self.remaining = self.recovery = self.intermission = 0
        self.game.hurt_ticks = 0
        self.game.note("ui")

    def _decide(self, won: bool, reason: str):
        self.decision = reason
        self.seals += int(won)
        self.strikes += int(not won)
        self.game.enemy_projectiles.clear()
        self.game.projectiles.clear()
        self.game.stamp_volley = None
        self.game.note("collect" if won else "damage")
        self.intermission = BREAK_TICKS
        self.remaining = self.recovery = 0
        self.boss.extra.update(counter_open=False, ability_windup=0, ability_cooldown=999)
        if self.seals == TO_WIN or self.strikes == TO_WIN:
            self.phase = "won" if won else "lost"
            if won:
                self.game.note("boss-defeat")

    def play(self, inp: InputState):
        game, extra = self.game, self.boss.extra
        self.elapsed += 1
        if self.intermission:
            self.intermission -= 1
            if not self.intermission:
                self._serve()
            else:
                inp = replace(inp, action_pressed=False)
        before = extra["ability_count"]
        # Close-range kicks require an opening. A moving shot can be parried
        # at any time, including during the counterkick window.
        extra["counter_open"] = self.can_kick
        game.step(replace(inp, interact=False, item=False, customize=False, pause=False,
                          action_pressed=inp.action_pressed and not game.attack_timer))
        # The court scores exchanges, never campaign points.
        game.floaters.clear()
        if self.intermission:
            return
        if extra["ability_count"] != before:
            self.recovery = 1
            extra["ability_cooldown"] = 999
            return
        if not self.recovery:
            return
        if game.hurt_ticks:
            self._decide(False, "OBJECTION DENIED")
        elif extra["countered"]:
            self._decide(True, "SIDESTEP" if extra["ability"] == "rubber-stamp" else "PARRY")
        elif extra["kick_landed"]:
            self._decide(True, "COUNTERKICK")
        elif self.can_kick:
            self.remaining -= 1
            if not self.remaining:
                self._decide(False, "DEADLINE MISSED")
        else:
            self.recovery += 1
            # A second stamp is staggered. Wait for the actual landing, even
            # if the player changed the flight distance by jumping.
            if self.recovery > 22 and not any(p.get("kind") == "stamp" for p in game.enemy_projectiles):
                self.remaining = self.window
                game.note("ui")

    def step(self, parent: GameSim, inp: InputState):
        self.game.last_input_device = parent.last_input_device
        if inp.interact or (inp.pause and self.phase in {"brief", "won", "lost"}):
            parent.appeal = None
            parent.scene = "stage-map"
            parent.note("ui")
            return
        if self.phase in {"brief", "won", "lost"}:
            if inp.jump_pressed:
                if self.phase != "brief":
                    parent.appeal = self.open(parent)
                parent.appeal.phase = "live"
                parent.appeal._serve()
            return
        if inp.pause or (self.phase == "paused" and inp.jump_pressed):
            self.phase = "live" if self.phase == "paused" else "paused"
            parent.note("ui")
            return
        if self.phase != "live":
            return
        self.play(inp)
        for cue in self.game.sfx:
            parent.note(cue)
        self.game.sfx.clear()
        if self.phase == "won":
            result = (self.strikes, self.elapsed)
            best = parent.appeal_bests.get(self.best_key)
            self.new_best = best is None or result < best
            if self.new_best:
                parent.appeal_bests[self.best_key] = result
