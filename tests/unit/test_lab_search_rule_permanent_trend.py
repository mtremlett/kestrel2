"""F1 of the frozen strategy list, on made-up markets worked out by hand."""

from __future__ import annotations

from datetime import date

import numpy as np

from desk import venues
from lab.judge_strategies import KINDS, Grid
from lab.search_rule_permanent_trend import decide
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


def test_a_quarter_in_each_while_all_three_rise_and_golds_goes_idle_when_it_falls() -> None:
    """Everything rises 0.1% a day; gold loses 1% a day after October 2005. A quarter each in VTI,
    TLT and GLD from the tenth month end, gold's idle from November's, the others unmoved."""
    moves = _still() + 0.001
    gold, tenth, october, november = (
        FUND["GLD"],
        _at(2004, 10, 29),
        _at(2005, 10, 31),
        _at(2005, 11, 30),
    )
    moves[october + 1 :, gold] = -0.01
    held, three = decide(_market(moves), DAYS), [FUND["VTI"], FUND["TLT"], gold]
    assert not held[:tenth].any()
    assert (held[tenth:november, three] == 0.25).all() and (held[november:, gold] == 0).all()
    assert (held[november:, three[:2]] == 0.25).all()
    assert (
        held[tenth:].sum(axis=1) == np.where(np.arange(tenth, len(DAYS)) < november, 0.75, 0.5)
    ).all()


def test_all_idle_when_all_three_fall_or_stand_at_their_average_whatever_the_rest_do() -> None:
    """Flat is not above; the seven other funds, rising, are never bought."""
    moves = _still() + 0.001
    moves[:, [FUND["VTI"], FUND["GLD"]]] = -0.001
    moves[:, FUND["TLT"]] = 0
    assert not decide(_market(moves), DAYS).any()


def test_later_days_change_no_earlier_answer() -> None:
    """On wandering funds, stopped mid-month, on a month's end and the day after."""
    steps = np.random.default_rng(1).normal(0.0004, 0.008, (len(DAYS), KINDS))
    closes = _market(steps)
    whole = decide(closes, DAYS)
    assert whole.any() and (whole.sum(axis=1) <= 1 + 1e-9).all()
    end = _at(2005, 11, 30)
    for stop in (end - 7, end + 1, end + 2):
        assert np.array_equal(decide(closes[:stop], DAYS[:stop]), whole[:stop])
