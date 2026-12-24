"""Fresh install choices, generated seed review, and reproducible QA defaults."""

import pytest

from omega_omarchy import DEFAULT_PLAY_SEED, FIXTURE_SEED, cli
from omega_omarchy.campaign import CAMPAIGN_ROSTER
from omega_omarchy.feedback import capture_context
from omega_omarchy.installer import InstallerSession, PARODY_STEPS, SEED_PRESETS
from omega_omarchy.physics import InputState
from omega_omarchy.reachability import validate_level
from omega_omarchy.sim import GameSim


def test_generate_reviews_seed_before_proceeding_and_keeps_it_when_browsing(monkeypatch):
    values = iter(("012345abcdef", "fedcba543210"))
    monkeypatch.setattr("omega_omarchy.installer.secrets.token_hex", lambda n: next(values))
    sim = GameSim.new(DEFAULT_PLAY_SEED)
    session = sim.installer
    session.step_index = PARODY_STEPS.index("seed")
    assert session.gum_page()["options"] == [*SEED_PRESETS, "Generate new seed"]

    # Wrap up from the first preset to Generate. Merely selecting it does
    # not replace the chosen world, nor does drawing the page repeatedly.
    sim.step(InputState(up_pressed=True))
    for _ in range(3):
        assert session.gum_page()["options"][session.seed_index] == "Generate new seed"
        assert session.choices.seed == DEFAULT_PLAY_SEED
    sim.step(InputState(interact=True))
    generated = session.choices.seed
    assert generated == "omega-012345abcdef"
    assert session.step == "seed"
    assert session.gum_page()["options"][session.seed_index] == f"Use seed: {generated}"
    for _ in range(5):
        sim.step(InputState(jump=True))  # Holding confirm is not a new press.
    assert session.step == "seed"

    # Browsing a preset and returning must not discard the generated seed.
    sim.step(InputState(up_pressed=True))
    assert session.choices.seed == SEED_PRESETS[1]
    sim.step(InputState(down_pressed=True))
    assert session.choices.seed == generated
    sim.step(InputState(down_pressed=True))
    sim.step(InputState(interact=True))
    assert session.step == "seed"
    assert session.choices.seed == "omega-fedcba543210"
    assert len(session.gum_page()["options"]) == 4
    sim.step(InputState(interact=True))
    assert session.step == "difficulty"
    assert ("Seed", "omega-fedcba543210") in session.confirm_rows()
    assert capture_context(sim)["seed"] == "omega-fedcba543210"
    session.prev_step()
    assert session.gum_page()["index"] == 2


def test_supplied_seed_stays_selected_and_reusable():
    session = InstallerSession(step_index=PARODY_STEPS.index("seed"))
    session.set_choice(seed=FIXTURE_SEED)
    assert session.gum_page()["options"][session.seed_index] == f"Use seed: {FIXTURE_SEED}"
    session.cycle(-1)
    session.cycle(1)
    session.next_step()
    assert session.choices.seed == FIXTURE_SEED


def test_generated_seed_seals_and_replays_the_same_world(monkeypatch):
    monkeypatch.setattr("omega_omarchy.installer.secrets.token_hex", lambda n: "a1b2c3d4e5f6")
    session = InstallerSession(step_index=PARODY_STEPS.index("seed"))
    session.cycle(-1)
    session.next_step()
    session.next_step()
    original = session.play_now()
    replay = InstallerSession()
    replay.set_choice(seed=original.identity.seed)
    assert replay.play_now().identity.digest() == original.identity.digest()
    assert original.identity.seed == "omega-a1b2c3d4e5f6"
    assert [chapter["chapterId"] for chapter in original.chapters] == [spec.id for spec in CAMPAIGN_ROSTER]


@pytest.mark.parametrize("seed", SEED_PRESETS)
def test_fresh_presets_have_a_reachable_chapter_one_boss(seed):
    session = InstallerSession()
    session.set_choice(seed=seed)
    world = session.play_now()
    for level in world.chapters[0].get("maps") or [world.chapters[0]]:
        report = validate_level(level["tiles"], require_logo=False)
        assert report["ok"], report["errors"]
        assert report["bossReachableWithoutRare"]


@pytest.mark.parametrize("arguments,expected", [
    (["run"], DEFAULT_PLAY_SEED),
    (["run", "--seed", "my-saved-world"], "my-saved-world"),
    (["run", "--headless"], FIXTURE_SEED),
    (["run", "--warp", "boss"], FIXTURE_SEED),
])
def test_cli_preserves_explicit_and_qualification_seeds(monkeypatch, arguments, expected):
    called = []
    monkeypatch.setattr("omega_omarchy.app.run_game", lambda **kwargs: called.append(kwargs))
    assert cli.main([*arguments, "--no-installed-content"]) == 0
    assert called[0]["seed"] == expected


def test_cli_web_defaults_to_a_fresh_preset(monkeypatch, tmp_path):
    called = []
    def build(dest, **kwargs):
        called.append(kwargs)
        return dest
    monkeypatch.setattr(cli, "build_web", build)
    assert cli.main(["web", "--web-out", str(tmp_path), "--no-installed-content"]) == 0
    assert called[0]["seed"] == DEFAULT_PLAY_SEED
