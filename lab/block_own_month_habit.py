"""block_own_month_habit - our form of thinkorswim's seasonal trading after Perry Kaufman (g2206):
a buy after a month that seldom rose in the `years` before it, a sell after one that often did.
A month rose when its last close is over the last close of the month before; equal is no rise. On a
month's first bar the month just ended is asked, by the same month of each of the `years` before
its own, whose rise or fall is not counted. Seldom is at most `pct` per cent of them, often at
least. Nothing fires on the first `wait` bars, nor while any of those years is not known. A `pct`
that is no whole number of the years is refused, and so is a `wait` that is not the sessions the
years need, so no setting can be moved and leave the rule as it was. Four years is thin proof."""

from __future__ import annotations

from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import Block, Kind, Param, Spot

_MONTH = 21  #: a month's sessions, by which `wait` is counted


def _wait(years: int) -> int:
    """The bars on which nothing is asked: a month of sessions for each month end needed, those of
    the years and the one before them, and one bar more."""
    return (12 * years + 1) * _MONTH + 1


class MonthHabit(Block):
    """Fires on the first bar after a month that seldom rose, or (`often`) after one that did."""

    def __init__(self, years: int, pct: int, wait: int, often: bool = False) -> None:
        self._count, part = divmod(years * pct, 100)
        if part:
            raise ValueError(f"pct {pct} of {years} years is no whole number of them")
        if wait != _wait(years):
            raise ValueError(f"wait {wait}: {years} years of month ends need {_wait(years)}")
        self._years, self._wait, self._often = years, wait, often
        self._seen = 0
        self._last: tuple[int, Decimal] | None = None  #: the last bar's month, counted, and close
        self._ends: dict[int, Decimal] = {}  #: each month ended and its last close
        self._rose: dict[int, bool] = {}  #: each whose month before is known, and whether it rose

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the month just ended has the habit this block waits for."""
        self._seen += 1
        month, last = 12 * bar.day.year + bar.day.month, self._last
        self._last = (month, bar.close)
        if last is None or last[0] == month:
            return False
        ended, close = last
        self._ends[ended] = close
        if (before := self._ends.get(ended - 1)) is not None:
            self._rose[ended] = close > before
        years = [ended - 12 * n for n in range(1, self._years + 1)]
        if self._seen <= self._wait or not self._rose.keys() >= set(years):
            return False
        rises = sum(self._rose[year] for year in years)
        return rises >= self._count if self._often else rises <= self._count


_HABIT = {"years": Param(int, 1, 20), "pct": Param(int, 0, 100)}
_HABIT["wait"] = Param(int, _wait(1), _wait(20))
MONTH_HABIT_BLOCKS = {
    "month_seldom_rose": Spot(Kind.ENTRY, MonthHabit, _HABIT),
    "month_often_rose": Spot(Kind.EXIT, partial(MonthHabit, often=True), _HABIT),
}
