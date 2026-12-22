"""F4 of the frozen strategy list, on made-up markets worked out by hand."""

from __future__ import annotations

from datetime import date

import numpy as np

from desk import venues
from lab.judge_strategies import KINDS, Grid
from lab.search_rule_risk_trend import decide
from lab.search_sums import FUND, Shares

DAYS = venues.sessions("US", date(2004, 1, 2), date(2006, 1, 17))  #: stops mid-month
SAW = np.where(np.arange(len(DAYS)) % 2, 1.0, -1.0)  #: up a day, down a day


def _market(moves: Shares) -> Grid:
    """Closes, whole pence, from each fund's daily gains."""
    return np.asarray(np.round(1e8 * np.cumprod(1 + moves, axis=0)), dtype=np.int64)


def _still() -> Shares:
    """Ten funds that never move."""
    return np.zeros((len(DAYS), KINDS))


def _at(year: int, month: int, day: int) -> int:
    """A date's row."""
    return DAYS.index(date(year, month, day))


def _rising() -> Shares:
    """Every fund up 0.1% a day on average, swinging alike."""
    return _still() + 0.001 + 0.004 * SAW[:, None]


def test_equal_swings_share_equally_and_double_the_swing_takes_half_the_share() -> None:
    """Nine alike: a ninth each. Gold swinging twice as much: 1 part to the others' 2, so 5.88%
    and 11.76%. Nothing before a year of changes, and cash never."""
    held, first = decide(_market(_rising()), DAYS), _at(2005, 1, 31)
    assert not held[:first].any()
    assert np.allclose(held[first:, :-1], 1 / 9, atol=1e-6) and not held[:, -1].any()
    moves = _rising()
    moves[:, FUND["GLD"]] += 0.004 * SAW
    held = decide(_market(moves), DAYS)[-1]
    assert np.allclose(held[FUND["GLD"]], 1 / 17, atol=1e-5)
    assert np.allclose(np.delete(held, [FUND["GLD"], FUND["SHY"]]), 2 / 17, atol=1e-5)


def test_a_falling_funds_share_is_idle_and_all_falling_is_all_idle() -> None:
    """Gold falling: its ninth is not handed to the others."""
    moves = _rising()
    moves[:, FUND["GLD"]] -= 0.002
    held = decide(_market(moves), DAYS)[-1]
    assert held[FUND["GLD"]] == 0 and np.allclose(held.sum(), 8 / 9, atol=1e-6)
    assert not decide(_market(_rising() - 0.002), DAYS).any()


def test_later_days_change_no_earlier_answer() -> None:
    """On wandering funds, stopped mid-month, on a month's end and the day after."""
    steps = np.random.default_rng(4).normal(0.0004, 0.008, (len(DAYS), KINDS))
    closes = _market(steps)
    whole = decide(closes, DAYS)
    assert whole.any() and (whole.sum(axis=1) <= 1 + 1e-9).all()
    end = _at(2005, 11, 30)
    for stop in (end - 7, end + 1, end + 2):
        assert np.array_equal(decide(closes[:stop], DAYS[:stop]), whole[:stop])
