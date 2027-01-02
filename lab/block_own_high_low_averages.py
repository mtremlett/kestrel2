"""block_own_high_low_averages - Kaufman's averages of the highs and of the lows: a buy on a high
over the plain average of the `n` highs before, a sell on a low under that of the `n` lows before,
today's left out of both. Exact decimals, never rounded: the price times n is set by the sum."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class HighOverAverageHigh(Block):
    """Fires on a high over the average of the `n` highs before; meeting it is not over it."""

    def __init__(self, n: int) -> None:
        self._highs: deque[Decimal] = deque(maxlen=n)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        n = len(self._highs)
        fires = n == self._highs.maxlen and bar.high * n > sum(self._highs)
        self._highs.append(bar.high)
        return fires


class LowUnderAverageLow(Block):
    """Fires on a low under the average of the `n` lows before; meeting it is not under it."""

    def __init__(self, n: int) -> None:
        self._lows: deque[Decimal] = deque(maxlen=n)

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        n = len(self._lows)
        fires = n == self._lows.maxlen and bar.low * n < sum(self._lows)
        self._lows.append(bar.low)
        return fires


HIGH_LOW_AVERAGE_BLOCKS = {
    "high_over_average_high": Spot(Kind.ENTRY, HighOverAverageHigh, {"n": DAYS_RANGE}),
    "low_under_average_low": Spot(Kind.EXIT, LowUnderAverageLow, {"n": DAYS_RANGE}),
}
