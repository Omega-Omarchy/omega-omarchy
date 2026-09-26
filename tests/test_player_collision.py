from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageDraw
import pytest

from omega_omarchy.character import DAVID
from omega_omarchy.character_build import build_pack, export_kit
from omega_omarchy.character_pack import POSES, pack_character, pose_size, validate_pack
from omega_omarchy.enemy_behavior import origins, tick_shot
from omega_omarchy.physics import Body
from omega_omarchy.player_collision import pose_bounds
from omega_omarchy.runtime_assets import asset_dir
from omega_omarchy.sim import Entity, GameSim


def encounter():
    sim = GameSim.new("visible-collision")
    sim.scene = "action"
    sim.tiles = ["."*24 for _ in range(10)] + ["#"*24]*3
    sim.body = Body(200,142,0,0,True,7,0,1)
    sim.score = 1000
    return sim


@pytest.mark.parametrize("kind", ["beam", "wave", "ball", "stamp", "legacy"])
@pytest.mark.parametrize("height,expected", [(128,960), (137,960), (110,1000)])
def test_incoming_attacks_hit_head_and_neck_but_miss_above_the_hair(kind,height,expected):
    sim = encounter()
    shot = dict(kind=kind, style="test", x=183., y=float(height), vx=25., vy=0.,
                radius=2, max_radius=2, life=30, distance_left=300, gravity=0, age=0)
    if kind == "beam":
        actor = Entity("enemy",8,7,extra={"variant":"goliath-fragment", "dir":1, "attack_state":"active"})
        sim.entities = [actor]
        actor.y += (height - origins(actor,sim.tick)[0][1]) / 16
        shot.update(vx=1, owner=0, emitter=0, volley="head-test", hit=False)
    sim.enemy_projectiles = [shot]
    sim._tick_enemy_projectiles()
    assert sim.score == expected
    if kind == "beam":
        sim._tick_enemy_projectiles()
        assert sim.score == expected, "one hit per beam volley"


def test_slide_bounds_follow_the_low_visible_pose_and_allow_overhead_dodges():
    sim = encounter()
    standing = sim.player_hitbox()
    sim.body = replace(sim.body, y=148, height=12, sliding=True, crouching=True)
    sliding = sim.player_hitbox()
    assert sliding.y > standing.y + 10 and sliding.height < standing.height
    shot = dict(kind="ball",style="cannonball",x=180.,y=128.,vx=30.,vy=0.,radius=2,
                life=10,distance_left=100,age=0)
    tick_shot(sim,shot)
    assert sim.score == 1000


def test_sprite_contact_covers_the_head_but_keeps_terrain_and_pickup_rules_separate():
    sim = encounter()
    actor = Entity("enemy",12.5,7,extra={"variant":"garden-glitch"})
    assert sim._entity_overlaps_player(actor,full_sprite=False,combat=True)
    assert not sim._entity_overlaps_player(actor,full_sprite=False)
    assert sim.body.width == 10 and sim.body.height == 18


def test_pose_bounds_ignore_transparent_padding_and_mirror_with_facing():
    image = Image.new("RGBA",(120,108))
    ImageDraw.Draw(image).rectangle((70,45,99,107),fill=(255,255,255,255))
    image.putpixel((0,0),(255,255,255,1))
    data = BytesIO(); image.save(data,format="PNG")
    assert pose_bounds(data.getvalue()) == pytest.approx((10/3,-21,40/3,0))


@pytest.fixture(scope="module")
def custom_packs(tmp_path_factory):
    base = tmp_path_factory.mktemp("silhouettes")
    result = []
    for name, top in (("tall-player",3),("short-player",57)):
        source = export_kit(base / name,asset_dir())
        record = json.loads((source / "character.json").read_text())
        record.update(id=name,name=name,author="Test",license="Test")
        (source / "character.json").write_text(json.dumps(record))
        for pose in POSES:
            w,h = pose_size(pose,"ultra")
            image = Image.new("RGBA",(w,h))
            ImageDraw.Draw(image).rectangle((w//2-12, min(top,h//2), w//2+21,h-1),fill="white")
            image.save(source / f"frames/{pose}.png")
        root = build_pack(source,base / f"{name}-pack")
        result.append((root,pack_character(validate_pack(root))))
    return result


def test_custom_character_height_and_facing_are_derived_from_the_imported_art(custom_packs):
    heights = []
    for root,character in custom_packs:
        sim = encounter()
        sim.installer.choices.character = character
        sim.installer.character_roots[(character.asset_pack,character.asset_digest)] = root
        before = sim.body
        right = sim.player_hitbox()
        heights.append(right.height)
        sim.body = replace(sim.body,facing=-1)
        left = sim.player_hitbox()
        assert left.x == pytest.approx(2*sim.body.feet[0] - right.x - right.width)
        assert left.height == right.height and left.y == right.y
        for fid in ("sixteen-bit","high","ultra"):
            sim.fidelity = fid
            assert sim.player_hitbox() == left
        assert (sim.body.width,sim.body.height,sim.body.feet) == (before.width,before.height,before.feet)
    assert heights[0] - heights[1] >= 16


def test_missing_pack_uses_the_same_david_bounds_as_the_visible_fallback():
    sim = encounter()
    david = sim.player_hitbox()
    sim.installer.choices.character = replace(DAVID,kind="custom",asset_pack="missing-test-art",asset_digest="sha256:"+"0"*64)
    assert sim.player_hitbox() == david


def test_combat_does_not_read_or_decode_art_after_profile_is_loaded(monkeypatch):
    sim = encounter()
    sim.player_hitbox()
    def unexpected(*args,**kwargs):
        raise AssertionError("combat must use cached geometry")
    monkeypatch.setattr(Path,"read_bytes",unexpected)
    for velocity in (-1,0,1):
        sim.body = replace(sim.body,vx=velocity,facing=-1 if velocity<0 else 1)
        for tick in range(24):
            sim.tick = tick
            assert sim.player_hitbox().height > 18
