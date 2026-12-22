"""F6 of the frozen strategy list, on made-up markets worked out by hand."""

from __future__ import annotations

from datetime import date

import numpy as np

from desk import venues
from lab.judge_strategies import KINDS, Grid
from lab.search_rule_trend_speeds import decide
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


def test_one_riser_at_a_20_per_cent_swing_is_half_and_a_calm_one_is_the_whole_never_more() -> None:
    """Gold beats cash on all three looks: 10% over 20% is half. At a 5% swing the 10% book would
    be twice the account: cut to all of it."""
    first = _at(2005, 1, 31)
    for swing, share in ((0.0126, 0.5), (0.00315, 1.0)):
        moves = _still()
        moves[:, FUND["GLD"]] = 0.001 + swing * SAW
        held = decide(_market(moves), DAYS)
        assert not held[:first].any()
        assert np.allclose(held[first:, FUND["GLD"]], share, atol=2e-3)
        assert np.array_equal(held.sum(axis=1), held[:, FUND["GLD"]])


def test_no_fund_over_cash_is_all_idle() -> None:
    """All rise, none faster than cash."""
    assert not decide(_market(_still() + 0.0003), DAYS).any()


def test_a_fund_up_on_one_look_of_three_is_given_a_third_and_twice_the_swing_a_half() -> None:
    """Shares and gold swing alike; gold's last 63 days fall, so only its year is up: 3 to 1.
    Bonds, up on all, swing twice as much: 3 to 1.5."""
    moves, gold, bonds = _still(), FUND["GLD"], FUND["IEF"]
    moves[:, [0, gold]] = 0.0015 + 0.0126 * SAW[:, None]
    moves[:, bonds] = 0.003 + 0.0252 * SAW
    stop = _at(2005, 11, 30) + 1
    moves[stop - 70 : stop, gold] -= 0.002
    held = decide(_market(moves)[:stop], DAYS[:stop])[-1]
    assert np.allclose(held[gold] / held[0], 1 / 3, atol=5e-3)
    assert np.allclose(held[bonds] / held[0], 1 / 2, atol=5e-3)


def test_later_days_change_no_earlier_answer() -> None:
    """On wandering funds, stopped mid-month, on a month's end and the day after."""
    steps = np.random.default_rng(6).normal(0.0004, 0.008, (len(DAYS), KINDS))
    closes = _market(steps)
    whole = decide(closes, DAYS)
    assert whole.any() and (whole.sum(axis=1) <= 1 + 1e-9).all()
    end = _at(2005, 11, 30)
    for stop in (end - 7, end + 1, end + 2):
        assert np.array_equal(decide(closes[:stop], DAYS[:stop]), whole[:stop])
