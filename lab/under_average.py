"""under_average - g622's house rule: a buy on the first close more than `pct` per cent under the
`n`-day exponential average, and a sale on a close at or over it. The average starts on the first
close shown and has the bar's own close in. A close already under the bar before is no first one,
and no buy is made while held. Its parts join the one list by lab.block_own_under_average."""

from __future__ import annotations

from decimal import Decimal

from desk.store import Bar
from lab.block_base import Block


class _FromAverage(Block):
    """The exponential average begun on the first close, two parts in `n` + 1 of each new one."""

    def __init__(self, n: int) -> None:
        self._n = n
        self._average: Decimal | None = None

    def _take(self, close: Decimal) -> Decimal:
        """The average with this close in."""
        before = close if self._average is None else self._average
        self._average = before + (close - before) * 2 / (self._n + 1)
        return self._average


class FirstCloseUnderAverage(_FromAverage):
    """Fires on a close more than `pct` per cent under the average, the one before not so."""

    def __init__(self, n: int, pct: Decimal) -> None:
        super().__init__(n)
        self._line = 100 - pct
        self._under = False  #: whether the close before was that far under

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        was, self._under = self._under, bar.close * 100 < self._take(bar.close) * self._line
        return self._under and not was and not holding


class CloseBackAtAverage(_FromAverage):
    """Fires on a close at or over the average."""

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        return bar.close >= self._take(bar.close)
