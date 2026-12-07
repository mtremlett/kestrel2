"""The trawl's pass: every setting is counted as a trial before the first cell is run."""

import json
import os
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from test_lab_plateau import _verdict
from test_lab_rung import line_of

from desk.lines import Line
from lab import batch, presets, rulebook, sweep, trawl, trials, tune
from lab.folds import Fold, Walked
from lab.ladder_set_trawl import BOARD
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
    progress.mkdir()
    (progress / "start").touch()
    os.utime(progress / "start", (1000.0, 1000.0))
    one, two = Line("AAA", "US", "USD", 1), Line("BBB", "US", "USD", 1)
    first = trawl.tick(progress, one, 10, 1010.0, 36000)  # 10 cells in 10 s: 1 a second
    again = trawl.tick(progress, one, 10, 1010.0, 36000)  # a re-run ticker counts once
    second = trawl.tick(progress, two, 40, 1050.0, 36000)  # 50 in 50 s: 35950 left, 9.99 h
    assert first == again == "trawl quick: 10/36000 cells, 1.00 cells/s, 10.0 h left"
    assert second == "trawl quick: 50/36000 cells, 1.00 cells/s, 10.0 h left"
    assert trawl.hours_left(0, 100, 5.0) is None


def test_a_finished_pass_writes_the_board_the_ladder_reads(tmp_path: Path) -> None:
    book = {"faber_tactical": rulebook.specs()["faber_tactical"]}
    lines, register, kept = (line_of("VUSA"), line_of("ISF")), tmp_path / "data.jsonl", tmp_path
    trials.start(register)

    def go(_todo: Sequence[Line], _each: Callable[[Sequence[Line]], None]) -> tune.Report[Line]:
        for line, made in cells.items():  # as the workers keep them; ISF's n=10 failed
            rows = [{"cell": batch.row(c), "code": "c", "data": "d", "bars": 9, "trades": []}
                    for c in made]  # fmt: skip
            rows[1] |= {"error": "ValueError: no bar"} if line.symbol == "ISF" else {}
            journal = sweep.journal(trawl.home(kept, presets.Preset.QUICK), line)
            journal.parent.mkdir(parents=True, exist_ok=True)
            journal.write_text("".join(f"{json.dumps(r)}\n" for r in rows), encoding="utf-8")
        return tune.Report("", "", 0, 0, (), 0, 0, 0.0, 1.0, 0)

    cells = trawl.plan(book, presets.Preset.QUICK, lines, *WINDOW).cells
    trawl.run(book, presets.Preset.QUICK, lines, WINDOW, register, tmp_path, kept, go)
    said = trawl.board(
        book, cells, register, trawl.home(kept, presets.Preset.QUICK),
        (lambda r: _verdict("0.02", r.key.cell.strategy, r.key.cell.line.symbol, (0, 3650)),
         lambda v: Walked((Fold(v, v),)), lambda v: v),
    )  # fmt: skip
    board = json.loads((tmp_path / BOARD).read_text(encoding="utf-8"))
    assert [(w["line"], w["setting"]) for w in board["winners"]] == [("VUSA.LSE", ["10"])]
    assert [(r["line"], r["reason"][:10]) for r in board["refused"]] == [("ISF.LSE", "no plateau")]
    assert said == "trawl board: 1 winners, 1 refused, 1 cells failed"
