"""F3 of the frozen strategy list, on made-up markets worked out by hand."""

from __future__ import annotations

from datetime import date

import numpy as np

from desk import venues
from lab.judge_strategies import KINDS, Grid
from lab.search_rule_mix_control import decide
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


def test_a_flat_market_is_held_50_30_20_and_nothing_before_eleven_changes() -> None:
    """The first month end has eleven daily changes behind it; no other fund is bought."""
    held, first = decide(_market(_still()), DAYS), _at(2004, 1, 30)
    assert not held[:first].any() and np.allclose(held[first:].sum(axis=1), 1)
    three = [FUND["VTI"], FUND["IEF"], FUND["GLD"]]
    assert np.allclose(held[first:, three], [0.5, 0.3, 0.2])


def test_a_14_per_cent_swing_halves_it_from_the_month_end_that_sees_it() -> None:
    """Eleven changes of plus and minus s have a sample swing of s x sqrt(252 x 12 / 11): 14% gives
    25/15/10, half idle, set at month end only, the ten days before a month end not enough to count
    the calm ones."""
    moves, three = _still(), [FUND["VTI"], FUND["IEF"], FUND["GLD"]]
    rough = _at(2005, 3, 10)
    moves[rough:, three] = (SAW[rough:] * 0.14 / np.sqrt(252 * 12 / 11))[:, None]
    held, march = decide(_market(moves), DAYS), _at(2005, 3, 31)
    assert np.allclose(held[march - 1, three], [0.5, 0.3, 0.2])
    assert np.allclose(held[march:, three], [0.25, 0.15, 0.10], atol=1e-6)
    assert np.allclose(held[march:].sum(axis=1), 0.5, atol=1e-6)


def test_later_days_change_no_earlier_answer() -> None:
    """On wandering funds, stopped mid-month, on a month's end and the day after."""
    steps = np.random.default_rng(3).normal(0.0004, 0.008, (len(DAYS), KINDS))
    closes = _market(steps)
    whole = decide(closes, DAYS)
    assert whole.any() and (whole.sum(axis=1) <= 1 + 1e-9).all()
    end = _at(2005, 11, 30)
    for stop in (end - 7, end + 1, end + 2):
        assert np.array_equal(decide(closes[:stop], DAYS[:stop]), whole[:stop])
