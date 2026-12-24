from types import SimpleNamespace
import json

import numpy as np
from PIL import Image
import pygame
import pytest

from omega_omarchy.environment_art import accepted_sources, ground_atlas, deck_atlas, parallax_plane
from omega_omarchy.presentation import FIDELITIES, TILE_ART_SIZE, view_scale
from omega_omarchy.render import Renderer
from omega_omarchy.terrain_visuals import (
    BOTTOM, DECK_COLUMNS, GROUND_COLUMNS, GROUND_ROWS, LEFT, RIGHT, TOP, ground_edges,
)


@pytest.mark.parametrize("fidelity", FIDELITIES)
def test_material_period_joins_and_keeps_existing_tier_density(tmp_path, fidelity):
    pixels = np.random.default_rng(42).integers(0, 256, (128, 256, 3), dtype=np.uint8)
    source = tmp_path / "material.png"
    Image.fromarray(pixels).save(source)
    cell = TILE_ART_SIZE[fidelity]
    ground = np.asarray(ground_atlas(source, cell))
    assert ground.shape == (cell * GROUND_ROWS, cell * GROUND_COLUMNS, 4)
    assert np.array_equal(ground[:, 0], ground[:, -1])
    assert np.array_equal(ground[0], ground[-1])
    assert (ground[:, :, 3] == 255).all()
    deck = np.asarray(deck_atlas(source, cell))
    assert deck.shape == (cell, cell * DECK_COLUMNS, 4)
    assert (deck[0, :, 3] == 255).all()
    assert not deck[-1, :, 3].any()
    assert np.array_equal(deck[:, 0], deck[:, -1])


def test_exposure_changes_only_for_actual_ground_boundaries():
    rows = ["###", "###", "###"]
    assert ground_edges(rows, 1, 1) == 0
    assert ground_edges(rows, 0, 0) == TOP | LEFT
    assert ground_edges(rows, 2, 2) == BOTTOM | RIGHT
    rows[0] = "#.#"
    assert ground_edges(rows, 1, 1) == TOP


@pytest.mark.parametrize("fidelity", FIDELITIES)
def test_world_aligned_cells_reuse_surfaces_and_invalidate_exposed_edges(tmp_path, fidelity):
    pygame.init()
    pygame.display.set_mode((64, 64))
    folder = tmp_path / "fidelity" / fidelity / "tiles"
    folder.mkdir(parents=True)
    cell = TILE_ART_SIZE[fidelity]
    atlas = Image.new("RGBA", (cell * GROUND_COLUMNS, cell * GROUND_ROWS))
    for y in range(GROUND_ROWS):
        for x in range(GROUND_COLUMNS):
            atlas.paste((x * 14 + 20, y * 24 + 20, 90, 255),
                        (x * cell, y * cell, (x + 1) * cell, (y + 1) * cell))
    atlas.save(folder / "corrupted_ground-atlas.png")
    renderer = Renderer(ensure_assets=False)
    renderer.root, renderer._fid_cur, renderer._vs = tmp_path, fidelity, view_scale(fidelity)
    rows = ["#" * (GROUND_COLUMNS + 4) for _ in range(GROUND_ROWS + 3)]
    sim = SimpleNamespace()
    first = renderer._terrain_pattern(sim, "corrupted", "#", 1, 1, rows)
    assert first is renderer._terrain_pattern(
        sim, "corrupted", "#", 1 + GROUND_COLUMNS, 1 + GROUND_ROWS, rows)
    neighbor = renderer._terrain_pattern(sim, "corrupted", "#", 2, 1, rows)
    assert neighbor.get_at((8 * renderer._vs, 8 * renderer._vs)) != first.get_at((8 * renderer._vs, 8 * renderer._vs))
    original = pygame.image.tobytes(first, "RGB")
    rows[0] = "#." + rows[0][2:]
    exposed = renderer._terrain_pattern(sim, "corrupted", "#", 1, 1, rows)
    assert exposed is not first
    assert pygame.image.tobytes(exposed, "RGB") != original
    assert pygame.image.tobytes(first, "RGB") == original
    assert len(renderer._terrain_pattern_cache) == 3
    assert renderer._terrain_pattern(sim, "garden", "#", 1, 1, rows) is None
    pygame.quit()


def test_cutout_plane_has_no_chroma_matte_and_stays_on_canvas(tmp_path):
    master = Image.new("RGBA", (160, 90), (255, 0, 255, 255))
    master.paste((30, 100, 80, 255), (15, 30, 70, 75))
    master.paste((50, 120, 90, 255), (100, 45, 145, 75))
    path = tmp_path / "plane.png"
    master.save(path)
    plane = parallax_plane(path, (320, 180), 2)
    a = np.asarray(plane)
    visible = a[:, :, 3] > 16
    assert visible.any() and not visible.all()
    assert not ((a[:, :, 0] > 150) & (a[:, :, 2] > 150) & visible).any()
    assert plane.height == 180 and plane.width > 320
    assert plane.getchannel("A").getbbox()[3] < plane.height


def test_source_manifest_cannot_escape_its_versioned_directory(tmp_path):
    directory = tmp_path / "overhaul-v1"
    directory.mkdir()
    (tmp_path / "outside.png").touch()
    (directory / "accepted.json").write_text(json.dumps({
        "palettes": {"corrupted": {"ground": "../outside.png"}}}))
    with pytest.raises(ValueError, match="Invalid environment master"):
        accepted_sources(tmp_path)


def test_ground_walkable_lip_uses_the_chapter_deck_material(tmp_path):
    pygame.init()
    pygame.display.set_mode((64, 64))
    folder = tmp_path / "fidelity/ultra/tiles"
    folder.mkdir(parents=True)
    Image.new("RGBA", (64 * GROUND_COLUMNS, 64 * GROUND_ROWS), (40, 50, 60, 255)).save(
        folder / "garden_ground-atlas.png")
    deck = Image.new("RGBA", (64 * DECK_COLUMNS, 64), (176, 148, 82, 255))
    deck.paste((0, 0, 0, 0), (0, 52, deck.width, 64))
    deck.save(folder / "garden_deck-atlas.png")
    renderer = Renderer(ensure_assets=False)
    renderer.root, renderer._fid_cur, renderer._vs = tmp_path, "ultra", 3
    tile = renderer._terrain_pattern(SimpleNamespace(), "garden", "#", 1, 1,
                                     ["...", "###", "###"])
    assert np.allclose(tile.get_at((24, 0))[:3], (176, 148, 82), atol=4)
    assert np.allclose(tile.get_at((24, 24))[:3], (40, 50, 60), atol=2)
    assert not tile.get_flags() & pygame.SRCALPHA
    pygame.quit()
