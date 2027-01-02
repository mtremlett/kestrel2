"""block_own_calendar_weeks - Donchian's 4-Week Rule as Kaufman prints it (PDF page 216): a buy
when the high is over the highest high of the calendar weeks before; a sale on a low under their
lowest low. The weeks are whole ones, Monday to Sunday, `days` / 7 of them before this one, so
this week's earlier days are left out and a week with a holiday is a week still. Nothing fires
until the first week shown is that far back; that week counts as whole however late it began."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import Block, Kind, Param, Spot


class BeyondWeeks(Block):
    """Fires on a high over the highs of the weeks before, or, `under`, a low under their lows."""

    def __init__(self, days: int, under: bool = False) -> None:
        if days % 7:
            raise ValueError(f"days {days} is not a whole number of weeks")
        self._back, self._under = timedelta(days), under
        self._first: date | None = None  #: the Monday of the first week shown
        self._weeks: dict[date, Decimal] = {}  #: each week's high, or low, by its Monday

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        week = bar.day - timedelta(bar.day.weekday())
        self._first = self._first or week
        self._weeks = {on: p for on, p in self._weeks.items() if on >= week - self._back}
        before = [p for on, p in self._weeks.items() if on < week]
        price, best = (bar.low, min) if self._under else (bar.high, max)
        self._weeks[week] = best(price, self._weeks.get(week, price))
        if self._first > week - self._back or not before:
            return False
        return price < min(before) if self._under else price > max(before)


_WHOLE_WEEKS = {
    "days": Param(int, 7, 364)
}  #: the weeks in calendar days, so a row's warm-up counts them
CALENDAR_WEEK_BLOCKS = {
    "high_over_calendar_weeks": Spot(Kind.ENTRY, BeyondWeeks, _WHOLE_WEEKS),
    "low_under_calendar_weeks": Spot(Kind.EXIT, partial(BeyondWeeks, under=True), _WHOLE_WEEKS),
}
