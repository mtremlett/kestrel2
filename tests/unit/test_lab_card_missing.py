"""The drafted rows the engine cannot run are counted by the part it lacks (RB-628)."""

from pathlib import Path

import pytest

from lab import card_missing, card_rows


def test_the_missing_parts_are_told_commonest_first(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert card_missing.main([str(tmp_path)]) == 1  # no rows is "could not tell", not "all run"
    capsys.readouterr()
    good = (card_rows.CARDS / "g623.toml").read_text(encoding="utf-8")
    (tmp_path / "g623.toml").write_text(good, encoding="utf-8")
    for name, part in (("a", "borrowing"), ("b", "shorting"), ("c", "shorting")):
        (tmp_path / f"{name}.toml").write_text(f"{part} = true\n{good}", encoding="utf-8")

    assert card_missing.main([str(tmp_path)]) == 0

    head, first, second = capsys.readouterr().out.splitlines()
    assert "1 of 4" in head
    assert "shorting" in first and "2" in first
    assert "borrowing" in second
