"""F5 of the frozen strategy list, on made-up markets worked out by hand."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from desk import venues
from lab.judge_strategies import KINDS, Grid
from lab.search_rule_dual_bonds import decide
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


@pytest.mark.parametrize(
    ("us", "abroad", "cash", "bought"),
    [
        (0.0006, 0.0004, 0.0001, "VTI"),
        (0.0004, 0.0006, 0.0001, "EFA"),
        (0.0004, 0.0004, 0.0001, "VTI"),  #: a tie: the first listed
        (0.0001, 0.0006, 0.0002, "IEF"),  #: US shares are asked, not the better of the two
        (0.0002, 0.0002, 0.0002, "IEF"),  #: no better than cash is not better
    ],
)
def test_each_branch_buys_its_one_fund_whole(
    us: float, abroad: float, cash: float, bought: str
) -> None:
    """Calm funds, so no brake; nothing before twelve months; bonds are not asked to rise."""
    moves = _still()
    moves[:, [FUND["VTI"], FUND["EFA"], FUND["SHY"]]] = us, abroad, cash
    moves[:, FUND["IEF"]] = -0.0001
    moves[:, FUND["GLD"]] = 0.002
    held, first = decide(_market(moves), DAYS), _at(2005, 1, 31)
    assert not held[:first].any()
    assert (held[first:, FUND[bought]] == 1).all() and (held.sum(axis=1)[first:] == 1).all()


def test_us_shares_at_a_20_per_cent_swing_are_held_at_half_the_rest_idle() -> None:
    """1.26% a day either way: R10 leaves one half."""
    moves = _still()
    moves[:, FUND["VTI"]] = 0.0006 + 0.0126 * SAW
    held = decide(_market(moves), DAYS)[-1]
    assert np.allclose(held[FUND["VTI"]], 0.5, atol=2e-3) and held.sum() == held[FUND["VTI"]]


def test_later_days_change_no_earlier_answer() -> None:
    """On wandering funds, stopped mid-month, on a month's end and the day after."""
    steps = np.random.default_rng(5).normal(0.0004, 0.008, (len(DAYS), KINDS))
    closes = _market(steps)
    whole = decide(closes, DAYS)
    assert whole.any() and (whole.sum(axis=1) <= 1 + 1e-9).all()
    end = _at(2005, 11, 30)
    for stop in (end - 7, end + 1, end + 2):
        assert np.array_equal(decide(closes[:stop], DAYS[:stop]), whole[:stop])
