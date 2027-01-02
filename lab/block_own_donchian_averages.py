"""block_own_donchian_averages - Donchian's 5 and 20 day averages as Kaufman prints them (PDF page
330): a buy on a close over both averages of closes by more than one average true range, a sale on
a close under either by more than one. The averages are plain ones, the true range is the plain
average of the `long` days, the first day's its high less its low, and all three are as they stood
the day before. Exact decimals: nothing is divided."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class RangeAboutAverages(Block):
    """Fires on a close a range over both averages, or, `under`, a range under either."""

    def __init__(self, short: int, long: int, under: bool = False) -> None:
        if short > long:
            raise ValueError(f"short {short} is longer than long {long}")
        self._closes: deque[Decimal] = deque(maxlen=long)
        self._ranges: deque[Decimal] = deque(maxlen=long)
        self._short, self._long, self._under = short, long, under

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires; never before `long` days stand."""
        fires = len(self._closes) == self._long and self._past(bar.close)
        last = self._closes[-1] if self._closes else bar.low  #: the first day has none
        self._ranges.append(max(bar.high, last) - min(bar.low, last))
        self._closes.append(bar.close)
        return fires

    def _past(self, close: Decimal) -> bool:
        """Whether the close is past the lines drawn from the days before it."""
        closes, side = list(self._closes), -1 if self._under else 1
        ranges = sum(self._ranges)
        past = (
            side * (close * n - sum(closes[-n:])) * self._long > ranges * n
            for n in (self._short, self._long)
        )
        return any(past) if self._under else all(past)


DONCHIAN_AVERAGE_BLOCKS = {
    name: Spot(kind, make, {"short": DAYS_RANGE, "long": DAYS_RANGE})
    for name, kind, make in (
        ("close_a_range_over_both_averages", Kind.ENTRY, RangeAboutAverages),
        (
            "close_a_range_under_either_average",
            Kind.EXIT,
            partial(RangeAboutAverages, under=True),
        ),
    )
}
