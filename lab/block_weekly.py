"""block_weekly - a line's weekly bars made from its daily ones, for the researched rules that
read weeks: a week is given on its Friday, or, its Friday a holiday, once a day of a later week
is seen, so the running week is never read and a week cut short by a holiday is still whole."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from datetime import date
from itertools import groupby

from desk.store import Bar


def _week_of(bar: Bar) -> tuple[int, int]:
    """The ISO year and week a daily bar falls in."""
    year, week, _ = bar.day.isocalendar()
    return year, week


def _week(days: Sequence[Bar]) -> Bar:
    """One week's daily bars, in day order, as one bar dated its last trading day."""
    return Bar(
        days[-1].day,
        days[0].open,
        max(day.high for day in days),
        min(day.low for day in days),
        days[-1].close,
        sum(day.volume for day in days),
    )


_FRIDAY = 4


def weeks(days: Sequence[Bar]) -> tuple[Bar, ...]:
    """Takes in a line's daily bars in day order: its closed weeks, the last left out while it
    runs (no Friday and no day of a later week seen), so later days never change one given."""
    made = [_week(list(group)) for _, group in groupby(days, key=_week_of)]
    if made and made[-1].day.weekday() != _FRIDAY:
        made.pop()
    return tuple(made)


def given(days: Sequence[Bar]) -> tuple[tuple[date, Bar], ...]:
    """Each closed week with the day it is first given on: its Friday, or, its Friday a holiday,
    the next day seen, after whose close alone it may be decided on."""
    seen = [bar.day for bar in days]
    return tuple(
        (week.day if week.day.weekday() == _FRIDAY else seen[bisect_right(seen, week.day)], week)
        for week in weeks(days)
    )
