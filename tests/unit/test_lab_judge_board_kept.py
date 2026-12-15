"""PLUMB 10a-ii: the board keeps each strategy's answer to each rung."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge, judge_board
from lab.judge_book import Costs
from lab.judge_kept import Store
from lab.judge_strategies import THE_FOUR

DAY = date(2026, 12, 15)


def _rung(name: str, mark: float = 1.0) -> judge.Rung:
    """A planted rung that never looks at a market."""
    return judge.Rung(name, (("mark", mark),), lambda _w, _m: True)


def _run(
    store: Store,
    rungs: tuple[judge.Rung, ...],
    closes: NDArray[np.int64],
    costs: Costs | None = None,
    days: tuple[date, ...] = (DAY,),
) -> int:
    """Judge the planted rungs through the store; how many answers were asked."""
    calls: list[tuple[str, str]] = []

    def ask(name: str, rung: judge.Rung) -> bool:
        calls.append((name, rung.name))
        return True

    judge_board.extend({}, rungs, judge_board.remembered(store, closes, days, ask, costs), DAY)
    return len(calls)


def test_a_second_run_asks_no_rung_and_a_changed_mark_asks_that_rung_alone(
    tmp_path: Path,
) -> None:
    """A second run on the same prices asks nothing; a new luck mark asks luck alone; a changed
    price or cost asks every answer it touches (PF56 capital, costs, library; PF58 another
    set's prices)."""
    store = Store(tmp_path)
    closes = np.arange(1, 41, dtype=np.int64).reshape(10, 4)
    rungs = (_rung("costs"), _rung("luck"), _rung("years"))
    n = len(THE_FOUR)
    assert _run(store, rungs, closes) == 3 * n
    assert _run(store, rungs, closes) == 0
    moved = (rungs[0], _rung("luck", 3.5), rungs[2])
    assert _run(store, moved, closes) == n  # luck alone, every strategy
    assert _run(store, moved, closes) == 0
    assert _run(store, moved, closes + 1) == 3 * n
    assert _run(store, moved, closes, Costs(commission_bp=9)) == 3 * n
    assert _run(store, moved, closes, Costs(commission_bp=9), (date(2026, 1, 1),)) == 3 * n


def test_a_changed_module_the_answers_lean_on_asks_again_and_a_kept_no_comes_back_no(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The world-drawing module is under the digest, and a kept False is given back as False."""
    store = Store(tmp_path)
    closes = np.arange(1, 41, dtype=np.int64).reshape(10, 4)
    answers: list[bool] = []

    def run() -> int:
        calls: list[int] = []

        def ask(_n: str, _r: judge.Rung) -> bool:
            calls.append(1)
            return False

        got = judge_board.extend(
            {}, (_rung("luck"),), judge_board.remembered(store, closes, (DAY,), ask), DAY
        )
        answers.extend(c.answer for row in got.values() for c in row.values())
        return len(calls)

    assert run() > 0
    assert run() == 0
    assert not any(answers)
    real = Path.read_text

    def edited(self: Path, *a: object, **k: object) -> str:
        return real(self, *a, **k) + ("#" if self.name == "worlds.py" else "")  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "read_text", edited)
    assert run() > 0
