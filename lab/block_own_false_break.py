"""block_own_false_break - our form of the Hikkake page (g1442): a day inside the one before it,
then a day with a lower high and a lower low closing at or over the close `n` days before it.
On the `wait` days after, the first close over the inside day's high buys; held, a close under
the lowest low from the inside day to the buying day sells. A newer pattern replaces an older,
its third day never a buying day; one seen while held is lost. The sell side waits without end,
so its floor is that of whatever close bought. Finished closes, exact decimals."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class FalseBreak(Block):
    """Fires on the buying close (or, `sell`, held, on a close under the pattern's low)."""

    def __init__(self, n: int, wait: int = 0, sell: bool = False) -> None:
        self._closes: deque[Decimal] = deque(maxlen=n)
        self._last: deque[Bar] = deque(maxlen=2)  #: the two bars before this one
        self._wait, self._sell = wait, sell
        self._level: Decimal | None = None  #: the armed pattern's inside-day high
        self._low = Decimal(0)  #: the lowest low since its inside day
        self._left = 0  #: the days it may still buy on; from a `wait` of 0, never ending
        self._floor: Decimal | None = None  #: held: the low a close under sells at

    def _pattern(self, bar: Bar) -> bool:
        """Whether this bar ends the pattern: an inside day, then a lower high and lower low
        closing at or over the close `n` days before it."""
        if len(self._last) < 2 or len(self._closes) < (self._closes.maxlen or 0):
            return False
        mother, inside = self._last
        return (
            inside.high < mother.high
            and inside.low > mother.low
            and bar.high < inside.high
            and bar.low < inside.low
            and bar.close >= self._closes[0]
        )

    def _bought(self, bar: Bar, holding: bool) -> bool:
        """Whether the bar is the armed pattern's buying close, arming one it ends."""
        if holding:
            self._level = None
            return False
        if self._pattern(bar):
            inside = self._last[-1]
            self._level, self._low, self._left = inside.high, min(inside.low, bar.low), self._wait
            return False
        if self._level is None:
            return False
        self._low, self._left = min(self._low, bar.low), self._left - 1
        if bar.close > self._level:
            self._level, self._floor = None, self._low
            return True
        if not self._left:
            self._level = None
        return False

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        sells = holding and self._floor is not None and bar.close < self._floor
        bought = self._bought(bar, holding)
        self._closes.append(bar.close)
        self._last.append(bar)
        return sells if self._sell else bought


FALSE_BREAK_BLOCKS = {
    "close_over_false_break": Spot(
        Kind.ENTRY, FalseBreak, {"n": DAYS_RANGE, "wait": Param(int, 1, 20)}
    ),
    "close_under_false_break_low": Spot(
        Kind.EXIT, partial(FalseBreak, sell=True), {"n": DAYS_RANGE}
    ),
}
