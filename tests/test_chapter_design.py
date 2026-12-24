"""Player-facing variety and traversal contracts for the Chapter 1 grammar."""

from copy import deepcopy

import pytest

from omega_omarchy.chapter_design import paint_chapter_one_section, plan_chapter_one, spire_layout, underpass_layout, workshop_layout
from omega_omarchy.content import load_content
from omega_omarchy.generation import _paint_macro_level, assemble_chapter
from omega_omarchy.reachability import find_spawn, normalize_ladder_tiles, reachable_from, validate_level
from omega_omarchy.rng import Streams
from omega_omarchy.physics import Body, InputState, TILE, step_body


@pytest.fixture(scope="module", params=[(seed, difficulty) for seed in range(4) for difficulty in ("casual", "standard", "precise")])
def chapter(request):
    seed, difficulty = request.param
    return assemble_chapter(
        load_content(), "corrupted-install", Streams(f"chapter-variety-{seed}"),
        difficulty=difficulty, include_optional=True, force_logo=True,
    )


def test_main_route_has_varied_decisions_and_uninterrupted_seams(chapter):
    sections = chapter["placements"]
    routes = [section["route"] for section in sections]
    assert len(set(routes)) >= 5
    assert all(a != b for a, b in zip(routes, routes[1:]))
    assert len({section["width"] for section in sections}) >= 3
    assert sections[0]["x"] == 20
    assert sections[-1]["x"] + sections[-1]["width"] == chapter["width"] - 24
    floor = chapter["height"] - 4
    for left, right in zip(sections, sections[1:]):
        assert left["x"] + left["width"] == right["x"]
        seam = right["x"]
        assert all(chapter["tiles"][floor][x] == "#" for x in range(seam - 1, seam + 2))


def test_opening_and_breather_have_no_hazards_or_moving_toys(chapter):
    sections = chapter["placements"]
    assert sections[0]["beat"] == "arrival"
    assert sections[1]["beat"] == "discovery"
    assert sections[-1]["beat"] == "climax"
    assert sum(s["beat"] == "breather" for s in sections) == 1
    for section in sections:
        if section["beat"] not in {"arrival", "breather"}:
            continue
        x0, end = section["x"], section["x"] + section["width"]
        assert not set("ME^") & set("".join(row[x0:end] for row in chapter["tiles"]))
        for key in ("movingPlatforms", "tiltingPlatforms", "windColumns"):
            for feature in chapter[key]:
                travel = feature.get("range", 0) if feature.get("axis") == "horizontal" else 0
                left = feature["x"] - travel
                right = feature["x"] + feature["width"] + travel
                assert right <= x0 or left >= end


def test_optional_rewards_are_supported_reachable_and_spread_through_chapter(chapter):
    tiles = chapter["tiles"]
    reached = reachable_from(tiles, find_spawn(tiles))
    logos = [(x, y) for y, row in enumerate(tiles) for x, glyph in enumerate(row) if glyph == "O"]
    assert len(logos) >= 3
    assert min(x for x, _ in logos) < chapter["width"] * 0.25
    assert max(x for x, _ in logos) > chapter["width"] * 0.75
    for x, y in logos:
        assert (x, y) in reached
        assert tiles[y + 1][x] in {"=", "+"}
    assert chapter["reachability"]["bossReachableWithoutRare"]
    assert chapter["attempt"] == 0


def test_no_consecutive_tower_or_staircase_reward_routes(chapter):
    family = {"sky-well": "tower", "twin-towers": "tower", "switchback": "stairs", "archive-stacks": "stairs", "hoist-loft": "hoist"}
    branches = [family.get(s["branchRecipe"], "chain") for s in chapter["placements"] if s["branchRecipe"]]
    assert all(a != b for a, b in zip(branches, branches[1:]))


def test_moving_platforms_have_clear_travel_and_headroom(chapter):
    assert chapter["movingPlatforms"]
    for feature in chapter["movingPlatforms"]:
        dx = feature["range"] if feature["axis"] == "horizontal" else 0
        dy = feature["range"] if feature["axis"] == "vertical" else 0
        for y in range(feature["y"] - dy - 2, feature["y"] + dy + 2):
            for x in range(feature["x"] - dx, feature["x"] + feature["width"] + dx):
                assert chapter["tiles"][y][x] == ".", (feature, x, y)


def test_every_spire_keeps_its_ride_landing_and_safe_return(chapter):
    floor = chapter["height"] - 4
    first_traversal = next(s for s in chapter["placements"] if s["beat"] == "traversal")
    assert first_traversal["route"] == "spire"
    assert first_traversal["x"] < chapter["width"] / 2
    for section in chapter["placements"]:
        if section["route"] != "spire":
            continue
        layout = spire_layout(section, floor)
        hoist, shelf = layout["hoist"], layout["shelf"]
        assert hoist is not None and shelf is not None
        cab = next(h for h in chapter["movingPlatforms"] if h["x"] == hoist["x"] and h.get("motion") == "hoist")
        assert cab["restY"] == floor - layout["stairs"][-1][2] - 1
        assert cab["crownY"] == shelf["y"] + 1
        reward = "O" if section["beat"] == "climax" else "C"
        assert chapter["tiles"][shelf["y"] - 1][shelf["left"] + 1] == reward
        assert all(chapter["tiles"][y][shelf["ladder"]] in {"L", "+"} for y in range(shelf["y"], floor))
        assert all(chapter["tiles"][floor][x] == "#" for x in range(hoist["x"], shelf["right"]))
        for key in ("movingPlatforms", "tiltingPlatforms", "windColumns"):
            for other in chapter[key]:
                if other is cab:
                    continue
                travel = other.get("range", 0) if other.get("axis") == "horizontal" else 0
                assert (other["x"] + other["width"] + travel <= section["x"]
                        or other["x"] - travel >= section["x"] + section["width"])


@pytest.mark.parametrize("width", [24, 25, 26, 27, 36])
def test_spire_stairs_climb_toward_the_exit_and_leave_room_for_a_hoist(width):
    section = {"x": 40, "width": width, "route": "spire", "rise": 4, "beat": "traversal"}
    layout = spire_layout(section, 58)
    heights = [height for _left, _right, height in layout["stairs"]]
    assert heights == ([1, 2, 3] if width < 27 else [1, 2, 3, 4])
    assert layout["stairs"][0][0] < layout["stairs"][-1][0]
    hoist = layout["hoist"]
    assert hoist["x"] >= layout["stairs"][-1][1]
    assert hoist["rest"] > hoist["crown"]
    shelf = layout["shelf"]
    assert shelf["left"] >= hoist["x"] + hoist["span"]
    assert shelf["y"] < hoist["crown"]


@pytest.mark.parametrize("recipe", ["sky-well", "twin-towers", "switchback", "archive-stacks", "suspended-chain", "bumper-gallery", "broken-bridge"])
@pytest.mark.parametrize("mirrored", [False, True])
def test_tall_ridge_under_each_branch_can_be_jumped_through_without_a_ladder(recipe, mirrored):
    floor = 36
    canvas = [list("." * 80) for _ in range(floor)] + [list("#" * 80) for _ in range(4)]
    section = dict(x=20, width=30, beat="discovery", route="ridge", rise=4,
                   mirrored=mirrored, branchRecipe=recipe)
    paint_chapter_one_section(canvas, section, floor, "standard", include_optional=True)
    tiles = normalize_ladder_tiles(["".join(row) for row in canvas])
    if recipe == "bumper-gallery":
        bx, by = next((x, y) for y, row in enumerate(tiles) for x, glyph in enumerate(row) if glyph == "^")
        assert tiles[by + 1][bx] in {"#", "="}
    body = Body(18 * TILE, floor * TILE - 18, 0, 0, True, 7, 0, 1)
    for _ in range(500):
        body = step_body(body, InputState(right=True, jump=True, jump_pressed=True), tiles)
        if body.x >= 51 * TILE:
            break
    assert body.x >= 51 * TILE, (recipe, mirrored, body)


def test_seed_changes_route_order_and_spacing_not_only_decoration():
    profile = load_content().chapter_profile("corrupted-install")["generation"]
    signatures = set()
    for seed in range(12):
        sections = plan_chapter_one(
            288, 32, tuple(profile["recipes"]), tuple(profile["sectorMotifs"]),
            Streams(f"plan-{seed}")["layout"], include_optional=True,
        )
        signatures.add(tuple((s["width"], s["route"], s["branchRecipe"], s["mirrored"]) for s in sections))
    assert len(signatures) == 12


@pytest.mark.parametrize("width,height,sector_width,optional", [(160, 32, 64, False), (160, 32, 20, True), (512, 96, 64, True), (256, 60, 32, False)])
def test_small_large_and_optional_free_content_profiles_still_complete(width, height, sector_width, optional):
    profile = deepcopy(load_content().chapter_profile("corrupted-install"))
    profile["generation"].update(widthBase=dict.fromkeys(("casual", "standard", "precise"), width), heightBase=height, sectorWidth=sector_width)
    c = _paint_macro_level(
        "corrupted-install", 0, Streams("profile-bounds"), difficulty="standard",
        include_optional=optional, force_logo=False, attempt=0, profile=profile,
    )
    report = validate_level(c["tiles"], require_all_logos=True)
    assert report["ok"], report["errors"]
    assert c["editPickupCount"] >= 3


def test_cosmetic_rng_draws_cannot_rewrite_chapter_one_collision():
    profile = load_content().chapter_profile("corrupted-install")
    first, changed = Streams("cosmetic-isolation"), Streams("cosmetic-isolation")
    for _ in range(31):
        changed["cosmetics"].random()
    options = dict(difficulty="standard", include_optional=True, force_logo=True, attempt=0, profile=profile)
    assert _paint_macro_level("corrupted-install", 0, first, **options)["tiles"] == _paint_macro_level("corrupted-install", 0, changed, **options)["tiles"]


def test_stranded_edit_reward_is_rejected_even_when_the_boss_is_reachable(chapter):
    tiles = list(chapter["tiles"])
    tiles[1] = tiles[1][:2] + "O" + tiles[1][3:]
    report = validate_level(tiles, require_all_logos=True)
    assert report["bossReachableWithoutRare"]
    assert not report["ok"]
    assert "logo-unreachable:2:1" in report["errors"]


def test_workshop_keeps_an_unedited_jump_and_a_three_tile_covered_bridge(chapter):
    from omega_omarchy.zone_delta import apply_operations
    section = next(s for s in chapter["placements"] if s["route"] == "workshop")
    plan = workshop_layout(section, chapter["height"] - 4)
    floor, (a, b) = plan["floor"], plan["gap"]
    assert chapter["tiles"][plan["pickup"][1]][plan["pickup"][0]] == "O"
    assert next(spawn["variant"] for spawn in chapter["enemySpawns"]
                if (spawn["x"], spawn["y"]) == plan["sentry"]) == "lint-launcher"
    edits = [{"op": "place", "x": x, "y": floor, "tile": "="} for x in range(a, b)]
    bridged = apply_operations(chapter["tiles"], edits)
    for tiles, jump in ((chapter["tiles"], True), (bridged, False)):
        body = Body((a - 2) * TILE, floor * TILE - 18, 0, 0, True, 7, 0, 1)
        lowest = body.feet[1]
        for tick in range(70):
            body = step_body(body, InputState(right=True, jump=jump and tick < 12, jump_pressed=jump and tick == 3), tiles)
            lowest = max(lowest, body.feet[1])
            if body.x >= (b + 1) * TILE:
                break
        assert body.x >= (b + 1) * TILE
        assert lowest <= floor * TILE + .1, "crossing must avoid the corrupt code"


def test_later_encounter_offers_a_guarded_roof_and_low_cache(chapter):
    encounters = [s for s in chapter["placements"] if s["beat"] == "encounter"]
    assert [s["route"] for s in encounters[:2]] == ["workshop", "underpass"]
    section = encounters[1]
    plan = underpass_layout(section, chapter["height"] - 4)
    floor, (a, b) = plan["floor"], plan["roof"]
    assert all(chapter["tiles"][floor - 2][x] == "=" for x in range(a, b))
    assert all(chapter["tiles"][floor][x] == "#" for x in range(a - 3, b + 3))
    cx, cy = plan["cache"]
    assert chapter["tiles"][cy][cx] == "C"
    assert (cx, cy) in reachable_from(chapter["tiles"], find_spawn(chapter["tiles"]))
    assert next(spawn["variant"] for spawn in chapter["enemySpawns"]
                if (spawn["x"], spawn["y"]) == plan["sentry"]) == "cache-gremlin"


@pytest.mark.parametrize("direction", [-1, 1])
@pytest.mark.parametrize("release_inside", [False, True])
def test_underpass_slide_clears_roof_and_restores_standing_body(chapter, direction, release_inside):
    section = next(s for s in chapter["placements"] if s["route"] == "underpass")
    plan = underpass_layout(section, chapter["height"] - 4)
    floor, (a, b) = plan["floor"], plan["roof"]
    body = Body(a * TILE - 10 if direction == 1 else b * TILE,
                floor * TILE - 18, 0, 0, True, 7, 0, direction)
    # Walking meets the low ceiling; this is a meaningful slide choice.
    moving = {"left": direction == -1, "right": direction == 1}
    wall = step_body(body, InputState(**moving), chapter["tiles"])
    assert wall.x == pytest.approx(body.x, abs=1e-5)
    for tick in range(100):
        down = tick < 2 if release_inside else tick < 60
        body = step_body(body, InputState(**moving, down=down, down_pressed=tick == 0), chapter["tiles"])
        assert body.feet[1] == pytest.approx(floor * TILE)
    assert body.height == 18 and not body.sliding
    assert body.x >= b * TILE if direction == 1 else body.x + body.width <= a * TILE


@pytest.mark.parametrize("direction", [-1, 1])
def test_underpass_roof_is_reachable_with_one_normal_jump(chapter, direction):
    section = next(s for s in chapter["placements"] if s["route"] == "underpass")
    plan = underpass_layout(section, chapter["height"] - 4)
    floor, (a, b) = plan["floor"], plan["roof"]
    body = Body((a - 3) * TILE if direction == 1 else (b + 2) * TILE,
                floor * TILE - 18, 0, 0, True, 7, 0, direction)
    landed = False
    for tick in range(100):
        body = step_body(body, InputState(left=direction == -1, right=direction == 1,
                                         jump=tick < 25, jump_pressed=tick == 5), chapter["tiles"])
        landed |= body.on_ground and abs(body.feet[1] - (floor - 2) * TILE) < .1
        assert not body.air_jump_used
    assert landed, "ordinary jump must land on the guarded roof"
    assert body.x >= b * TILE if direction == 1 else body.x + body.width <= a * TILE
