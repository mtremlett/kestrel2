"""The board's crash rung, asked of a strategy's own holdings."""

from collections.abc import Callable
from datetime import date, timedelta

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_board as jb
from lab import judge_results, judge_strategies
from lab.judge_holdings import Holdings

DAYS = tuple(d for d in (date(2006, 1, 2) + timedelta(n) for n in range(5800)) if d.weekday() < 5)


def _holds(line: int) -> Callable[[NDArray[np.int64]], NDArray[np.int64]]:
    return lambda c: np.where(np.arange(c.shape[1]) == line, 9000, 0) * np.ones(c.shape, int)


def test_the_board_refuses_a_strategy_that_fell_in_a_named_crash_and_passes_a_steady_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One fund loses 40% in the 2020 crash, another never moves; the rest is flat. A history
    that begins inside the warm-up of the 2008 crash has not traded through it: no pass."""
    asked = {r.name: r for r in jb.BOARD_RUNGS}
    assert "crash" in asked, "the board never asks the crash rung"
    days = DAYS
    closes = np.full((len(days), 10), 10_000, dtype=np.int64)
    inside = [i for i, d in enumerate(days) if date(2020, 2, 20) <= d <= date(2020, 3, 23)]
    closes[inside, 0] = np.linspace(10_000, 6_000, len(inside)).astype(np.int64)
    closes[inside[-1] + 1 :, 0] = 6_000
    four = {"fell": _holds(0), "steady": _holds(1)}
    monkeypatch.setattr(judge_strategies, "THE_FOUR", four)
    monkeypatch.setattr(jb, "THE_FOUR", four)
    assert jb._stands(asked["crash"])
    assert not jb._asked("fell", asked["crash"], closes, days)
    assert jb._asked("steady", asked["crash"], closes, days)
    late = days.index(date(2007, 1, 1))
    assert not jb._asked("steady", asked["crash"], closes[late:], days[late:])


def test_the_boards_kept_crash_figure_charges_no_fall_that_ended_before_the_crash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A fund that lost a third over 2019 and a tenth inside the 2020 crash: the board says yes
    and keeps about a tenth, the fall it judged by."""
    closes = np.full((len(DAYS), 10), 10_000, dtype=np.int64)
    before = [i for i, d in enumerate(DAYS) if d.year == 2019]
    inside = [i for i, d in enumerate(DAYS) if date(2020, 2, 20) <= d <= date(2020, 3, 23)]
    closes[before, 0] = np.linspace(20_000, 13_000, len(before)).astype(np.int64)
    closes[: before[0], 0] = 20_000
    closes[before[-1] + 1 :, 0] = 13_000
    closes[inside, 0] = np.linspace(13_000, 11_700, len(inside)).astype(np.int64)
    monkeypatch.setattr(judge_strategies, "THE_FOUR", {"fell before": _holds(0)})
    crash = next(r for r in jb.BOARD_RUNGS if r.name == "crash")
    assert jb._asked("fell before", crash, closes, DAYS)
    figure, mark = judge_results._crash(Holdings("fell before", closes, DAYS), dict(crash.marks))
    assert mark == 0.20 and figure is not None and 0.05 < figure < 0.10
