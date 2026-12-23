"""The board's crash rung, asked of a strategy's own holdings."""

from collections.abc import Callable
from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_board as jb
from lab import (
    judge_board_crash,
    judge_results,
    judge_rung_survival,
    judge_strategies,
)
from lab.judge_holdings import Holdings

DAYS = tuple(d for d in (date(2006, 1, 2) + timedelta(n) for n in range(5800)) if d.weekday() < 5)


def _holds(line: int) -> Callable[[NDArray[np.int64]], NDArray[np.int64]]:
    return lambda c: np.where(np.arange(c.shape[1]) == line, 9000, 0) * np.ones(c.shape, int)


def test_the_board_refuses_a_strategy_that_fell_in_a_named_crash_and_passes_a_steady_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One fund loses 40% in the 2020 crash, another never moves; the rest is flat. A history
    that begins inside the warm-up of the 2008 crash has not traded through it: no pass."""
    monkeypatch.setattr(
        judge_rung_survival, "named", lambda *_a, **_k: SimpleNamespace(size=None)
    )  #: full size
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
    assert not jb._asked("steady", asked["crash"], closes[late:], days[late:])  #: hidden in warm-up


def test_the_boards_kept_crash_figure_charges_no_fall_that_ended_before_the_crash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A fund that lost a third over 2019 and a tenth inside the 2020 crash: the board says yes
    and keeps nine tenths of that, the fall it judged by, a share of what the account then held."""
    monkeypatch.setattr(
        judge_rung_survival, "named", lambda *_a, **_k: SimpleNamespace(size=None)
    )  #: full size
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
    assert mark == 0.20 and figure is not None and 0.08 < figure < 0.10


def test_a_crash_before_a_strategy_can_trade_on_its_own_warm_up_is_untested_never_survived() -> (
    None
):
    """The 2008 crash begins about 460 sessions in. A strategy needing 300 sessions has traded
    through it, one needing 500 has not: untested, so no pass, no figure, and said by name. One
    needing 20 is tested on a history a year's warm-up would leave out; with none declared, the
    ladder's own longest look-back stands."""
    closes = np.full((len(DAYS), 10), 10_000, dtype=np.int64)
    held, late = _holds(1)(closes), DAYS.index(date(2007, 6, 1))
    stands, said = judge_board_crash.stands, judge_board_crash.said
    assert stands(held, closes, DAYS, 300) and not said(DAYS, 300)
    assert not stands(held, closes, DAYS, 500) and "the 2008 crash" in said(DAYS, 500)
    assert stands(held[late:], closes[late:], DAYS[late:], 20)
    assert not stands(held[late:], closes[late:], DAYS[late:])


def test_the_board_reads_a_crash_on_the_book_at_the_size_survival_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """His 23 Dec (O738): a quarter of the size is a quarter of each day's move."""
    days = tuple(date(2000, 1, 3) + timedelta(n) for n in range(3000))
    closes = np.rint(10_000 * (1 + 0.3 * np.sin(np.arange(3000) / 200)))[:, None].astype(np.int64)
    judge_strategies.register("sized", closes, np.full((3000, 1), 9000, dtype=np.int64), warm=1)
    h = Holdings("sized", closes, days)
    falls = []
    for size in (1.0, 0.25):
        named = SimpleNamespace(size=size)
        monkeypatch.setattr(judge_rung_survival, "named", lambda *_a, n=named, **_k: n)
        worth = np.asarray(judge_board_crash.traded(h).equity, dtype=np.float64)
        falls.append(float((1 - worth / np.maximum.accumulate(worth)).max()))
    judge_strategies.REGISTERED.clear()
    assert falls[1] < 0.35 * falls[0]


def test_on_the_boards_own_road_an_untested_crash_is_never_real_money() -> None:
    """RB-719: a flat book passes only when it traded through every named crash. A crash before its
    prices, or inside its warm-up with later ones survived, leaves it untested: shut."""
    crash = next(r for r in jb.BOARD_RUNGS if r.name == "crash")

    def cell(first: date, warm: int) -> bool:
        days = tuple(
            d
            for n in range(30 * 366)
            if (d := first + timedelta(n)).weekday() < 5 and d <= date(2025, 6, 30)
        )
        closes = np.full((len(days), 1), 10_000, dtype=np.int64)
        asked = np.full((len(days), 1), 1_000, dtype=np.int64)
        judge_strategies.register("flat", closes, asked, warm=warm)
        said = jb._asked("flat", crash, closes, days)
        judge_strategies.REGISTERED.clear()
        return said

    assert cell(date(1996, 1, 1), 1), "every named crash traded through: survived"
    assert not cell(date(2012, 1, 2), 1), "the earlier crashes are before its prices"
    assert not cell(date(1996, 1, 1), 4000), "2000 and 2008 inside its warm-up, later ones held"
