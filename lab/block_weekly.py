"""block_weekly - a line's weekly bars made from its daily ones, for the researched rules that
read weeks: a week is given only once a day of a later week is seen, so the running week is
never read and a week cut short by a holiday is still whole."""

from __future__ import annotations

from collections.abc import Sequence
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


def closed_weeks(days: Sequence[Bar]) -> tuple[Bar, ...]:
    """Takes in a line's daily bars in day order: its closed weeks, the last, still running
    one (no day of a later week seen) left out, so adding later days never changes one given."""
    weeks = [_week(list(group)) for _, group in groupby(days, key=_week_of)]
    return tuple(weeks[:-1])
