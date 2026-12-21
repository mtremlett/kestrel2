"""F2 of the frozen strategy list, on made-up markets worked out by hand."""

from __future__ import annotations

from datetime import date

import numpy as np

from desk import venues
from lab.judge_strategies import KINDS, Grid
from lab.search_rule_winter import decide
from lab.search_sums import FUND, Shares

DAYS = venues.sessions("US", date(2004, 1, 2), date(2014, 1, 15))  #: stops mid-month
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


def test_ten_winters_are_held_from_octobers_last_session_to_aprils_and_braked() -> None:
    """The pair moves 1.26% a day together, a 20% swing, so 25% each in winter, the hand's own
    calendar saying when; nothing all summer nor before the brake's first look."""
    moves = _still()
    moves[:, [FUND["VTI"], FUND["EWU"]]] = (SAW * 0.0126)[:, None]
    held, winter = decide(_market(moves), DAYS), np.zeros(len(DAYS), dtype=np.bool_)
    for year in range(2004, 2014):
        begins = max(d for d in DAYS if (d.year, d.month) == (year, 10))
        ends = [d for d in DAYS if (d.year, d.month) == (year + 1, 4)]
        winter |= np.array([begins <= d and (not ends or d < ends[-1]) for d in DAYS])
    assert winter.sum() > 1100
    assert np.allclose(held[winter][:, [FUND["VTI"], FUND["EWU"]]], 0.25, atol=1e-3)
    assert not held[~winter].any() and np.allclose(held[winter].sum(axis=1), 0.5, atol=2e-3)


def test_a_calm_winter_is_held_whole_and_nothing_else_is_ever_bought() -> None:
    """Half and half, not lifted over the whole, while the other funds rise."""
    moves = _still() + 0.001
    held = decide(_market(moves), DAYS)[_at(2005, 1, 14)]
    assert held[FUND["VTI"]] == held[FUND["EWU"]] == 0.5 and held.sum() == 1


def test_later_days_change_no_earlier_answer() -> None:
    """On wandering funds, stopped mid-month, on a month's end and the day after."""
    steps = np.random.default_rng(2).normal(0.0004, 0.008, (len(DAYS), KINDS))
    closes = _market(steps)
    whole = decide(closes, DAYS)
    assert whole.any() and (whole.sum(axis=1) <= 1 + 1e-9).all()
    end = _at(2005, 11, 30)
    for stop in (end - 7, end + 1, end + 2):
        assert np.array_equal(decide(closes[:stop], DAYS[:stop]), whole[:stop])
