"""F7 of the frozen strategy list, on made-up markets worked out by hand."""

from __future__ import annotations

from datetime import date

import numpy as np

from desk import venues
from lab.judge_strategies import KINDS, Grid
from lab.search_rule_canary import decide
from lab.search_sums import FUND, Shares

DAYS = venues.sessions("US", date(2004, 1, 2), date(2006, 1, 17))  #: stops mid-month


def _market(moves: Shares) -> Grid:
    """Closes, whole pence, from each fund's daily gains."""
    return np.asarray(np.round(1e8 * np.cumprod(1 + moves, axis=0)), dtype=np.int64)


def _still() -> Shares:
    """Ten funds that never move."""
    return np.zeros((len(DAYS), KINDS))


def _at(year: int, month: int, day: int) -> int:
    """A date's row."""
    return DAYS.index(date(year, month, day))


PACES = np.array([5, 4, 3, 2, 6, 1, 7, 0.5, 0.4, 0.2]) / 10_000  #: gold, TLT, VTI, EFA lead


def _held(**paces: float) -> dict[str, float]:
    """What is held at the end, by fund, some funds' daily gains changed."""
    moves = _still() + PACES
    for fund, pace in paces.items():
        moves[:, FUND[fund]] = pace
    held = decide(_market(moves), DAYS)
    assert not held[: _at(2005, 1, 31)].any()
    assert (held[_at(2005, 1, 31) :] == held[-1]).all()
    return {fund: float(held[-1, at]) for fund, at in FUND.items() if held[-1, at]}


def test_no_warning_is_a_quarter_in_each_of_the_best_four_and_nought_is_no_warning() -> None:
    """The four fastest; emerging shares standing dead still have a momentum of nought."""
    four = {"GLD": 0.25, "TLT": 0.25, "VTI": 0.25, "EFA": 0.25}
    assert _held() == four and _held(EEM=0) == four


def test_one_warning_is_the_best_two_and_half_in_the_better_defence() -> None:
    """Emerging shares falling: bonds beat cash, half in bonds; bonds falling: that half idle;
    bonds the best fund of all: their quarter and the half."""
    assert _held(EEM=-0.0001) == {"GLD": 0.25, "TLT": 0.25, "IEF": 0.5}
    assert _held(IEF=-0.0001) == {"GLD": 0.25, "TLT": 0.25}
    assert _held(EEM=-0.0001, IEF=0.001) == {"IEF": 0.75, "GLD": 0.25}


def test_two_warnings_are_all_in_defence_all_idle_when_cash_is_the_better() -> None:
    """Bonds falling behind cash: nothing held. Cash falling faster: all in bonds."""
    assert _held(EEM=-0.0001, IEF=-0.0001) == {}
    assert _held(EEM=-0.0001, IEF=-0.0001, SHY=-0.0002) == {"IEF": 1.0}


def test_the_last_month_weighs_twelve_times_the_year() -> None:
    """Emerging shares up 0.05% a day for a year, then down 0.15% a day for 21: by hand,
    12 x -3.1% + 4 x -1.1% + 2 x 2.1% + 8.7% = -29%, a warning though the year is up."""
    moves, stop = _still() + PACES, _at(2005, 11, 30) + 1
    moves[:, FUND["EEM"]] = 0.0005
    moves[stop - 21 : stop, FUND["EEM"]] = -0.0015
    held = decide(_market(moves)[:stop], DAYS[:stop])
    assert held[-2, FUND["IEF"]] == 0 and held[-1, FUND["IEF"]] == 0.5


def test_later_days_change_no_earlier_answer() -> None:
    """On wandering funds, stopped mid-month, on a month's end and the day after."""
    steps = np.random.default_rng(7).normal(0.0004, 0.008, (len(DAYS), KINDS))
    closes = _market(steps)
    whole = decide(closes, DAYS)
    assert whole.any() and (whole.sum(axis=1) <= 1 + 1e-9).all()
    end = _at(2005, 11, 30)
    for stop in (end - 7, end + 1, end + 2):
        assert np.array_equal(decide(closes[:stop], DAYS[:stop]), whole[:stop])
