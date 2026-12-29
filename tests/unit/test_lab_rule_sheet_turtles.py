"""RB-1119: the Turtles' second-system rows are told apart from the Turtles' own printed rule."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_lab_judge_top import NOW, _answer, _door

from lab import card_rows, judge_counted, judge_top, rule_sheet

ROWS = [f"T4-2-{fund}" for fund in ("SPY", "GLD", "TLT", "SLV", "USO", "FXY", "FXF")]
#: a number of the row's, a step off -> the point its sheet must then name beside the other two
STEPS = {
    "entry = { n = 55 }": ("entry = { n = 54 }", "entry"),
    "exit = { n = 20 }": ("exit = { n = 19 }", "exit"),
    "k = 2 }": ("k = 3 }", "stop"),
}


def _loose(said: str, name: str) -> set[str]:
    """The points the note names as not the author's on the row's one line."""
    (line,) = [one for one in said.splitlines() if one.strip().startswith(f"{name}: LOOSE,")]
    before_ours = line.split("ours")[0]
    return {point for point in rule_sheet.SHEET_POINTS if point in before_ours}


def test_the_nightly_note_says_the_turtle_rows_miss_the_markets_and_the_size_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    judge_counted.keep(home, judge_counted.mark(), {}, (), NOW)
    for name in ROWS:
        _answer(home, name, "market")
    judge_top.main(home, _door, NOW)
    said = capsys.readouterr().out
    assert "RULE SHEETS: 0 true, 7 loose, 0 with no sheet, of 7 card rows judged" in said
    for name in ROWS:
        assert _loose(said, name) == {"universe", "size"}, name

    # the printed 55, 20 and two N are held to: a row a step off any of them is named for it
    rows, sheets = tmp_path / "rows", tmp_path / "sheets"
    rows.mkdir()
    sheets.mkdir()
    for name in ROWS:
        sheet = (rule_sheet.SHEETS / f"{name}.toml").read_text(encoding="utf-8")
        (sheets / f"{name}.toml").write_text(sheet, encoding="utf-8")
    monkeypatch.setattr(rule_sheet, "CARDS", rows)
    monkeypatch.setattr(rule_sheet, "SHEETS", sheets)
    for old, (new, point) in STEPS.items():
        for name in ROWS:
            written = (card_rows.CARDS / f"{name}.toml").read_text(encoding="utf-8")
            assert old in written, f"{name} no longer holds {old}"
            (rows / f"{name}.toml").write_text(written.replace(old, new), encoding="utf-8")
        said = "\n".join(rule_sheet.told(ROWS))
        for name in ROWS:
            assert _loose(said, name) == {point, "universe", "size"}, name
