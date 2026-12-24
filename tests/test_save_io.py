"""Small save-reader fixtures without generating a game world or rendering."""

from pathlib import Path

import pytest

from omega_omarchy.save import SaveError, read_save


def test_invalid_utf8_save_is_reported_as_unreadable(tmp_path: Path):
    path = tmp_path / "slot.json"
    path.write_bytes(b"\xff\xfe")

    with pytest.raises(SaveError, match="unreadable save"):
        read_save(path)


@pytest.mark.parametrize("raw", [b"{", b"{}"])
def test_other_corrupt_save_inputs_remain_recoverable(tmp_path: Path, raw: bytes):
    path = tmp_path / "slot.json"
    path.write_bytes(raw)

    with pytest.raises(SaveError):
        read_save(path)


def test_missing_save_remains_recoverable(tmp_path: Path):
    with pytest.raises(SaveError, match="unreadable save"):
        read_save(tmp_path / "missing.json")
