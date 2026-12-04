"""The trawl's pass: every setting is counted as a trial before the first cell is run."""

import time
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from desk.lines import Line
from lab import batch, presets, rulebook, sweep, trawl, trials, tune
from lab.universe import UNIVERSE

WINDOW = (date(2020, 1, 1), date(2020, 12, 31))
ROWS = ("faber_tactical", "weinstein_stage")


def test_a_pass_enters_every_setting_as_a_trial_before_it_runs(tmp_path: Path) -> None:
    book = {name: rulebook.specs()[name] for name in ROWS}
    lines, register = UNIVERSE[:2], tmp_path / "trials.jsonl"
    seen: list[Any] = []
    trials.start(register)

    def go(todo: Sequence[Line], _each: Callable[[Sequence[Line]], None]) -> tune.Report[Line]:
        seen.append({q: trials.count(register, q) for q in (f"trawl {n}" for n in ROWS)})
        seen.append(list(todo))
        return tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)  # nothing run

    for _ in range(2):  # the second pass finds the questions open and adds nothing
        trawl.run(book, presets.Preset.QUICK, lines, WINDOW, register, tmp_path, tmp_path, go)
    wanted = {
        f"trawl {n}": len(presets.settings(book[n], presets.Preset.QUICK, trawl.SEED)) * 2
        for n in ROWS
    }
    assert seen[0] == wanted == seen[2]
    assert seen[1] == list(lines)


def test_a_lost_register_beside_kept_runs_is_never_begun_again(tmp_path: Path) -> None:
    (tmp_path / "kept" / "standard").mkdir(parents=True)
    (tmp_path / "kept" / "standard" / "AAA.jsonl").write_text("{}\n")
    folders = [str(tmp_path / n) for n in ("store", "kept", "data")]
    with pytest.raises(RuntimeError, match="earlier runs"):
        trawl.main(["quick", *folders])


def test_a_pass_reports_cells_per_second_and_its_eta(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    total = {"quick": 1000, "exhaustive": 100000}
    ticks = iter((0.0, 1.0, 2.0))
    monkeypatch.setattr(time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(sweep, "reader", lambda _path: None)
    monkeypatch.setattr(batch, "run", lambda cells, _read, _journal: tuple(cells))
    line = UNIVERSE[0]
    cells: Any = {line: (1, 2, 3)}
    trawl.work(tmp_path, tmp_path, cells, total, 2, [line, line])
    first, later = capsys.readouterr().err.splitlines()
    assert "6 cells done, 6.00 cells/s" in first
    hours = [float(t.split("exhaustive ")[1].rstrip("h")) for t in (first, later)]
    assert 0 < hours[1] < hours[0]
