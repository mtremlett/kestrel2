"""Weekly bars from the daily ones, given only once a week has closed."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from desk.store_parts import Bar
from lab import block_weekly


def _bar(day: date, o: str, h: str, low: str, c: str, v: int) -> Bar:
    return Bar(day, Decimal(o), Decimal(h), Decimal(low), Decimal(c), v)


FULL = [
    _bar(date(2026, 3, 23), "10", "11", "9", "10.5", 100),
    _bar(date(2026, 3, 24), "10.5", "12", "10", "11", 100),
    _bar(date(2026, 3, 25), "11", "11.5", "8", "9", 100),
    _bar(date(2026, 3, 26), "9", "10", "9", "9.5", 100),
    _bar(date(2026, 3, 27), "9.5", "10", "9", "10", 100),
]
SHORT = [  # Good Friday, 3 April 2026, closed
    _bar(date(2026, 3, 30), "10", "13", "10", "12", 200),
    _bar(date(2026, 3, 31), "12", "12", "11", "11", 200),
    _bar(date(2026, 4, 1), "11", "14", "11", "13", 200),
    _bar(date(2026, 4, 2), "13", "13", "12", "12.5", 200),
]
OPEN = [
    _bar(date(2026, 4, 7), "12.5", "15", "12", "14", 300),
    _bar(date(2026, 4, 8), "14", "16", "14", "15", 300),
]
WILD = [
    _bar(date(2026, 4, 9), "99", "999", "1", "500", 9),
    _bar(date(2026, 4, 13), "1", "2", "1", "1", 1),
]
WEEK_ONE = _bar(date(2026, 3, 27), "10", "12", "8", "10", 500)
WEEK_TWO = _bar(date(2026, 4, 2), "10", "14", "10", "12.5", 800)


def test_a_week_is_made_from_its_days_and_given_only_once_it_has_closed() -> None:
    """A full week on its Friday, with its figures by hand, and the running week never."""
    assert tuple(block_weekly.weeks(FULL[:4])) == ()
    assert tuple(block_weekly.weeks(FULL)) == (WEEK_ONE,)


def test_weeks_are_made_from_daily_bars_only_once_closed_a_holiday_week_whole() -> None:
    """A Good Friday week whole, given only once a later day is seen; every prefix of the days
    gives a prefix of the weeks, so later days, however wild, change no week already given."""
    assert tuple(block_weekly.weeks(FULL + SHORT)) == (WEEK_ONE,)
    assert tuple(block_weekly.weeks(FULL + SHORT + OPEN[:1])) == (WEEK_ONE, WEEK_TWO)
    assert tuple(block_weekly.weeks(FULL + SHORT + OPEN)) == (WEEK_ONE, WEEK_TWO)
    days = FULL + SHORT + OPEN + WILD
    every = block_weekly.weeks(days)
    assert every[:2] == (WEEK_ONE, WEEK_TWO) and len(every) == 3
    for n in range(len(days) + 1):
        given = block_weekly.weeks(days[:n])
        assert given == every[: len(given)]
