"""block_own_gaps - Rob Hanna's two up gaps left unfilled at a high (his page of 5 November
2019): fires at a close when that day's low and the day before's each stayed over the close
before it, and the close is the highest of the last `n`, its own in, an equal one counting.
Silent before `n` closes are known, and never while held."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class TwoUnfilledGapsAtHigh(Block):
    """Fires on the second of two up gaps in a row left unfilled, at an `n`-day high close."""

    def __init__(self, n: int) -> None:
        self._closes: deque[Decimal] = deque(maxlen=n)
        self._lows: deque[Decimal] = deque(maxlen=2)  #: the last two days' lows

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        closes, lows = self._closes, self._lows
        gaps = len(closes) >= 2 and lows[-1] > closes[-2] and bar.low > closes[-1]
        closes.append(bar.close)
        lows.append(bar.low)
        known = len(closes) == closes.maxlen
        return gaps and known and not holding and bar.close >= max(closes)


GAPS_BLOCKS = {
    "two_unfilled_gaps_at_high": Spot(Kind.ENTRY, TwoUnfilledGapsAtHigh, {"n": DAYS_RANGE}),
}
