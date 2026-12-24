"""Musical decisions follow the simulation, including player-paced story cuts."""

from .campaign import CAMPAIGN_ROSTER


_SCENES = {
    "installer": "score-install",
    "oligarchy": "score-oligarchy",
    "appeal": "score-appeal",
    "chapter-complete": "score-clear",
    "recovery": "score-retry",
}
_ROUTES = {
    "irrational-desktop": "score-pi",
    "ghost-in-the-shell-script": "score-ghost",
    "super-key-sleigh": "score-sleigh",
}
_CHAPTERS = {chapter.palette: "score-" + chapter.palette for chapter in CAMPAIGN_ROSTER}
_CHAPTERS.update(corrupted="score-home", cow="score-cow")


def score_for(sim) -> str | None:
    """Keep each piece running across adjacent maps, edits and combat modes."""
    scene = sim.scene
    if scene == "prologue":
        from .sim import PROLOGUE_BEATS

        shot = PROLOGUE_BEATS[sim.story_beat][2]
        return "score-rift" if shot in {"corrupt", "rift", "login"} else "score-machine"
    if scene == "stage-map":
        route = sim.season
        return _ROUTES.get(route.seed, "score-map") if route else "score-map"
    if scene == "level-intro":
        return _CHAPTERS[CAMPAIGN_ROSTER[sim.level_intro_target].palette]
    if scene == "boss-defeat":
        # Goliath's intermediate falls are part of the same fight.
        if (sim.boss_defeat or {}).get("nextPhase") in {"duel", "minions"}:
            return "score-final"
        return "score-clear"
    if scene not in {"action", "turn", "flight", "edit", "network"}:
        return _SCENES.get(scene)
    # A scene can be opened in isolation before a chapter is loaded.
    if sim.world is None:
        return None
    palette = sim.active_palette
    if palette == "cow":
        return "score-cow"
    # The boss checkpoint survives a loss, but the gate reopens on a retry.
    # Only look for the gate once the player has reached that checkpoint.
    if (sim.combat and sim.combat.boss_id) or (
        sim.boss_checkpoint and sim.boss_checkpoint[0] == sim.map_index
        and any(e.kind == "boss-gate" and e.extra.get("state") in {"closing", "closed"}
                for e in sim.entities)
    ):
        return "score-final" if palette == "goliath" else "score-boss"
    return _CHAPTERS.get(palette, "score-home")


def score_level(scene: str, in_combat: bool) -> float:
    """Leave room for combat, editing feedback and menus."""
    if scene in {"audio-settings", "pause", "items", "customize", "reroll-confirm", "remap"}:
        return .5
    if in_combat or scene in {"turn", "edit", "network", "boss-defeat"}:
        return .72
    return 1.0
