"""PLUMB 10a-ii: the board keeps each strategy's answer to each rung."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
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
    price or cost asks every answer it touches."""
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
