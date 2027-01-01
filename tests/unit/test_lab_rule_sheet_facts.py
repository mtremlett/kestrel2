"""RB-1159: a rule sheet says when its author trades and what results the author printed."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_lab_judge_top import NOW, _answer, _door
from test_lab_rule_sheet import MET, NO_SHEET, ROW, _sheet

from lab import judge_counted, judge_top, rule_sheet

FACTS = {
    "fill": 'whose = "author", page = "p.21", prints = "that close", row = { fill = "same_close" }',
    "figures": 'whose = "author", page = "p.24", prints = "none printed"',
}


def test_the_nightly_note_counts_the_sheets_that_say_the_fill_time_and_the_printed_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A sheet with neither point, with both, with another fill time, and unfinished ones."""
    home = tmp_path / "home"
    home.mkdir()
    judge_counted.keep(home, judge_counted.mark(), {}, (), NOW)
    _answer(home, ROW, "market")
    _answer(home, NO_SHEET, "market")

    def note(name: str, points: dict[str, str]) -> tuple[str, str]:
        """The note's count and the row's own line, on one planted sheet."""
        _sheet(tmp_path / name, points)
        monkeypatch.setattr(rule_sheet, "SHEETS", tmp_path / name)
        judge_top.main(home, _door, NOW)
        lines = capsys.readouterr().out.splitlines()
        head = next(x for x in lines if "RULE SHEETS:" in x)
        return head, next(x for x in lines if x.strip().startswith(f"{ROW}: ") and "author" in x)

    head, line = note("neither", MET)
    assert "0 of 2 say the fill time and the printed results" in head, "the note counts no facts"
    assert "TRUE to its author's sheet" in line and "lacks fill, figures" in line
    head, line = note("one", MET | {"fill": FACTS["fill"]})
    assert "0 of 2 say" in head and "lacks figures" in line, "one point alone is not both"
    head, line = note("both", MET | FACTS)
    assert "1 of 2 say the fill time and the printed results" in head
    assert "TRUE to its author's sheet" in line and "lacks" not in line
    assert "printed results (author, p.24): none printed" in line
    other = FACTS["fill"].replace("same_close", "next_open")
    head, line = note("other", MET | FACTS | {"fill": other})
    assert "LOOSE, not its author's fill;" in line and "0 true, 1 loose" in head
    for point in FACTS:
        pageless = FACTS[point].replace('page = "p.2', 'prints_on = "p.2')
        with pytest.raises(ValueError, match=f"{ROW}: .*{point}"):
            note(f"pageless {point}", MET | FACTS | {point: pageless})
    for at, (point, said) in enumerate(
        (
            ("fill", 'whose = "author", page = "p.21", prints = "that close"'),
            ("figures", FACTS["figures"] + ', row = { fill = "same_close" }'),
        )
    ):
        with pytest.raises(ValueError, match=f"{ROW}: .*{point}"):
            note(f"unfinished {at}", MET | FACTS | {point: said})
