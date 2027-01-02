"""block_own_luk_pullback - the desk's reading of a pullback buy after Martin Luk, not his own
rule. The buy: at a close, the 9-day exponential average over the 21-day, that over the 50-day,
the 9-day higher than the day before, the close over the 50 and 150-day ones, a low no more than 5
per cent under the close, and a low under the `n`-day average with a close over it. Leaning on
the 21-day, also no low under it since the latest 20-day high (a high over each of the 19 before),
that day itself buying nothing. Every average begins as the plain mean of its first closes.
The sale is the rows' `close_under_ema` at 9. The page's other sale, a close under the signal
day's low, needs no part: that low is under the signal day's 9-day average, which cannot fall
while held, so such a close is already under the average. Selling a third into strength and
sizing by risk are left out."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from desk.strategy import _Exponential
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

FAST, SLOW = 9, 21  #: the two averages a dip may lean on
MIDDLE, LONG = 50, 150  #: the averages of the rise behind them
HIGH_DAYS = 19  #: the highs before a day's own that it must beat to be a 20-day high


class LukPullback(Block):
    """Fires on a dip under the `n`-day average closed back over it, in a rising stack."""

    def __init__(self, n: int) -> None:
        self._lean = n
        self._averages = {days: _Exponential(days) for days in {FAST, SLOW, MIDDLE, LONG, n}}
        self._highs: deque[Decimal] = deque(maxlen=HIGH_DAYS)
        self._dipped = True  #: a low under the slow average since the high, or no high seen yet
        self._fast_before: Decimal | None = None

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        now = {days: average.add(bar.close) for days, average in self._averages.items()}
        fresh = len(self._highs) == HIGH_DAYS and bar.high > max(self._highs)
        self._highs.append(bar.high)
        first = not (self._dipped or fresh)
        fast, slow, lean = now[FAST], now[SLOW], now[self._lean]
        middle, long = now[MIDDLE], now[LONG]
        self._dipped = not fresh and (self._dipped or (slow is not None and bar.low < slow))
        before, self._fast_before = self._fast_before, fast
        if fast is None or slow is None or middle is None or long is None:
            return False
        if lean is None or before is None:
            return False
        rising = fast > slow > middle and fast > before and bar.close > max(middle, long)
        reclaimed = bar.low < lean < bar.close and bar.low * 100 >= bar.close * 95
        return rising and reclaimed and (self._lean != SLOW or first)


LUK_PULLBACK_BLOCKS = {
    "luk_pullback": Spot(Kind.ENTRY, LukPullback, {"n": DAYS_RANGE}),
}
