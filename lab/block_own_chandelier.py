"""block_own_chandelier - the old house code's chandelier exit: a sell on a close under the
highest high of the last `n` bars, today's in, less `k` times the plain mean of the last `n` true
ranges. A true range is the bar's high less its low, each widened to the close before, so it needs
two bars: the first `n` bars are silent and it reads from bar n + 1. Days before a buy count, as
the old code counted them. Exact fractions, never rounded."""

from __future__ import annotations

from collections import deque
from fractions import Fraction

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class UnderChandelier(Block):
    """Fires on a close under the `n`-bar highest high less `k` mean true ranges."""

    def __init__(self, n: int, k: int) -> None:
        self._highs: deque[Fraction] = deque(maxlen=n)
        self._ranges: deque[Fraction] = deque(maxlen=n)
        self._n, self._k = n, k
        self._last: Fraction | None = None  #: the close before, for the true range

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        high, low, close = Fraction(bar.high), Fraction(bar.low), Fraction(bar.close)
        self._highs.append(high)
        if self._last is not None:
            self._ranges.append(max(high, self._last) - min(low, self._last))
        self._last = close
        if len(self._ranges) < self._n:
            return False
        return close < max(self._highs) - self._k * sum(self._ranges) / self._n


CHANDELIER_BLOCKS = {
    "under_chandelier": Spot(Kind.EXIT, UnderChandelier, {"n": DAYS_RANGE, "k": Param(int, 1, 10)}),
}
