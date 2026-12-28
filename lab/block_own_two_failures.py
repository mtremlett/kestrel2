"""block_own_two_failures - Rob Hanna's failure of bulls followed by a failure of bears (his page
of 27 February 2013): yesterday's high was over the high before it yet it closed under that day's
close, today's low is under yesterday's low yet it closed over yesterday's close, and today's
close is under the plain average of the last `n`, today's in. A tie fails each. Silent until `n`
closes and the day before yesterday are known; never while held."""

from __future__ import annotations

from collections import deque

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class BullThenBearFailure(Block):
    """Fires on a failed new high followed by a failed new low, under the `n`-day average."""

    def __init__(self, n: int) -> None:
        self._n, self._kept = n, max(n, 3)
        self._bars: deque[Bar] = deque(maxlen=self._kept)

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._bars.append(bar)
        if holding or len(self._bars) < self._kept:
            return False
        before, last = self._bars[-3], self._bars[-2]
        closes = [b.close for b in self._bars][-self._n :]
        return (
            last.high > before.high
            and last.close < before.close
            and bar.low < last.low
            and bar.close > last.close
            and bar.close * self._n < sum(closes)
        )


TWO_FAILURES_BLOCKS = {
    "bull_then_bear_failure": Spot(Kind.ENTRY, BullThenBearFailure, {"n": DAYS_RANGE}),
}
