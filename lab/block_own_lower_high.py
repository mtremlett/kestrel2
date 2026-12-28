"""block_own_lower_high - our form of g1346's Dow pivots, never the author's rule. A swing high is
a high over each of the `side` highs before and after it, a swing low the mirror, each known at
the `side`th close after it. While, as known at the close before, the last swing high is under the
one before and the last swing low under the one before, a close over that high buys, each swing
high once. The sell: `n` sessions held. Exact decimals, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class CloseOverLowerHigh(Block):
    """Fires, flat, on a close over the last swing high, unused, while highs and lows both fall."""

    def __init__(self, side: int) -> None:
        self._bars: deque[Bar] = deque(maxlen=2 * side + 1)
        self._highs: list[Decimal] = []  #: the last two swing highs known, the newest last
        self._lows: list[Decimal] = []
        self._used = False  #: whether the last swing high has been bought

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        falls = len(self._highs) == len(self._lows) == 2 and self._lows[0] > self._lows[1]
        falls = falls and self._highs[0] > self._highs[1]
        fired = falls and not holding and not self._used and bar.close > self._highs[-1]
        self._used |= fired
        self._bars.append(bar)
        if len(self._bars) == self._bars.maxlen:
            half = len(self._bars) // 2
            mid, others = self._bars[half], [b for n, b in enumerate(self._bars) if n != half]
            if all(mid.high > other.high for other in others):
                self._highs, self._used = [*self._highs[-1:], mid.high], False
            if all(mid.low < other.low for other in others):
                self._lows = [*self._lows[-1:], mid.low]
        return fired


class HeldSessions(Block):
    """Fires on the `n`th close seen held in a row; a flat close starts the count again. Not
    lab.blocks' TimeStop: that file loads this one as it is made, and block_base marks every
    frozen row (lab.card_freeze), so neither can give it."""

    def __init__(self, n: int) -> None:
        self._held: deque[Bar] = deque(maxlen=n)  #: the bars seen held since the last flat one

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the position has now been held `n` sessions."""
        if not holding:
            self._held.clear()
            return False
        self._held.append(bar)
        return len(self._held) == self._held.maxlen


LOWER_HIGH_BLOCKS = {
    "close_over_lower_high": Spot(Kind.ENTRY, CloseOverLowerHigh, {"side": Param(int, 1, 20)}),
    "held_since_lower_high": Spot(Kind.EXIT, HeldSessions, {"n": DAYS_RANGE}),
}
