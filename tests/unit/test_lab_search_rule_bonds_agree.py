"""F8 of the frozen strategy list, on made-up markets worked out by hand."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from desk import venues
from lab.judge_strategies import KINDS, Grid
from lab.search_rule_bonds_agree import decide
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
    ("us", "bonds", "bought"),
    [
        (0.0005, 0.0004, "VTI"),
        (0.0001, 0.0004, "IEF"),
        (0.0005, 0.0001, None),
        (0.0001, 0.0001, None),
        (0.0005, 0.0002, None),  #: level with cash is not over it
        (0.0002, 0.0004, "IEF"),
    ],
)
def test_the_four_sign_pairs_over_cash_each_give_their_holding(
    us: float, bonds: float, bought: str | None
) -> None:
    """Cash gains 0.02% a day, so a fund up less than that is not positive; idle is all idle."""
    moves = _still()
    moves[:, [FUND["VTI"], FUND["IEF"], FUND["SHY"]]] = us, bonds, 0.0002
    held, first = decide(_market(moves), DAYS), _at(2005, 1, 31)
    assert not held[:first].any()
    want = np.zeros(KINDS)
    if bought:
        want[FUND[bought]] = 1
    assert (held[first:] == want).all()


def test_shares_at_a_20_per_cent_swing_are_held_at_half() -> None:
    """1.26% a day either way: R10 leaves one half, the rest idle."""
    moves = _still()
    moves[:, FUND["VTI"]] = 0.0006 + 0.0126 * SAW
    moves[:, FUND["IEF"]] = 0.0003
    held = decide(_market(moves), DAYS)[-1]
    assert np.allclose(held[FUND["VTI"]], 0.5, atol=2e-3) and held.sum() == held[FUND["VTI"]]


def test_later_days_change_no_earlier_answer() -> None:
    """On wandering funds, stopped mid-month, on a month's end and the day after."""
    steps = np.random.default_rng(8).normal(0.0004, 0.008, (len(DAYS), KINDS))
    closes = _market(steps)
    whole = decide(closes, DAYS)
    assert whole.any() and (whole.sum(axis=1) <= 1 + 1e-9).all()
    end = _at(2005, 11, 30)
    for stop in (end - 7, end + 1, end + 2):
        assert np.array_equal(decide(closes[:stop], DAYS[:stop]), whole[:stop])
