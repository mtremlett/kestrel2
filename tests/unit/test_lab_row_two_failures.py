"""Hanna's failed new high then failed new low: the part alone, on days with known answers."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab.block_own import own_parts
from lab.block_own_two_failures import TWO_FAILURES_BLOCKS

Day = tuple[float, float, float]  #: high, low, close


def _fires(days: list[Day], held: bool = False) -> bool:
    """Whether the part, shown these days, fires at the last."""
    part = TWO_FAILURES_BLOCKS["bull_then_bear_failure"].make(10)
    said = False
    for n, day in enumerate(days):
        high, low, close = (Decimal(str(price)) for price in day)
        on = date(2018, 1, 8) + timedelta(n)
        said = part.see(Bar(on, close, high, low, close, 1000), held)
    return said


def test_a_failed_new_low_the_day_after_a_failed_new_high_fires_under_the_ten_day_average() -> None:
    """Fires once; a tie, a held position, a close over the average or too few closes do not."""
    assert TWO_FAILURES_BLOCKS.keys() <= own_parts().keys(), "the walk finds no part of its own"
    first: Day = (118.6, 117.8, 118.0)
    bull, bear = (118.9, 117.3, 117.5), (118.0, 116.9, 117.8)
    lead: list[Day] = [(121.3, 120.7, 121.0)] * 7
    assert _fires([*lead, first, bull, bear])
    assert not _fires([*lead, first, bull, bear], held=True)
    assert not _fires([*lead[1:], first, bull, bear]), "nine closes are no ten-day average"
    for second, third in [
        ((118.6, 117.3, 117.5), bear),  #: the high only level with the day before
        ((118.9, 117.3, 118.0), (118.6, 116.9, 118.2)),  #: the first close only level
        (bull, (118.0, 117.3, 117.8)),  #: the low only level
        (bull, (118.0, 116.9, 117.5)),  #: the second close only level
    ]:
        assert not _fires([*lead, first, second, third])
    low: list[Day] = [(c + 0.3, c - 0.3, c) for c in (113.0, 121.0, *[117.5] * 5)]
    assert _fires([*low, first, bull, bear]), "under its mean of ten closes"
    assert not _fires([*[(117.3, 116.7, 117.0)] * 7, first, bull, bear]), "over the average"
