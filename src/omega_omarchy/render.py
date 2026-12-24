"""Software renderer for play, stills, and headless inspection."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import pygame
from pygame import Surface

from . import INSTALLER_COMPLETION_ACTION, festival_art
from .runtime_assets import BRONZE, PALETTE, asset_dir
from .accessibility import ACTION_LABELS
from .character_pack import decode_png, pose_size, resolve_pack
from .campaign import CAMPAIGN_ROSTER
from .installer import (
    CONFIRM_PROMPT,
    GREETER_TAGLINE,
    NAV_HINT,
    PROGRESS_TIPS,
    PROGRESS_TITLE,
    SETUP_ACCOUNT,
    SETUP_MACHINE,
)

LIME_MARK = (158, 206, 106)
SHIFT_CYAN = (125, 207, 255)
GUM_PURPLE = (173, 142, 230)
BAR_FILL = (164, 172, 214)
BAR_DOT = (80, 86, 112)
from .physics import TILE
from .mob_animation import MOBS, mob_facing, mob_flip, mob_rel, mob_tilt
from .combat import RECRUIT_TRUST, RECRUIT_DOGMA, RECRUIT_BS, companion_combo_actions, focus_tier
from .enemy_visuals import attack as draw_enemy_attack, mob_trail, warning as draw_enemy_warning
from .arena import EARLY_PRESSURE, JOB_FOCUS, current_pattern
from .chapter_jobs import JOBS
from .field_effects import (
    bomb_burst, boss_energy, boss_heated_aura, boss_projectile, conveyor_deck_draw,
    crosswind_draw, crumble_marks, empty_stamp_hand, enemy_resolve_bar,
    firewall_shield_bar, job_marker, kick_arc, linker_tether_beam, phase_platform_draw,
    relay, spark_emitter_draw, stamp_hand_pose, stamp_impact, vault_lock,
)
from .invisible_platform import platform_alpha
from .corruption import GRACE_TICKS, PICKUP_KINDS, pickup_visible
from .terrain_visuals import BOTTOM, DECK_COLUMNS, GROUND_COLUMNS, LEFT, RIGHT, TOP, atlas_cell, ground_edges, traversal_material
from .hud_art import (
    medal_art, METER_HEIGHT, METER_PITCH, METER_STEPS, METER_WIDTH,
    battle_meter_chassis, footer_chassis, header_chassis, meter_chassis, meter_label_plate,
)
from .presentation import (
    CHAR_WORLD_HEIGHT,
    SLIDE_WORLD_DROP,
    FIDELITIES,
    canvas_size,
    migrate_quality,
    view_scale,
)
from .sim import (
    ATTACKS,
    BOSS_SETTLE_TICKS,
    MEDALS,
    BOSS_FIELD_HEALTH,
    CANNON_BARREL_HEIGHT,
    CANNON_BARREL_PIVOT,
    CANNON_BARREL_WIDTH,
    CANNON_BASE_HEIGHT,
    CANNON_BASE_WIDTH,
    CANNON_MAX_CHARGE_TICKS,
    COMBO_WINDOW_TICKS,
    EDIT_PALETTE,
    ITEMS,
    LEVEL_INTRO_BUILD_TICKS,
    LEVEL_INTRO_EXIT_FADE_TICKS,
    LEVEL_INTRO_HOLD_TICKS,
    LEVEL_INTRO_LEVEL_FADE_TICKS,
    LEVEL_INTRO_MAP_FADE_TICKS,
    LEVEL_INTRO_TICKS,
    LEVEL_INTRO_WHITE_HOLD_TICKS,
    LEVEL_INTRO_WORLD_REVEAL_TICK,
    NETWORK_TICKS,
    OMEGA_LETTERS,
    PROLOGUE_BEATS,
    PROLOGUE_LOGIN_FLASH_HOLD_TICKS,
    PROLOGUE_LOGIN_FLASH_IN_TICKS,
    PROLOGUE_LOGIN_FLASH_OUT_TICKS,
    PROLOGUE_PASSWORD,
    PROLOGUE_SKIP_HOLD_TICKS,
    PROLOGUE_TYPE_TICKS,
    STAGE_MAP_FLASH_HOLD_TICKS,
    STAGE_MAP_FLASH_IN_TICKS,
    STAGE_MAP_FLASH_OUT_TICKS,
    STAGE_MAP_TRANSITION_TICKS,
    STAGE_NODE_POSITIONS,
    GameSim,
    cow_cannon_geometry,
)

INTERNAL = (320, 180)  # logical camera in world pixels; fidelity only changes raster density
# Secondary instructions still need to be readable on the dark installer.
# Theme "muted" is suitable for decoration, but too dark for required keys.
CONTROL_HINT = tuple((4 * fg + bg) // 5 for fg, bg in zip(PALETTE["fg"], PALETTE["dark"]))
# Kept for save/inspect compatibility. Collision never reads this.
QUALITY_SCALE = {
    "eight-bit": 2,
    "sixteen-bit": 2,
    "clean-pixel": 2,
    "crt": 2,
    "high": 3,
    "ultra": 4,
}
BOSS_WORLD_HEIGHT = 52
ENEMY_WORLD_HEIGHT = 24
PROLOGUE_MIND_HERO_X = 164
PROLOGUE_MIND_HERO_FEET_Y = 122
PROLOGUE_MIND_HERO_HEIGHT = 38
PROLOGUE_MIND_HERO_ANGLE = -8.0
PROLOGUE_MIND_BRAIN = (181, 92)
PROLOGUE_DOOR_END_SCALE = 0.435


def parallax_offset(layer_width: int, viewport_width: int, camera_x: float, max_camera_x: float, depth: float) -> int:
    """Reveal one finite panorama without wrapping or duplicating its bitmap."""

    travel = max(0, layer_width - viewport_width)
    progress = 0.0 if max_camera_x <= 0 else max(0.0, min(1.0, camera_x / max_camera_x))
    return -round(travel * progress * max(0.0, min(1.0, depth)))


def foreground_parallax_y(camera_y: float, max_camera_y: float, raster_scale: int) -> int:
    """Keep ground-affixed foreground art in exact vertical world lockstep."""

    vertical_ascent = max(0.0, max_camera_y - camera_y)
    return round(vertical_ascent * raster_scale)


def background_parallax_y(
    camera_y: float,
    max_camera_y: float,
    depth: float,
    raster_scale: int,
) -> int:
    """Ground-register a structural scenery plane without adding time drift."""

    vertical_ascent = max(0.0, max_camera_y - camera_y)
    factor = max(0.0, min(0.28, 0.08 + depth * 0.13))
    cap = max(40.0, max_camera_y * 0.14)
    return round(min(cap, vertical_ascent * factor) * raster_scale)


class Renderer:
    def __init__(self, *, ensure_assets: bool = True):
        self.root = asset_dir()
        if ensure_assets and not (self.root / "characters" / "david_sixteen-bit_ots.png").exists():
            # Asset generation depends on Pillow and NumPy and belongs to the
            # developer build, not the browser runtime.
            from .assets import build_assets

            build_assets(self.root)
        pygame.font.init()
        self._font_cache: dict[tuple[int, int, bool], pygame.font.Font] = {}
        self._omarchy_font_cache: dict[tuple[int, int], pygame.font.Font] = {}
        self.cache: dict[str, Surface] = {}
        self._persist: Surface | None = None
        self._curve_cache: dict[tuple[int, int, int, int], tuple[tuple[int, int, int], ...]] = {}
        self._crt_overlay_cache: dict[tuple[int, ...], Surface] = {}
        self._actor_transform_cache: dict[tuple[Any, ...], Surface] = {}
        self._tile_blit_cache: dict[tuple[Any, ...], Surface] = {}
        self._terrain_atlas_cache: dict[tuple[str, str, str], Surface | None] = {}
        self._terrain_pattern_cache: dict[tuple[Any, ...], Surface] = {}
        self._parallax_scale_cache: dict[tuple[Any, ...], tuple[Surface, pygame.Rect]] = {}
        self._world_backdrop: Surface | None = None
        self._defeat_energy: Surface | None = None
        self._world_backdrop_key: tuple[Any, ...] | None = None
        self._world_backdrop_previous_key: tuple[Any, ...] | None = None
        # The browser's default per-pixel blitter is costly on large scenery.
        # SDL2 preserves coverage and colors, with at most two RGB units of
        # rounding difference in the scenery comparison. Native SDL stays on
        # its existing path, where this change does not provide the same gain.
        self._parallax_blit_flags = pygame.BLEND_ALPHA_SDL2 if sys.platform == "emscripten" else 0
        self._image_metadata: dict[str, dict] = {}
        self._scene_background_cache: dict[tuple[Any, ...], tuple[Surface, bool]] = {}
        self._scene_art_cache: dict[tuple[Any, ...], Surface] = {}
        self._platform_cache: dict[tuple[Any, ...], Surface] = {}
        self._panel_cache: dict[tuple[Any, ...], Surface] = {}
        self._solid_overlay_cache: dict[tuple[Any, ...], Surface] = {}
        self._hud_brand_cache: dict[tuple[int, str, str], Surface] = {}
        self._character_fit_cache: dict[tuple[Any, ...], Surface] = {}
        self._cannon_barrel_cache: dict[tuple[Any, ...], Surface] = {}
        self._portal_view_cache: dict[tuple[Any, ...], Surface] = {}
        self._cow_title_cache: dict[tuple[Any, ...], Surface] = {}
        self._corruption_texture_cache: dict[tuple[Any, ...], Surface] = {}
        self._icon_fit_cache: dict[tuple[str, str, tuple[int, int], bool], Surface] = {}
        self._fit_text_cache: dict[tuple[Any, ...], Surface] = {}
        self._blit_text_cache: dict[tuple[Any, ...], Surface] = {}
        self._flash_overlay: Surface | None = None
        self._flash_color: tuple[int, int, int] | None = None
        self._use_surface_alpha_flash = sys.platform == "emscripten"
        self._vs = 1
        self._fid_cur = "ultra"
        self._iw, self._ih = INTERNAL
        self._canvas: Surface | None = None
        self._stage_transition_source: Surface | None = None
        self._stage_transition_active = False
        self._character_roots: dict[tuple[str, str], Path | None] = {}
        self._character_errors: dict[tuple[str, str], str] = {}
        self._fid_key_cache: dict[tuple[str, str], str] = {}
        self._credits_renderer = None

    def _load(self, rel: str) -> Surface:
        if rel not in self.cache:
            path = self.root / rel
            self.cache[rel] = pygame.image.load(str(path)).convert_alpha()
        return self.cache[rel]

    def _fid(self, sim: GameSim, rel: str) -> Surface:
        # frame() resolves and stashes the fidelity once via _layout(); sim
        # never mutates mid-frame, so every other call site in the same
        # frame can reuse it instead of re-deriving it (a dict copy plus a
        # handful of lookups) per tile/actor/icon.
        fid = self._fid_cur
        cache_key = (fid, rel)
        key = self._fid_key_cache.get(cache_key)
        if key is None:
            candidate = self.root / "fidelity" / fid / rel
            key = f"fidelity/{fid}/{rel}" if candidate.is_file() else rel
            self._fid_key_cache[cache_key] = key
        return self._load(key)

    def _active_fid(self, sim: GameSim) -> str:
        if sim.scene == "installer" or (sim.scene in {"credits", "chapter-credits", "ending"} and sim.credits_return_scene == "installer"):
            step = sim.installer.step
            page = sim.installer.gum_page()
            if sim.scene == "installer" and step == "quality" and page:
                idx = int(page.get("index") or 0)
                if 0 <= idx < len(FIDELITIES):
                    return FIDELITIES[idx]
            return getattr(sim.installer.choices, "fidelity", "ultra") or "ultra"
        fid, _ = migrate_quality(sim.quality, sim.settings)
        return getattr(sim, "fidelity", None) or fid

    def _character_sprite(self, sim: GameSim, pose: str) -> Surface:
        if sim.scene == "installer" or sim.world is None:
            self._character_roots.update(sim.installer.character_roots)
        record = sim.installer.choices.character.to_record() if sim.scene == "installer" or sim.world is None else sim.world.character
        pack_id, digest = str(record.get("assetPack") or ""), str(record.get("assetDigest") or "")
        key = (pack_id, digest)
        if pack_id and key not in self._character_roots:
            try:
                self._character_roots[key] = resolve_pack(record, assets=self.root)
            except (ValueError, OSError, KeyError, TypeError) as error:
                self._character_roots[key] = None
                self._character_errors[key] = str(error)
        root = self._character_roots.get(key)
        if key in self._character_errors:
            warning = self._character_errors[key] + " Using David art."
            if warning not in sim.messages:
                sim.messages.append(warning)
        if root:
            # Called directly (e.g. character-pack validation) without a
            # preceding frame(), so _fid_cur can be stale here; re-derive.
            fid = self._active_fid(sim)
            path = root / fid / f"{pose}.png"
            key_path = str(path)
            if key_path not in self.cache:
                pixels = decode_png(path.read_bytes())
                self.cache[key_path] = pygame.image.frombytes(pixels, pose_size(pose, fid), "RGBA").convert_alpha()
            return self.cache[key_path]
        # Legacy custom records had no complete art pack. Resolve the entire
        # character to David consistently instead of mixing partial recolors.
        return self._fid(sim, f"characters/david_{pose}.png")

    def preload_character_portraits(self, session) -> None:
        """Warm one selection image per frame using already validated packs."""
        self._character_roots.update(session.character_roots)
        for root in session.character_roots.values():
            for fid in FIDELITIES:
                path = root / fid / "portrait.png"
                if str(path) not in self.cache:
                    self.cache[str(path)] = pygame.image.frombytes(
                        decode_png(path.read_bytes()), pose_size("portrait", fid), "RGBA").convert_alpha()
                    return
        for fid in FIDELITIES:
            rel = f"fidelity/{fid}/characters/david_portrait.png"
            if rel not in self.cache:
                self._load(rel)
                return

    def _layout(self, sim: GameSim) -> tuple[str, int, int, int]:
        fid = self._active_fid(sim)
        vs = view_scale(fid)
        w, h = canvas_size(fid)
        return fid, vs, w, h

    def _font(self, *, big: bool = False, logical_size: int | None = None, bold: bool = False) -> pygame.font.Font:
        vs = self._vs
        size = logical_size or (16 if big else 10)
        key = (vs, size, bold)
        if key not in self._font_cache:
            # The browser and minimal Linux installations have no dependable
            # system monospace font. Bundle the same face everywhere so arrow
            # bindings, punctuation and layout survive without fontconfig.
            name = "DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"
            self._font_cache[key] = pygame.font.Font(str(self.root / "ui" / name), size * vs)
        return self._font_cache[key]

    def _omarchy_font(self, logical_size: int) -> pygame.font.Font:
        """Load the vendored vectorized wordmark alphabet for display titles."""

        key = (self._vs, logical_size)
        if key not in self._omarchy_font_cache:
            source = self.root / "ui" / "omarchy-font.ttf"
            if source.is_file():
                self._omarchy_font_cache[key] = pygame.font.Font(
                    str(source), logical_size * self._vs
                )
            else:
                self._omarchy_font_cache[key] = self._font(logical_size=logical_size, bold=True)
        return self._omarchy_font_cache[key]

    def _lp(self, x: int, y: int) -> tuple[int, int]:
        return x * self._vs, y * self._vs

    def _lr(self, x: int, y: int, w: int, h: int) -> pygame.Rect:
        v = self._vs
        return pygame.Rect(x * v, y * v, w * v, h * v)

    def _fit(self, img: Surface, size: tuple[int, int]) -> Surface:
        if img.get_size() == size:
            return img
        if img.get_width() > size[0] or img.get_height() > size[1]:
            return pygame.transform.smoothscale(img, size)
        return pygame.transform.scale(img, size)

    def _fid_fit(self, sim: GameSim, rel: str, size: tuple[int, int], *, flip: bool = False) -> Surface:
        """Fit an asset, cached by fidelity, path, size and orientation.

        Many world entities (items, the penguin pickup, the logo) reuse the
        same source art and the same on-screen size every frame; only their
        position changes. Re-running _fit for each instance every frame was
        pure waste at higher fidelity, where scaling cost the most.
        """
        cache_key = (self._fid_cur, rel, size, flip)
        fitted = self._icon_fit_cache.get(cache_key)
        if fitted is None:
            fitted = self._fit(self._fid(sim, rel), size)
            if flip:
                fitted = pygame.transform.flip(fitted, True, False)
            if len(self._icon_fit_cache) >= 256:
                self._icon_fit_cache.clear()
            self._icon_fit_cache[cache_key] = fitted
        return fitted

    def _fit_character(self, image: Surface, size: tuple[int, int]) -> Surface:
        """Read-only fit of an accepted pose; source identity distinguishes packs."""
        key = (image, size)
        fitted = self._character_fit_cache.get(key)
        if fitted is None:
            fitted = self._fit(image, size)
            if len(self._character_fit_cache) >= 64:
                self._character_fit_cache.clear()
            self._character_fit_cache[key] = fitted
        return fitted

    def _solid_overlay(self, size: tuple[int, int], color: tuple[int, ...]) -> Surface:
        """Reuse constant fills, using SDL's uniform-alpha fast path on web.

        Like screen flashes, uniform-alpha blending can round a color channel
        one level differently. Native rendering retains its exact arithmetic.
        """
        key = (size, color)
        overlay = self._solid_overlay_cache.get(key)
        if overlay is None:
            if self._use_surface_alpha_flash and len(color) == 4:
                overlay = Surface(size)
                overlay.fill(color[:3])
                overlay.set_alpha(color[3])
            else:
                overlay = Surface(size, pygame.SRCALPHA)
                overlay.fill(color)
            if len(self._solid_overlay_cache) >= 24:
                self._solid_overlay_cache.clear()
            self._solid_overlay_cache[key] = overlay
        return overlay

    @staticmethod
    def _opaque_tile(image: Surface) -> Surface:
        """Avoid alpha blending only when every fitted pixel is fully opaque."""
        if (image.get_flags() & pygame.SRCALPHA and image.get_colorkey() is None
                and image.get_alpha() in (None, 255)
                and pygame.mask.from_surface(image, 254).count() == image.get_width() * image.get_height()):
            return image.convert()
        return image

    def _world_background(
        self, surf: Surface, sky: tuple[int, int, int],
        layers: list[tuple[Surface, tuple[int, int], pygame.Rect]],
    ) -> None:
        """Reuse one settled backdrop; all actors and effects stay outside it.

        Key the actual raster positions, including parallax rounding. Wait for
        a repeated key before making a copy so continuous camera motion does
        not pay for a full-screen snapshot on every frame.
        """
        key = (surf.get_size(), surf.get_masks(), sky, self._parallax_blit_flags,
               tuple((image, xy, tuple(bounds)) for image, xy, bounds in layers))
        full_clip = surf.get_clip() == surf.get_rect()
        if full_clip and key == self._world_backdrop_key and self._world_backdrop is not None:
            surf.blit(self._world_backdrop, (0, 0))
        else:
            surf.fill(sky)
            for image, xy, bounds in layers:
                surf.blit(image, xy, bounds, special_flags=self._parallax_blit_flags)
            if full_clip and key == self._world_backdrop_previous_key:
                self._world_backdrop = surf.copy()
                self._world_backdrop_key = key
        self._world_backdrop_previous_key = key if full_clip else None

    def _image_entry(self, layer: Surface, rel: str, manifest: str = "parallax-bounds.json") -> dict:
        """Read size-checked offline metadata for the resolved fidelity asset."""
        key = self._fid_key_cache.get((self._fid_cur, rel), rel)
        folder = str(Path(key).parent)
        metadata_key = str(Path(folder) / manifest)
        if metadata_key not in self._image_metadata:
            try:
                metadata = json.loads((self.root / metadata_key).read_text())
                self._image_metadata[metadata_key] = metadata if isinstance(metadata, dict) else {}
            except (OSError, ValueError):
                self._image_metadata[metadata_key] = {}
        entry = self._image_metadata[metadata_key].get(Path(key).name, {})
        if isinstance(entry, dict) and entry.get("size") == list(layer.get_size()):
            return entry
        return {}

    def _parallax_bounds(self, layer: Surface, rel: str) -> pygame.Rect:
        """Read offline alpha bounds; old/unlisted assets remain supported."""
        values = self._image_entry(layer, rel).get("bounds")
        if (isinstance(values, list) and len(values) == 4
                and all(type(value) is int and value >= 0 for value in values)):
            rect = pygame.Rect(values)
            if rect.right <= layer.get_width() and rect.bottom <= layer.get_height():
                return rect
        return layer.get_bounding_rect(min_alpha=1)

    def _scene_layer(self, sim: GameSim, rel: str, shade: tuple[int, ...] | None = None) -> tuple[Surface, bool]:
        """Cache the original smoothscale, baking tint only over opaque art."""
        size = (self._iw, self._ih)
        key = (self._fid_cur, rel, size, shade)
        prepared = self._scene_background_cache.get(key)
        if prepared is None:
            source = self._fid(sim, rel)
            image = pygame.transform.smoothscale(source, size)
            opaque = self._image_entry(source, rel, "scene-backgrounds.json").get("opaque") is True
            if opaque:
                background = Surface(size)
                background.blit(image, (0, 0))
                if shade is not None:
                    background.blit(self._solid_overlay(size, shade), (0, 0))
                image = background
            prepared = (image, opaque)
            if len(self._scene_background_cache) >= 16:
                self._scene_background_cache.clear()
            self._scene_background_cache[key] = prepared
        return prepared

    def _scene_background(self, surf: Surface, sim: GameSim, rel: str,
                          shade: tuple[int, ...], fallback: tuple[int, ...]) -> None:
        baked = False
        try:
            image, baked = self._scene_layer(sim, rel, shade)
            surf.blit(image, (0, 0))
        except Exception:
            surf.fill(fallback)
        if not baked:
            surf.blit(self._solid_overlay((self._iw, self._ih), shade), (0, 0))

    def _remember_scene_art(self, key: tuple[Any, ...], image: Surface) -> Surface:
        if len(self._scene_art_cache) >= 96:
            self._scene_art_cache.clear()
        self._scene_art_cache[key] = image
        return image

    def _scene_box(self, size: tuple[int, int], color: tuple[int, ...]) -> Surface:
        key = ("box", self._vs, size, color)
        box = self._scene_art_cache.get(key)
        if box is None:
            box = Surface(size, pygame.SRCALPHA)
            box.fill(color)
            pygame.draw.rect(box, BRONZE, box.get_rect(), max(1, self._vs))
            self._remember_scene_art(key, box)
        return box

    @staticmethod
    def _binding_pair(sim: GameSim, action: str) -> str:
        keyboard = sim.binding_label(action, compact=True)
        gamepad = sim.binding_label(action, device="gamepad", compact=True)
        return f"{keyboard}/{gamepad}"

    def _legible_text_color(self, color: tuple[int, int, int]) -> tuple[int, int, int]:
        """Lift dark 16-bit glyphs without changing panel or world colors."""

        if self._fid_cur != "sixteen-bit":
            return color
        luminance = 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]
        if luminance >= 160:
            return color
        return tuple(min(255, round(channel * 1.15)) for channel in color)

    def blit_text(self, surf: Surface, text: str, xy: tuple[int, int], color: tuple[int, int, int] | None = None, *, fid: str | None = None) -> None:
        color = self._legible_text_color(color or PALETTE["bright_green"])
        cache_key = (text, color, self._vs)
        img = self._blit_text_cache.get(cache_key)
        if img is None:
            img = self._font().render(text, True, color)
            if len(self._blit_text_cache) >= 512:
                self._blit_text_cache.clear()
            self._blit_text_cache[cache_key] = img
        surf.blit(img, self._lp(*xy))

    def fit_text(
        self,
        surf: Surface,
        text: str,
        rect: tuple[int, int, int, int],
        color: tuple[int, int, int] | None = None,
        *,
        align: str = "left",
        max_size: int = 10,
        min_size: int = 6,
        bold: bool = False,
    ) -> pygame.Rect:
        """Fit, then ellipsize, a UI label inside a logical rectangle."""

        color = self._legible_text_color(color or PALETTE["bright_green"])
        x, y, w, h = rect
        # The image only depends on the text/width/style, not where it lands,
        # so most HUD labels (unchanged frame to frame) hit this cache instead
        # of re-running the size search and re-rasterizing every call.
        cache_key = (str(text), w, color, max_size, min_size, bold, self._vs)
        image = self._fit_text_cache.get(cache_key)
        if image is None:
            limit = max(1, w * self._vs)
            chosen = self._font(logical_size=min_size, bold=bold)
            for size in range(max_size, min_size - 1, -1):
                candidate = self._font(logical_size=size, bold=bold)
                if candidate.size(str(text))[0] <= limit:
                    chosen = candidate
                    break
            shown = str(text)
            if chosen.size(shown)[0] > limit:
                ellipsis = "…"
                while shown and chosen.size(shown + ellipsis)[0] > limit:
                    shown = shown[:-1]
                shown = shown.rstrip() + ellipsis
            image = chosen.render(shown, True, color)
            if len(self._fit_text_cache) >= 512:
                self._fit_text_cache.clear()
            self._fit_text_cache[cache_key] = image
        px = x * self._vs
        if align == "center":
            px += (w * self._vs - image.get_width()) // 2
        elif align == "right":
            px += w * self._vs - image.get_width()
        py = y * self._vs + max(0, (h * self._vs - image.get_height()) // 2)
        return surf.blit(image, (px, py))

    def wrapped_text(
        self,
        surf: Surface,
        text: str,
        rect: tuple[int, int, int, int],
        color: tuple[int, int, int],
        *,
        max_lines: int = 2,
        logical_size: int = 8,
    ) -> tuple[str, ...]:
        x, y, w, h = rect
        words = str(text).split()
        lines: list[str] = []
        font = self._font(logical_size=logical_size)
        while words and len(lines) < max_lines:
            line = words.pop(0)
            while words and font.size(f"{line} {words[0]}")[0] <= w * self._vs:
                line += " " + words.pop(0)
            lines.append(line)
        if words and lines:
            lines[-1] += " …"
        line_h = max(1, h // max(1, max_lines))
        for i, line in enumerate(lines):
            self.fit_text(surf, line, (x, y + i * line_h, w, line_h), color, max_size=logical_size, min_size=6)
        return tuple(lines)

    def _panel(self, surf: Surface, rect: tuple[int, int, int, int], *, fill: tuple[int, int, int] = (8, 10, 18)) -> None:
        try:
            size = (rect[2] * self._vs, rect[3] * self._vs)
            key = (self._fid_cur, size, fill)
            panel = self._panel_cache.get(key)
            if panel is None:
                frame = self._load(f"fidelity/{self._fid_cur}/ui/panel.png")
                fitted = self._fit(frame, size)
                # The original first filled this rectangle opaquely, then
                # blended its frame. Bake that exact result once so repeated
                # panels can use an opaque copy instead of another alpha pass.
                panel = Surface(size)
                panel.fill(fill)
                panel.blit(fitted, (0, 0))
                if len(self._panel_cache) >= 32:
                    self._panel_cache.clear()
                self._panel_cache[key] = panel
            surf.blit(panel, self._lp(rect[0], rect[1]))
        except Exception:
            pygame.draw.rect(surf, fill, self._lr(*rect))
            pygame.draw.rect(surf, BRONZE if self._fid_cur == "ultra" else LIME_MARK, self._lr(*rect), max(1, self._vs))

    def frame(self, sim: GameSim) -> Surface:
        fid, vs, iw, ih = self._layout(sim)
        self._fid_cur = fid
        self._vs = vs
        self._iw, self._ih = iw, ih
        if self._canvas is None or self._canvas.get_size() != (iw, ih):
            self._canvas = Surface((iw, ih))
        transition_active = sim.scene == "stage-map" and sim.stage_map_transition_ticks > 0
        if transition_active and not self._stage_transition_active:
            self._stage_transition_source = self._canvas.copy()
        self._stage_transition_active = transition_active
        surf = self._canvas
        if sim.scene == "installer":
            surf.fill(PALETTE.get("bg", PALETTE["dark"]))
        else:
            surf.fill(PALETTE["dark"])
        if sim.scene == "installer":
            self._installer(surf, sim)
        elif sim.scene == "prologue":
            self._prologue(surf, sim)
        elif sim.scene == "stage-map":
            self._stage_map(surf, sim)
        elif sim.scene == "appeal":
            self._appeal(surf, sim)
        elif sim.scene == "level-intro":
            self._level_intro(surf, sim)
        elif sim.scene == "pause":
            self._world(surf, sim)
            self._pause(surf, sim)
        elif sim.scene == "audio-settings":
            self._world(surf, sim)
            self._audio_settings(surf, sim)
        elif sim.scene == "items":
            self._world(surf, sim)
            self._items(surf, sim)
        elif sim.scene == "remap":
            self._world(surf, sim)
            self._remap(surf, sim)
        elif sim.scene == "customize":
            self._world(surf, sim)
            self._customize(surf, sim)
        elif sim.scene == "flight":
            self._world(surf, sim)
            self._flight(surf, sim)
        elif sim.scene == "network":
            self._network(surf, sim)
        elif sim.scene == "edit":
            self._world(surf, sim)
            self._ots(surf, sim)
        elif sim.scene == "turn":
            self._world(surf, sim)
            self._turn(surf, sim)
        elif sim.scene == "reroll-confirm":
            self._world(surf, sim)
            self._reroll_confirm(surf, sim)
        elif sim.scene == "recovery":
            self._world(surf, sim)
            self._recovery(surf, sim)
        elif sim.scene == "chapter-complete":
            self._world(surf, sim)
            self._chapter_complete(surf, sim)
        elif sim.scene == "chapter-credits":
            self._cinematic_credits(surf, sim)
        elif sim.scene == "oligarchy":
            self._oligarchy(surf, sim)
        elif sim.scene in {"ending", "credits"}:
            self._cinematic_credits(surf, sim)
        else:
            self._world(surf, sim)
            self._hud(surf, sim)
            if sim.combat and sim.scene == "action":
                self._combat_action(surf, sim)
            if sim.flash_ticks > 0:
                self._flash(surf, sim)
            if sim.scene == "action" and sim.active_palette == "cow" and sim.cow_reveal_ticks > 0:
                self._cow_reveal(surf, sim)
        if sim.audio_captions and sim.audio_caption and sim.audio_caption_ticks > 0:
            self._audio_caption(surf, sim.audio_caption)
        record = sim.installer.choices.character.to_record() if sim.scene == "installer" else (sim.world.character if sim.world else {})
        missing_key = (str(record.get("assetPack") or ""), str(record.get("assetDigest") or ""))
        if missing_key in self._character_errors:
            pygame.draw.rect(surf, (42, 27, 21), self._lr(8, 2, 304, 14))
            self.fit_text(surf, f"Missing {missing_key[0]} art · using David · reinstall saved pack", (12, 3, 296, 12), PALETTE["yellow"], max_size=7, min_size=5)
        _, disp = migrate_quality(sim.quality, sim.settings)
        fid = self._fid_cur
        disp = getattr(sim, "display", None) or disp
        crt = (sim.settings.get("crt") or {}) if sim.settings else {}
        reduced = bool(sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion)
        if disp == "crt" and not reduced and sim.scene not in {"ending", "credits", "chapter-credits"}:
            surf = self._crt(surf, crt)
        else:
            self._persist = None
        if not transition_active:
            self._stage_transition_source = None
        return surf

    def _posterize(self, surf: Surface, colors: int) -> Surface:
        arr = pygame.surfarray.array3d(surf)
        factor = max(1, 256 // max(2, int(colors ** (1 / 3))))
        arr = (arr // factor) * factor
        out = Surface(surf.get_size())
        pygame.surfarray.blit_array(out, arr)
        return out

    def _curve(self, surf: Surface, amount: float) -> Surface:
        """Fast curved-screen approximation using SDL-accelerated row bands.

        The former implementation copied the full framebuffer into NumPy and
        performed an allocating advanced-index remap every frame. This keeps
        work in pygame/SDL's compiled scaling paths and caches only a tiny row
        geometry table when the slider or fidelity changes.
        """

        amount = max(0.0, min(1.0, float(amount)))
        if amount <= 0.0:
            return surf
        w, h = surf.get_size()
        key = (w, h, round(amount * 1000), self._vs)
        cached = self._curve_cache.get(key)
        if cached is None:
            band_h = max(2, 2 * self._vs)
            max_inset = max(1, round(w * 0.065 * amount))
            geometry: list[tuple[int, int, int]] = []
            for y in range(0, h, band_h):
                height = min(band_h, h - y)
                normalized_y = abs((y + height * 0.5) - h * 0.5) / max(1.0, h * 0.5)
                inset = round(max_inset * normalized_y * normalized_y)
                # Integer-pixel inset changes are sparse at the deliberately
                # subtle end of the slider. Merge equal neighboring bands so
                # the normal 12% setting needs only a handful of transforms.
                if geometry and geometry[-1][2] == inset:
                    previous_y, previous_h, _ = geometry[-1]
                    geometry[-1] = (previous_y, previous_h + height, inset)
                else:
                    geometry.append((y, height, inset))
            cached = tuple(geometry)
            if len(self._curve_cache) >= 48:
                self._curve_cache.clear()
            self._curve_cache[key] = cached

        curved = Surface((w, h))
        curved.fill((0, 0, 0))
        for y, height, inset in cached:
            row = surf.subsurface((0, y, w, height))
            if inset:
                row = pygame.transform.smoothscale(row, (max(1, w - inset * 2), height))
            curved.blit(row, (inset, y))
        return curved

    def _crt_overlay(
        self,
        size: tuple[int, int],
        *,
        scan: float,
        scan_size: float,
        mask: float,
        vignette: float,
    ) -> Surface:
        """Cache the static scanline, phosphor-mask, and vignette treatment."""

        w, h = size
        key = (
            w,
            h,
            self._vs,
            round(scan * 1000),
            round(scan_size * 1000),
            round(mask * 1000),
            round(vignette * 1000),
        )
        cached = self._crt_overlay_cache.get(key)
        if cached is not None:
            return cached
        overlay = Surface((w, h), pygame.SRCALPHA)
        scan_step = max(2, round((2.0 + 0.6 * scan_size) * self._vs))
        scan_h = max(1, round((0.25 + 0.75 * scan_size) * self._vs))
        darkness = max(0, min(86, round(78 * scan)))
        if darkness:
            for y in range(scan_step - scan_h, h, scan_step):
                pygame.draw.rect(overlay, (0, 0, 0, darkness), (0, y, w, scan_h))
        if mask:
            mask_layer = Surface((w, h), pygame.SRCALPHA)
            spacing = max(3, 3 * self._vs)
            mask_darkness = max(1, min(32, round(mask * 38)))
            for x in range(spacing - 1, w, spacing):
                pygame.draw.line(mask_layer, (0, 0, 0, mask_darkness), (x, 0), (x, h))
            overlay.blit(mask_layer, (0, 0))
        if vignette:
            vignette_layer = Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(
                vignette_layer,
                (0, 0, 0, int(72 * vignette)),
                vignette_layer.get_rect(),
                max(2, 12 * self._vs),
            )
            overlay.blit(vignette_layer, (0, 0))
        if len(self._crt_overlay_cache) >= 48:
            self._crt_overlay_cache.clear()
        self._crt_overlay_cache[key] = overlay
        return overlay

    def _crt(self, surf: Surface, crt: dict[str, Any]) -> Surface:
        w, h = surf.get_size()
        persist = float(crt.get("persistence", 0.08))
        # A tier switch changes the framebuffer density. Never composite a
        # previous tier's pixels into the new canvas.
        if self._persist is not None and self._persist.get_size() != (w, h):
            self._persist = None
        if self._persist is not None and persist:
            mix = surf.copy()
            mix.set_alpha(int(255 * (1.0 - persist)))
            out = self._persist.copy()
            out.blit(mix, (0, 0))
        else:
            out = surf.copy()
        self._persist = out.copy()

        # Bloom is luminance-preserving: a low-resolution copy softly adds the
        # image's own colors instead of misaligning red/blue channels.
        bloom = float(crt.get("bloom", 0.22))
        if bloom:
            divisor = max(2, 4 * self._vs)
            small = pygame.transform.smoothscale(out, (max(1, w // divisor), max(1, h // divisor)))
            glow = pygame.transform.smoothscale(small, (w, h))
            # Special additive blits ignore per-surface alpha on some pygame
            # backends. Pre-dim RGB so bloom stays subtle instead of doubling
            # the framebuffer into a pink/white wash.
            strength = max(1, min(48, int(128 * bloom)))
            glow.fill((strength, strength, strength), special_flags=pygame.BLEND_RGB_MULT)
            out.blit(glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        scan = float(crt.get("scanlines", 0.35))
        scan_size = float(crt.get("scanlineSize", 0.12))
        mask = float(crt.get("mask", 0.0))
        vig = float(crt.get("vignette", 0.2))
        out.blit(self._crt_overlay((w, h), scan=scan, scan_size=scan_size, mask=mask, vignette=vig), (0, 0))
        noise = float(crt.get("noise", 0.04))
        if noise:
            speck = Surface((w, h), pygame.SRCALPHA)
            import random

            for _ in range(int((w * h / (320 * 180)) * 90 * noise)):
                speck.set_at((random.randrange(w), random.randrange(h)), (255, 255, 255, 12))
            out.blit(speck, (0, 0))
        return self._curve(out, float(crt.get("curvature", 0.0)))

    def _center(self, surf: Surface, text: str, y: int, color: tuple[int, int, int], big: bool = False) -> None:
        self.fit_text(surf, text, (8, y, 304, 20 if big else 12), color, align="center", max_size=16 if big else 10, min_size=7, bold=big)

    def _wordmark(self, surf: Surface, y: int = 8, pulse: bool = False, tick: int = 0) -> None:
        try:
            base = self._load("ui/omarchy-wordmark.png")
        except Exception:
            mark = pygame.font.SysFont("monospace", 28, bold=True)
            base = mark.render("OMARCHY", True, LIME_MARK)
        img = base
        if pulse:
            img = self._wordmark_pulse(base, tick)
        if self._vs != 1:
            img = pygame.transform.scale(img, (img.get_width() * self._vs, img.get_height() * self._vs))
        x = (self._iw - img.get_width()) // 2
        self._omega_modifier(surf, x + 4 * self._vs, max(0, (y - 7) * self._vs))
        surf.blit(img, (x, y * self._vs))
        return img.get_height()

    def _wordmark_pulse(self, base: Surface, tick: int) -> Surface:
        img = base.copy()
        w, h = img.get_size()
        band = 10
        center = (tick * 2) % (w + band * 2) - band
        try:
            atlas = self._load("ui/omarchy-wordmark-pulse.png")
            if atlas.get_size() != (w, h * band):
                atlas = None
        except Exception:
            atlas = None
        for px in range(max(0, center - band + 1), min(w, center + band)):
            distance = abs(px - center)
            if atlas is not None:
                # Copy RGBA exactly, including partially transparent edges.
                # Ordinary alpha blending would tint the existing pixel twice.
                img.fill((0, 0, 0, 0), (px, 0, 1, h))
                img.blit(atlas, (px, 0), (px, distance * h, 1, h), special_flags=pygame.BLEND_RGBA_ADD)
            else:
                # Older asset bundles and the missing-logo fallback still work.
                falloff = 1.0 - distance / band
                for py in range(h):
                    color = img.get_at((px, py))
                    if color.a >= 16:
                        img.set_at((px, py), tuple(int(c + (target - c) * falloff)
                                   for c, target in zip(color[:3], SHIFT_CYAN)) + (color.a,))
        return img

    def _omega_modifier(self, surf: Surface, x: int, y: int, owned: str | None = None) -> None:
        """Draw the installer/title OMEGA modifier, optionally as progress."""

        font = self._font(logical_size=8, bold=True)
        if owned is None or owned == OMEGA_LETTERS:
            omega = font.render(OMEGA_LETTERS, True, BRONZE)
            surf.blit(omega, (x, y))
            width = omega.get_width()
        else:
            cursor = x
            owned_set = set(owned)
            for letter in OMEGA_LETTERS:
                color = (255, 194, 95) if letter in owned_set else (132, 148, 172)
                glyph = font.render(letter, True, color)
                surf.blit(glyph, (cursor, y))
                cursor += glyph.get_width()
            width = cursor - x
        line_y = y + 8 * self._vs
        pygame.draw.line(surf, SHIFT_CYAN, (x, line_y), (x + width, line_y), max(1, self._vs))

    def _prologue_backdrop(
        self,
        surf: Surface,
        sim: GameSim,
        rel: str,
        shade_alpha: int = 44,
    ) -> None:
        self._scene_background(surf, sim, rel, (0, 0, 10, shade_alpha), (8, 14, 24))

    def _rig_part(self, surf: Surface, sim: GameSim, name: str, point: tuple[float, float], angle: float,
                  size: tuple[int, int], pivot: tuple[float, float]) -> None:
        image = self._fid_fit(sim, f"ui/custodian-{name}.png", (size[0] * self._vs, size[1] * self._vs))
        # Rotate around the measured hinge, not around the sprite's center.
        offset = pygame.Vector2((size[0] / 2 - pivot[0]) * self._vs,
                                (size[1] / 2 - pivot[1]) * self._vs).rotate(angle)
        image = pygame.transform.rotate(image, -angle)
        center = (round(point[0] * self._vs + offset.x), round(point[1] * self._vs + offset.y))
        surf.blit(image, image.get_rect(center=center))

    def _prologue_custodians(self, surf: Surface, sim: GameSim, staging: str, *, tick: int | None = None) -> None:
        from .articulation import custodian_pose, custodian_x

        reduced = bool(sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion)
        tick = sim.story_ticks if tick is None else tick
        for right, home in ((False, 94), (True, 238)):
            x = custodian_x(home, tick, right=right, staging=staging, reduced=reduced)
            pose = custodian_pose(x, 122, tick, right=right, reduced=reduced, corrupt=staging == "corrupt")
            body = self._fid_fit(sim, "ui/custodian-body.png", (30 * self._vs, 44 * self._vs))
            surf.blit(body, self._lp(x - 15, 78))
            self._rig_part(surf, sim, "upper", pose.shoulder, pose.angles[0], (36, 10), (4.5, 5))
            self._rig_part(surf, sim, "fore", pose.elbow, pose.angles[1], (32, 9), (4, 4.5))
            self._rig_part(surf, sim, "claw-closed" if pose.closed else "claw-open", pose.wrist, pose.angles[2], (22, 18), (3, 9))
            joint = self._fid_fit(sim, "ui/custodian-joint.png", (7 * self._vs, 7 * self._vs))
            for point in (pose.shoulder, pose.elbow, pose.wrist):
                surf.blit(joint, joint.get_rect(center=self._lp(*point)))

    def _prologue_hero(
        self,
        surf: Surface,
        sim: GameSim,
        frame: str,
        x: float,
        feet_y: float,
        logical_height: float,
        *,
        flip: bool = False,
        alpha: int = 255,
        angle: float = 0.0,
    ) -> None:
        hero = self._character_sprite(sim, frame)
        height = max(1, round(logical_height * self._vs))
        width = max(1, round(hero.get_width() / max(1, hero.get_height()) * height))
        key = ("hero", hero, width, height, flip, angle)
        prepared = self._scene_art_cache.get(key)
        if prepared is None:
            prepared = self._fit_character(hero, (width, height))
            if flip:
                prepared = pygame.transform.flip(prepared, True, False)
            if angle:
                prepared = pygame.transform.rotozoom(prepared, angle, 1.0)
            self._remember_scene_art(key, prepared)
        hero = prepared
        if alpha < 255:
            hero = hero.copy()
            hero.set_alpha(max(0, alpha))
        if angle:
            center = (round(x * self._vs), round((feet_y - logical_height / 2) * self._vs))
            surf.blit(hero, hero.get_rect(center=center))
        else:
            surf.blit(hero, (round(x * self._vs - width / 2), round(feet_y * self._vs - height)))

    def _prologue_orbs(
        self,
        surf: Surface,
        anchor_x: float,
        anchor_y: float,
        tick: int,
        *,
        scale: float = 1.0,
        tether: tuple[float, float] | None = None,
    ) -> None:
        """Keep the same three black-orb custodians across story beats."""

        for index in range(3):
            phase = tick / 17.0 + index * 2.1
            orb_x = anchor_x + (index - 1) * 18 * scale + math.sin(phase) * 5 * scale
            orb_y = anchor_y + (index % 2) * 12 * scale + math.cos(phase) * 5 * scale
            if tether is not None:
                pygame.draw.line(
                    surf,
                    (38, 51, 66),
                    self._lp(*tether),
                    self._lp(orb_x, orb_y),
                    max(1, self._vs),
                )
            radius = max(3, round((7 + index) * scale))
            pygame.draw.circle(surf, (0, 1, 3), self._lp(orb_x, orb_y), radius * self._vs)
            pygame.draw.circle(
                surf,
                SHIFT_CYAN,
                self._lp(orb_x, orb_y),
                radius * self._vs,
                max(1, self._vs),
            )

    def _prologue_sled(self, surf: Surface, x: float, feet_y: float, scale: float = 1.0) -> None:
        """Ground the captured pose while its intentionally still feet travel."""

        width = max(18.0, 38.0 * scale)
        height = max(4.0, 6.0 * scale)
        left = x - width / 2
        top = feet_y - height * 0.42
        pygame.draw.ellipse(
            surf,
            (0, 0, 2),
            pygame.Rect(
                round(left * self._vs),
                round(top * self._vs),
                round(width * self._vs),
                round(height * self._vs),
            ),
        )
        pygame.draw.arc(
            surf,
            (54, 70, 82),
            pygame.Rect(
                round(left * self._vs),
                round(top * self._vs),
                round(width * self._vs),
                round(height * self._vs),
            ),
            math.pi,
            math.tau,
            max(1, self._vs),
        )
        pygame.draw.line(
            surf,
            SHIFT_CYAN,
            (round((left + width * 0.18) * self._vs), round((top + height) * self._vs)),
            (round((left + width * 0.82) * self._vs), round((top + height) * self._vs)),
            max(1, self._vs),
        )

    def _prologue_mind_waves(
        self,
        surf: Surface,
        tick: int,
        *,
        corrupt: bool,
        brain: tuple[float, float] = (193, 85),
    ) -> None:
        color = PALETTE["red"] if corrupt else SHIFT_CYAN
        brain_x, brain_y = brain
        for ring in range(4):
            radius = 5 + ((tick * 0.42 + ring * 9) % 36)
            pygame.draw.ellipse(
                surf,
                color,
                self._lr(brain_x - radius, brain_y - radius * 0.46, radius * 2, radius * 0.92),
                max(1, self._vs),
            )

    def _prologue_transit(self, surf: Surface, sim: GameSim) -> None:
        """Animate a first-person rush through the dimensional tunnel."""

        try:
            base, _ = self._scene_layer(sim, "ui/prologue-rift.png")
            cycle = (sim.story_ticks % 36) / 36.0
            zoom = 1.07 + cycle * 0.09 + math.sin(sim.story_ticks / 7.0) * 0.015
            size = (round(self._iw * zoom), round(self._ih * zoom))
            tunnel = pygame.transform.smoothscale(base, size)
            drift_x = round(math.sin(sim.story_ticks / 10.0) * 3 * self._vs)
            drift_y = round(math.cos(sim.story_ticks / 13.0) * 2 * self._vs)
            surf.blit(
                tunnel,
                (
                    (self._iw - size[0]) // 2 + drift_x,
                    (self._ih - size[1]) // 2 + drift_y,
                ),
            )
        except Exception:
            surf.fill((7, 14, 48))

        effect = Surface((self._iw, self._ih), pygame.SRCALPHA)
        center_x, center_y = 160 * self._vs, 89 * self._vs
        max_radius = 190 * self._vs
        for index in range(42):
            angle = index * 2.399963 + math.sin(sim.story_ticks / 31.0 + index) * 0.08
            distance = (12 + (sim.story_ticks * 4 + index * 23) % 178) * self._vs
            length = (8 + distance / max(1, 18 * self._vs)) * self._vs
            x0 = center_x + math.cos(angle) * distance
            y0 = center_y + math.sin(angle) * distance * 0.54
            x1 = center_x + math.cos(angle) * min(max_radius, distance + length)
            y1 = center_y + math.sin(angle) * min(max_radius, distance + length) * 0.54
            color = (198, 239, 255, 180) if index % 5 else (238, 175, 255, 180)
            pygame.draw.line(effect, color, (x0, y0), (x1, y1), max(1, self._vs))
        for ring in range(5):
            phase = ((sim.story_ticks * 3 + ring * 43) % 215) / 215.0
            radius = (5 + phase * 178) * self._vs
            pygame.draw.ellipse(
                effect,
                (125, 207, 255, max(20, round(170 * (1.0 - phase)))),
                pygame.Rect(
                    center_x - radius,
                    center_y - radius * 0.54,
                    radius * 2,
                    radius * 1.08,
                ),
                max(1, self._vs),
            )
        surf.blit(effect, (0, 0))
        if sim.story_ticks >= 168:
            whiteout = Surface((self._iw, self._ih), pygame.SRCALPHA)
            whiteout.fill((220, 242, 255, min(232, (sim.story_ticks - 168) * 6)))
            surf.blit(whiteout, (0, 0))

    def _prologue_login(self, surf: Surface, sim: GameSim) -> None:
        # Omarchy's real post-install SDDM theme is deliberately spare: the
        # official mark, a lock, one outlined entry field, and image bullets.
        surf.fill((26, 27, 38))
        try:
            key = ("login-logo", self._vs)
            logo = self._scene_art_cache.get(key)
            if logo is None:
                logo = pygame.transform.smoothscale(self._load("ui/omarchy-wordmark.png"), (256 * self._vs, 60 * self._vs))
                self._remember_scene_art(key, logo)
            logo_x = (self._iw - logo.get_width()) // 2
            self._omega_modifier(surf, logo_x + 5 * self._vs, 1 * self._vs)
            surf.blit(logo, (logo_x, 9 * self._vs))
        except Exception:
            self._wordmark(surf, 9, pulse=False, tick=sim.story_ticks)

        lock_color = (190, 198, 255)
        pygame.draw.rect(surf, lock_color, self._lr(78, 80, 24, 18), border_radius=3 * self._vs)
        pygame.draw.rect(surf, lock_color, self._lr(82, 71, 16, 17), border_radius=8 * self._vs)
        pygame.draw.rect(surf, (26, 27, 38), self._lr(86, 75, 8, 10), border_radius=4 * self._vs)
        pygame.draw.circle(surf, (2, 5, 11), self._lp(90, 88), 2 * self._vs)
        pygame.draw.rect(surf, (2, 5, 11), self._lr(89, 88, 2, 5), border_radius=self._vs)

        pygame.draw.rect(surf, (2, 5, 11), self._lr(108, 77, 143, 24))
        pygame.draw.rect(surf, lock_color, self._lr(108, 77, 143, 24), max(1, self._vs))
        count = max(0, min(len(PROLOGUE_PASSWORD), (sim.story_ticks - 12) // 2))
        for index in range(min(count, 21)):
            pygame.draw.circle(surf, lock_color, self._lp(118 + index * 6, 89), 2 * self._vs)

    def _prologue_login_transition(self, surf: Surface, sim: GameSim) -> None:
        """White through the submitted login, then fade it off the world map."""

        tick = sim.story_transition_ticks
        opaque_at = PROLOGUE_LOGIN_FLASH_IN_TICKS
        reveal_at = opaque_at + PROLOGUE_LOGIN_FLASH_HOLD_TICKS
        if tick <= reveal_at:
            self._prologue_login(surf, sim)
        else:
            self._stage_map(surf, sim)
        if tick <= opaque_at:
            alpha = round(255 * tick / max(1, opaque_at))
        elif tick <= reveal_at:
            alpha = 255
        else:
            elapsed = tick - reveal_at
            alpha = round(255 * (1.0 - elapsed / max(1, PROLOGUE_LOGIN_FLASH_OUT_TICKS)))
        whiteout = Surface((self._iw, self._ih), pygame.SRCALPHA)
        whiteout.fill((255, 255, 255, max(0, min(255, alpha))))
        surf.blit(whiteout, (0, 0))

    @staticmethod
    def _transfer_angle(sim: GameSim) -> float:
        kind = (sim.world.character if sim.world else {}).get("kind", "david")
        return PROLOGUE_MIND_HERO_ANGLE + {"omarch-king": 8.0, "omarch-queen": 5.0}.get(kind, 0.0)

    def _prologue(self, surf: Surface, sim: GameSim) -> None:
        """Input-paced exposition with deterministic in-engine choreography."""

        beat_index = max(0, min(sim.story_beat, len(PROLOGUE_BEATS) - 1))
        heading, _, staging = PROLOGUE_BEATS[beat_index]
        copy = sim.story_copy

        if staging == "login" and sim.story_transition_ticks:
            self._prologue_login_transition(surf, sim)
            return

        if staging == "title":
            surf.fill((3, 5, 12))
            for ring in range(7):
                radius = (18 + ring * 18 + sim.story_ticks // 3) % 150
                pygame.draw.circle(
                    surf,
                    (18, 34 + ring * 4, 48),
                    self._lp(160, 76),
                    radius * self._vs,
                    max(1, self._vs),
                )
            self._wordmark(surf, 52, pulse=True, tick=sim.story_ticks)
        elif staging == "login":
            self._prologue_login(surf, sim)
        elif staging == "rift":
            self._prologue_transit(surf, sim)
        else:
            campus = staging in {"orb-capture", "orb-door"}
            self._prologue_backdrop(
                surf,
                sim,
                "ui/prologue-campus.png" if campus else "ui/prologue-transfer.png",
                92 if staging == "corrupt" else 44,
            )
            try:
                if staging == "orb-capture":
                    hero_x = 66 + min(1.0, sim.story_ticks / 150.0) * 62
                    self._prologue_hero(surf, sim, "prologue-captured", hero_x, 116, 45)
                    self._prologue_sled(surf, hero_x, 116)
                    self._prologue_orbs(
                        surf,
                        hero_x + 38,
                        78,
                        sim.tick,
                        tether=(hero_x + 4, 92),
                    )
                elif staging == "orb-door":
                    travel = min(1.0, sim.story_ticks / 175.0)
                    # Preserve continuity at the start, then finish 25%
                    # smaller than the prior destination scale as the party
                    # recedes through the distant doorway.
                    scale = 1.0 - travel * (1.0 - PROLOGUE_DOOR_END_SCALE)
                    x = 128 + 120 * travel
                    feet_y = 116
                    self._prologue_hero(
                        surf,
                        sim,
                        "prologue-captured",
                        x,
                        feet_y,
                        44 * scale,
                    )
                    self._prologue_sled(surf, x, feet_y, scale)
                    self._prologue_orbs(
                        surf,
                        x + 38 * scale,
                        feet_y - 38 * scale,
                        sim.tick,
                        scale=scale,
                        tether=(x + 4 * scale, feet_y - 24 * scale),
                    )
                elif staging == "orb-machine":
                    pull_ticks = 84
                    if sim.story_ticks < pull_ticks:
                        travel = sim.story_ticks / pull_ticks
                        x = 24 + 152 * travel
                        self._prologue_hero(surf, sim, "prologue-captured", x, 116, 42)
                        self._prologue_sled(surf, x, 116)
                        self._prologue_orbs(
                            surf,
                            x + 38,
                            78,
                            sim.tick,
                            tether=(x + 4, 92),
                        )
                    else:
                        turned = sim.story_ticks >= 144
                        # Once the sled withdraws, David drops its six-pixel
                        # height so his feet remain planted on the floor.
                        self._prologue_hero(surf, sim, "side-idle", 176, 122, 44, flip=turned)
                        orb_x = 214 if not turned else 214 - (sim.story_ticks - 144) * 2.5
                        if orb_x > -30:
                            self._prologue_orbs(
                                surf,
                                orb_x,
                                78,
                                sim.tick,
                            )
                elif staging in {"transfer", "corrupt"}:
                    self._prologue_mind_waves(
                        surf,
                        sim.story_ticks,
                        corrupt=staging == "corrupt",
                        brain=PROLOGUE_MIND_BRAIN,
                    )
                    if staging == "corrupt":
                        for index in range(28):
                            x = (index * 47 + sim.story_ticks * 3) % 320
                            y = (index * 29 + sim.story_ticks * 2) % 132
                            pygame.draw.rect(surf, PALETTE["red"], self._lr(x, y, 2, 5))
                    self._prologue_hero(
                        surf,
                        sim,
                        "prologue-transfer",
                        PROLOGUE_MIND_HERO_X,
                        PROLOGUE_MIND_HERO_FEET_Y,
                        PROLOGUE_MIND_HERO_HEIGHT,
                        angle=self._transfer_angle(sim),
                    )
                if not campus:
                    # Physical custodians stand in front of the projected waves.
                    self._prologue_custodians(surf, sim, staging)
            except Exception:
                pass

        if staging == "corrupt" and not (sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion):
            # Shake the scene only; narration remains comfortably readable.
            phase = sim.story_ticks // 5
            dx = (0, 1, 0, -1, 0, 0)[phase % 6]
            dy = (0, 0, 0, 1, 0, -1, 0, 0)[phase % 8]
            surf.blit(surf.copy(), self._lp(dx, dy))

        box = self._scene_box((300 * self._vs, 55 * self._vs), (3, 5, 12, 232))
        surf.blit(box, self._lp(10, 118))
        self.fit_text(surf, heading, (20, 124, 280, 12), PALETTE["bright_green"], max_size=9, min_size=6, bold=True)
        revealed_count = max(1, sim.story_ticks // PROLOGUE_TYPE_TICKS)
        revealed = copy[:revealed_count]
        self.wrapped_text(surf, revealed, (20, 138, 280, 25), PALETTE["fg"], max_lines=3, logical_size=7)
        copy_complete = revealed_count >= len(copy)
        if copy_complete:
            self.fit_text(
                surf,
                f"PRESS {sim.prompt_binding('jump', compact=True)} OR ENTER TO CONTINUE",
                (20, 164, 162, 7),
                PALETTE["yellow"],
                max_size=5,
                min_size=4,
            )
        else:
            bob = (sim.story_ticks // 8) % 2
            pygame.draw.polygon(
                surf,
                PALETTE["yellow"],
                [self._lp(75, 164 + bob), self._lp(83, 164 + bob), self._lp(79, 169 + bob)],
            )
        skip_center = self._lp(218, 166)
        skip_radius = 5 * self._vs
        pygame.draw.circle(surf, CONTROL_HINT, skip_center, skip_radius, max(1, self._vs))
        if sim.story_skip_ticks:
            ratio = sim.story_skip_ticks / PROLOGUE_SKIP_HOLD_TICKS
            pygame.draw.arc(
                surf,
                SHIFT_CYAN,
                pygame.Rect(
                    skip_center[0] - skip_radius,
                    skip_center[1] - skip_radius,
                    skip_radius * 2,
                    skip_radius * 2,
                ),
                -math.pi / 2,
                -math.pi / 2 + math.tau * ratio,
                max(1, 2 * self._vs),
            )
        self.fit_text(
            surf,
            sim.prompt_binding("turn", compact=True),
            (215, 163, 6, 6),
            SHIFT_CYAN if sim.story_skip_ticks else CONTROL_HINT,
            align="center",
            max_size=5,
            min_size=4,
            bold=True,
        )
        self.fit_text(
            surf,
            "HOLD TO SKIP",
            (227, 162, 70, 8),
            SHIFT_CYAN if sim.story_skip_ticks else CONTROL_HINT,
            align="left",
            max_size=5,
            min_size=4,
        )

    def _stage_title(self) -> Surface:
        key = ("stage-title", self._vs)
        title = self._scene_art_cache.get(key)
        if title is not None:
            return title
        title_font = self._omarchy_font(12)
        title = title_font.render("Omega Omarchy", True, PALETTE["bright_green"])
        max_title = self._lr(18, 4, 284, 15)
        if title.get_width() > max_title.width or title.get_height() > max_title.height:
            ratio = min(
                max_title.width / title.get_width(),
                max_title.height / title.get_height(),
            )
            title = pygame.transform.smoothscale(
                title,
                (
                    max(1, round(title.get_width() * ratio)),
                    max(1, round(title.get_height() * ratio)),
                ),
            )
        return self._remember_scene_art(key, title)

    def _stage_emblem(self, diameter: int) -> Surface:
        key = ("stage-emblem", diameter)
        fitted = self._scene_art_cache.get(key)
        if fitted is not None:
            return fitted
        emblem = self._load("ui/omega-omarchy-icon.png")
        bounds = emblem.get_bounding_rect(min_alpha=8)
        if bounds.width and bounds.height:
            emblem = emblem.subsurface(bounds).copy()
        return self._remember_scene_art(key, self._fit(emblem, (diameter, diameter)))

    def _route_hint(self, sim: GameSim, *, passport: bool) -> str:
        index = sim.stage_cursor
        select = sim.prompt_binding("jump", compact=True)
        if index not in sim.unlocked_stage_indices():
            if index == 4:
                n = sum(route.boss.id in sim.converted for route in CAMPAIGN_ROSTER[1:4])
                return f"Clear all three middle routes ({n}/3)"
            return "Clear " + CAMPAIGN_ROSTER[4 if index == 5 else 0].name
        if CAMPAIGN_ROSTER[index].boss.id in sim.converted:
            action = sim.prompt_binding("action", compact=True)
            return f"{select} REPLAY    {action} APPEAL"
        job = sim.job_brief if index == sim.chapter_index else JOBS[index]
        return f"{select} MOUNT" if passport else f"{job.title.upper()}   /   {select} MOUNT"

    def _passport(self, surf: Surface, sim: GameSim) -> None:
        surf.blit(self._solid_overlay(surf.get_size(), (4, 6, 14, 160)), (0, 0))
        self._panel(surf, (4, 2, 312, 176), fill=(9, 13, 24))
        gold, ink, muted = PALETTE["yellow"], PALETTE["fg"], (145, 151, 177)
        count = sum(map(len, sim.chapter_medals.values()))
        full = len(CAMPAIGN_ROSTER) * len(MEDALS)
        self.fit_text(surf, "CAMPAIGN PASSPORT", (21, 15, 125, 13), gold, max_size=11, bold=True)
        status = "FULLY CUSTOMIZED" if count == full else f"{count}/{full} MEDALS"
        victories = len(sim.appeal_bests)
        record = f"{victories}/{len(CAMPAIGN_ROSTER)} WON"
        if victories == len(CAMPAIGN_ROSTER):
            record = "CLEAN SWEEP" if all(s == 0 for s, _ in sim.appeal_bests.values()) else "DOCKET CLEAR"
        self.fit_text(surf, f"{status}   /   {record}", (174, 16, 124, 11),
                      LIME_MARK, align="right", max_size=8, bold=True)
        self.fit_text(surf, "ROUTE", (20, 29, 82, 8), muted, max_size=6, bold=True)
        for x, w, label in [(108, 22, "BEST"), (241, 60, "APPEAL")]:
            self.fit_text(surf, label, (x, 29, w, 8), muted, max_size=6, align="center", bold=True)
        for j, mark in enumerate(MEDALS):
            self.fit_text(surf, mark, (132 + j*27, 29, 26, 8), muted, max_size=6, min_size=5,
                          align="center", bold=True)
        unlocked = sim.unlocked_stage_indices()
        for i, route in enumerate(CAMPAIGN_ROSTER):
            y = 39 + i * 14
            selected = i == sim.stage_cursor
            color = (36, 60, 82) if selected else ((17, 23, 37) if i % 2 else (23, 30, 46))
            surf.fill(color, self._lr(16, y, 288, 13))
            if selected:
                surf.fill(SHIFT_CYAN, self._lr(16, y, 2, 13))
            self.fit_text(surf, route.name, (21, y, 85, 13), ink if i in unlocked else muted,
                          max_size=7, min_size=5, bold=selected)
            grade = sim.chapter_bests.get(route.id, "OK" if route.boss.id in sim.converted
                                          else ("NEW" if i in unlocked else "LOCK"))
            self.fit_text(surf, grade, (108, y, 22, 13), gold if grade.startswith("S") else SHIFT_CYAN,
                          align="center", max_size=8, min_size=5, bold=True)
            for j, mark in enumerate(MEDALS):
                earned = mark in sim.chapter_medals.get(route.id, ())
                surf.blit(medal_art(mark, self._vs, earned), self._lp(140 + j*27, y+1))
            best = sim.appeal_bests.get(route.id)
            text = ("OPEN" if route.boss.id in sim.converted else "-")
            if best:
                text = f"3-{best[0]}  {best[1]/60:.2f}s"
            self.fit_text(surf, text, (241, y, 60, 13), LIME_MARK if best else muted,
                          align="center", max_size=7, min_size=5, bold=bool(best))
        job = sim.job_brief if sim.chapter_index == sim.stage_cursor else JOBS[sim.stage_cursor]
        detail = f"{job.title.upper()}   /   {job.instruction}"
        self.fit_text(surf, detail, (18, 123, 284, 10), gold, max_size=7, min_size=5, align="center")
        saved = sim.passport_saved
        key = sim.prompt_binding("item", compact=True)
        back = sim.prompt_binding("turn", compact=True)
        save_label = "SAVE FAILED" if saved < 0 else ("SAVED" if saved else f"{key} SAVE")
        hint = f"{self._route_hint(sim, passport=True)}     {save_label}     {back} BACK"
        hint_color = PALETTE["red"] if saved < 0 else (LIME_MARK if saved else SHIFT_CYAN)
        self.fit_text(surf, hint, (18, 145, 284, 11), hint_color,
                      align="center", max_size=8, min_size=5, bold=True)
        if sim.season:
            surf.blit(festival_art.token(sim.season.token, self._vs), self._lp(149, 13))
        tip = sim.season_status(sim.stage_cursor) if sim.season else "Medals carry over. Earn 5500 points + 3 medals in one run for S+."
        self.fit_text(surf, tip,
                      (18, 133, 284, 10), ink, align="center", max_size=6, min_size=5)

    def _appeal(self, surf: Surface, sim: GameSim) -> None:
        court = sim.appeal
        game = court.game
        self._world(surf, game)
        if game.flash_ticks and court.phase == "live":
            self._flash(surf, game)
        gold, red, ink = PALETTE["yellow"], PALETTE["red"], PALETTE["fg"]
        select = sim.prompt_binding("jump", compact=True)
        kick = sim.prompt_binding("action", compact=True)
        leave = sim.prompt_binding("interact", compact=True)
        self._panel(surf, (3, 2, 314, 22))
        self.fit_text(surf, "SEALS", (14, 7, 33, 11), LIME_MARK, max_size=8, bold=True)
        self.fit_text(surf, "STRIKES", (267, 7, 39, 11), red, align="right", max_size=8, bold=True)
        for n in range(3):
            surf.blit(medal_art("SEAL", self._vs, n < court.seals), self._lp(48 + 12*n, 8))
            surf.blit(medal_art("STRIKE", self._vs, n < court.strikes), self._lp(231 + 12*n, 8))
        tie = court.seals == court.strikes == 2
        self.fit_text(surf, "FINAL ARGUMENT" if tie else "APPEALS COURT", (86, 6, 148, 13), gold,
                      align="center", max_size=10, bold=True)
        if court.phase == "live":
            stamp = court.boss.extra["ability"] == "rubber-stamp"
            title = court.pattern.name.upper()
            hint = court.pattern.hint
            color = SHIFT_CYAN
            if court.intermission:
                title = court.decision
                color = red if title in ("OBJECTION DENIED", "DEADLINE MISSED") else LIME_MARK
                hint = "Reposition for the next attack"
            elif court.can_kick:
                title = f"{kick}  COUNTERKICK"
                hint = "Close in and kick the boss"
                color = gold
                x = round((court.boss.x + .5) * TILE - game.cam_x)
                y = round((court.boss.y + 1) * TILE + court.boss.extra.get("offset_y", 0) - game.cam_y)
                for side in (-1, 1):
                    for top, dy in ((y - 42, 7), (y, -7)):
                        points = [(x + 16*side, top), (x + 23*side, top), (x + 23*side, top + dy)]
                        for shade, width in (((31, 18, 24), 3), (gold, 1)):
                            pygame.draw.lines(surf, shade, False, [self._lp(*p) for p in points], width*self._vs)
            elif not stamp:
                hint += f"   /   {kick} parry"
            elif court.pattern.name == "Filed":
                hint = "Move two tiles away from the seal"
            self._panel(surf, (86, 25, 148, 17))
            self.fit_text(surf, title, (91, 28, 138, 10), color, align="center", max_size=8, bold=True)
            if court.can_kick:
                w = max(1, round(136 * court.remaining / court.window))
                surf.fill(gold, self._lr(160 - w//2, 40, w, 2))
            self._panel(surf, (10, 162, 300, 16))
            pause = sim.prompt_binding("pause", compact=True)
            self.fit_text(surf, hint, (19, 165, 226, 10), ink, max_size=7, min_size=5)
            self.fit_text(surf, f"{pause} PAUSE", (248, 165, 52, 10), SHIFT_CYAN, align="right", max_size=7)
            return

        surf.blit(self._solid_overlay(surf.get_size(), (3, 6, 15, 110)), (0, 0))
        self._panel(surf, (12, 32, 197, 132))
        def line(text, y, color=ink, size=7, bold=False):
            self.fit_text(surf, text, (23, y, 175, 12), color, align="center",
                          max_size=size, min_size=5, bold=bold)

        line(court.chapter.boss.name.upper(), 46, SHIFT_CYAN, 9, True)
        best = sim.appeal_bests.get(court.best_key)
        if court.phase in ("won", "lost"):
            won = court.phase == "won"
            line("OVERRULED" if won else "APPEAL DENIED", 59, LIME_MARK if won else red, 12, True)
            line(court.ruling if won else "Please resubmit in triplicate.", 76)
            line(f"{court.seals} - {court.strikes}    /    {court.elapsed/60:.2f}s", 93, gold, 9, True)
            line("NEW PERSONAL BEST" if court.new_best else court.decision, 106, LIME_MARK if won else red)
            command = "RETRY"
        else:
            paused = court.phase == "paused"
            line("IN RECESS" if paused else "Your victory has been appealed.", 59, gold, 9, True)
            line("Win 3 seals before 3 strikes.", 76)
            stamp = court.boss.extra["ability"] == "rubber-stamp"
            line("Dodge the first stamp by two tiles." if stamp else f"{kick}  Parry an incoming shot.", 88)
            line(f"Or kick the boss on gold with {kick}.", 100, gold)
            line("A hit or missed window costs a strike.", 112)
            command = "RESUME" if paused else "START"
        if best:
            line(f"BEST   3-{best[0]}    /    {best[1]/60:.2f}s", 125, LIME_MARK)
        line(f"{select} {command}     {leave} BACK", 137, SHIFT_CYAN, 8, True)

    def _stage_map(
        self, surf: Surface, sim: GameSim, *, omit_intro_identity: bool = False
    ) -> None:
        """Render boss nodes directly over their distinct world regions."""

        transition = max(0, int(getattr(sim, "stage_map_transition_ticks", 0)))
        elapsed = STAGE_MAP_TRANSITION_TICKS - transition
        source_until = STAGE_MAP_FLASH_IN_TICKS + STAGE_MAP_FLASH_HOLD_TICKS
        if transition and elapsed < source_until and self._stage_transition_source is not None:
            source = self._stage_transition_source
            if source.get_size() != surf.get_size():
                source = pygame.transform.smoothscale(source, surf.get_size())
            surf.blit(source, (0, 0))
            alpha = (
                round(255 * elapsed / max(1, STAGE_MAP_FLASH_IN_TICKS))
                if elapsed < STAGE_MAP_FLASH_IN_TICKS
                else 255
            )
            whiteout = Surface((self._iw, self._ih), pygame.SRCALPHA)
            whiteout.fill((255, 255, 255, max(0, min(255, alpha))))
            surf.blit(whiteout, (0, 0))
            return

        self._scene_background(surf, sim, "ui/stage-world-map.png", (0, 0, 8, 30), (3, 5, 13))
        if sim.passport and not omit_intro_identity:
            self._passport(surf, sim)
            return
        if not omit_intro_identity:
            title = self._stage_title()
            max_title = self._lr(18, 4, 284, 15)
            surf.blit(title, (max_title.centerx - title.get_width() // 2, max_title.y))
        unlocked = set(sim.unlocked_stage_indices())
        for index, (spec, (x, y)) in enumerate(zip(CAMPAIGN_ROSTER, STAGE_NODE_POSITIONS)):
            selected = index == sim.stage_cursor
            available = index in unlocked
            converted = spec.boss.id in sim.converted
            ring = LIME_MARK if converted else (PALETTE["yellow"] if available else BRONZE)
            radius = 17 if selected else 14
            pygame.draw.circle(surf, (4, 7, 12), self._lp(x, y), radius * self._vs)
            pygame.draw.circle(surf, ring, self._lp(x, y), radius * self._vs, max(1, self._vs))
            if selected and not omit_intro_identity:
                still = sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion
                pulse = radius + 3 + (0 if still else (sim.tick // 5) % 3)
                try:
                    diameter = pulse * 2 * self._vs
                    emblem = self._stage_emblem(diameter)
                    surf.blit(emblem, (x * self._vs - diameter // 2, y * self._vs - diameter // 2))
                except Exception:
                    pygame.draw.circle(
                        surf,
                        SHIFT_CYAN,
                        self._lp(x, y),
                        pulse * self._vs,
                        max(1, self._vs),
                    )
            try:
                if selected and omit_intro_identity:
                    continue
                suffix = "-converted" if converted else ""
                boss = self._fid(sim, f"bosses/{spec.boss.id}{suffix}.png")
                bh = (27 if selected else 23) * self._vs
                bw = max(1, round(boss.get_width() / max(1, boss.get_height()) * bh))
                key = ("stage-boss", boss, bw, bh, available)
                prepared = self._scene_art_cache.get(key)
                if prepared is None:
                    prepared = self._fit(boss, (bw, bh))
                    if not available:
                        prepared = pygame.transform.grayscale(prepared)
                    self._remember_scene_art(key, prepared)
                boss = prepared
                surf.blit(boss, (x * self._vs - bw // 2, y * self._vs - bh // 2))
            except Exception:
                pass
            if not omit_intro_identity and spec.id in sim.chapter_bests:
                grade = sim.chapter_bests[spec.id]
                surf.fill((9, 14, 23), self._lr(x+6, y+8, 15, 10))
                self.fit_text(surf, grade, (x+6, y+8, 15, 10), PALETTE["yellow"],
                              align="center", max_size=8, bold=True)
            if not omit_intro_identity and spec.id in sim.appeal_bests:
                surf.blit(medal_art("SEAL", self._vs, True), self._lp(x-18, y+8))
        selected = CAMPAIGN_ROSTER[sim.stage_cursor]
        if selected.boss.id in sim.converted:
            state = "CONVERTED"
        elif sim.stage_cursor in unlocked:
            state = "AVAILABLE"
        else:
            state = "LOCKED"
        if selected.id in sim.chapter_bests:
            state += f" · BEST {sim.chapter_bests[selected.id]}"
        panel = self._scene_box((304 * self._vs, 25 * self._vs), (2, 5, 11, 226))
        surf.blit(panel, self._lp(8, 151))
        self.fit_text(
            surf,
            f"{selected.name} · {selected.boss.title} · {state}",
            (14, 155, 292, 9),
            PALETTE["yellow"],
            align="center",
            max_size=6,
            min_size=4,
            bold=True,
        )
        key = sim.prompt_binding("turn", compact=True)
        hint = f"{self._route_hint(sim, passport=False)}     {key} PASSPORT"
        self.fit_text(surf, hint, (14, 165, 292, 8), SHIFT_CYAN, align="center", max_size=7, min_size=5)
        if transition:
            fade_elapsed = max(0, elapsed - source_until)
            alpha = round(255 * (1.0 - fade_elapsed / max(1, STAGE_MAP_FLASH_OUT_TICKS)))
            whiteout = Surface((self._iw, self._ih), pygame.SRCALPHA)
            whiteout.fill((255, 255, 255, max(0, min(255, alpha))))
            surf.blit(whiteout, (0, 0))

    @staticmethod
    def _intro_ease(value: float) -> float:
        value = max(0.0, min(1.0, value))
        return 1.0 - (1.0 - value) ** 3

    def _intro_rotated_rect(
        self,
        surf: Surface,
        color: tuple[int, int, int],
        center: tuple[float, float],
        size: tuple[float, float],
        angle: float,
    ) -> None:
        block = Surface(
            (max(1, round(size[0] * self._vs)), max(1, round(size[1] * self._vs))),
            pygame.SRCALPHA,
        )
        block.fill((*color, 255))
        rotated = pygame.transform.rotate(block, angle)
        destination = rotated.get_rect(
            center=(round(center[0] * self._vs), round(center[1] * self._vs))
        )
        surf.blit(rotated, destination)

    def _level_intro_backdrop(self, surf: Surface, sim: GameSim, progress: float, *, reduced: bool) -> None:
        """Assemble a geometric title-card field out of the white transition."""

        progress = 1.0 if reduced else self._intro_ease(progress)
        key = ("intro-backdrop", self._fid_cur, self._vs, sim.level_intro_target)
        if progress == 1.0 and key in self._scene_art_cache:
            surf.blit(self._scene_art_cache[key], (0, 0))
            return
        surf.fill((250, 250, 252))
        width = round(self._iw * progress)
        if not width:
            return

        design = Surface((self._iw, self._ih))
        design.fill((5, 8, 18))
        grid_color = (19, 31, 45)
        for x in range(12, 320, 24):
            pygame.draw.line(
                design, grid_color, self._lp(x, 0), self._lp(x, 180), max(1, self._vs)
            )
        for y in range(12, 180, 24):
            pygame.draw.line(
                design, grid_color, self._lp(0, y), self._lp(320, y), max(1, self._vs)
            )
        pygame.draw.rect(design, (9, 15, 28), self._lr(7, 7, 306, 166))
        pygame.draw.rect(design, BRONZE, self._lr(7, 7, 306, 166), max(1, self._vs))
        pygame.draw.rect(design, (12, 26, 34), self._lr(12, 138, 296, 30))
        pygame.draw.line(
            design, SHIFT_CYAN, self._lp(12, 138), self._lp(308, 138), max(1, self._vs)
        )

        # Structural bars settle into a circuit-board-like frame while a few
        # smaller shards overshoot the viewport during construction.
        bars = (
            ((82, 42), (142, 8), -18.0, BRONZE),
            ((118, 113), (210, 11), 8.0, (28, 75, 70)),
            ((223, 151), (188, 7), -10.0, SHIFT_CYAN),
        )
        for index, (target, size, target_angle, color) in enumerate(bars):
            local = self._intro_ease(max(0.0, min(1.0, progress * 1.35 - index * 0.16)))
            start_x = -size[0]
            center = (
                start_x + (target[0] - start_x) * local,
                target[1] + (index - 1) * 28 * (1.0 - local),
            )
            self._intro_rotated_rect(
                design,
                color,
                center,
                size,
                -68.0 + (target_angle + 68.0) * local,
            )

        triangle_progress = self._intro_ease(max(0.0, min(1.0, progress * 1.5 - 0.2)))
        for index, (target_x, target_y, color) in enumerate(
            ((22, 119, LIME_MARK), (145, 30, SHIFT_CYAN), (286, 130, BRONZE))
        ):
            cx = -28 + (target_x + 28) * triangle_progress
            cy = target_y + math.sin((index + 1) * 1.7) * 18 * (1.0 - triangle_progress)
            angle = math.radians((1.0 - triangle_progress) * 210 + index * 120)
            radius = (8 + index * 2) * self._vs
            center_x, center_y = cx * self._vs, cy * self._vs
            points = [
                (
                    round(center_x + math.cos(angle + point * math.tau / 3) * radius),
                    round(center_y + math.sin(angle + point * math.tau / 3) * radius),
                )
                for point in range(3)
            ]
            pygame.draw.polygon(design, color, points, max(1, self._vs))

        if not reduced and progress < 0.98:
            fly = progress * 390 - 45
            for index in range(3):
                x = fly - index * 72
                pygame.draw.polygon(
                    design,
                    (230, 234, 241),
                    [
                        self._lp(round(x), 19 + index * 34),
                        self._lp(round(x - 18), 28 + index * 34),
                        self._lp(round(x), 37 + index * 34),
                    ],
                )
        # A lit arena vignette ties the card to the selected chapter. The
        # character remains a separate, animated registered sprite above it.
        spec = CAMPAIGN_ROSTER[max(0, min(sim.level_intro_target, len(CAMPAIGN_ROSTER) - 1))]
        vignette = self._fit(self._fid(sim, f"bg/{spec.palette}/parallax-0.png"), (116 * self._vs, 122 * self._vs)).copy()
        tint = Surface(vignette.get_size(), pygame.SRCALPHA)
        tint.fill((8, 13, 27, 125))
        vignette.blit(tint, (0, 0))
        design.blit(vignette, self._lp(182, 12))
        glow = Surface((116 * self._vs, 122 * self._vs), pygame.SRCALPHA)
        for radius in range(50, 8, -3):
            pygame.draw.circle(glow, (*SHIFT_CYAN, 4 + (50 - radius)), (58 * self._vs, 66 * self._vs), radius * self._vs)
        design.blit(glow, self._lp(182, 12))
        pygame.draw.arc(design, BRONZE, self._lr(190, 28, 98, 98), .2, 2.8, max(1, self._vs))
        pygame.draw.arc(design, SHIFT_CYAN, self._lr(187, 25, 104, 104), 3.35, 5.9, max(1, self._vs))
        pygame.draw.ellipse(design, (6, 10, 20), self._lr(194, 123, 92, 10))
        pygame.draw.ellipse(design, BRONZE, self._lr(194, 123, 92, 10), max(1, self._vs))
        for index in range(6):
            pygame.draw.line(design, SHIFT_CYAN if index <= sim.level_intro_target else (42, 56, 65),
                             self._lp(18 + index * 25, 112), self._lp(35 + index * 25, 112), max(2, 2 * self._vs))
        left = self._iw - width
        if progress == 1.0:
            self._remember_scene_art(key, design)
        surf.blit(design, (left, 0), pygame.Rect(left, 0, width, self._ih))

    def _level_intro_identity(
        self,
        surf: Surface,
        sim: GameSim,
        motion_progress: float,
        detail_progress: float,
    ) -> None:
        """Move the selected route-map identity into the finished title card."""

        target = max(0, min(sim.level_intro_target, len(CAMPAIGN_ROSTER) - 1))
        spec = CAMPAIGN_ROSTER[target]
        node_x, node_y = STAGE_NODE_POSITIONS[target]
        motion = self._intro_ease(motion_progress)
        detail = self._intro_ease(detail_progress)

        title = self._stage_title()
        title_start = ((self._iw - title.get_width()) // 2, 4 * self._vs)
        title_end = (49 * self._vs, 12 * self._vs)
        title_position = (
            round(title_start[0] + (title_end[0] - title_start[0]) * motion),
            round(title_start[1] + (title_end[1] - title_start[1]) * motion),
        )
        surf.blit(title, title_position)

        start_diameter = 40.0
        end_diameter = 34.0
        diameter = max(1, round((start_diameter + (end_diameter - start_diameter) * motion) * self._vs))
        emblem = self._stage_emblem(diameter)
        emblem_center = (
            node_x + (27 - node_x) * motion,
            node_y + (25 - node_y) * motion,
        )
        surf.blit(
            emblem,
            (
                round(emblem_center[0] * self._vs - diameter / 2),
                round(emblem_center[1] * self._vs - diameter / 2),
            ),
        )

        suffix = "-converted" if spec.boss.id in sim.converted else ""
        try:
            boss = self._fid(sim, self._boss_pose_rel(sim, spec.boss.id, defeated=bool(suffix)))
            boss_height = max(1, round((27 + (102 - 27) * motion) * self._vs))
            boss_width = max(1, round(boss.get_width() / max(1, boss.get_height()) * boss_height))
            boss = self._fit_character(boss, (boss_width, boss_height))
            boss_center = (
                node_x + (239 - node_x) * motion,
                node_y + (78 - node_y) * motion,
            )
            surf.blit(
                boss,
                (
                    round(boss_center[0] * self._vs - boss_width / 2),
                    round(boss_center[1] * self._vs - boss_height / 2),
                ),
            )
        except Exception:
            pass

        if detail <= 0.0:
            return
        detail_x = round(-155 + 170 * detail)
        self.fit_text(
            surf,
            f"INSTALLATION {target + 1:02d}",
            (detail_x, 50, 158, 10),
            SHIFT_CYAN,
            max_size=8,
            min_size=6,
            bold=True,
        )
        self.fit_text(
            surf,
            f"BOSS // {spec.boss.title.upper()}",
            (detail_x, 67, 164, 10),
            PALETTE["yellow"],
            max_size=8,
            min_size=5,
            bold=True,
        )
        self.fit_text(
            surf,
            f"RECOVER // {spec.boss.capability.replace('-', ' ').upper()}",
            (detail_x, 84, 168, 10),
            (160, 183, 201),
            max_size=7,
            min_size=5,
        )

        level_x = round(-308 + 320 * detail)
        self.fit_text(
            surf,
            spec.name.upper(),
            (level_x, 145, 290, 21),
            PALETTE["bright_green"],
            max_size=16,
            min_size=8,
            bold=True,
        )

        name = self._font(logical_size=8, bold=True).render(
            spec.boss.name.upper(), True, (238, 240, 246)
        )
        limit = 116 * self._vs
        if name.get_width() > limit:
            scale = limit / name.get_width()
            name = pygame.transform.smoothscale(
                name,
                (limit, max(1, round(name.get_height() * scale))),
            )
        name = pygame.transform.rotate(name, 90)
        name_x = 302 * self._vs - name.get_width() // 2
        name_target_y = 16 * self._vs
        name_y = round(self._ih + (name_target_y - self._ih) * detail)
        surf.blit(name, (name_x, name_y))

    def _level_intro(self, surf: Surface, sim: GameSim) -> None:
        """Bridge route selection to play with a constructed boss title card."""

        tick = max(0, min(int(sim.level_intro_ticks), LEVEL_INTRO_TICKS))
        reduced = bool(sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion)
        map_end = LEVEL_INTRO_MAP_FADE_TICKS + LEVEL_INTRO_WHITE_HOLD_TICKS
        build_end = map_end + LEVEL_INTRO_BUILD_TICKS
        hold_end = build_end + LEVEL_INTRO_HOLD_TICKS
        motion = 1.0 if reduced else tick / max(1, build_end)

        if tick < map_end:
            if tick < LEVEL_INTRO_MAP_FADE_TICKS:
                self._stage_map(surf, sim, omit_intro_identity=True)
                alpha = round(
                    255 * tick / max(1, LEVEL_INTRO_MAP_FADE_TICKS - 1)
                )
                whiteout = Surface((self._iw, self._ih), pygame.SRCALPHA)
                whiteout.fill((255, 255, 255, max(0, min(255, alpha))))
                surf.blit(whiteout, (0, 0))
            else:
                surf.fill((255, 255, 255))
            if not reduced:
                self._level_intro_identity(surf, sim, motion, 0.0)
            return

        if tick >= LEVEL_INTRO_WORLD_REVEAL_TICK:
            self._world(surf, sim)
            self._hud(surf, sim)
            reveal = (tick - LEVEL_INTRO_WORLD_REVEAL_TICK) / max(
                1, LEVEL_INTRO_LEVEL_FADE_TICKS
            )
            alpha = round(255 * (1.0 - max(0.0, min(1.0, reveal))))
            whiteout = Surface((self._iw, self._ih), pygame.SRCALPHA)
            whiteout.fill((255, 255, 255, alpha))
            surf.blit(whiteout, (0, 0))
            return

        build = max(0.0, min(1.0, (tick - map_end) / max(1, LEVEL_INTRO_BUILD_TICKS)))
        self._level_intro_backdrop(surf, sim, build, reduced=reduced)
        self._level_intro_identity(surf, sim, motion, build)

        if tick >= hold_end:
            fade = (tick - hold_end) / max(1, LEVEL_INTRO_EXIT_FADE_TICKS)
            alpha = round(255 * max(0.0, min(1.0, fade)))
            whiteout = Surface((self._iw, self._ih), pygame.SRCALPHA)
            whiteout.fill((255, 255, 255, alpha))
            surf.blit(whiteout, (0, 0))

    def _build_stamp(self, surf: Surface) -> None:
        from .release import release_label

        self.fit_text(
            surf,
            release_label(),
            (8, 168, 150, 9),
            PALETTE.get("muted", PALETTE["fg"]),
            align="left",
            max_size=6,
            min_size=5,
        )

    def _installer(self, surf: Surface, sim: GameSim) -> None:
        step = sim.installer.step
        reduced = bool(sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion)
        pulse = (not reduced) and step == "greeter"
        if step == "greeter":
            if sim.load_slots:
                self._wordmark(surf, 14, pulse=False)
                self._panel(surf, (26, 65, 268, 105), fill=(10, 15, 27))
                self.fit_text(surf, "LOAD A LOCAL SAVE", (41, 77, 238, 11),
                              PALETTE["yellow"], max_size=9, bold=True, align="center")
                for i, (label, _) in enumerate(sim.load_slots):
                    y = 91 + i*13
                    selected = i == sim.load_cursor
                    if selected:
                        surf.fill(LIME_MARK, self._lr(48, y, 224, 12))
                    self.fit_text(surf, label, (50, y, 220, 12), PALETTE["dark"] if selected else PALETTE["fg"],
                                  align="center", max_size=8, bold=selected)
                tip = f"Up / Down    {sim.prompt_binding('jump')} load    {sim.prompt_binding('pause')} back"
                self.fit_text(surf, sim.save_notice if sim.save_notice_ticks else tip, (42, 145, 236, 10),
                              SHIFT_CYAN, align="center", max_size=7)
                return
            route = sim.calendar
            if route:
                festival_art.garland(surf, route, self._vs, 0 if reduced else sim.tick)
            self._wordmark(surf, 40, pulse=pulse, tick=sim.tick)
            self._center(surf, GREETER_TAGLINE, 91, PALETTE["fg"])
            start = sim.prompt_binding("jump") if sim.last_input_device == "gamepad" else "Return"
            load = sim.prompt_binding("turn")
            select = sim.prompt_binding("item")
            self.fit_text(surf, f"{start}  Start Install      {load}  Load Save", (15, 108, 290, 13),
                          LIME_MARK, align="center", max_size=10, bold=True)
            if route:
                self.fit_text(surf, f"<   {route.name.upper()}    /    {select}  {route.title}   >",
                              (15, 126, 290, 13), route.color, align="center", max_size=9, bold=True)
                detail = f"Find 12 {route.token}s. Each pair earns a {route.prize.replace('-', ' ')}."
                self.fit_text(surf, detail, (14, 141, 292, 10), PALETTE["fg"], align="center", max_size=7)
            else:
                self.fit_text(surf, f"{select}   Seasonal routes", (12, 129, 296, 12),
                              SHIFT_CYAN, align="center", max_size=9)
            if sim.save_notice_ticks:
                self.fit_text(surf, sim.save_notice, (14, 153, 292, 11), PALETTE["red"],
                              align="center", max_size=8, bold=True)
            self._build_stamp(surf)
            return
        if step == "progress":
            self._wordmark(surf, 36, pulse=pulse, tick=sim.tick)
            self._center(surf, PROGRESS_TITLE, 84, PALETTE["fg"])
            self._progress_bar(surf, sim)
            self.fit_text(surf, f"{round(sim.installer.progress_fraction * 100)}% · {sim.installer.total_elapsed_s:.1f}s", (80, 129, 160, 12), PALETTE["fg"], align="center", max_size=8, min_size=6)
            self._build_stamp(surf)
            tip = PROGRESS_TIPS[(sim.tick // 90) % len(PROGRESS_TIPS)]
            self._center(surf, f"Tip: {tip}", 112, LIME_MARK)
            return
        if step == "complete":
            self._wordmark(surf, 44, pulse=pulse, tick=sim.tick)
            self._center(surf, sim.installer.installed_line, 94, PALETTE["fg"])
            label = INSTALLER_COMPLETION_ACTION
            text = self._font().render(label, True, self._legible_text_color(PALETTE["dark"]))
            pad_x, pad_y = 6 * self._vs, 3 * self._vs
            bw, bh = text.get_width() + pad_x * 2, text.get_height() + pad_y * 2
            bx = (self._iw - bw) // 2
            by = 108 * self._vs
            pygame.draw.rect(surf, LIME_MARK, pygame.Rect(bx, by, bw, bh))
            if self._fid_cur != "sixteen-bit":
                pygame.draw.rect(surf, (245, 245, 248), pygame.Rect(bx, by, bw, bh), self._vs)
            surf.blit(text, (bx + pad_x, by + pad_y))
            tip = PROGRESS_TIPS[(sim.tick // 90) % len(PROGRESS_TIPS)]
            self._center(surf, f"Tip: {tip}", 138, LIME_MARK)
            self._build_stamp(surf)
            return
        # Setup pages: wordmark pins to the top, like the live configurator.
        self._wordmark(surf, 8, pulse=False)
        try:
            from .installer import PARODY_STEPS

            self.fit_text(surf, f"{sim.installer.step_index + 1:02d}/{len(PARODY_STEPS):02d}", (270, 8, 38, 9), PALETTE.get("muted", PALETTE["fg"]), align="right", max_size=7, min_size=6)
        except Exception:
            pass
        if step == "confirm":
            self._confirm_table(surf, sim)
            return
        if step == "character":
            self._character_setup(surf, sim)
            return
        page = sim.installer.gum_page()
        if page is None:
            return
        fid = self._fid_cur
        row_h = 13 if fid == "ultra" else 12 if fid == "high" else 11
        self.fit_text(surf, page["header"], (24, 54, 270, 12), PALETTE["fg"], max_size=10, min_size=7, bold=True)
        if page.get("ownerHint"):
            self.fit_text(surf, str(page["ownerHint"]), (24, 65, 270, 10), CONTROL_HINT, max_size=8, min_size=6)
        prompt_y = 76 if page.get("ownerHint") else 68
        self.fit_text(surf, page["prompt"], (24, prompt_y, 270, 11), GUM_PURPLE, max_size=9, min_size=7)
        selected = int(page["index"])
        for i, option in enumerate(page["options"]):
            y = prompt_y + 12 + i * row_h
            if i == selected:
                pygame.draw.rect(surf, LIME_MARK, self._lr(20, y - 1, 280, row_h))
                if fid != "sixteen-bit":
                    pygame.draw.rect(surf, (245, 245, 248), self._lr(20, y - 1, 280, row_h), self._vs)
                self.fit_text(surf, f"> {option}", (24, y, 270, row_h), PALETTE["dark"], max_size=9, min_size=6)
            else:
                self.fit_text(surf, f"  {option}", (32, y, 262, row_h), (116, 122, 148), max_size=9, min_size=6)
        if page.get("footnote"):
            self.fit_text(surf, str(page["footnote"]), (24, 150, 272, 10), PALETTE["yellow"], max_size=8, min_size=6)
        self.fit_text(surf, page.get("nav") or NAV_HINT, (24, 164, 272, 10), CONTROL_HINT, max_size=8, min_size=6)

    def _character_setup(self, surf: Surface, sim: GameSim) -> None:
        session = sim.installer
        if session.character_help_open:
            self.fit_text(surf, "Create with your agent", (24, 54, 270, 12), PALETTE["fg"], max_size=10, min_size=7, bold=True)
            lines = ["1. Give your agent the character kit + your idea.",
                     "2. Generate all poses, then validate and build.",
                     "3. Import the ZIP and choose your character.",
                     "The kit includes 26 poses and exact art dimensions."]
            import sys
            if sys.platform == "emscripten":
                lines += ["Download the agent kit below the game.", "Use Import character ZIP when it is ready."]
            else:
                lines += ["Saved to ~/.local/share/omega-omarchy/", "character-agent-kit.zip (or your XDG data folder)."]
            for index, line in enumerate(lines):
                self.fit_text(surf, line, (20, 70 + index * 12, 280, 11), PALETTE["fg"], max_size=8, min_size=6)
            self.fit_text(surf, "Up/down returns to character selection", (20, 160, 280, 12), SHIFT_CYAN, max_size=8, min_size=6)
            return
        page = session.gum_page()
        self.fit_text(surf, "Choose your character", (24, 54, 270, 12), PALETTE["fg"], max_size=10, min_size=7, bold=True)
        index = session.character_index
        options = page["options"]
        start = max(0, min(index - 3, len(options) - 5))
        for row, option_index in enumerate(range(start, min(len(options), start + 5))):
            active = option_index == index
            y = 70 + row * 13
            if active:
                pygame.draw.rect(surf, LIME_MARK, self._lr(18, y - 1, 188, 13), border_radius=2 * self._vs)
            self.fit_text(surf, ("> " if active else "  ") + options[option_index], (21, y, 182, 12), PALETTE["dark"] if active else PALETTE["fg"], max_size=9, min_size=6)
        if session.character_agent_selected:
            self.fit_text(surf, "YOUR", (215, 79, 87, 16), GUM_PURPLE, align="center", max_size=15, min_size=8, bold=True)
            self.fit_text(surf, "CHARACTER", (215, 99, 87, 14), SHIFT_CYAN, align="center", max_size=10, min_size=7, bold=True)
        else:
            portrait = self._character_sprite(sim, "portrait")
            portrait = self._fit(portrait, (75 * self._vs, 75 * self._vs))
            surf.blit(portrait, self._lp(223, 61))
        name = session.choices.character.name or "Type a name"
        self.fit_text(surf, "Name: " + name + ("_" if session.name_entry_started else ""), (20, 138, 280, 12), SHIFT_CYAN, max_size=9, min_size=7)
        self.fit_text(surf, page["footnote"], (20, 151, 280, 10), PALETTE["yellow"], max_size=7, min_size=5)
        self.fit_text(surf, page["nav"], (20, 165, 280, 10), CONTROL_HINT, max_size=7, min_size=6)

    def _progress_bar(self, surf: Surface, sim: GameSim) -> None:
        width = 88
        x = (320 - width) // 2
        y = 96
        filled = round(width * sim.installer.progress_fraction)
        pygame.draw.rect(surf, BAR_FILL, self._lr(x, y, max(2, filled), 6))
        for i in range(filled + 2, width, 3):
            pygame.draw.rect(surf, BAR_DOT, self._lr(x + i, y + 2, 1, 1))

    def _confirm_table(self, surf: Surface, sim: GameSim) -> None:
        self.fit_text(surf, SETUP_ACCOUNT, (24, 56, 270, 11), PALETTE["fg"], max_size=9, min_size=7, bold=True)
        rows = sim.installer.confirm_rows()
        pygame.draw.rect(surf, PALETTE["accent"], self._lr(20, 68, 280, 74), self._vs)
        if self._fid_cur != "sixteen-bit":
            pygame.draw.rect(surf, (20, 22, 32), self._lr(21, 69, 278, 72))
        pygame.draw.line(surf, PALETTE["accent"], self._lp(125, 68), self._lp(125, 142), self._vs)
        for i, (field, value) in enumerate(rows):
            self.fit_text(surf, field, (26, 70 + i * 9, 96, 9), PALETTE["fg"], max_size=8, min_size=6)
            self.fit_text(surf, str(value), (130, 70 + i * 9, 164, 9), PALETTE["fg"], max_size=8, min_size=6)
        self.fit_text(surf, CONFIRM_PROMPT, (24, 143, 270, 10), PALETTE["cyan"], max_size=8, min_size=6)
        yes = sim.installer.confirm_accept
        if yes:
            pygame.draw.rect(surf, LIME_MARK, self._lr(24, 154, 28, 11))
            self.fit_text(surf, "Yes", (28, 154, 22, 11), PALETTE["dark"], max_size=8, min_size=6)
            self.fit_text(surf, "No, change it", (60, 154, 90, 11), PALETTE["fg"], max_size=8, min_size=6)
        else:
            self.fit_text(surf, "Yes", (28, 154, 22, 11), PALETTE["fg"], max_size=8, min_size=6)
            pygame.draw.rect(surf, LIME_MARK, self._lr(56, 154, 84, 11))
            self.fit_text(surf, "No, change it", (60, 154, 76, 11), PALETTE["dark"], max_size=8, min_size=6)
        self.fit_text(surf, "toggle  •  enter submit", (24, 167, 272, 9), CONTROL_HINT, max_size=7, min_size=6)

    def _flash(self, surf: Surface, sim: GameSim) -> None:
        kind = sim.flash_kind
        alpha = min(90, 8 * sim.flash_ticks)
        color = {
            "bomb": (125, 207, 255, alpha),
            "convert": (158, 206, 106, alpha),
            "penguin": (232, 176, 64, alpha),
            "combat": (247, 118, 142, alpha),
        }.get(kind, (255, 255, 255, alpha))
        if self._flash_overlay is None or self._flash_overlay.get_size() != (self._iw, self._ih):
            self._flash_overlay = Surface((self._iw, self._ih), 0 if self._use_surface_alpha_flash else pygame.SRCALPHA)
            self._flash_color = None
        overlay = self._flash_overlay
        if self._use_surface_alpha_flash:
            # The flash has one alpha value everywhere. SDL's uniform-alpha
            # path is much faster in WebAssembly than blending an RGBA image.
            # Its integer rounding differs by at most one RGB unit; preserve
            # the same color, opacity curve, full-screen coverage, and ticks.
            if self._flash_color != color[:3]:
                overlay.fill(color[:3])
                self._flash_color = color[:3]
            overlay.set_alpha(alpha)
        else:
            # Native SDL's per-pixel path benchmarks faster on this workload.
            overlay.fill(color)
        surf.blit(overlay, (0, 0))

    def _goliath_arena_story_layer(self, surf: Surface, sim: GameSim, cam_x: int, cam_y: int) -> None:
        """Affix Goliath's booth or blocked X profile to the arena wall."""

        boss = next(
            (
                entity
                for entity in sim.entities
                if entity.kind == "boss" and entity.extra.get("boss") == "goliath"
            ),
            None,
        )
        if boss is None:
            return
        stage = str(boss.extra.get("goliath_stage") or "duel")
        arena_x = float(boss.extra.get("arena_x", boss.x)) * TILE
        floor_y = (float(boss.extra.get("arena_y", boss.y)) + 1.0) * TILE
        if stage == "penguin":
            x = round(arena_x - 84.0 - cam_x)
            y = round(floor_y - 112.0 - cam_y)
            if x > 320 or x + 84 < 0 or y > 180 or y + 48 < 0:
                return
            pygame.draw.rect(surf, (3, 5, 9), self._lr(x - 3, y - 3, 90, 54))
            pygame.draw.rect(surf, BRONZE, self._lr(x - 3, y - 3, 90, 54), max(1, 2 * self._vs))
            glass = Surface((78 * self._vs, 38 * self._vs), pygame.SRCALPHA)
            glass.fill((19, 43, 48, 210))
            pygame.draw.rect(glass, (86, 170, 152, 180), glass.get_rect(), max(1, self._vs))
            surf.blit(glass, self._lp(x + 3, y + 3))
            try:
                operator = self._fid(sim, "bosses/goliath.png")
                oh = 34 * self._vs
                ow = max(1, round(operator.get_width() / max(1, operator.get_height()) * oh))
                operator = self._fit(operator, (ow, oh))
                surf.blit(operator, (round((x + 46) * self._vs - ow / 2), (y + 42) * self._vs - oh))
            except Exception:
                pass
            pygame.draw.rect(surf, (35, 27, 25), self._lr(x, y + 42, 84, 9))
            pygame.draw.rect(surf, PALETTE["red"], self._lr(x + 5, y + 44, 21, 3))
            pygame.draw.rect(surf, LIME_MARK, self._lr(x + 30, y + 44, 13, 3))
            pygame.draw.line(surf, PALETTE["red"], self._lp(x + 84, y + 23), self._lp(x + 101, y + 36), max(1, self._vs))
            self.fit_text(
                surf,
                "REMOTE CONTROL",
                (x + 4, y - 1, 76, 7),
                PALETTE["red"],
                align="center",
                max_size=5,
                min_size=4,
                bold=True,
            )
            return
        if stage not in {"minions", "surrendered"}:
            return

        # The account and portrait match Goliath's public persona; the blocked
        # notice remains part of the fictional, world-locked boss encounter.
        x = round(arena_x - 154.0 - cam_x)
        y = round(floor_y - 112.0 - cam_y)
        if x > 320 or x + 148 < 0 or y > 180 or y + 83 < 0:
            return
        pygame.draw.rect(surf, (8, 8, 10), self._lr(x - 3, y - 3, 154, 89), border_radius=4 * self._vs)
        pygame.draw.rect(surf, (246, 247, 248), self._lr(x, y, 148, 83), border_radius=4 * self._vs)
        avatar = self._fit(self._load("ui/social/goliath-profile.png"), (24 * self._vs, 24 * self._vs)).copy()
        mask = Surface(avatar.get_size(), pygame.SRCALPHA)
        pygame.draw.circle(mask, (255, 255, 255, 255), (12 * self._vs, 12 * self._vs), 12 * self._vs)
        avatar.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surf.blit(avatar, self._lp(x + 7, y + 4))
        self.fit_text(surf, "Goliath", (x + 36, y + 4, 88, 11), (15, 18, 20), max_size=8, min_size=7, bold=True)
        self.fit_text(surf, "X", (x + 129, y + 7, 12, 12), (15, 18, 20), max_size=10, min_size=8, bold=True)
        self.fit_text(
            surf,
            "@goliathfyi",
            (x + 36, y + 16, 88, 10),
            (92, 99, 106),
            max_size=6,
            min_size=4,
        )
        self.fit_text(surf, "You are blocked", (x + 10, y + 31, 128, 13), (15, 18, 20), max_size=10, min_size=7, bold=True)
        self.wrapped_text(
            surf,
            "You can't follow or view this account's posts.",
            (x + 10, y + 46, 128, 17),
            (83, 91, 98),
            max_lines=2,
            logical_size=6,
        )
        pygame.draw.rect(surf, (207, 214, 219), self._lr(x + 10, y + 64, 128, 12), max(1, self._vs), border_radius=6 * self._vs)
        self.fit_text(surf, "View profile", (x + 15, y + 65, 118, 10), (15, 18, 20), align="center", max_size=6, min_size=5, bold=True)

    def _terrain_pattern(self, sim: GameSim, palette: str, kind: str,
                         x: int, y: int, rows: list[str]) -> Surface | None:
        """Reuse world-aligned material cells and trims only on exposed edges."""
        if kind not in {"#", "="}:
            return None
        fid, vs = self._fid_cur, self._vs
        atlas_key = (fid, palette, kind)
        if atlas_key not in self._terrain_atlas_cache:
            role = "ground" if kind == "#" else "deck"
            relative = f"tiles/{palette}_{role}-atlas.png"
            path = self.root / "fidelity" / fid / relative
            atlas = self._fid(sim, relative) if path.is_file() else None
            # Solid ground must stay opaque through resampling. SDL's RGBA
            # downsampler can otherwise introduce slight alpha into a fully
            # solid source, adding haze and avoidable blending to every tile.
            if atlas is not None and kind == "#":
                atlas = atlas.convert()
            self._terrain_atlas_cache[atlas_key] = atlas
        atlas = self._terrain_atlas_cache[atlas_key]
        if atlas is None:
            return None
        cx, cy = atlas_cell(kind, x, y)
        edges = ground_edges(rows, x, y) if kind == "#" else 0
        key = (fid, palette, kind, cx, cy, edges)
        cached = self._terrain_pattern_cache.get(key)
        if cached is not None:
            return cached
        cell = atlas.get_width() // (GROUND_COLUMNS if kind == "#" else DECK_COLUMNS)
        tile = self._fit(atlas.subsurface((cx * cell, cy * cell, cell, cell)), (TILE * vs, TILE * vs))
        if edges:
            tile = tile.copy()
            tw = TILE * vs
            if edges & TOP:
                deck = self._terrain_pattern(sim, palette, "=", x, y, rows)
                if deck is not None:
                    tile.blit(deck, (0, 0), (0, 0, tw, 2 * vs))
                else:
                    pygame.draw.line(tile, (172, 185, 166), (0, 0), (tw - 1, 0), vs)
                    pygame.draw.line(tile, (92, 111, 94), (0, vs), (tw - 1, vs), vs)
            if edges & LEFT:
                tile.fill((195, 203, 203), (0, 0, vs, tw), special_flags=pygame.BLEND_RGB_MULT)
            if edges & RIGHT:
                tile.fill((142, 149, 157), (tw - vs, 0, vs, tw), special_flags=pygame.BLEND_RGB_MULT)
            if edges & BOTTOM:
                tile.fill((115, 123, 133), (0, tw - vs, tw, vs), special_flags=pygame.BLEND_RGB_MULT)
        tile = self._opaque_tile(tile)
        if len(self._terrain_pattern_cache) >= 1024:
            self._terrain_pattern_cache.clear()
        self._terrain_pattern_cache[key] = tile
        return tile

    def _traversal_deck(self, sim: GameSim, palette: str, material: str,
                        x: int, y: int, rows: list[str]) -> Surface | None:
        tile = self._terrain_pattern(sim, material, "=", x, y, rows)
        return tile if tile is not None else self._terrain_pattern(sim, palette, "=", x, y, rows)

    def _corruption_texture(self, sim: GameSim, *, alpha: int = 255) -> Surface:
        key = (self._fid_cur, self._vs, alpha)
        cached = self._corruption_texture_cache.get(key)
        if cached is not None:
            return cached
        if alpha != 255:
            texture = self._corruption_texture(sim).copy()
            texture.set_alpha(alpha)
            self._corruption_texture_cache[key] = texture
            return texture
        vs = self._vs
        size = 128 * vs
        base = Surface((size, size))
        base.fill((32, 0, 4))
        try:
            effect = self._fid(sim, "effects/corruption-code.png")
            base.blit(self._fit(effect, (size, size)), (0, 0))
        except (FileNotFoundError, pygame.error):
            pass
        if self._fid_cur == "ultra":
            # Bake readable binary into the shared field once, rather than
            # repainting disconnected little streams in every logical tile.
            for x in range(3, 128, 9):
                for y in range(2 + (x * 5) % 13, 122, 17):
                    color = (222, 30, 40) if (x + y) % 3 else (255, 86, 54)
                    if (x * 7 + y) & 1:
                        pygame.draw.line(base, color, ((x + 1) * vs, y * vs),
                                         ((x + 1) * vs, (y + 4) * vs), vs)
                    else:
                        pygame.draw.rect(base, color, (x * vs, y * vs, 3 * vs, 5 * vs), vs)
        # Mirrored repeats meet at matching edge pixels. The artwork has no
        # authored seamless border; reflecting it removes hard wrap seams.
        texture = Surface((size * 2, size * 2))
        texture.blit(base, (0, 0))
        texture.blit(pygame.transform.flip(base, True, False), (size, 0))
        texture.blit(pygame.transform.flip(base, False, True), (0, size))
        texture.blit(pygame.transform.flip(base, True, True), (size, size))
        if len(self._corruption_texture_cache) >= 6:
            self._corruption_texture_cache.clear()
        self._corruption_texture_cache[key] = texture
        return texture

    def _corruption_region(self, surf: Surface, sim: GameSim, rect: pygame.Rect,
                           cam_x: int, cam_y: int, *, alpha: int = 255) -> None:
        """Clip one world-aligned field to any hazard shape without tile seams."""
        target = rect.clip(surf.get_rect()).clip(surf.get_clip())
        if not target:
            return
        texture = self._corruption_texture(sim, alpha=alpha)
        period = texture.get_width()
        phase = 0 if sim.accessibility.reduced_motion else (sim.tick // 3) * self._vs
        y = target.top
        while y < target.bottom:
            sy = (y + cam_y * self._vs - phase) % period
            height = min(target.bottom - y, period - sy)
            x = target.left
            while x < target.right:
                sx = (x + cam_x * self._vs) % period
                width = min(target.right - x, period - sx)
                surf.blit(texture, (x, y), (sx, sy, width, height))
                x += width
            y += height

    def _world(self, surf: Surface, sim: GameSim) -> None:
        if not sim.tiles or sim.body is None:
            return
        fid = self._fid_cur
        reduced_motion = bool(sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion)
        skies = {
            "sixteen-bit": (48, 64, 120),
            "high": (18, 16, 36),
            "ultra": (10, 12, 28),
        }
        max_x = max(0, len(sim.tiles[0]) * TILE - INTERNAL[0])
        max_y = max(0, len(sim.tiles) * TILE - INTERNAL[1])
        shake_x, shake_y = sim.shake_offset()
        cam_x = max(0, min(max_x, int(sim.cam_x) + shake_x))
        cam_y = max(0, min(max_y, int(sim.cam_y) + shake_y))
        pal = sim.active_palette if sim.world else CAMPAIGN_ROSTER[sim.chapter_index].palette
        vs = self._vs
        tw = TILE * vs
        layers = {"sixteen-bit": 2, "high": 3, "ultra": 4}.get(fid, 2)
        backdrop_layers = []
        for i in range(layers):
            rel = f"bg/{pal}/parallax-{i}.png"
            try:
                layer = self._fid(sim, rel)
            except Exception:
                try:
                    rel = f"bg/parallax-{i}.png"
                    layer = self._fid(sim, rel)
                except Exception:
                    break
            scale_key = (fid, pal, i, self._iw, self._ih)
            prepared = self._parallax_scale_cache.get(scale_key)
            if prepared is None:
                if layer.get_height() != self._ih:
                    scaled_w = max(self._iw, round(layer.get_width() * self._ih / max(1, layer.get_height())))
                    scaled = pygame.transform.smoothscale(layer, (scaled_w, self._ih))
                else:
                    scaled = layer
                if len(self._parallax_scale_cache) >= 32:
                    self._parallax_scale_cache.clear()
                # Keep the original canvas width for camera registration, but
                # never blend its fully transparent padding. Some authored
                # strips are >90% empty. Offline bounds avoid an expensive
                # alpha scan on the first frame, with a fallback after scaling.
                bounds = self._parallax_bounds(scaled, rel)
                if self._image_entry(scaled, rel).get("opaque") is True:
                    # Fully opaque PNGs still arrive with SRCALPHA. A display
                    # format copy avoids blending a full canvas unnecessarily.
                    scaled = scaled.convert()
                prepared = (scaled, bounds)
                self._parallax_scale_cache[scale_key] = prepared
            layer, bounds = prepared
            # Keep the smoothed camera's fractional position for scenery. The
            # world grid remains integer-aligned, while wide authored planes
            # advance regularly instead of holding on a truncated camera value.
            depth = 0.40 + i * 0.18
            ox = parallax_offset(layer.get_width(), self._iw, sim.cam_x, max_x, depth)
            oy = 0 if i == 0 else background_parallax_y(sim.cam_y, max_y, depth, vs)
            backdrop_layers.append((layer, (ox + bounds.x, oy + bounds.y), bounds))
        self._world_background(surf, skies.get(fid, PALETTE["dark"]), backdrop_layers)
        if sim.season and sim.scene == "action":
            festival_art.atmosphere(surf, sim.season, vs, 0 if reduced_motion else sim.tick)
        if pal == "goliath":
            self._goliath_arena_story_layer(surf, sim, cam_x, cam_y)
        deferred_ladders: list[tuple[int, int, int, int, str]] = []
        map_h = len(sim.tiles)
        map_w = len(sim.tiles[0]) if sim.tiles else 0
        y0 = max(0, int(cam_y // TILE) - 1)
        y1 = min(map_h, int((cam_y + INTERNAL[1]) // TILE) + 2)
        x0 = max(0, int(cam_x // TILE) - 1)
        x1 = min(map_w, int((cam_x + INTERNAL[0]) // TILE) + 2)
        front = sim.active_corruption_front
        if front is not None:
            edge = round((front.x - cam_x) * vs)
            self._corruption_region(surf, sim, pygame.Rect(0, 0, max(0, edge), self._ih), cam_x, cam_y)
        # Horizontal runs sample one world-coordinate field. Adjacent cells
        # and rows continue the same image instead of choosing random crops.
        for y in range(y0, y1):
            row = sim.tiles[y]
            x = x0
            while x < x1:
                if row[x] != "M":
                    x += 1
                    continue
                start = x
                while x < x1 and row[x] == "M":
                    x += 1
                self._corruption_region(surf, sim,
                    pygame.Rect(start * tw - cam_x * vs, y * tw - cam_y * vs,
                                (x - start) * tw, tw), cam_x, cam_y)
        for y in range(y0, y1):
            row = sim.tiles[y]
            for x in range(x0, x1):
                cell = row[x]
                px, py = int(x * tw - cam_x * vs), int(y * tw - cam_y * vs)
                if px < -tw or py < -tw or px > self._iw or py > self._ih:
                    continue
                if cell in {"L", "+"}:
                    deferred_ladders.append((x, y, px, py, cell))
                if cell in {"#", "=", "I", "^", "D", "G"}:
                    alpha = 255
                    if cell == "I":
                        run_x = x
                        while run_x > 0 and row[run_x - 1] == "I":
                            run_x -= 1
                        alpha = platform_alpha(sim.body, x, y, sim.tick, run_x=run_x, reduced_motion=sim.accessibility.reduced_motion)
                        if sim.chapter_index == 3 and f"{run_x},{y}" in sim.job.marks:
                            alpha = max(alpha, 156)
                        if not alpha:
                            continue
                    art_cell = "=" if cell == "I" else cell
                    tile = (self._traversal_deck(sim, pal, traversal_material(pal), x, y, sim.tiles)
                            if cell == "=" else self._terrain_pattern(sim, pal, art_cell, x, y, sim.tiles))
                    patterned = tile is not None
                    variant = 0
                    if tile is None:
                        key = f"tiles/{pal}_{art_cell}.png"
                        try:
                            tile = self._fid(sim, key)
                        except Exception:
                            try:
                                tile = self._load(f"tiles/{pal}_{art_cell}.png")
                            except Exception:
                                pygame.draw.rect(surf, PALETTE["brown"], (px, py, tw, tw))
                                continue
                        variant = (x * 17 + y * 31 + sim.chapter_index * 13) % 4 if cell in {"#", "="} else 0
                        blit_key = (fid, pal, art_cell, tw, variant)
                        fitted = self._tile_blit_cache.get(blit_key)
                        if fitted is None:
                            fitted = self._fit(tile, (tw, tw))
                            if variant:
                                fitted = pygame.transform.flip(
                                    fitted, variant in {1, 3}, variant == 2 and cell == "#"
                                )
                            fitted = self._opaque_tile(fitted)
                            if len(self._tile_blit_cache) >= 256:
                                self._tile_blit_cache.clear()
                            self._tile_blit_cache[blit_key] = fitted
                        tile = fitted
                    if cell == "I":
                        green_key = f"invisible-green:{fid}:{pal}:{tw}:{x % DECK_COLUMNS if patterned else 0}"
                        if green_key not in self.cache:
                            green = pygame.transform.grayscale(tile)
                            green.fill((48, 48, 48, 0), special_flags=pygame.BLEND_RGBA_ADD)
                            green.fill((*LIME_MARK, 255), special_flags=pygame.BLEND_RGBA_MULT)
                            self.cache[green_key] = green
                        tile = self.cache[green_key].copy()
                        tile.set_alpha(alpha)
                    surf.blit(tile, (px, py))
                    if not patterned and fid != "sixteen-bit" and cell == "#" and variant in {2, 3}:
                        pygame.draw.line(
                            surf,
                            (*PALETTE["accent"], 110),
                            (px + (4 + variant) * vs, py + 6 * vs),
                            (px + (9 + variant) * vs, py + 11 * vs),
                            max(1, vs),
                        )
                if cell == "B":
                    block = self._fid(sim, "items/block.png")
                    block_key = (fid, "block", tw)
                    fitted_block = self._tile_blit_cache.get(block_key)
                    if fitted_block is None:
                        fitted_block = self._fit(block, (tw, tw))
                        self._tile_blit_cache[block_key] = fitted_block
                    surf.blit(fitted_block, (px, py))
        for entity in sim.entities:
            if not entity.alive or entity.kind != "wind-column":
                continue
            if entity.extra.get("axis") == "horizontal":
                crosswind_draw(surf, entity, (cam_x, cam_y), sim.tick, vs, reduced_motion)
                continue
            px = int(entity.x * tw - cam_x * vs)
            py = int(entity.y * tw - cam_y * vs)
            width = int(float(entity.extra.get("width") or 1) * tw)
            height = int(float(entity.extra.get("height") or 6) * tw)
            vis_top = max(py, -tw)
            vis_bottom = min(py + height, self._ih + tw)
            if vis_bottom <= vis_top:
                continue
            vis_h = vis_bottom - vis_top
            draw_width = max(width + 8 * vs, round(width * 1.9))
            # Include the ribbon sway and the base arc, not just its collider.
            left = px - (draw_width - width) // 2 - vs
            if left > self._iw or left + draw_width + 2 * vs < 0:
                continue
            try:
                gust = self._fid_fit(sim, "effects/wind-column.png", (draw_width, max(1, vis_h)))
                # A slow alternating mirror gives the modeled ribbons a
                # second silhouette without inventing a duplicate asset.
                if ((sim.tick + int(entity.x) * 7) // 9) % 2:
                    gust = pygame.transform.flip(gust, True, False)
                sway = round(__import__("math").sin((sim.tick + int(entity.x) * 7) / 12.0) * vs)
                surf.blit(gust, (px - (draw_width - width) // 2 + sway, vis_top))
            except Exception:
                veil = Surface((max(1, width), max(1, vis_h)), pygame.SRCALPHA)
                for line in range(4):
                    lx = int((line + 1) * width / 5)
                    offset = int((sim.tick * (2 + line) + line * 13) % max(1, vis_h))
                    pygame.draw.line(veil, (*SHIFT_CYAN, 190), (lx, vis_h - offset), (lx, max(0, vis_h - offset - 10 * vs)), max(1, vs))
                surf.blit(veil, (px, vis_top))
            pygame.draw.arc(surf, BRONZE, (px, py + height - 5 * vs, width, 8 * vs), 0.0, 3.14, max(1, vs))
        for entity in sim.entities:
            if not entity.alive or entity.kind not in {"tilt-platform", "moving-platform"}:
                continue
            span = max(1, int(entity.extra.get("width") or 4))
            pivot = float(entity.extra.get("pivot", span / 2 - 0.5)) + 0.5
            center_x = int((entity.x * TILE + pivot * TILE - cam_x) * vs)
            center_y = int((entity.y * TILE - cam_y) * vs)
            # A bounding circle covers every rotation and the pivot marker.
            radius = math.ceil(math.hypot(span * tw, 7 * vs) / 2) + 3 * vs
            if (center_x + radius < 0 or center_x - radius > self._iw
                    or center_y + radius < 0 or center_y - radius > self._ih):
                continue
            # Anchor the pattern to the platform's rest position, so a moving
            # plank carries its material with it.
            atlas_start = int(entity.extra.get("base_x", entity.x)) % DECK_COLUMNS
            material = "alloy" if entity.kind == "moving-platform" else traversal_material(pal)
            plank_key = (fid, pal, material, span, vs, atlas_start)
            plank = self._platform_cache.get(plank_key)
            if plank is None:
                plank = Surface((span * tw, 7 * vs), pygame.SRCALPHA)
                try:
                    for segment in range(span):
                        tile = self._traversal_deck(sim, pal, material, atlas_start + segment, 0, sim.tiles)
                        if tile is not None:
                            # The static deck includes transparent space below
                            # its face. Fit just the face into the narrower cab.
                            bounds = tile.get_bounding_rect()
                            deck_tile = self._fit(tile.subsurface(bounds), (tw, 7 * vs))
                        else:
                            deck_tile = self._fid_fit(sim, f"tiles/{pal}_=.png", (tw, 7 * vs))
                        plank.blit(deck_tile, (segment * tw, 0))
                    pygame.draw.rect(plank, BRONZE if material == "timber" else (108, 143, 149), plank.get_rect(), vs)
                except Exception:
                    plank.fill((48, 40, 35, 255))
                    pygame.draw.rect(plank, BRONZE, plank.get_rect(), max(1, vs))
                if len(self._platform_cache) >= 64:
                    self._platform_cache.clear()
                self._platform_cache[plank_key] = plank
            angle = -math.degrees(float(entity.extra.get("angle") or 0.0))
            if entity.kind == "tilt-platform":
                plank = pygame.transform.rotate(plank, angle)
            surf.blit(plank, (center_x - plank.get_width() // 2, center_y - plank.get_height() // 2))
            if entity.extra.get("motion") == "hoist":
                # A chevron marks the cab that waits for a rider, distinct from
                # the lifts that cycle on their own.
                nose_x = center_x
                nose_y = center_y - plank.get_height() // 2 - 7 * vs
                arm = 5 * vs
                pygame.draw.line(surf, LIME_MARK, (nose_x - arm, nose_y + arm), (nose_x, nose_y), max(1, vs))
                pygame.draw.line(surf, LIME_MARK, (nose_x + arm, nose_y + arm), (nose_x, nose_y), max(1, vs))
            if entity.kind == "tilt-platform":
                pygame.draw.circle(surf, PALETTE["yellow"], (center_x, center_y), 3 * vs)
                pygame.draw.circle(surf, PALETTE["dark"], (center_x, center_y), max(1, vs))
        material = traversal_material(pal)
        for entity in sim.entities:
            if not entity.alive or entity.kind not in {"crumble-platform", "pulse-trap", "phase-platform", "conveyor-deck", "spark-emitter"}:
                continue
            x, y = int(entity.x), int(entity.y)
            px, py = round((x * TILE - cam_x) * vs), round((y * TILE - cam_y) * vs)
            span_px = int(entity.extra.get("width") or 2) * tw
            if px < -span_px or px > self._iw or py < -2 * tw or py > self._ih + 2 * tw:
                continue
            if entity.kind == "pulse-trap":
                relay(surf, entity, (cam_x, cam_y), vs, reduced_motion)
                continue
            if entity.kind == "phase-platform":
                phase_platform_draw(surf, entity, (cam_x, cam_y), vs, reduced_motion)
                continue
            if entity.kind == "conveyor-deck":
                conveyor_deck_draw(surf, entity, (cam_x, cam_y), sim.tick, vs, reduced_motion)
                continue
            if entity.kind == "spark-emitter":
                spark_emitter_draw(surf, entity, (cam_x, cam_y), vs, reduced_motion)
                continue
            down = int(entity.extra.get("down") or 0)
            if not down:
                for offset in (0, 1):
                    deck = self._traversal_deck(sim, pal, material, x + offset, y, sim.tiles)
                    if deck is None:
                        deck = self._fid_fit(sim, f"tiles/{pal}_=.png", (tw, tw))
                    surf.blit(deck, (px + offset * tw, py), (0, 0, tw, 8 * vs))
            crumble_marks(surf, px, py, vs, int(entity.extra.get("strain") or 0), down)
        # Ladder rails must remain readable where a lift or seesaw crosses
        # their route. Draw both ordinary and walkable-deck ladder glyphs in a
        # small foreground tile pass, after dynamic platforms but before actors.
        for x, y, px, py, cell in deferred_ladders:
            if cell == "+":
                deck = self._traversal_deck(sim, pal, material, x, y, sim.tiles)
                if deck is not None:
                    surf.blit(deck, (px, py))
                    cell = "L"
            try:
                key = f"tiles/{material}_L.png" if cell == "L" else f"tiles/{pal}_{cell}.png"
                fitted = self._fid_fit(sim, key, (tw, tw))
            except (FileNotFoundError, pygame.error):
                try:
                    fitted = self._fid_fit(sim, f"tiles/{pal}_{cell}.png", (tw, tw))
                except (FileNotFoundError, pygame.error):
                    pygame.draw.rect(surf, PALETTE["brown"], (px, py, tw, tw))
                    continue
            surf.blit(fitted, (px, py))
        # A translucent foreground wash identifies engulfed terrain, without
        # hiding footholds, actors, or pickups during their warning period.
        if front is not None:
            edge = round((front.x - cam_x) * vs)
            self._corruption_region(surf, sim, pygame.Rect(0, 0, max(0, edge), self._ih),
                                    cam_x, cam_y, alpha=64)
            if 0 <= edge < self._iw:
                pygame.draw.line(surf, (222, 30, 40), (edge, 0), (edge, self._ih), max(1, vs))
        for entity in sim.entities:
            if not entity.alive:
                continue
            if entity.kind in PICKUP_KINDS:
                age = int(entity.extra.get("corruption_age") or 0)
                if not pickup_visible(age, reduced_motion=sim.accessibility.reduced_motion):
                    continue
            if entity.kind == "boss" and (entity.extra.get("in_combat") or sim.scene == "chapter-complete"):
                continue
            px = int(entity.x * tw - cam_x * vs + float(entity.extra.get("offset_x") or 0.0) * vs)
            py = int(entity.y * tw - cam_y * vs + float(entity.extra.get("offset_y") or 0.0) * vs)
            if entity.kind == "souvenir":
                if -tw < px < self._iw and -tw < py < self._ih:
                    festival_art.field_token(surf, sim.season, px, py, vs, 0 if reduced_motion else sim.tick)
            elif entity.kind == "job-node":
                kind = entity.extra["node"]
                claimed = sim.job.complete or entity.extra["mark"] in sim.job.marks
                frame = 0 if sim.accessibility.reduced_motion else (sim.tick // 10) % 4
                if -tw < px < self._iw and -tw < py < self._ih:
                    surf.blit(job_marker(kind, vs, frame, claimed), (px - 2 * vs, py - 2 * vs))
                if not claimed and kind in ("package", "switch", "flag"):
                    # Mark the ladder itself even when the shelf is offscreen.
                    lx = round((entity.extra["ladder"] * TILE + 8 - cam_x) * vs)
                    ly = round(((len(sim.tiles) - 4) * TILE - 32 - cam_y) * vs)
                    if 0 < lx < self._iw and 32 * vs < ly < self._ih:
                        color = PALETTE["yellow"] if kind == "package" else SHIFT_CYAN
                        for dy, tint in ((1, PALETTE["dark"]), (0, color)):
                            points = [(lx + dx*vs, ly + (h + dy)*vs) for dx, h in ((-4, 3), (0, -1), (4, 3))]
                            pygame.draw.lines(surf, tint, False, points, 2 * vs)
            elif entity.kind == "penguin":
                surf.blit(self._fid_fit(sim, "items/penguin.png", (tw, tw)), (px, py))
            elif entity.kind == "logo":
                bob = int(vs * __import__("math").sin(sim.tick / 8))
                if fid != "sixteen-bit":
                    glow = pygame.Surface((tw + 4 * vs, tw + 4 * vs), pygame.SRCALPHA)
                    glow.fill((158, 206, 106, 40))
                    surf.blit(glow, (px - 2 * vs, py - 2 * vs + bob))
                surf.blit(self._fid_fit(sim, "items/omarchy-logo.png", (tw, tw)), (px, py + bob))
            elif entity.kind == "gate" and entity.extra.get("lock"):
                surf.blit(vault_lock(vs), (px, py))
            elif entity.kind == "item":
                try:
                    item_name = str(entity.extra.get("item") or "logic-bomb")
                    surf.blit(self._fid_fit(sim, f"items/{item_name}.png", (tw, tw)), (px, py))
                except Exception:
                    pygame.draw.rect(surf, PALETTE["cyan"], (px + 4 * vs, py + 4 * vs, 8 * vs, 8 * vs))
            elif entity.kind == "network":
                if entity.extra.get("skyway"):
                    self._ring_portal(surf, sim, px / vs + 8, py / vs + 16)
                    continue
                protocol = str(entity.extra.get("protocol") or "ethernet")
                rel = "items/patch-cable.png" if protocol == "ethernet" else "items/fork-beacon.png"
                try:
                    hardware = self._fid(sim, rel)
                    size = 20 * vs
                    surf.blit(self._fit(hardware, (size, size)), (px + tw // 2 - size // 2, py + tw - size))
                except Exception:
                    pygame.draw.rect(surf, SHIFT_CYAN, (px + 3 * vs, py + 3 * vs, 10 * vs, 10 * vs), max(1, vs))
                pulse = 5 * vs + int(2 * vs * __import__("math").sin(sim.tick / 5))
                pygame.draw.circle(surf, SHIFT_CYAN, (px + tw // 2, py + tw // 2), max(vs, pulse), max(1, vs))
            elif entity.kind == "omega-block":
                letter = str(entity.extra.get("letter") or "?")
                plate = Surface((12 * vs, 10 * vs), pygame.SRCALPHA)
                plate.fill((5, 8, 14, 226))
                pygame.draw.rect(plate, BRONZE, plate.get_rect(), max(1, vs))
                surf.blit(plate, (px + 2 * vs, py + 3 * vs))
                self.fit_text(
                    surf,
                    letter,
                    (px // vs + 2, py // vs + 2, 12, 11),
                    PALETTE["bright_green"],
                    align="center",
                    max_size=9,
                    min_size=7,
                    bold=True,
                )
            elif entity.kind == "omega-door":
                try:
                    door = self._fid(sim, "items/omega-door.png")
                    dh = 52 * vs
                    dw = max(24 * vs, round(door.get_width() / max(1, door.get_height()) * dh))
                    door = self._fid_fit(sim, "items/omega-door.png", (dw, dh))
                    if entity.extra.get("exit"):
                        door = self._cow_exit_door(sim, door)
                    bob = round(__import__("math").sin(sim.tick / 11.0) * vs)
                    surf.blit(door, (px + tw // 2 - dw // 2, py + tw - dh + bob))
                    if entity.extra.get("exit"):
                        sign_h = 6 * vs
                        sign_w = 18 * vs
                        sign_rect = (
                            px + tw // 2 - sign_w // 2,
                            py + tw - dh - sign_h - 3 * vs + bob,
                        )
                        try:
                            sign = self._fit(self._fid(sim, "items/exit-sign.png"), (sign_w, sign_h))
                            surf.blit(sign, sign_rect)
                        except Exception:
                            self.fit_text(
                                surf,
                                "EXIT",
                                (px // vs - 16, py // vs - 36, 48, 12),
                                (255, 70, 64),
                                align="center",
                                max_size=8,
                                min_size=6,
                                bold=True,
                            )
                except Exception:
                    pygame.draw.rect(surf, LIME_MARK, (px - 4 * vs, py - 30 * vs, tw + 8 * vs, 46 * vs), max(2, vs))
            elif entity.kind == "cow-cannon":
                try:
                    base_width = round(CANNON_BASE_WIDTH * vs)
                    base_height = round(CANNON_BASE_HEIGHT * vs)
                    base = self._fid_fit(
                        sim, "items/cow-cannon-base.png",
                        (base_width, base_height),
                    )
                    angle = float(entity.extra.get("angle", sim.cannon_angle))
                    rotated = self._cannon_barrel(sim, angle)
                    geometry = cow_cannon_geometry(entity, angle)
                    pivot_x, pivot_y = geometry["pivot"]
                    center_dx = CANNON_BARREL_WIDTH / 2 - CANNON_BARREL_WIDTH * CANNON_BARREL_PIVOT[0]
                    center_dy = CANNON_BARREL_HEIGHT / 2 - CANNON_BARREL_HEIGHT * CANNON_BARREL_PIVOT[1]
                    radians = math.radians(angle)
                    rotated_dx = center_dx * math.cos(radians) + center_dy * math.sin(radians)
                    rotated_dy = -center_dx * math.sin(radians) + center_dy * math.cos(radians)
                    center = (
                        round((pivot_x + rotated_dx - cam_x) * vs),
                        round((pivot_y + rotated_dy - cam_y) * vs),
                    )
                    ground_y = round((geometry["ground"][1] - cam_y) * vs)
                    shadow_x = round((entity.x * TILE + 35 - cam_x) * vs)
                    pygame.draw.ellipse(
                        surf,
                        (0, 0, 3, 155),
                        (shadow_x - 34 * vs, ground_y - 5 * vs, 68 * vs, 7 * vs),
                    )
                    # The barrel rotates behind a stationary, ground-locked
                    # carriage. Drawing the base second also masks the axle.
                    surf.blit(rotated, rotated.get_rect(center=center))
                    base_x, base_y = geometry["base"]
                    surf.blit(
                        base,
                        (
                            round((base_x - cam_x) * vs),
                            round((base_y - cam_y) * vs),
                        ),
                    )
                    if sim.cannon_launch_active and sim.cannon_launch_ticks < 8:
                        muzzle_x, muzzle_y = geometry["muzzle"]
                        flare = (
                            round((muzzle_x - cam_x) * vs),
                            round((muzzle_y - cam_y) * vs),
                        )
                        pygame.draw.circle(surf, (255, 238, 174), flare, (10 - sim.cannon_launch_ticks) * vs)
                        pygame.draw.circle(surf, SHIFT_CYAN, flare, max(2, (7 - sim.cannon_launch_ticks) * vs))
                except Exception:
                    pygame.draw.rect(surf, BRONZE, (px, py - 5 * tw, 9 * tw, 6 * tw), max(2, vs))
            elif entity.kind == "boss-gate":
                state = str(entity.extra.get("state") or "open")
                height_cells = int(entity.extra.get("height") or 6)
                total = max(1, int(entity.extra.get("close_total") or 12))
                remaining = max(0, int(entity.extra.get("closing_ticks") or 0))
                closed = 1.0 if state == "closed" else (0.0 if state == "open" else 1.0 - remaining / total)
                top_y = (entity.y - height_cells + 1) * tw - cam_y * vs
                gate_y = round(top_y - (1.0 - closed) * height_cells * tw)
                try:
                    panel = self._fid_fit(sim, f"tiles/{pal}_G.png", (tw, tw))
                    first_segment = max(0, -gate_y // tw)
                    last_segment = min(height_cells, (self._ih - gate_y + tw - 1) // tw)
                    for segment in range(first_segment, last_segment):
                        surf.blit(panel, (px, gate_y + segment * tw))
                except Exception:
                    pygame.draw.rect(surf, BRONZE, (px, gate_y, tw, height_cells * tw))
                opening_h = height_cells * tw
                rail_w = max(2 * vs, tw // 7)
                # The raised door still needs an unmistakable frame; otherwise
                # a fully open panel vanishes into the modeled background.
                rails = pygame.Rect(px - rail_w, int(top_y), tw + 2 * rail_w, opening_h)
                if rails.colliderect(surf.get_rect()):
                    self._boss_gate_frame(surf, sim, pal, rails, rail_w, tw)
                lamp = (158, 206, 106) if state == "open" else (247, 118, 142)
                center = (px + tw // 2, int(top_y) - vs)
                pygame.draw.circle(surf, (40, 30, 24), center, max(3 * vs, tw // 8))
                pygame.draw.circle(surf, lamp, center, max(2 * vs, tw // 9))
            elif entity.kind in {"enemy", "boss"}:
                stamp_hand = ""
                if entity.kind == "boss":
                    boss_id = entity.extra.get("boss") or CAMPAIGN_ROSTER[sim.chapter_index].boss.id
                    goliath_stage = str(entity.extra.get("goliath_stage") or "")
                    sprite_id = "goliath-cyborg-penguin" if goliath_stage == "penguin" else boss_id
                    windup = int(entity.extra.get("ability_windup") or 0)
                    release = int(entity.extra.get("ability_flash") or 0)
                    defeated = bool(entity.extra.get("converted")) and not entity.extra.get("defeat_settling")
                    active = bool(0 < windup <= 10 or release >= 7) and sim.scene != "boss-defeat"
                    if boss_id == "package-bureaucrat" and sim.scene == "action" and release and not reduced_motion:
                        stamp_hand = stamp_hand_pose(sim.stamp_volley, sim.tick)
                        active = bool(stamp_hand) or windup > 0
                    rel = self._boss_pose_rel(sim, sprite_id, defeated=defeated, active=active, idle_motion=False)
                else:
                    variant = str(entity.extra.get("variant") or "dogma-sprite")
                    rel = mob_rel(variant, sim.tick, converted=bool(entity.extra.get("converted")), extra=entity.extra,
                                  acting=False if sim.scene == "turn" or sim.combat is not None else None)
                try:
                    image = self._fid(sim, rel)
                except Exception:
                    try:
                        image = self._load(rel)
                    except Exception:
                        continue
                variant = str(entity.extra.get("variant") or "")
                animal_height = 30 if variant == "cow" else (34 if variant == "llama" else ENEMY_WORLD_HEIGHT)
                boss_height = 72 if entity.extra.get("goliath_stage") == "penguin" else BOSS_WORLD_HEIGHT
                eh = int(animal_height * vs) if entity.kind == "enemy" else int(boss_height * vs)
                ew = max(1, int(image.get_width() / max(1, image.get_height()) * eh))
                # Every on-screen enemy/boss re-ran this base fit every frame
                # before the wobble transform below even got to its own cache.
                fit_key = (self._fid_cur, rel, (ew, eh), False)
                fitted = self._icon_fit_cache.get(fit_key)
                if fitted is None:
                    fitted = self._fit(image, (ew, eh))
                    if len(self._icon_fit_cache) >= 256:
                        self._icon_fit_cache.clear()
                    self._icon_fit_cache[fit_key] = fitted
                image = fitted
                phase = float(entity.extra.get("phase") or (sim.tick + int(entity.x) * 5) * 0.08)
                angle = 0.0
                scale_x = 1.0
                scale_y = 1.0
                if entity.kind == "enemy" and sim.scene == "action":
                    angle = mob_tilt(variant, entity.extra)
                hit_react = sim.tick < int(entity.extra.get("hit_react_until") or 0)
                if (entity.kind == "boss" and sim.scene == "action" and not entity.extra.get("converted")
                        and not reduced_motion):
                    if hit_react or release >= 12:
                        angle = -4
                    elif windup:
                        angle = 2
                if entity.kind == "enemy" and variant not in MOBS:
                    behavior = str(entity.extra.get("behavior") or "jump")
                    cadence = math.sin(phase * 2.2)
                    if behavior == "jump":
                        airborne = float(entity.extra.get("offset_y") or 0.0) < -1.0
                        scale_x = 0.96 if airborne else 1.0 + max(0.0, cadence) * 0.07
                        scale_y = 1.05 if airborne else 1.0 - max(0.0, cadence) * 0.06
                        angle = cadence * 1.7
                    elif "fly" in behavior:
                        scale_x = 1.0 + cadence * 0.035
                        scale_y = 1.0 - cadence * 0.035
                        angle = math.sin(phase * 1.35) * 5.0
                    else:
                        recoil = max(0.0, (int(entity.extra.get("cooldown") or 0) - 68) / 18.0)
                        scale_x = 1.0 + min(0.08, recoil * 0.04)
                        scale_y = 1.0 - min(0.06, recoil * 0.03)
                        angle = cadence * 2.2
                    if entity.extra.get("converted"):
                        scale_y += math.sin((sim.tick + int(entity.x) * 9) / 8.0) * 0.025
                # Quantized transforms create readable authored beats without
                # resampling every Ultra sprite every frame. A bounded cache
                # keeps the animation inexpensive on the same modest hardware
                # targeted by the optimized CRT path.
                scale_x = round(scale_x * 50) / 50
                scale_y = round(scale_y * 50) / 50
                angle = round(angle)
                animated_size = (max(1, round(ew * scale_x)), max(1, round(eh * scale_y)))
                if entity.kind == "boss":
                    facing = sim.stamp_volley.facing if stamp_hand and sim.stamp_volley else int(entity.extra.get("dir") or -1)
                    flip = facing > 0
                else:
                    flip = mob_flip(variant, mob_facing(variant, entity.extra))
                empty_hand = stamp_hand == "release"
                transform_key = (fid, rel, animated_size, angle, flip, empty_hand)
                transformed = self._actor_transform_cache.get(transform_key)
                if transformed is None:
                    if empty_hand:
                        image = empty_stamp_hand(image)
                    transformed = (
                        pygame.transform.scale(image, animated_size)
                        if fid == "sixteen-bit"
                        else pygame.transform.smoothscale(image, animated_size)
                    )
                    if abs(angle) >= 1:
                        transformed = pygame.transform.rotate(transformed, angle)
                    if flip:
                        transformed = pygame.transform.flip(transformed, True, False)
                    if len(self._actor_transform_cache) >= 1024:
                        self._actor_transform_cache.clear()
                    self._actor_transform_cache[transform_key] = transformed
                image = transformed
                ew, eh = image.get_size()
                if entity.extra.get("phasing"):
                    image = image.copy()
                    image.set_alpha(105)
                if entity.extra.get("pit_corrupted"):
                    image = image.copy()
                    image.fill((255, 56, 64, 255), special_flags=pygame.BLEND_RGBA_MULT)
                    pygame.draw.circle(
                        surf,
                        (150, 8, 18),
                        (px + tw // 2, py + tw // 2),
                        max(5 * vs, ew // 3),
                    )
                draw_at = (px + tw // 2 - ew // 2, py + tw - eh)
                if variant == "garden-glitch" and angle:
                    # Keep the original 24px body's center as the lean pivot.
                    draw_at = (px + tw // 2 - ew // 2, py + tw - animal_height * vs // 2 - eh // 2)
                if entity.kind == "boss" and entity.extra.get("heated") and not entity.extra.get("converted") and sim.scene == "action":
                    boss_heated_aura(surf, (px + tw // 2, py + tw - eh // 2), ew, eh, sim.tick, vs, reduced_motion)
                if entity.kind == "boss" and (windup or release) and sim.scene == "action":
                    style = "rubber-stamp" if boss_id == "package-bureaucrat" else entity.extra.get("ability")
                    boss_energy(surf, (px + tw // 2, py + tw - eh // 2), ew, vs, windup, release,
                                style, facing, reduced_motion)
                elif variant == "garden-glitch" and sim.scene == "action":
                    mob_trail(surf, entity, (px + tw // 2, py + tw - animal_height * vs // 2), vs, reduced_motion)
                surf.blit(image, draw_at)
                if hit_react and sim.scene == "action" and not reduced_motion and (sim.tick // 2) % 2 == 0:
                    flash = image.copy()
                    flash.fill((115, 105, 70, 0), special_flags=pygame.BLEND_RGBA_ADD)
                    flash.set_alpha(145)
                    surf.blit(flash, draw_at)
                if entity.kind == "enemy" and sim.scene == "action" and not entity.extra.get("converted"):
                    if variant == "firewall-sentinel":
                        firewall_shield_bar(surf, entity, (px + tw // 2, py + tw - eh // 2), vs, reduced_motion)
                    elif variant == "linker-drone":
                        t_idx = int(entity.extra.get("tether_target", -1))
                        if 0 <= t_idx < len(sim.entities):
                            ally = sim.entities[t_idx]
                            if ally.alive and not ally.extra.get("converted"):
                                ax = round((ally.x * TILE + 8 - cam_x) * vs)
                                ay = round((ally.y * TILE + 6 + float(ally.extra.get("offset_y") or 0.0) - cam_y) * vs)
                                linker_tether_beam(surf, (px + tw // 2, py + tw - 4 * vs), (ax, ay), sim.tick, vs, reduced_motion)
                    enemy_resolve_bar(
                        surf,
                        px + tw // 2,
                        draw_at[1],
                        float(entity.extra.get("hp") or 0.0),
                        float(entity.extra.get("max_hp") or 0.0),
                        vs,
                    )
                if entity.kind == "boss" and boss_id == "singularity":
                    self._singularity_defeat_energy(surf, sim, px + tw // 2, py + tw)
                if entity.kind == "enemy" and sim.scene == "action":
                    draw_enemy_warning(surf, entity, sim.tick, (cam_x, cam_y), vs, reduced_motion)
        for p in getattr(sim, "particles", []):
            pygame.draw.rect(
                surf,
                p["color"],
                (int((p["x"] - cam_x) * vs), int((p["y"] - cam_y) * vs), 2 * vs, 2 * vs),
            )
        for popup in getattr(sim, "floaters", []):
            if popup.get("space") != "world":
                continue
            sx = int((float(popup["x"]) - cam_x) * vs)
            sy = int((float(popup["y"]) - cam_y) * vs)
            self.fit_text(surf, str(popup["text"]), (sx // vs - 24, sy // vs, 48, 10), tuple(popup.get("color") or PALETTE["yellow"]), align="center", max_size=8, min_size=6, bold=True)
        for shot in getattr(sim, "projectiles", []):
            if shot.get("ally"):
                sx = int((float(shot["x"]) - cam_x) * vs)
                sy = int((float(shot["y"]) - cam_y) * vs)
                if shot.get("parried"):
                    vx, vy = float(shot.get("vx", 0)), float(shot.get("vy", 0))
                    tail = (round(sx - vx * 2.2 * vs), round(sy - vy * 2.2 * vs))
                    pygame.draw.line(surf, (42, 168, 206), tail, (sx, sy), max(2, 3 * vs))
                    pygame.draw.circle(surf, (24, 96, 128), (sx, sy), 6 * vs)
                    pygame.draw.circle(surf, (125, 249, 255), (sx, sy), 4 * vs)
                    pygame.draw.circle(surf, (242, 255, 255), (sx, sy), max(1, 2 * vs))
                else:
                    pygame.draw.circle(surf, (18, 38, 30), (sx, sy), 5 * vs)
                    pygame.draw.circle(surf, LIME_MARK, (sx, sy), 3 * vs)
                    pygame.draw.circle(surf, SHIFT_CYAN, (sx, sy), max(1, vs))
                continue
            item_name = str(shot.get("item") or "logic-bomb")
            sh = (12 if item_name == "penguin-flock" else 9) * vs
            try:
                icon = self._fid_fit(sim, f"items/{item_name}.png", (sh, sh))
                sx = int((shot["x"] - cam_x) * vs - sh / 2)
                sy = int((shot["y"] - cam_y) * vs - sh / 2)
                center = (sx + sh // 2, sy + sh // 2)
                vx, vy = float(shot.get("vx", 0)), float(shot.get("vy", 0))
                if item_name == "logic-bomb":
                    for age, color in ((3, (78, 144, 142)), (2, (124, 208, 190)), (1, (237, 199, 100))):
                        trail = (round(center[0] - age * vx * vs), round(center[1] - age * vy * vs))
                        pygame.draw.circle(surf, color, trail, (2 if age == 1 else 1) * vs)
                else:
                    pygame.draw.line(surf, SHIFT_CYAN, (center[0] - round(vx * vs), center[1]), center, vs)
                surf.blit(icon, (sx, sy))
            except Exception:
                pass
        for x, y, start in sim.bomb_bursts:
            bomb_burst(surf, round((x - cam_x) * vs), round((y - cam_y) * vs), sim.tick - start,
                       vs, reduced_motion)
        for x, y, start in sim.stamp_impacts:
            stamp_impact(surf, round((x - cam_x) * vs), round((y - cam_y) * vs), sim.tick - start,
                         vs, reduced_motion)
        for shot in getattr(sim, "enemy_projectiles", []):
            if shot.get("kind") == "beam" and sim.combat is not None:
                continue
            if draw_enemy_attack(surf, shot, (cam_x, cam_y), vs, reduced_motion, sim.stamp_volley):
                continue
            boss_projectile(surf, shot, (cam_x, cam_y), vs)
        if front is not None and sim.scene == "action" and sim.combat is None:
            if front.elapsed >= GRACE_TICKS - 300 and front.x > 0 and front.x < cam_x:
                distance = max(0, round((sim.body.x - front.x) / TILE)) if sim.body else 0
                self.fit_text(surf, f"CORRUPTION < {distance} tiles", (5, 33, 100, 8),
                              PALETTE["red"], max_size=5, min_size=4)
        if sim.scene in {"flight", "edit"}:
            self._edit_ghost(surf, sim, cam_x, cam_y)
        if sim.scene in {"flight", "edit", "turn"} or sim.combat is not None or sim.cannon_loaded:
            return
        frame = sim.side_sprite_frame()
        if sim.scene == "network" and sim.network_protocol == "skyway":
            frame = "side-jump" if sim.network_destination[1] * TILE < sim.body.y else "side-fall"
        sprite = self._character_sprite(sim, frame)
        target_h = CHAR_WORLD_HEIGHT * vs
        nh = target_h
        nw = max(1, int(sprite.get_width() / max(1, sprite.get_height()) * nh))
        sprite = self._fit_character(sprite, (nw, nh))
        if sim.body.facing < 0:
            sprite = pygame.transform.flip(sprite, True, False)
        feet_x, feet_y = sim.body.feet
        px = int((feet_x - cam_x) * vs - nw / 2)
        py = int((feet_y - cam_y) * vs - nh)
        if frame == "side-slide":
            # The low authored silhouette contains canvas breathing room. Drop
            # it into the platform plane so the bracing hand/hip read as a
            # surface slide rather than a low airborne kick.
            py += SLIDE_WORLD_DROP * vs
        if sim.hurt_ticks > 0 and not reduced_motion and (sim.hurt_ticks // 3) % 2 == 0:
            sprite = sprite.copy()
            sprite.set_alpha(150)
        if sim.season and len(sim.souvenirs) == 12:
            # A tiny constellation follows the player after the last find.
            for i in range(3):
                phase = i*2.094 + (0 if reduced_motion else sim.tick*.06)
                festival_art.sparkle(surf, px + nw//2 + round(math.cos(phase)*10*vs),
                                     py + round((1 + math.sin(phase)*3)*vs), vs, sim.season.color)
        surf.blit(sprite, (px, py))
        for arc in getattr(sim, "kick_arcs", []):
            kick_arc(surf, arc, (cam_x, cam_y), vs, reduced_motion)
        if sim.debug_hitboxes:
            combat_box = sim.player_hitbox()
            pygame.draw.rect(surf, (255, 195, 80),
                (round((combat_box.x - cam_x) * vs), round((combat_box.y - cam_y) * vs),
                 round(combat_box.width * vs), round(combat_box.height * vs)), max(1, vs))
            pygame.draw.rect(
                surf,
                (80, 255, 120),
                (
                    int((sim.body.x - cam_x) * vs),
                    int((sim.body.y - cam_y) * vs),
                    int(sim.body.width * vs),
                    int(sim.body.height * vs),
                ),
                max(1, vs),
            )
        if pal == "front":
            try:
                # Each hardware island owns a complete foreground plane. No
                # runtime subsurface cut can expose an interior source seam.
                piece_index = min(3, int(getattr(sim, "map_index", 0)))
                foreground = self._fid(sim, f"bg/front/foreground-{piece_index + 1}.png")
                if foreground.get_size() != (self._iw, self._ih):
                    foreground = pygame.transform.smoothscale(foreground, (self._iw, self._ih))
                world_w = len(sim.tiles[0]) * TILE
                anchor = world_w * (0.44 + 0.08 * (piece_index % 2))
                ox = round((anchor - cam_x * 1.22) * vs - foreground.get_width() / 2)
                # This is a viewport-side foreground plane, not a floating
                # world prop. It stays registered at the ground camera and
                # descends only as the player/camera climbs above that datum.
                oy = foreground_parallax_y(cam_y, max_y, vs)
                surf.blit(foreground, (ox, oy))
            except Exception:
                pass

    def _cannon_barrel(self, sim: GameSim, angle: float) -> Surface:
        """Reuse an exact angle/label image; aiming and charging stay continuous."""
        vs = self._vs
        count = min(6, math.ceil(sim.cannon_charge_ticks * 6 / max(1, CANNON_MAX_CHARGE_TICKS)))
        label = "LAUNCH"[:count] if sim.cannon_loaded else None
        full_power = sim.cannon_charge_ticks >= CANNON_MAX_CHARGE_TICKS
        color = (255, 255, 255) if label and full_power and (sim.tick // 6) % 2 else LIME_MARK
        key = (self._fid_cur, vs, angle, label, color)
        rotated = self._cannon_barrel_cache.get(key)
        if rotated is not None:
            return rotated
        width, height = round(CANNON_BARREL_WIDTH * vs), round(CANNON_BARREL_HEIGHT * vs)
        barrel = self._fid_fit(sim, "items/cow-cannon-barrel.png", (width, height)).copy()
        panel = pygame.Rect(round(width * .42), round(height * .49), round(width * .32), round(height * .20))
        pygame.draw.rect(barrel, (7, 10, 15, 242), panel, border_radius=max(1, 2 * vs))
        pygame.draw.rect(barrel, BRONZE, panel, max(1, vs), border_radius=max(1, 2 * vs))
        if label:
            glyph = self._font(logical_size=7, bold=True).render(label, True, color)
            if glyph.get_width() > panel.width - 4 * vs:
                glyph = pygame.transform.smoothscale(glyph, (panel.width - 4 * vs, max(vs, panel.height - 4 * vs)))
            barrel.blit(glyph, glyph.get_rect(center=panel.center))
        elif label is None:
            mark = self._load("ui/omarchy-wordmark.png")
            mark = self._fit(mark, (max(1, panel.width - 8 * vs), max(1, panel.height - 6 * vs)))
            barrel.blit(mark, mark.get_rect(center=panel.center))
        rotated = pygame.transform.rotozoom(barrel, angle, 1.0)
        if len(self._cannon_barrel_cache) >= 16:
            self._cannon_barrel_cache.clear()
        self._cannon_barrel_cache[key] = rotated
        return rotated

    def _edit_ghost(self, surf: Surface, sim: GameSim, cam_x: int, cam_y: int) -> None:
        ghost_data = sim.edit_player_ghost
        if not ghost_data or int(ghost_data.get("map_index", -1)) != sim.map_index:
            return
        frame = str(ghost_data.get("frame") or "side-idle")
        sprite = self._character_sprite(sim, frame)
        nh = CHAR_WORLD_HEIGHT * self._vs
        nw = max(1, int(sprite.get_width() / max(1, sprite.get_height()) * nh))
        sprite = self._fit(sprite, (nw, nh))
        if int(ghost_data.get("facing") or 1) < 0:
            sprite = pygame.transform.flip(sprite, True, False)
        sprite = pygame.transform.grayscale(sprite)
        sprite.set_alpha(138)
        feet_x = float(ghost_data["feet_x"])
        feet_y = float(ghost_data["feet_y"])
        px = int((feet_x - cam_x) * self._vs - nw / 2)
        py = int((feet_y - cam_y) * self._vs - nh)
        py += round(float(ghost_data.get("visual_drop") or 0.0) * self._vs)
        surf.blit(sprite, (px, py))

    def _hud_identity(self, sim: GameSim) -> Surface:
        letters = "".join(letter for letter in OMEGA_LETTERS if letter in sim.omega_letters)
        key = (self._vs, sim.hud_wordmark, letters)
        badge = self._hud_brand_cache.get(key)
        if badge is not None:
            return badge
        badge = Surface(self._lp(66, 21), pygame.SRCALPHA)
        self._omega_modifier(badge, 0, 0, letters)
        try:
            logo_name = "oligarchy-logo-hud.png" if sim.hud_wordmark == "OLIGARCHY" else "omarchy-logo-hud.png"
            logo = self._load(f"ui/{logo_name}")
            bounds = logo.get_bounding_rect(min_alpha=8)
            if bounds.width and bounds.height:
                logo = logo.subsurface(bounds)
            target_w = 63 * self._vs
            target_h = 10 * self._vs
            scale = min(target_w / logo.get_width(), target_h / logo.get_height())
            logo = self._fit(logo, (max(1, round(logo.get_width() * scale)), max(1, round(logo.get_height() * scale))))
            badge.blit(logo, self._lp(0, 10))
        except (FileNotFoundError, pygame.error):
            self.fit_text(badge, sim.hud_wordmark, (0, 10, 63, 10), PALETTE["bright_green"], max_size=7, min_size=5, bold=True)
        if len(self._hud_brand_cache) >= 64:
            self._hud_brand_cache.clear()
        self._hud_brand_cache[key] = badge
        return badge

    def _hud(self, surf: Surface, sim: GameSim) -> None:
        surf.blit(header_chassis(self._vs, self._iw), (0, 0))
        surf.blit(self._hud_identity(sim), self._lp(8, 4))
        combo_active = (sim.combo_name or sim.combo >= 2) and sim.combo_ticks > 0
        self.fit_text(surf, f"{sim.score:07d}", (83, 4 if combo_active else 7, 57, 13),
                      PALETTE["yellow"], align="center", max_size=11, bold=True)
        if combo_active:
            combo_label = sim.combo_name if sim.combo_name else f"COMBO x{sim.combo}"
            combo_color = (
                LIME_MARK
                if sim.combo_name
                else (
                    (255, 130, 96)
                    if sim.combo >= 8
                    else (PALETTE["yellow"] if sim.combo >= 6 else (LIME_MARK if sim.combo >= 4 else SHIFT_CYAN))
                )
            )
            self.fit_text(surf, combo_label, (83, 15, 57, 7), combo_color, align="center",
                          max_size=5, min_size=4, bold=True)
            ratio = max(0.0, min(1.0, sim.combo_ticks / max(1, COMBO_WINDOW_TICKS)))
            bar_w = max(1, round(49 * ratio))
            pygame.draw.rect(surf, (24, 30, 42), self._lr(87, 22, 49, 2))
            pygame.draw.rect(surf, combo_color, self._lr(87, 22, bar_w, 2))
        try:
            penguin = self._fid_fit(sim, "items/penguin.png", (14 * self._vs, 14 * self._vs))
            surf.blit(penguin, self._lp(149, 7))
            self.fit_text(surf, f"{sim.penguins:02d}", (165, 7, 17, 14),
                          PALETTE["fg"], align="center", max_size=10, bold=True)
        except (FileNotFoundError, pygame.error):
            self.blit_text(surf, f"p{sim.penguins:02d}", (148, 8), PALETTE["fg"])

        for x, label in (
            (194, sim.prompt_binding("item", compact=True)),
            (259, sim.prompt_binding("action", compact=True)),
        ):
            self.fit_text(
                surf,
                label,
                (x + 1, 7, 13, 14),
                PALETTE["yellow"],
                align="center",
                max_size=7,
                min_size=4,
                bold=True,
            )
        try:
            item = sim.current_item
            icon = self._fid_fit(sim, f"items/{item}.png", (16 * self._vs, 16 * self._vs))
            surf.blit(icon, self._lp(214, 6))
        except (FileNotFoundError, pygame.error):
            self.blit_text(surf, "--", (216, 9), PALETTE["fg"])
        power = round(12 * max(0, min(100, sim.item_strength)) / 100)
        if power:
            surf.fill((75, 163, 192), self._lr(241, 20 - power, 4, power))
            surf.fill(SHIFT_CYAN, self._lr(241, 20 - power, 4, 1))
        try:
            kick = self._fid_fit(sim, "items/kick.png", (17 * self._vs, 17 * self._vs))
            surf.blit(kick, self._lp(282, 6))
        except (FileNotFoundError, pygame.error):
            self.blit_text(surf, "K", (288, 8), PALETTE["cyan"])

        if sim.scene == "action" and sim.tiles and sim.body and sim.map_index != sim.secret_map_index:
            self._route_strip(surf, sim)
        # Mega Man-style field telemetry stays at the viewport edges instead
        # of consuming another header slot. Player BS rises from the bottom;
        # an arena boss's resolve falls as direct side-view hits land.
        self._side_meter(surf, 3, 37, sim.player_bs, 100, "BS", PALETTE["red"])
        active_boss = next(
            (
                entity
                for entity in sim.entities
                if entity.kind == "boss"
                and entity.alive
                and not entity.extra.get("converted")
                and sim._boss_arena_ready(entity)
            ),
            None,
        )
        footer = sim.messages[-1] if sim.messages else ""
        if sim.scene == "action" and not sim.dispatch_ticks and not sim.combat:
            footer = ""
            if sim.map_index != sim.secret_map_index:
                if sim.season:
                    footer = sim.season_status(sim.chapter_index)
                elif sim.chapter_index == 0 and sim.body and sim.body.x < 44*TILE:
                    jump = sim.prompt_binding("jump", compact=True)
                    kick = sim.prompt_binding("action", compact=True)
                    footer = f"{jump} twice to double jump   /   {kick} kick or parry   /   double-tap to sprint"
                elif sim.chapter_index == 2 and sim.map_index < len(sim.chapter.get("maps", [])) - 1:
                    footer = "Find the network link   /   Check below the high shelves"
                elif not sim.job.complete:
                    footer = sim.job_brief.instruction
        if active_boss is not None:
            hp = float(active_boss.extra.get("hp") or 0.0)
            maximum = max(1.0, float(active_boss.extra.get("max_hp") or BOSS_FIELD_HEALTH))
            label = "PENGUIN" if active_boss.extra.get("goliath_stage") == "penguin" else "BOSS"
            self._side_meter(surf, 310, 37, hp, maximum, label, PALETTE["yellow"], label_left=True)
            if sim.scene == "action":
                extra = active_boss.extra
                pattern = current_pattern(extra)
                ready = sim.debate_ready(active_boss, manual=True)
                needed = extra.get("opening_length", 3)
                released = extra.get("ability_count", 0)
                name = pattern.name.upper() if pattern else "OPENING"
                if ready:
                    name = (f"{sim.prompt_binding('interact', compact=True)}  DEBATE"
                            if sim._boss_in_debate_range(active_boss) else "CLOSE IN TO DEBATE")
                    if pattern:
                        footer = f"{pattern.name.upper()}   /   {pattern.hint}"
                elif pattern:
                    tip = f"Parry or deal {EARLY_PRESSURE} damage"
                    if extra.get("ability") == "rubber-stamp":
                        tip = ("Move two tiles to counter" if pattern.name == "Filed"
                               else f"Kick or throw for {EARLY_PRESSURE} damage")
                    footer = f"{pattern.hint}   /   {tip}"
                self._panel(surf, (91, 29, 138, 12), fill=(11, 12, 24))
                for i in range(needed):
                    color = LIME_MARK if i < released else (PALETTE["yellow"] if i == released else (77, 85, 111))
                    pygame.draw.rect(surf, color, self._lr(96 + 6*i, 33, 4, 4))
                self.fit_text(surf, name, (116, 31, 108, 8), LIME_MARK if ready else SHIFT_CYAN,
                              align="center", max_size=7, min_size=5, bold=True)
        elif getattr(sim, "goliath_stage", "") == "minions":
            minions = [entity for entity in sim.entities if entity.extra.get("goliath_minion")]
            hp = sum(max(0.0, float(entity.extra.get("hp") or 0.0)) for entity in minions)
            maximum = sum(max(1.0, float(entity.extra.get("max_hp") or 5.0)) for entity in minions)
            self._side_meter(surf, 310, 37, hp, maximum, "MINIONS", PALETTE["yellow"], label_left=True)
        elif sim.scene == "action" and sim.map_index != sim.secret_map_index:
            job = sim.job
            brief = sim.job_brief
            if job.timer or job.banner or job.hint:
                count = job.count(sim.chapter_index, sim.rebuttals)
                label = f"{brief.title.upper()}   {count}/{brief.goal}"
                if job.timer:
                    label = f"REACH THE FLAG   {(job.timer + 5) // 6 / 10:.1f}s"
                elif job.complete:
                    label = f"JOB DONE   +500   /   -1 WAVE   +{JOB_FOCUS} FOCUS"
                    footer = brief.payoff
                elif job.hint:
                    label = job.hint.upper() + f"   {count}/{brief.goal}"
                elif job.banner:
                    footer = brief.instruction
                self._panel(surf, (77, 29, 166, 12), fill=(11, 12, 24))
                self.fit_text(surf, label, (80, 31, 160, 8), LIME_MARK if job.complete else SHIFT_CYAN,
                              align="center", max_size=7, min_size=5, bold=True)
        if footer and sim.scene != "boss-defeat":
            surf.blit(footer_chassis(self._vs, self._iw), (0, 166 * self._vs))
            self.fit_text(surf, footer, (8, 167, 304, 12), PALETTE["yellow"], max_size=9, min_size=6)

    def _route_strip(self, surf, sim):
        """Mark this map's player, retreat point, pursuer and optional detours."""
        width = len(sim.tiles[0]) * TILE

        def at(px):
            return min(314, max(5, 5 + round(309 * px / width)))

        surf.fill((11, 16, 28), self._lr(4, 26, 312, 3))
        surf.fill((68, 84, 104), self._lr(5, 27, 310, 1))
        player = at(sim.body.center[0])
        surf.fill((91, 149, 102), self._lr(5, 27, player-4, 1))
        front = sim.active_corruption_front
        if front and front.x > 0:
            surf.fill(PALETTE["red"], self._lr(5, 27, at(front.x)-4, 1))
        stop = sim.rest_stops.get(sim.map_index)
        if stop:
            surf.fill(SHIFT_CYAN, self._lr(at(stop[0]*TILE), 26, 2, 3))
        if sim.season:
            for i, (m, x, _) in enumerate(sim.season.pair(sim.chapter_index, sim.world.identity.difficulty)):
                if m == sim.map_index and sim.chapter_index*2 + i not in sim.souvenirs:
                    festival_art.sparkle(surf, at(x*TILE)*self._vs, 27*self._vs,
                                         self._vs, PALETTE["yellow"])
        surf.fill(LIME_MARK, self._lr(player-1, 26, 3, 3))
        surf.fill((255, 255, 245), self._lr(player, 26, 1, 2))

    def _side_meter(
        self,
        surf: Surface,
        x: int,
        y: int,
        value: float,
        maximum: float,
        label: str,
        color: tuple[int, int, int],
        *,
        label_left: bool = False,
    ) -> None:
        empty, lit = meter_chassis(self._vs, color)
        surf.blit(empty, self._lp(x, y))
        filled = max(0, min(METER_STEPS, math.ceil(METER_STEPS * value / max(1.0, maximum))))
        if filled:
            start = (METER_HEIGHT - 1 - filled * METER_PITCH) * self._vs
            changed = pygame.Rect(2 * self._vs, start, 5 * self._vs, filled * METER_PITCH * self._vs)
            surf.blit(lit, (x * self._vs + changed.x, y * self._vs + start), changed)
        label_w = 31 if label_left else 13
        label_x = x + METER_WIDTH - label_w if label_left else x - 2
        surf.blit(meter_label_plate(self._vs, label_w), self._lp(label_x, y - 8))
        self.fit_text(
            surf,
            label,
            (label_x + 2, y - 8, label_w - 4, 7),
            color,
            align="right" if label_left else "center",
            max_size=5,
            min_size=4,
            bold=True,
        )

    def _combat_action(self, surf: Surface, sim: GameSim) -> None:
        if not sim.combat:
            return
        self._battle_ui(surf, sim, tactical=False)

    def _battle_meter(self, surf: Surface, x: int, y: int, width: int, value: float,
                      color: tuple[int, int, int]) -> None:
        vs = self._vs
        empty, lit = battle_meter_chassis(vs, width, color)
        surf.blit(empty, self._lp(x, y))
        filled = round((width - 2) * vs * max(0.0, min(1.0, value / 100)))
        if filled:
            surf.blit(lit, self._lp(x + 1, y + 1), (vs, vs, filled, 4 * vs))

    def _battle_actor_blit(
        self,
        surf: Surface,
        sim: GameSim,
        image: Surface,
        xy: tuple[int, int],
        actor_id: str,
    ) -> None:
        """Move only the actor whose queued turn is resolving."""

        active = sim.battle_actor == actor_id and sim.battle_delay_ticks > 0
        if active and not (sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion):
            progress = 1 - sim.battle_delay_ticks / max(1, sim.battle_stage_ticks)
            motion = __import__("math").sin(progress * __import__("math").pi)
            direction = -1 if actor_id == "foe" else 1
            xy = (xy[0] + round(direction * 6 * motion * self._vs), xy[1] - round(2 * motion * self._vs))
        if active:
            pygame.draw.ellipse(
                surf,
                (96, 104, 52),
                pygame.Rect(
                    xy[0] - 5 * self._vs,
                    xy[1] + image.get_height() - 8 * self._vs,
                    image.get_width() + 10 * self._vs,
                    12 * self._vs,
                ),
            )
        surf.blit(image, xy)
        if active and sim.battle_flash_ticks > 0 and (sim.battle_flash_ticks // 2) % 2 == 0:
            flash = image.copy()
            flash.fill((110, 100, 62, 0), special_flags=pygame.BLEND_RGBA_ADD)
            flash.set_alpha(150)
            surf.blit(flash, xy)

    @staticmethod
    def _battle_player_pose(sim: GameSim) -> str:
        if sim.battle_actor != "player" or sim.battle_delay_ticks <= 0:
            return "battle"
        progress = 1 - sim.battle_delay_ticks / max(1, sim.battle_stage_ticks)
        if progress < .15 or progress > .85:
            return "battle"
        return {"patch": "side-action", "demonstrate": "side-air-action",
                "fork": "side-action", "item": "side-bomb"}.get(sim.battle_player_action, "side-bomb")

    def _battle_ui(self, surf: Surface, sim: GameSim, *, tactical: bool) -> None:
        """A staged, windowed JRPG encounter rather than portrait telemetry."""

        if not sim.combat:
            return
        battle = sim.combat
        foe = battle.foe
        shade = self._solid_overlay((self._iw, self._ih), (2, 4, 12, 112 if self._fid_cur == "ultra" else 142))
        surf.blit(shade, (0, 0))

        # Scenic battle stage: distant line, modeled floor, grounding shadows.
        stage_tint = self._solid_overlay((self._iw, 88 * self._vs), (3, 6, 16, 88))
        surf.blit(stage_tint, (0, 24 * self._vs))
        for row, color in enumerate(((25, 34, 50), (22, 29, 42), (17, 22, 34), (12, 16, 26))):
            pygame.draw.polygon(
                surf,
                color,
                [self._lp(0, 78 + row * 9), self._lp(320, 70 + row * 10), self._lp(320, 112), self._lp(0, 112)],
            )
        pygame.draw.ellipse(surf, (4, 6, 12), self._lr(20, 96, 70, 12))
        pygame.draw.ellipse(surf, (4, 6, 12), self._lr(198, 94, 112, 14))

        self._panel(surf, (8, 5, 304, 20), fill=(7, 9, 17))
        title = f"{foe.name}  ·  ROUND {battle.round_index + 1:02d}"
        self.fit_text(surf, title, (18, 8, 210, 13), PALETTE["bright_green"], max_size=9, min_size=6, bold=True)
        tier = focus_tier(battle.focus)
        focus_label = f"{'MAX' if tier == 'BREAKTHROUGH' else tier} {battle.focus:02d}" if tier else f"FOCUS {battle.focus:02d}"
        focus_color = PALETTE["yellow"] if tier == "BREAKTHROUGH" else (LIME_MARK if tier == "FLOW" else SHIFT_CYAN)
        self.fit_text(surf, focus_label, (230, 8, 72, 13), focus_color, align="right", max_size=8, min_size=5, bold=bool(tier))
        try:
            if battle.boss_id and foe.id == "goliath-cyborg-penguin":
                foe_rel = self._boss_pose_rel(sim, "goliath-cyborg-penguin", active=sim.battle_actor == "foe" and sim.battle_delay_ticks > 0, idle_motion=False)
            else:
                foe_rel = self._boss_pose_rel(sim, battle.boss_id, active=sim.battle_actor == "foe" and sim.battle_delay_ticks > 0, idle_motion=False) if battle.boss_id else mob_rel(foe.id, sim.tick, acting=sim.battle_actor == "foe" and sim.battle_delay_ticks > 0, facing=-1)
            foe_img = self._fid(sim, foe_rel)
            fh = (76 if battle.boss_id else 58) * self._vs
            fw = max(1, round(foe_img.get_width() / max(1, foe_img.get_height()) * fh))
            foe_img = self._fid_fit(sim, foe_rel, (fw, fh), flip=not battle.boss_id and mob_flip(foe.id, -1))
            self._battle_actor_blit(
                surf,
                sim,
                foe_img,
                (259 * self._vs - fw // 2, 104 * self._vs - fh),
                "foe",
            )
        except Exception:
            pass
        try:
            hero = self._character_sprite(sim, self._battle_player_pose(sim))
            hh = 66 * self._vs
            hw = max(1, round(hero.get_width() / max(1, hero.get_height()) * hh))
            hero = self._fit_character(hero, (hw, hh))
            # The player begins at the far-left of the formation, leaving the rest
            # of the player's field for recruited helpers.
            self._battle_actor_blit(
                surf,
                sim,
                hero,
                (52 * self._vs - hw // 2, 106 * self._vs - hh),
                "player",
            )
        except Exception:
            pass
        # Recruited sign carriers remain present in the encounter instead of
        # turning into invisible passive stat bonuses.
        companions = tuple(getattr(sim, "active_companions", ()))
        if len(companions) == 1:
            anchors = (126,)
        else:
            anchors = tuple(
                round(108 + index * 52 / max(1, len(companions) - 1))
                for index in range(len(companions))
            )
        for index, companion_id in enumerate(companions):
            try:
                ally_rel = mob_rel(companion_id, sim.tick, converted=True, acting=sim.battle_actor == companion_id and sim.battle_delay_ticks > 0, facing=1)
                ally = self._fid(sim, ally_rel)
                ah = 34 * self._vs
                aw = max(1, round(ally.get_width() / max(1, ally.get_height()) * ah))
                ally = self._fid_fit(sim, ally_rel, (aw, ah), flip=mob_flip(companion_id, 1))
                anchor_x = anchors[index] * self._vs
                anchor_y = (106 - (index % 2) * 5) * self._vs
                self._battle_actor_blit(
                    surf,
                    sim,
                    ally,
                    (anchor_x - aw // 2, anchor_y - ah),
                    companion_id,
                )
            except Exception:
                pass

        intent = str(battle.foe_intent or "entrench")
        counter = battle.counter_for_intent(has_evidence=sim.penguins > 0)
        counter_label = "SHOW" if counter == "demonstrate" else (counter or "—").upper()
        streak_suffix = f"  ·  x{battle.read_streak}" if battle.read_streak >= 2 else ""
        self._panel(surf, (70, 27, 146, 15), fill=(11, 7, 16))
        self.fit_text(
            surf,
            f"INTENT: {intent.replace('-', ' ').upper()}  ·  READ: {counter_label}{streak_suffix}",
            (76, 30, 134, 9),
            PALETTE["yellow"],
            align="center",
            max_size=6,
            min_size=4,
            bold=True,
        )

        if battle.foe_ready_to_recruit and not sim.battle_actor:
            self.fit_text(surf, f"{sim.prompt_binding('interact')}   RECRUIT NOW", (72, 43, 142, 10),
                          LIME_MARK, align="center", max_size=8, bold=True)
        if sim.battle_actor:
            actor_label = {
                "player": f"{battle.player.name.upper()} ACTS",
                "foe": f"{foe.name.upper()} REPLIES",
                "justice-signaler": "JUSTICE SIGNALER ASSISTS",
                "detractabot": "DETRACTABOT ASSISTS",
                "cow": "COW ASSISTS",
                "llama": "LLAMA ASSISTS",
            }.get(sim.battle_actor, sim.battle_actor.replace("-", " ").upper())
            self.fit_text(
                surf,
                actor_label,
                (72, 43, 142, 10),
                PALETTE["yellow"],
                align="center",
                max_size=7,
                min_size=5,
                bold=True,
            )

        timeline = ("player",) + tuple(companions) + ("foe",)
        segment_w = max(18, 174 // max(1, len(timeline)))
        start_x = 73
        for index, actor in enumerate(timeline):
            active = sim.battle_actor == actor
            queued = any(str(stage.get("actor")) == actor for stage in getattr(sim, "battle_queue", []))
            color = PALETTE["yellow"] if active else (SHIFT_CYAN if queued else (52, 57, 72))
            x = start_x + index * segment_w
            pygame.draw.rect(surf, color, self._lr(x, 107, segment_w - 2, 4))
            if active and sim.battle_delay_ticks:
                remaining = max(1, round((segment_w - 3) * min(1.0, sim.battle_delay_ticks / 24)))
                pygame.draw.rect(surf, PALETTE["fg"], self._lr(x + 1, 108, remaining, 2))

        # Action queues can advance before the previous numbers expire. Give
        # each side its own lane between the actors, showing its latest change.
        changes = {p["side"]: p for p in sim.floaters if p.get("space") == "battle"}
        if changes:
            surf.blit(self._scene_box((146*self._vs, 11*self._vs), (6, 7, 16, 205)), self._lp(70, 54))
            for side, popup in changes.items():
                if len(changes) == 1:
                    x, w = 72, 142
                else:
                    x, w = (72, 42) if side == "player" else (116, 98)
                self.fit_text(surf, str(popup["text"]), (x, 54, w, 11),
                              tuple(popup.get("color") or PALETTE["yellow"]), align="center",
                              max_size=8, min_size=5, bold=True)

        self._panel(surf, (8, 114, 194, 61), fill=(7, 9, 18))
        self._panel(surf, (205, 114, 107, 61), fill=(7, 9, 18))
        self.fit_text(surf, battle.player.name.upper(), (18, 118, 55, 8), PALETTE["fg"],
                      max_size=7, min_size=4, bold=True)
        self.fit_text(surf, f"BS {battle.player.bs}", (75, 118, 31, 8), PALETTE["red"], max_size=6)
        self._battle_meter(surf, 106, 119, 78, battle.player.bs, PALETTE["red"])
        meters = (("TRUST", foe.trust, RECRUIT_TRUST, LIME_MARK),
                  ("DOGMA", foe.corruption, RECRUIT_DOGMA, PALETTE["yellow"]),
                  ("FOE BS", foe.bs, RECRUIT_BS, SHIFT_CYAN))
        for i, (label, value, goal, color) in enumerate(meters):
            y = 128 + i*7
            met = value >= goal if i == 0 else value <= goal
            target = f"{goal}+" if i == 0 else f"{goal} max"
            self.fit_text(surf, label, (18, y, 31, 8), color, max_size=7, min_size=5)
            self.fit_text(surf, str(value), (48, y, 16, 8), PALETTE["fg"], align="right", max_size=6)
            self._battle_meter(surf, 68, y+1, 78, value, color)
            marker = 69 + round(76 * goal / 100)
            surf.fill((252, 247, 223), self._lr(marker, y+1, 1, 6))
            self.fit_text(surf, "OK" if met else target, (150, y, 34, 8),
                          LIME_MARK if met else PALETTE["fg"], max_size=6, bold=met)
        log = battle.log[-1] if battle.log else f"{foe.name} is weighing the argument."
        self.wrapped_text(
            surf,
            log,
            (18, 151, 166, 21),
            PALETTE["fg"],
            max_lines=3,
            logical_size=6,
        )

        commands = (
            (sim.prompt_binding("jump", compact=True), "REASON", "reason"),
            (sim.prompt_binding("action", compact=True), "PATCH", "patch"),
            ("<", "FORK", "fork"),
            (">", "SHOW", "demonstrate"),
            (sim.prompt_binding("item", compact=True), "ITEM", "item"),
            (sim.prompt_binding("turn", compact=True), "REUSE", "reuse"),
            (sim.prompt_binding("interact", compact=True), "RECRUIT", "recruit"),
        )
        synergies = companion_combo_actions(companions)
        for i, (key, name, action_id) in enumerate(commands):
            col, row = divmod(i, 4)
            x = 211 + col * 48
            y = 122 + row * 11
            ready = name == "RECRUIT" and battle.foe_ready_to_recruit
            is_counter = not battle.foe_ready_to_recruit and action_id == counter
            if ready:
                pygame.draw.rect(surf, LIME_MARK, self._lr(x - 1, y, 46, 10))
            elif is_counter:
                pygame.draw.rect(surf, (38, 32, 16), self._lr(x - 1, y, 46, 10))
                pygame.draw.rect(surf, PALETTE["yellow"], self._lr(x - 1, y, 46, 10), max(1, self._vs))
            color = PALETTE["dark"] if ready else (PALETTE["yellow"] if is_counter else PALETTE["cyan"])
            self.fit_text(surf, key, (x, y, 8, 10), PALETTE["yellow"] if not ready else color, align="center", max_size=7, min_size=5, bold=True)
            self.fit_text(surf, name, (x + 9, y, 33, 10), color, max_size=6, min_size=4)
            if action_id in synergies and not ready:
                pygame.draw.rect(surf, LIME_MARK, self._lr(x + 42, y + 3, 2, 4))

    def _pause(self, surf: Surface, sim: GameSim) -> None:
        fid = self._fid_cur
        self._panel(surf, (36, 18, 248, 146), fill=(8, 10, 18) if fid != "sixteen-bit" else PALETTE["dark"])
        self.blit_text(surf, "PAUSED", (58, 32), PALETTE["bright_green"], fid=fid)
        disp = getattr(sim, "display", "clean")
        row_ids = sim.pause_rows()
        if len(row_ids) <= 11:
            self.blit_text(surf, "SYSTEM + LOADOUT", (58, 44 if len(row_ids) > 4 else 47), GUM_PURPLE, fid=fid)
        crt = dict(sim.settings.get("crt") or {})
        values = {
            "fidelity": ("FIDELITY", fid),
            "display": ("DISPLAY", disp),
            "items": ("ITEMS", sim.current_item.replace("-", " ")),
            "audio": ("SOUND", "muted" if sim.audio_muted else sim.audio_fidelity),
            "controls": ("CONTROLS", "remap"),
            "reroll": ("NEW WORLD", "confirm"),
            "omega-code": ("OMEGA CODE", "export"),
            "credits": ("CREDITS", "roll"),
            "feedback": ("FEEDBACK", "F / report"),
        }
        row_h = 7 if len(row_ids) > 10 else (8 if len(row_ids) > 4 else 14)
        start_y = 50 if len(row_ids) > 11 else (54 if len(row_ids) > 4 else 60)
        for i, row_id in enumerate(row_ids):
            y = start_y + i * row_h
            active = sim.pause_cursor == i
            if active:
                pygame.draw.rect(surf, LIME_MARK, self._lr(56, y, 150, 8 if len(row_ids) > 4 else 12))
            color = PALETTE["dark"] if active else PALETTE["fg"]
            if row_id in {"scanlines", "curvature", "phosphor"}:
                key = {"scanlines": "scanline", "curvature": "curvatureControl", "phosphor": "phosphor"}[row_id]
                label = {"scanlines": "SCANLINES", "curvature": "CURVE", "phosphor": "PHOSPHOR"}[row_id]
                fallback = crt.get("intensity", 0.12) if key != "phosphor" else 0.12
                amount = max(0.0, min(1.0, float(crt.get(key, fallback))))
                self.fit_text(surf, f"> {label}" if active else f"  {label}", (59, y, 47, 8), color, max_size=7, min_size=5)
                pygame.draw.rect(surf, (28, 32, 46), self._lr(108, y + 2, 65, 4))
                pygame.draw.rect(surf, PALETTE["dark"] if active else SHIFT_CYAN, self._lr(108, y + 2, max(1, round(65 * amount)), 4))
                self.fit_text(surf, f"{round(amount * 100):02d}%", (176, y, 27, 8), color, align="right", max_size=6, min_size=5)
            else:
                label, value = values[row_id]
                compact = len(row_ids) > 4
                self.fit_text(
                    surf,
                    f"> {label}: {value}" if active else f"  {label}: {value}",
                    (59, y, 144, 8 if compact else 12),
                    color,
                    max_size=7 if compact else 8,
                    min_size=5,
                )
        try:
            port = self._character_sprite(sim, "portrait")
            ph = 38 * self._vs
            portrait_box = self._lr(226, 38, 42, 44)
            pygame.draw.rect(surf, (18, 20, 32), portrait_box)
            pygame.draw.rect(surf, BRONZE if fid == "ultra" else LIME_MARK, portrait_box, self._vs)
            bounds = port.get_bounding_rect(min_alpha=16)
            if bounds.width and bounds.height:
                port = port.subsurface(bounds).copy()
            surf.blit(self._fit(port, (ph, ph)), (228 * self._vs, 41 * self._vs))
        except Exception:
            pass
        medals = sim.mastery_medals
        for i, (label, tip) in enumerate((("REFLEX", "2 parry / 4 dodge"), ("BUILD", "Workshop cache"),
                                          ("JOB", "Chapter job"), ("RESOLVE", "3 reads / half HP"))):
            earned = label in medals
            y = 85 + i * 11
            surf.blit(medal_art(label, self._vs, earned), self._lp(204, y-1))
            self.fit_text(surf, label if earned else tip, (216, y, 57, 8),
                          LIME_MARK if earned else PALETTE["fg"], max_size=6, min_size=4)
        brief = sim.job_brief
        progress = sim.job.count(sim.chapter_index, sim.rebuttals)
        self.fit_text(surf, f"{brief.title.upper()}  {progress}/{brief.goal}", (124, 29, 142, 9),
                      LIME_MARK if sim.job.complete else SHIFT_CYAN, align="right", max_size=7, bold=True)
        self.fit_text(surf, "5500 PTS   S 2 / S+ 3 MEDALS", (119, 38, 103, 8),
                      PALETTE["yellow"], align="center", max_size=6)
        self._panel(surf, (36, 164, 248, 14), fill=(8, 10, 18))
        hint = f"JOB DONE   /   One fewer wave   +{JOB_FOCUS} focus" if sim.job.complete else brief.instruction
        self.fit_text(surf, hint, (40, 166, 240, 10), SHIFT_CYAN, align="center", max_size=7, min_size=5)
        def key(name):
            return sim.prompt_binding(name, compact=True)

        hint = f"{key('jump')} select    {key('pause')} resume    {key('turn')} load"
        if row_ids[sim.pause_cursor] not in {"credits", "feedback", "items", "audio", "omega-code"}:
            hint += f"    {key('action')} save"
        if sim.save_notice_ticks:
            hint = sim.save_notice
        elif sim.omega_text and row_ids[sim.pause_cursor] == "omega-code":
            hint = "Code ready"
        self.fit_text(surf, hint, (51, 136, 218, 12), SHIFT_CYAN, align="center", max_size=8, min_size=5)
        if len(row_ids) <= 10:
            label = sim.season_status(sim.chapter_index) if sim.season else "Left / right to change     F to report a bug"
            self.fit_text(surf, label, (53, 126, 214, 10), PALETTE["fg"], align="center", max_size=7)

    def _audio_settings(self, surf: Surface, sim: GameSim) -> None:
        shade = Surface((self._iw, self._ih), pygame.SRCALPHA)
        shade.fill((2, 4, 10, 194))
        surf.blit(shade, (0, 0))
        self._panel(surf, (28, 10, 264, 160), fill=(7, 9, 18))
        self.blit_text(surf, "SOUND", (42, 20), PALETTE["bright_green"])
        self.fit_text(
            surf,
            "Independent from art fidelity",
            (42, 31, 236, 9),
            PALETTE["cyan"],
            max_size=7,
            min_size=5,
        )
        audio = dict(sim.settings.get("audio") or {})
        labels = {
            "quality": "QUALITY",
            "master": "MASTER",
            "music": "MUSIC",
            "effects": "EFFECTS",
            "ui": "INTERFACE",
            "mute": "MUTE",
            "captions": "CAPTIONS",
            "back": "BACK",
        }
        volume_keys = {
            "master": "masterVolume",
            "music": "musicVolume",
            "effects": "effectsVolume",
            "ui": "uiVolume",
        }
        for index, row in enumerate(sim.audio_settings_rows):
            y = 43 + index * 14
            selected = index == sim.audio_cursor
            if selected:
                pygame.draw.rect(surf, LIME_MARK, self._lr(40, y, 238, 11))
            color = PALETTE["dark"] if selected else PALETTE["fg"]
            self.fit_text(
                surf,
                ("> " if selected else "  ") + labels[row],
                (43, y + 1, 78, 9),
                color,
                max_size=7,
                min_size=5,
                bold=selected,
            )
            if row in volume_keys:
                amount = float(audio.get(volume_keys[row], 0.8))
                pygame.draw.rect(surf, (28, 32, 46), self._lr(126, y + 4, 112, 5))
                pygame.draw.rect(
                    surf,
                    PALETTE["dark"] if selected else SHIFT_CYAN,
                    self._lr(126, y + 4, max(1, round(112 * amount)), 5),
                )
                self.fit_text(surf, f"{round(amount * 100):02d}%", (242, y + 1, 31, 9), color, align="right", max_size=6, min_size=5)
            elif row == "quality":
                value = sim.audio_fidelity
                self.fit_text(surf, f"< {value} >", (126, y + 1, 147, 9), color, align="right", max_size=7, min_size=5)
            elif row == "mute":
                self.fit_text(surf, "ON" if sim.audio_muted else "OFF", (126, y + 1, 147, 9), color, align="right", max_size=7, min_size=5)
            elif row == "captions":
                self.fit_text(surf, "ON" if sim.audio_captions else "OFF", (126, y + 1, 147, 9), color, align="right", max_size=7, min_size=5)
        self.fit_text(
            surf,
            "Arrows adjust · Select toggle · Back closes",
            (42, 151, 236, 9),
            PALETTE["cyan"],
            align="center",
            max_size=6,
            min_size=4,
        )

    def _audio_caption(self, surf: Surface, caption: str) -> None:
        width = min(236, max(88, len(caption) * 6 + 18))
        x = (320 - width) // 2
        self._panel(surf, (x, 157, width, 17), fill=(4, 5, 10))
        self.fit_text(
            surf,
            f"♪ {caption}",
            (x + 5, 161, width - 10, 9),
            PALETTE["fg"],
            align="center",
            max_size=7,
            min_size=5,
        )

    def _remap(self, surf: Surface, sim: GameSim) -> None:
        shade = Surface((self._iw, self._ih), pygame.SRCALPHA)
        shade.fill((2, 4, 10, 190))
        surf.blit(shade, (0, 0))
        self._panel(surf, (10, 10, 300, 160), fill=(7, 9, 18))
        self.blit_text(surf, "CONTROL BINDINGS", (22, 20), PALETTE["bright_green"])
        device = "KEYBOARD" if sim.remap_device == "keyboard" else "GAMEPAD BUTTONS"
        slot = "ALT" if sim.remap_device == "keyboard" and sim.remap_slot else "PRIMARY"
        self.fit_text(
            surf,
            f"{device} · {slot}" if sim.remap_device == "keyboard" else device,
            (22, 34, 276, 11),
            PALETTE["cyan"],
            max_size=8,
            min_size=6,
            bold=True,
        )
        actions = sim.remap_actions
        rows_per_column = 6 if sim.remap_device == "keyboard" else 4
        for index, action in enumerate(actions):
            column, row = divmod(index, rows_per_column)
            x = 18 + column * 146
            y = 47 + row * 12
            selected = index == sim.remap_cursor
            if selected:
                pygame.draw.rect(surf, LIME_MARK, self._lr(x, y, 138, 11))
            color = PALETTE["dark"] if selected else PALETTE["fg"]
            label = ACTION_LABELS[action]
            binding = sim.binding_label(
                action,
                device=sim.remap_device,
                slot=sim.remap_slot,
                compact=True,
            )
            self.fit_text(
                surf,
                label,
                (x + 3, y, 100, 10),
                color,
                max_size=7,
                min_size=5,
            )
            self.fit_text(
                surf,
                binding,
                (x + 104, y, 30, 10),
                color,
                align="right",
                max_size=7,
                min_size=5,
                bold=True,
            )
        feedback = sim.remap_feedback or "Choose an action, then bind it."
        self.fit_text(
            surf,
            feedback,
            (20, 121, 280, 10),
            PALETTE["yellow"] if sim.remap_waiting else PALETTE["fg"],
            align="center",
            max_size=7,
            min_size=5,
        )
        if sim.remap_waiting:
            help_text = (
                (
                    "ESC cancels · Backspace clears alternate"
                    if sim.remap_slot == 1
                    else "ESC cancels capture"
                )
                if sim.remap_device == "keyboard"
                else "D-pad Left cancels capture"
            )
        else:
            help_text = (
                "Reuse: device · Left/Right: slot · Confirm: bind"
                if sim.remap_device == "keyboard"
                else "Reuse: device · Confirm: bind"
            )
        self.fit_text(
            surf,
            help_text,
            (18, 133, 284, 9),
            PALETTE["cyan"],
            align="center",
            max_size=6,
            min_size=4,
        )
        self.fit_text(
            surf,
            "Action: reset one · Item: reset all · Interact/Pause: back",
            (18, 142, 284, 9),
            PALETTE["accent"],
            align="center",
            max_size=6,
            min_size=4,
        )

    def _items(self, surf: Surface, sim: GameSim) -> None:
        shade = Surface((self._iw, self._ih), pygame.SRCALPHA)
        shade.fill((2, 4, 10, 176))
        surf.blit(shade, (0, 0))
        self._panel(surf, (14, 16, 292, 148))
        self.blit_text(surf, "SELECT LOADOUT", (34, 29), PALETTE["bright_green"])
        item_key = sim.prompt_binding("item", compact=True)
        action_key = sim.prompt_binding("action", compact=True)
        confirm_key = sim.prompt_binding("jump", compact=True)
        interact_key = sim.prompt_binding("interact", compact=True)
        self.blit_text(
            surf,
            f"{item_key} ITEM",
            (34, 44),
            PALETTE["cyan"] if sim.item_menu_row == 0 else PALETTE["fg"],
        )
        for i, item in enumerate(ITEMS):
            x = 34 + i * 31
            selected = sim.item_menu_row == 0 and sim.item_menu_cursor % len(ITEMS) == i
            owned = item in sim.inventory
            pygame.draw.rect(surf, (22, 25, 38), self._lr(x, 55, 28, 33))
            pygame.draw.rect(surf, LIME_MARK if selected else (70, 76, 96), self._lr(x, 55, 28, 33), max(1, self._vs))
            try:
                icon = self._fid(sim, f"items/{item}.png")
                if not owned:
                    icon = icon.copy()
                    icon.set_alpha(45)
                surf.blit(self._fit(icon, (20 * self._vs, 20 * self._vs)), self._lp(x + 4, 58))
            except Exception:
                pass
            self.blit_text(surf, str(sim.inventory.count(item)) if owned else "-", (x + 10, 78), PALETTE["yellow"] if owned else PALETTE.get("muted", (100, 104, 122)))
        item_name = ITEMS[sim.item_menu_cursor % len(ITEMS)].replace("-", " ") if sim.item_menu_row == 0 else sim.current_item.replace("-", " ")
        self.fit_text(surf, item_name, (34, 90, 252, 12), PALETTE["yellow"], max_size=9, min_size=6)

        self.blit_text(
            surf,
            f"{action_key} ATTACK",
            (34, 106),
            PALETTE["cyan"] if sim.item_menu_row == 1 else PALETTE["fg"],
        )
        for i, attack in enumerate(ATTACKS):
            x = 88 + i * 68
            selected = sim.item_menu_row == 1 and sim.item_menu_cursor % len(ATTACKS) == i
            if selected:
                pygame.draw.rect(surf, LIME_MARK, self._lr(x - 3, 105, 64, 14))
            self.fit_text(surf, attack.replace("-", " "), (x, 106, 58, 13), PALETTE["dark"] if selected else PALETTE["fg"], max_size=8, min_size=6)
        selected_name = (
            ATTACKS[sim.item_menu_cursor % len(ATTACKS)]
            if sim.item_menu_row == 1
            else ITEMS[sim.item_menu_cursor % len(ITEMS)]
        )
        self.fit_text(
            surf,
            f"equipped: {item_key} {sim.current_item.replace('-', ' ')} / {action_key} {sim.current_attack.replace('-', ' ')}",
            (34, 127, 252, 12),
            PALETTE["fg"],
            max_size=8,
            min_size=5,
        )
        self.fit_text(
            surf,
            f"{confirm_key} equip {selected_name}   {interact_key}/{item_key} back",
            (34, 137, 252, 11),
            PALETTE["cyan"],
            max_size=7,
            min_size=5,
        )

    def _customize(self, surf: Surface, sim: GameSim) -> None:
        pygame.draw.rect(surf, PALETTE["dark"], self._lr(16, 24, 288, 130))
        pygame.draw.rect(surf, PALETTE["cyan"], self._lr(16, 24, 288, 130), self._vs)
        self.blit_text(surf, "LIMITLESS", (24, 32), PALETTE["bright_green"])
        enabled = bool(sim.settings.get("limitlessEnabled"))
        self.fit_text(surf, "enabled" if enabled else "offline start-fresh", (24, 47, 270, 12), PALETTE["yellow"], max_size=9, min_size=6)
        status = sim.limitless_status or (
            f"{sim.prompt_binding('jump', compact=True)} query   "
            f"{sim.prompt_binding('interact', compact=True)} close"
        )
        self.fit_text(surf, status, (24, 67, 270, 12), PALETTE["fg"], max_size=9, min_size=6)
        receipt = sim.limitless_receipt or {}
        if receipt:
            self.fit_text(surf, f"adopted={receipt.get('adopted')} {receipt.get('treatment', '')}", (24, 87, 270, 12), PALETTE["cyan"], max_size=8, min_size=6)
            self.wrapped_text(surf, str(receipt.get("reason", "")), (24, 102, 270, 28), PALETTE["fg"], max_lines=2, logical_size=8)

    def _cow_exit_door(self, sim: GameSim, door: Surface) -> Surface:
        """A bounded, static window onto the saved return location, not another world tick."""
        target = sim.secret_return_map
        if not 0 <= target < len(sim.chapter_map_tiles):
            return door
        tiles = sim.chapter_map_tiles[target]
        palette = sim.chapter_map_palettes[target]
        key = (id(sim.world), id(tiles), sim.secret_visit, target,
               sim.secret_return_position, self._fid_cur, door.get_size())
        cached = self._portal_view_cache.get(key)
        if cached is not None:
            return cached
        # A close crop makes the return terrain legible in a narrow doorway.
        # Draw only this small postcard; never render or simulate a second map
        # every frame. Re-entry and fidelity changes invalidate the cache.
        vs = self._vs
        width, height = 64, 160
        view = Surface((width * vs, height * vs))
        view.fill((10, 12, 28))
        x, y = sim.secret_return_position
        cx = max(0, min(len(tiles[0]) * TILE - width, x + 5 - width / 2))
        cy = max(0, min(len(tiles) * TILE - height, y + 18 - height * .76))
        for layer_index in range(3 if self._fid_cur != "sixteen-bit" else 2):
            rel = f"bg/{palette}/parallax-{layer_index}.png"
            try:
                background = self._fid_fit(sim, rel, (width * 2 * vs, height * vs))
                offset = round(cx * (.05 + layer_index * .03)) % (width * vs)
                view.blit(background, (-offset, 0))
            except (FileNotFoundError, pygame.error):
                pass
        for ty in range(max(0, int(cy // TILE)), min(len(tiles), int((cy + height) // TILE) + 1)):
            for tx in range(max(0, int(cx // TILE)), min(len(tiles[ty]), int((cx + width) // TILE) + 1)):
                cell = tiles[ty][tx]
                if cell not in {"#", "=", "^", "D", "G", "L", "+"}:
                    continue
                tile = (self._traversal_deck(sim, palette, traversal_material(palette), tx, ty, tiles)
                        if cell == "=" else self._terrain_pattern(sim, palette, cell, tx, ty, tiles))
                if tile is None:
                    tile = self._fid_fit(sim, f"tiles/{palette}_{cell}.png", (TILE * vs, TILE * vs))
                view.blit(tile, (round((tx * TILE - cx) * vs), round((ty * TILE - cy) * vs)))
        # Aperture follows the inside edge of the accepted 128x192 door art.
        # The frame, steps, lighting and all entrance imagery remain intact.
        dw, dh = door.get_size()
        aperture = Surface((dw, dh), pygame.SRCALPHA)
        points = [(40, 173), (40, 72), (43, 59), (49, 49), (58, 43),
                  (67, 41), (78, 45), (87, 55), (92, 70), (92, 173)]
        pygame.draw.polygon(aperture, (255, 255, 255, 255),
                            [(round(x * dw / 128), round(y * dh / 192)) for x, y in points])
        scene = Surface((dw, dh), pygame.SRCALPHA)
        rect = pygame.Rect(round(40 * dw / 128), round(41 * dh / 192),
                           round(53 * dw / 128), round(133 * dh / 192))
        scene.blit(self._fit(view, rect.size), rect)
        scene.blit(aperture, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        cached = door.copy()
        cached.blit(scene, (0, 0))
        if len(self._portal_view_cache) >= 6:
            self._portal_view_cache.clear()
        self._portal_view_cache[key] = cached
        return cached

    def _cow_reveal(self, surf: Surface, sim: GameSim) -> None:
        from .sim import COW_REVEAL_TICKS
        elapsed = COW_REVEAL_TICKS - sim.cow_reveal_ticks
        reduced = bool(sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion)
        # A gentle 1.5 Hz color flash, never a full-screen strobe. Reduced
        # Motion holds the same cream title for the entire three-second cue.
        phase = 0 if reduced else elapsed // 20 % 2
        key = (self._vs, phase)
        title = self._cow_title_cache.get(key)
        if title is None:
            text = "SECRET COW LEVEL!!!"
            size = 20
            font = self._omarchy_font(size)
            while font.size(text)[0] > 280 * self._vs and size > 8:
                size -= 1
                font = self._omarchy_font(size)
            glyph = font.render(text, False, (255, 246, 206) if phase == 0 else LIME_MARK)
            outline = font.render(text, False, (29, 18, 48))
            pillow = font.render(text, False, (148, 80, 178))
            pad = 4 * self._vs
            title = Surface((glyph.get_width() + pad * 2, glyph.get_height() + pad * 2), pygame.SRCALPHA)
            for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 3), (-1, -1), (1, -1), (-1, 2), (1, 2)):
                title.blit(outline, (pad + dx * self._vs, pad + dy * self._vs))
            title.blit(pillow, (pad, pad + 2 * self._vs))
            title.blit(glyph, (pad, pad))
            self._cow_title_cache[key] = title
        y = 42 * self._vs
        if not reduced and elapsed < 20:
            y -= round((1 - elapsed / 20) ** 2 * 14 * self._vs)
        surf.blit(title, ((self._iw - title.get_width()) // 2, y))

    def _singularity_defeat_energy(self, surf: Surface, sim: GameSim,
                                   center_x: int, feet_y: int) -> None:
        """A contained landing ripple and deterministic, dissipating core sparks."""
        defeat_scene = sim.scene == "boss-defeat" or (
            sim.scene == "pause" and sim.paused_from == "boss-defeat")
        age = sim.boss_defeat_ticks - BOSS_SETTLE_TICKS
        if (not defeat_scene or sim.boss_defeat.get("bossId") != "singularity"
                or not 0 <= age < 48 or sim.settings.get("reducedMotion")
                or sim.accessibility.reduced_motion):
            return
        vs = self._vs
        size = (128 * vs, 84 * vs)
        destination = pygame.Rect(center_x - 64 * vs, feet_y - 78 * vs, *size)
        if not destination.colliderect(surf.get_rect()):
            return
        # Reuse one small RGB plate. Additive black is transparent, so fading
        # never darkens the scenery or allocates a full-screen alpha layer.
        if self._defeat_energy is None or self._defeat_energy.get_size() != size:
            self._defeat_energy = Surface(size)
        energy = self._defeat_energy
        energy.fill((0, 0, 0))
        floor = 78 * vs
        for delay in (0, 8):
            elapsed = age - delay
            if not 0 <= elapsed < 30:
                continue
            phase = elapsed / 30
            radius = round((6 + 54 * phase) * vs)
            height = max(2 * vs, round((3 + 7 * phase) * vs))
            color = tuple(round(c * (1 - phase) ** 2) for c in (192, 128, 245))
            pygame.draw.ellipse(energy, color,
                                (64 * vs - radius, floor - height // 2,
                                 radius * 2, height), vs)
        fade = (1 - age / 48) ** 2
        for index in range(12):
            angle = (index + .5) * math.pi / 12
            speed = 1.2 + (index % 3) * .35
            vx, vy = math.cos(angle) * speed, -math.sin(angle) * speed
            # The eye in the accepted fallen pose is slightly left of center.
            x = round((56 + vx * age) * vs)
            y = round((69 + vy * age + .018 * age * age) * vs)
            if y >= floor:
                continue
            color = tuple(round(c * fade) for c in (
                (176, 112, 255) if index % 3 else (158, 206, 106)))
            previous = max(0, age - 3)
            tail = (round((56 + vx * previous) * vs),
                    round((69 + vy * previous + .018 * previous * previous) * vs))
            pygame.draw.line(energy, color, tail, (x, y), vs)
            pygame.draw.rect(energy, color, (x, y, 2 * vs, 2 * vs))
        surf.blit(energy, destination, special_flags=pygame.BLEND_RGB_ADD)

    def _boss_gate_frame(self, surf: Surface, sim: GameSim, palette: str, frame: pygame.Rect,
                         rail_w: int, tile_px: int) -> None:
        """Continue the modeled door metal onto its fixed frame."""
        vs = self._vs
        key = (self._fid_cur, "gate-frame", palette, rail_w, tile_px)
        trim = self._tile_blit_cache.get(key)
        beam_h = 4 * vs
        header = pygame.Rect(frame.x, frame.y - 3 * vs, frame.width, beam_h)
        for x in (frame.left, frame.right - rail_w):
            pygame.draw.rect(surf, (40, 30, 24), (x, frame.top, rail_w, frame.height))
        pygame.draw.rect(surf, BRONZE, header)
        if trim is None:
            try:
                swatch = self._fid_fit(sim, f"tiles/{palette}_G.png", (tile_px, tile_px))
            except (FileNotFoundError, pygame.error):
                return
            rail = swatch.subsurface((0, 0, rail_w, tile_px))
            beam = self._fit(pygame.transform.rotate(rail, 90), (frame.width, beam_h))
            trim = Surface((frame.width, tile_px + beam_h), pygame.SRCALPHA)
            trim.blit(beam, (0, 0))
            trim.blit(rail, (0, beam_h))
            trim.blit(pygame.transform.flip(rail, True, False), (frame.width - rail_w, beam_h))
            self._tile_blit_cache[key] = trim
        # The base color maintains an intact frame even if rail art has small
        # transparent slots. Draw only segments that touch the screen.
        surf.blit(trim, header.topleft, (0, 0, frame.width, beam_h))
        first = max(0, -frame.top // tile_px)
        last = min(frame.height // tile_px, (surf.get_height() - frame.top + tile_px - 1) // tile_px)
        segment = pygame.Rect(0, beam_h, frame.width, tile_px)
        for index in range(first, last):
            surf.blit(trim, (frame.x, frame.y + index * tile_px), segment)

    def _ring_portal(self, surf: Surface, sim: GameSim, x: float, feet_y: float, *, scale: float = 1.0) -> None:
        size = (round(32 * scale * self._vs), round(12 * scale * self._vs))
        pad = self._fid_fit(sim, "items/ring-pad.png", size)
        ring = self._fid_fit(sim, "items/ring-portal.png", size)
        left = round(x * self._vs - size[0] / 2)
        surf.blit(pad, (left, round(feet_y * self._vs - size[1])))
        reduced = bool(sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion)
        for index in range(3):
            phase = index / 3 if reduced else ((sim.tick / 95 + index / 3) % 1)
            height = (4 + phase * 34) * scale
            part = ring.copy()
            part.set_alpha(round(230 * (1 - phase * .6)))
            surf.blit(part, (left, round((feet_y - height) * self._vs - size[1] / 2)))

    @staticmethod
    def _boss_pose_rel(sim: GameSim, boss_id: str, *, defeated: bool = False, active: bool = False, idle_motion: bool = True) -> str:
        reduced = bool(sim.settings.get("reducedMotion") or sim.accessibility.reduced_motion)
        suffix = "-defeated" if defeated else "-active" if active or (idle_motion and not reduced and sim.tick // 24 % 4 == 1) else ""
        return f"bosses/{boss_id}{suffix}.png"

    def _network(self, surf: Surface, sim: GameSim) -> None:
        """Multimedia interstitial for deterministic hardware traversal."""

        if sim.network_protocol == "skyway":
            self._world(surf, sim)
            self._hud(surf, sim)
            return

        progress = max(0.0, min(1.0, 1.0 - sim.network_ticks / max(1, NETWORK_TICKS)))
        protocol_name = sim.network_protocol if sim.network_protocol in {"ethernet", "wifi"} else "ethernet"
        try:
            backdrop = self._fid(sim, f"ui/network-{protocol_name}.png")
            zoom = 1.0 + progress * 0.065
            scaled = self._fit(
                backdrop,
                (max(self._iw, round(self._iw * zoom)), max(self._ih, round(self._ih * zoom))),
            )
            wobble = round(__import__("math").sin(progress * 18.0) * self._vs) if protocol_name == "wifi" else 0
            surf.blit(scaled, ((self._iw - scaled.get_width()) // 2 + wobble, (self._ih - scaled.get_height()) // 2))
            shade = Surface((self._iw, self._ih), pygame.SRCALPHA)
            shade.fill((0, 4, 10, 44))
            surf.blit(shade, (0, 0))
        except Exception:
            surf.fill((2, 5, 12))
        # The Ultra-derived foreground plate carries the dimensional socket or
        # radio hardware. Only packets remain live, preserving visual motion
        # without laying primitive geometry over the prerendered treatment.
        try:
            overlay = self._fid(sim, f"ui/network-{protocol_name}-overlay.png")
            pulse = 1.0 + __import__("math").sin(progress * 12.0) * 0.012
            overlay = self._fit(
                overlay,
                (max(1, round(self._iw * pulse)), max(1, round(self._ih * pulse))),
            )
            surf.blit(overlay, ((self._iw - overlay.get_width()) // 2, (self._ih - overlay.get_height()) // 2))
        except Exception:
            pass
        for index in range(12):
            phase = (progress * 1.8 + index / 12) % 1.0
            x = round(18 + phase * 284)
            wave = __import__("math").sin((phase + index * 0.17) * 6.283)
            y = round(88 + wave * (28 if sim.network_protocol == "wifi" else 13))
            color = PALETTE["yellow"] if index % 3 == 0 else SHIFT_CYAN
            pygame.draw.rect(surf, color, self._lr(x, y, 3, 3))
        self._panel(surf, (18, 10, 284, 24), fill=(5, 8, 17))
        protocol = sim.network_protocol.upper() or "NETWORK"
        phase_label = "NEGOTIATING" if progress < 0.34 else ("ROUTING" if progress < 0.68 else "TRAVERSING")
        self.fit_text(surf, f"{protocol} · {phase_label}", (26, 15, 268, 14), PALETTE["bright_green"], align="center", max_size=10, min_size=6, bold=True)
        self._panel(surf, (28, 136, 264, 32), fill=(5, 8, 17))
        self.fit_text(surf, sim.network_operation, (38, 140, 244, 12), PALETTE["fg"], align="center", max_size=8, min_size=5)
        pygame.draw.rect(surf, (24, 30, 44), self._lr(40, 156, 240, 5))
        pygame.draw.rect(surf, SHIFT_CYAN, self._lr(40, 156, max(2, round(240 * progress)), 5))

    def _flight(self, surf: Surface, sim: GameSim) -> None:
        sprite = self._character_sprite(sim, "flight")
        from .sim import FLIGHT_TICKS

        remaining = max(1, sim.flight_ticks)
        progress = (FLIGHT_TICKS - remaining) / max(1, FLIGHT_TICKS - 1)
        if getattr(sim, "flight_direction", "out") == "in":
            progress = 1.0 - progress
        base_h = CHAR_WORLD_HEIGHT * self._vs
        ots, ots_x, ots_y = self._ots_layout(sim)
        ots_bounds = ots.get_bounding_rect(min_alpha=8)
        end_x = ots_x + ots_bounds.centerx
        end_y = ots_y + ots_bounds.bottom
        nh = max(8, round(base_h + (ots.get_height() - base_h) * progress))
        nw = max(8, int(sprite.get_width() / max(1, sprite.get_height()) * nh))
        sprite = self._fit(sprite, (nw, nh))
        sprite_bounds = sprite.get_bounding_rect(min_alpha=8)
        if sim.body is not None:
            feet_x, feet_y = sim.body.feet
            start_x = int((feet_x - sim.cam_x) * self._vs)
            start_y = int((feet_y - sim.cam_y) * self._vs)
        else:
            start_x, start_y = self._iw // 2, self._ih // 2
        cx = round(start_x + (end_x - start_x) * progress)
        cy = round(start_y + (end_y - start_y) * progress)
        # Flight and seated OTS art have different silhouettes. Matching their
        # feet alone still makes the shoulders jump. Resolve into the actual
        # seated image before the flight ends (and reverse this on return).
        settle = max(0.0, min(1.0, (progress - 0.72) / 0.28))
        if settle < 1:
            moving = sprite.copy()
            moving.set_alpha(round(255 * (1 - settle)))
            surf.blit(moving, (cx - sprite_bounds.centerx, cy - sprite_bounds.bottom))
        if settle > 0:
            seated = ots.copy()
            seated.set_alpha(round(255 * settle))
            surf.blit(seated, (ots_x, ots_y))
        label = "flying back into play" if getattr(sim, "flight_direction", "out") == "in" else "flying into edit view"
        if sim.flight_direction == "out" and sim.flight_ticks == 0 and sim.edit_preparation_job is not None:
            label = "Opening the construction view" + "." * (1 + sim.tick // 20 % 3)
        self.blit_text(surf, label, (8, 164), PALETTE["bright_green"])

    def _ots(self, surf: Surface, sim: GameSim) -> None:
        fid = self._fid_cur
        vs = self._vs
        tw = TILE * vs
        cam_x = int(sim.cam_x)
        cam_y = int(sim.cam_y)
        ots, ots_x, ots_y = self._ots_layout(sim)
        shade = self._solid_overlay((self._iw, self._ih), (0, 0, 0, 50 if fid == "sixteen-bit" else 76))
        surf.blit(shade, (0, 0))

        # 1. Live Reachability Forecast Overlay: highlight newly opened route cells.
        if sim.edit_new_reachable:
            reach_tint = self._solid_overlay((tw - 2 * vs, tw - 2 * vs), (110, 232, 178, 52))
            for rx_tile, ry_tile in sim.edit_new_reachable:
                sx = int(rx_tile * tw - cam_x * vs)
                sy = int(ry_tile * tw - cam_y * vs)
                if -tw < sx < self._iw and -tw < sy < self._ih:
                    surf.blit(reach_tint, (sx + vs, sy + vs))
                    pygame.draw.circle(surf, LIME_MARK, (sx + tw // 2, sy + tw // 2), max(1, vs))

        # 2. Live Tactical Threat Overlay: mark hostile mobs and active hazards in view.
        for entity in sim.entities:
            if not entity.alive:
                continue
            if entity.kind == "enemy" and not entity.extra.get("converted"):
                ex = int(entity.x * tw - cam_x * vs)
                ey = int(entity.y * tw - cam_y * vs)
                if -tw < ex < self._iw and -tw < ey < self._ih:
                    pygame.draw.rect(surf, (255, 130, 96), (ex, ey - 8 * vs, tw, 24 * vs), max(1, vs))
                    facing = -1 if int(entity.extra.get("dir") or -1) < 0 else 1
                    line_end = ex + tw // 2 + facing * 3 * tw
                    pygame.draw.line(surf, (247, 118, 142), (ex + tw // 2, ey + 4 * vs), (line_end, ey + 4 * vs), max(1, vs))
            elif entity.kind in {"pulse-trap", "spark-emitter"}:
                hx = int(entity.x * tw - cam_x * vs)
                hy = int(entity.y * tw - cam_y * vs)
                if -tw < hx < self._iw and -tw < hy < self._ih:
                    box_y = hy - tw if entity.kind == "pulse-trap" else hy + tw
                    pygame.draw.rect(surf, PALETTE["yellow"], (hx + vs, box_y, tw - 2 * vs, tw), max(1, vs))

        cursor_rect = self._lr(round(sim.edit_cursor[0] * TILE - sim.cam_x), round(sim.edit_cursor[1] * TILE - sim.cam_y), TILE, TILE)
        if cursor_rect.colliderect(ots.get_rect(topleft=(ots_x, ots_y))):
            ots = ots.copy()
            ots.set_alpha(65)
        surf.blit(ots, (ots_x, ots_y))

        controls_y = 26 if cursor_rect.bottom > 118 * vs else 118
        panel = self._solid_overlay((234 * vs, 62 * vs), (8, 13, 20, 228))
        surf.blit(panel, self._lp(84, controls_y - 2))
        pygame.draw.rect(surf, (62, 92, 108), self._lr(84, controls_y - 2, 234, 62), max(1, vs))

        # 3. Five-tile visual tactical palette strip.
        pal = sim.active_palette
        active_idx = getattr(sim, "edit_tile_index", 0) % len(EDIT_PALETTE)
        tile = EDIT_PALETTE[active_idx]
        tile_labels = {"=": "DECK", "L": "LADDER", "^": "BUMPER", "#": "COVER", "D": "CRACK"}
        for idx, glyph in enumerate(EDIT_PALETTE):
            bx = 88 + idx * 45
            by = controls_y
            selected = idx == active_idx
            pygame.draw.rect(surf, (22, 36, 46) if selected else (12, 18, 28), self._lr(bx, by, 42, 14))
            pygame.draw.rect(surf, PALETTE["bright_green"] if selected else (54, 68, 84), self._lr(bx, by, 42, 14), max(1, vs))
            try:
                icon = self._fid_fit(sim, f"tiles/{pal}_{glyph}.png", (10 * vs, 10 * vs))
                surf.blit(icon, self._lp(bx + 2, by + 2))
            except Exception:
                self.fit_text(surf, glyph, (bx + 2, by + 2, 10, 10), PALETTE["yellow"], align="center", max_size=7, min_size=5, bold=True)
            self.fit_text(
                surf,
                tile_labels[glyph],
                (bx + 13, by + 3, 28, 9),
                PALETTE["bright_green"] if selected else PALETTE["fg"],
                max_size=6,
                min_size=4,
                bold=selected,
            )

        self.fit_text(
            surf,
            f"{sim.prompt_binding('turn', compact=True)} tile · "
            f"{sim.prompt_binding('action', compact=True)} paint · "
            f"{sim.prompt_binding('item', compact=True)} erase · "
            f"{sim.prompt_binding('jump', compact=True)} seal · "
            f"{sim.prompt_binding('interact', compact=True)} undo",
            (88, controls_y + 16, 226, 10),
            PALETTE["cyan"],
            max_size=7,
            min_size=5,
        )
        summary = sim.edit_tactical_summary()
        tags = []
        if summary["clean_patch"]:
            tags.append("CLEAN PATCH +250")
        elif sim.edit_reward is not None and sim.edit_placed_used <= 5:
            tags.append("PAR <=5")
        if summary["kinetic_route"]:
            tags.append("KINETIC +200")
        if summary["insulated_hazards"]:
            tags.append(f"INSULATED x{summary['insulated_hazards']}")
        if summary["cover_blocks"]:
            tags.append(f"COVER x{summary['cover_blocks']}")
        tag_str = (" · " + " · ".join(tags)) if tags else ""
        self.fit_text(
            surf,
            f"{sim.edit_placed_used}/16 tiles · {sim.edit_budget_used}/24 ops{tag_str}",
            (88, controls_y + 28, 226, 10),
            PALETTE["yellow"] if tags else PALETTE["cyan"],
            max_size=6,
            min_size=4,
            bold=bool(tags),
        )
        if sim.edit_reward is not None:
            gx, gy = sim.edit_reward
            px, py = gx * TILE - sim.cam_x + 8, gy * TILE - sim.cam_y + 8
            color = PALETTE["bright_green"] if sim.edit_goal_ready else PALETTE["yellow"]
            marker_x, marker_y = max(8, min(312, px)), max(40, min(114, py))
            pygame.draw.circle(surf, color, self._lp(marker_x, marker_y), 7 * vs, vs)
            if py < 40 or py > 114:
                dy = -1 if py < 40 else 1
                pygame.draw.lines(surf, color, False,
                                  [self._lp(marker_x - 3, marker_y), self._lp(marker_x, marker_y + 4 * dy),
                                   self._lp(marker_x + 3, marker_y)], vs)
            status = "Route connected · seal and climb!" if sim.edit_goal_ready else "Build a route to the gold cache · +300"
            if sim.edit_forecast_job is not None:
                status = "Checking the route · keep building"
            if sim.edit_seal_job is not None:
                status = f"Checking safe passage · {sim.prompt_binding('interact', compact=True)} cancel"
            self.fit_text(surf, status, (88, controls_y + 40, 226, 10), color, max_size=7, min_size=5, bold=sim.edit_goal_ready)
        elif sim.edit_seal_job is not None:
            self.fit_text(surf, f"Checking safe passage · {sim.prompt_binding('interact', compact=True)} cancel",
                          (88, controls_y + 40, 226, 10), PALETTE["cyan"], max_size=7, min_size=5)
        else:
            self.fit_text(
                surf,
                f"{sim.prompt_binding('customize', compact=True)} reset · place # cover or insulate relays for bonuses",
                (88, controls_y + 40, 226, 10),
                PALETTE["fg"],
                max_size=6,
                min_size=4,
            )

        # 4. Cursor cell with translucent ghost tile preview.
        cx, cy = sim.edit_cursor
        if sim.body:
            rx = int(cx * tw - cam_x * vs)
            ry = int(cy * tw - cam_y * vs)
            blocked = (cx, cy) in sim.edit_reserved_cells()
            if not blocked:
                try:
                    ghost_tile = self._fid_fit(sim, f"tiles/{pal}_{tile}.png", (tw, tw)).copy()
                    ghost_tile.set_alpha(150)
                    surf.blit(ghost_tile, (rx, ry))
                except Exception:
                    pass
            cursor_color = PALETTE["red"] if blocked else PALETTE["bright_green"]
            pygame.draw.rect(surf, cursor_color, (rx, ry, tw, tw), vs)
            if fid != "sixteen-bit":
                overlay = self._solid_overlay((tw, tw), (247, 118, 142, 82) if blocked else (158, 206, 106, 48))
                surf.blit(overlay, (rx, ry))
            if blocked:
                pygame.draw.line(surf, cursor_color, (rx + 3 * vs, ry + 3 * vs), (rx + tw - 3 * vs, ry + tw - 3 * vs), max(1, vs))
                pygame.draw.line(surf, cursor_color, (rx + tw - 3 * vs, ry + 3 * vs), (rx + 3 * vs, ry + tw - 3 * vs), max(1, vs))

    def _ots_sprite(self, sim: GameSim) -> Surface:
        return self._character_sprite(sim, "ots")

    def _cinematic_credits(self, surf: Surface, sim: GameSim) -> None:
        if self._credits_renderer is None:
            from .credits_render import CreditsRenderer
            self._credits_renderer = CreditsRenderer(self)
        self._credits_renderer.draw(surf, sim)

    def _ots_layout(self, sim: GameSim, ots: Surface | None = None) -> tuple[Surface, int, int]:
        ots = ots or self._ots_sprite(sim)
        max_h = 96 * self._vs
        if ots.get_height() > max_h:
            scale = max_h / ots.get_height()
            ots = self._fit(ots, (max(1, int(ots.get_width() * scale)), max_h))
        return ots, 4 * self._vs, self._ih - ots.get_height()

    def _turn(self, surf: Surface, sim: GameSim) -> None:
        self._battle_ui(surf, sim, tactical=True)

    def _oligarchy(self, surf: Surface, sim: GameSim) -> None:
        surf.fill(PALETTE["dark"])
        try:
            logo = self._load("ui/oligarchy-logo-hud.png")
            bounds = logo.get_bounding_rect(min_alpha=8)
            if bounds.width and bounds.height:
                logo = logo.subsurface(bounds).copy()
            max_w, max_h = 280 * self._vs, 40 * self._vs
            scale = min(max_w / logo.get_width(), max_h / logo.get_height())
            logo = self._fit(logo, (max(1, round(logo.get_width() * scale)), max(1, round(logo.get_height() * scale))))
            surf.blit(logo, ((self._iw - logo.get_width()) // 2, 54 * self._vs))
        except Exception:
            self.blit_text(surf, "OLIGARCHY", (90, 70), PALETTE["bright_green"])
        self.blit_text(surf, "FORMED", (130, 102), PALETTE["cyan"])
        self.blit_text(surf, "Elite capital. Public code.", (70, 114), PALETTE["fg"])
        self.fit_text(surf, "The extra letters arrived as packages.", (28, 138, 264, 14), PALETTE["yellow"], max_size=9, min_size=6, align="center")

    def _chapter_complete(self, surf: Surface, sim: GameSim) -> None:
        spec = CAMPAIGN_ROSTER[sim.chapter_index]
        shade = Surface((self._iw, self._ih), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 150))
        surf.blit(shade, (0, 0))
        self._panel(surf, (27, 17, 266, 146), fill=(7, 9, 16))
        self.fit_text(
            surf,
            f"CHAPTER {sim.chapter_index + 1} COMPLETE",
            (46, 29, 228, 18),
            PALETTE["bright_green"],
            align="center",
            max_size=13,
            min_size=8,
            bold=True,
        )
        self.fit_text(
            surf,
            spec.name.upper(),
            (46, 50, 228, 12),
            PALETTE["cyan"],
            align="center",
            max_size=9,
            min_size=6,
        )
        self.wrapped_text(
            surf,
            spec.boss.converted_line,
            (46, 63, 228, 24),
            PALETTE["fg"],
            max_lines=3,
            logical_size=7,
        )
        self.fit_text(
            surf,
            f"SCORE {sim.chapter_tally_score():07d}   PENGUINS {sim.chapter_tally_penguins():02d}",
            (46, 87, 228, 11),
            PALETTE["yellow"],
            align="center",
            max_size=9,
            min_size=6,
        )
        if not sim.chapter_complete_ready():
            return
        grade, rank_title = sim.chapter_rank()
        rank_color = (
            PALETTE["yellow"]
            if grade.startswith("S")
            else (LIME_MARK if grade == "A" else (SHIFT_CYAN if grade == "B" else PALETTE["fg"]))
        )
        highlights = [f"RANK {grade} · {rank_title}"]
        if sim.best_combo >= 2:
            highlights.append(f"PEAK x{sim.best_combo}")
        if sim.rebuttals:
            highlights.append(f"PARRIES {sim.rebuttals}")
        if sim.close_calls:
            highlights.append(f"DODGES {sim.close_calls}")
        self.fit_text(
            surf,
            "   ".join(highlights),
            (38, 100, 244, 10),
            rank_color,
            align="center",
            max_size=7,
            min_size=5,
            bold=True,
        )
        self.fit_text(surf, f"{sim.rank_points} PTS", (38, 111, 48, 10), SHIFT_CYAN, max_size=7, min_size=5)
        for i, mark in enumerate(MEDALS):
            x = 88 + 43*i
            earned = mark in sim.mastery_medals
            surf.blit(medal_art(mark, self._vs, earned), self._lp(x, 111))
            self.fit_text(surf, mark, (x+11, 111, 31, 10), LIME_MARK if earned else (145, 151, 177),
                          max_size=6, min_size=5, bold=earned)
        jump = self._binding_pair(sim, "jump")
        action = self._binding_pair(sim, "action")
        turn = self._binding_pair(sim, "turn")
        self.fit_text(
            surf,
            sim.save_notice if sim.save_notice_ticks else f"{jump} credits   {action} save",
            (46, 122, 228, 10),
            PALETTE["fg"],
            align="center",
            max_size=8,
            min_size=6,
        )
        self.fit_text(
            surf,
            sim.chapter_continue_hint or f"{turn} RETURN TO ROUTE MAP",
            (42, 134, 236, 10),
            PALETTE["accent"],
            align="center",
            max_size=8,
            min_size=6,
        )

    def _reroll_confirm(self, surf: Surface, sim: GameSim) -> None:
        shade = Surface((self._iw, self._ih), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 165))
        surf.blit(shade, (0, 0))
        self._panel(surf, (34, 22, 252, 136), fill=(7, 9, 16))
        self.fit_text(surf, "REROLL WORLD?", (48, 36, 224, 17), PALETTE["yellow"], align="center", max_size=12, min_size=8, bold=True)
        self.wrapped_text(
            surf,
            "Archive this world. Keep character, settings and converted capabilities. Reset chapter progress, score, items and penguins.",
            (51, 58, 218, 31),
            PALETTE["fg"],
            max_lines=3,
            logical_size=7,
        )
        self.fit_text(surf, sim.reroll_seed_preview(), (49, 92, 222, 11), PALETTE["cyan"], align="center", max_size=8, min_size=5)
        for yes, x, label in ((False, 83, "NO"), (True, 179, "YES")):
            active = bool(sim.reroll_confirm_yes) == yes
            fill = LIME_MARK if active else (31, 36, 49)
            color = PALETTE["dark"] if active else PALETTE["fg"]
            pygame.draw.rect(surf, fill, self._lr(x, 106, 58, 19))
            pygame.draw.rect(surf, BRONZE, self._lr(x, 106, 58, 19), max(1, self._vs))
            self.fit_text(surf, label, (x, 110, 58, 10), color, align="center", max_size=8, min_size=6, bold=True)
        jump = self._binding_pair(sim, "jump")
        interact = self._binding_pair(sim, "interact")
        self.fit_text(
            surf,
            f"Arrows/D-pad choose · {jump} confirm · {interact} cancel",
            (45, 132, 230, 10),
            PALETTE["accent"],
            align="center",
            max_size=7,
            min_size=5,
        )

    def _recovery(self, surf: Surface, sim: GameSim) -> None:
        shade = Surface((self._iw, self._ih), pygame.SRCALPHA)
        shade.fill((20, 4, 12, 175))
        surf.blit(shade, (0, 0))
        self._panel(surf, (38, 32, 244, 116), fill=(12, 8, 14))
        self.fit_text(surf, "BS METER MAXED", (52, 49, 216, 18), PALETTE["accent"], align="center", max_size=13, min_size=8, bold=True)
        self.fit_text(surf, "The argument overloaded. Nobody was deleted.", (52, 76, 216, 12), PALETTE["fg"], align="center", max_size=8, min_size=6)
        if sim.boss_checkpoint:
            destination = "Boss gate   /   Fresh encounter"
        elif sim._field_landing():
            destination = f"Field checkpoint   /   Tile {sim.rest_stops[sim.map_index][0]}"
        else:
            destination = "Map entrance"
        self.fit_text(surf, f"{destination}   /   -{min(100, sim.score)} pts", (52, 94, 216, 12),
                      PALETTE["yellow"], align="center", max_size=8, min_size=6)
        jump = self._binding_pair(sim, "jump")
        interact = self._binding_pair(sim, "interact")
        self.fit_text(
            surf,
            f"{jump} or {interact}  RETRY",
            (52, 121, 216, 12),
            PALETTE["bright_green"],
            align="center",
            max_size=10,
            min_size=7,
            bold=True,
        )



def save_surface(surf: Surface, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surf, str(path))
