"""The trawl's pass: every setting is counted as a trial before the first cell is run."""

from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from desk.lines import Line
from lab import presets, rulebook, trawl, trials, tune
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


def test_a_pass_reports_cells_per_second_and_its_eta(tmp_path: Path) -> None:
    progress = tmp_path / "quick.progress"
    progress.write_text("1000.0 0\n", encoding="utf-8")
    first = trawl.tick(progress, 10, 1010.0, 100)  # 10 cells in 10 s: 1 a second, 90 s left
    second = trawl.tick(progress, 40, 1030.0, 100)  # 50 in 30 s: 60 cells left at 1.67 a second
    assert first == "trawl quick: 10/100 cells, 1.00 cells/s, 0.0 h left"
    assert second == "trawl quick: 50/100 cells, 1.67 cells/s, 0.0 h left"
    assert trawl.hours_left(10, 100, 10.0) == 90 / 3600
    assert trawl.hours_left(50, 100, 30.0) == 30 / 3600
    assert trawl.hours_left(0, 100, 5.0) is None
