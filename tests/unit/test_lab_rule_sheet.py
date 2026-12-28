"""RB-1119: the nightly note says which judged rows are true to their author's printed rule."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_lab_judge_top import NOW, _answer, _door

from lab import card_rows, judge_counted, judge_top

ROW = "g1543"  #: Faber's five funds, a fifth each while over their 10-month average
NO_SHEET = "g72"  #: a row with no sheet yet
#: each point of a planted sheet that the row meets, and what makes the row miss that point alone
MET = {
    "entry": 'whose = "author", page = "p.21", prints = "over", row = { "each.over_average" = 10 }',
    "exit": 'whose = "author", page = "p.21", prints = "under", row = { "each.over_average" = 10 }',
    "stop": 'whose = "author", page = "p.21", prints = "none", absent = ["stop", "params.stop"]',
    "universe": 'whose = "author", page = "p.29", prints = "SPY first", '
    'row = { lines = ["SPY", "EFA", "IEF", "DBC", "IYR"] }',
    "size": 'whose = "author", page = "p.29", prints = "a fifth", row = { "each.share" = 0.2 }',
}
MISSED = {
    "entry": ("= 10 }", "= 12 }"),
    "exit": ("= 10 }", "= 9 }"),
    "stop": ('"none"', '"8% under the buy", row = { "params.stop.pct" = 8 }'),  # row has none
    "universe": ('["SPY", ', '["VTI", '),
    "size": ("0.2 }", "0.25 }"),
}


def _sheet(folder: Path, points: dict[str, str]) -> None:
    """One planted sheet of the row's, in a folder of its own."""
    folder.mkdir()
    lines = ['source = "a planted page"', *(f"{k} = {{ {v} }}" for k, v in points.items())]
    (folder / f"{ROW}.toml").write_text("\n".join(lines), encoding="utf-8")


def test_the_nightly_note_says_which_judged_rows_are_loose_and_on_which_point(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The shipped sheet, each point missed alone, a point left open, and two unfinished sheets."""
    home = tmp_path / "home"
    home.mkdir()
    judge_counted.keep(home, judge_counted.mark(), {}, (), NOW)
    _answer(home, ROW, "market")
    _answer(home, NO_SHEET, "market")

    def note() -> str:
        judge_top.main(home, _door, NOW)
        return capsys.readouterr().out

    true = f"{ROW}: TRUE to its author's sheet"
    said = note()
    assert "RULE SHEETS:" in said and "of 2 card rows judged" in said, "the note tells no sheet"
    assert true in said, "the sheet on main and its row agree on all five points"
    from lab import rule_sheet

    every = rule_sheet.told(path.stem for path in card_rows.CARDS.glob("*.toml"))
    assert len(every) == 1 + len(list(rule_sheet.SHEETS.glob("*.toml"))), "a line a sheet"

    for point, (old, new) in MISSED.items():
        folder = tmp_path / point
        _sheet(folder, MET | {point: MET[point].replace(old, new)})
        monkeypatch.setattr(rule_sheet, "SHEETS", folder)
        said = note()
        assert "RULE SHEETS: 0 true, 1 loose, 1 with no sheet, of 2 card rows judged" in said
        assert f"{ROW}: LOOSE, not its author's {point}; not counted against the author" in said
    _sheet(tmp_path / "none", MET)
    monkeypatch.setattr(rule_sheet, "SHEETS", tmp_path / "none")
    written = (card_rows.CARDS / f"{ROW}.toml").read_text(encoding="utf-8")
    monkeypatch.setattr(rule_sheet, "CARDS", tmp_path)
    for added, kept in (
        ('stop = "no_stop"', True),
        ('stop = "stop_from_paid"', False),
        ("params.stop = { n = 5 }", False),
    ):
        (tmp_path / f"{ROW}.toml").write_text(f"{added}\n{written}", encoding="utf-8")
        assert (true in note()) is kept, f"{added}: the author prints no stop"
    monkeypatch.setattr(rule_sheet, "CARDS", card_rows.CARDS)
    _sheet(tmp_path / "ours", MET | {"stop": 'whose = "ours", prints = "none printed"'})
    monkeypatch.setattr(rule_sheet, "SHEETS", tmp_path / "ours")
    said = note()
    assert true in said and "ours where the author prints nothing: stop" in said
    pageless = MET["size"].replace('page = "p.29", ', "")
    short = {point: how for point, how in MET.items() if point != "stop"}
    unheld = 'whose = "author", page = "p.21", prints = "8% under the buy"'
    for at, (lacks, points) in enumerate(
        (
            ("size", MET | {"size": pageless}),
            ("stop", short),
            ("stop", MET | {"stop": unheld}),
            ("stop", MET | {"stop": 'whose = "author", page = "p.21", prints = "none"'}),
            ("stop", MET | {"stop": unheld + ", row = {}"}),
        )
    ):
        folder = tmp_path / f"unfinished {at}"
        _sheet(folder, points)
        monkeypatch.setattr(rule_sheet, "SHEETS", folder)
        with pytest.raises(ValueError, match=f"{ROW}: .*{lacks}"):
            note()
