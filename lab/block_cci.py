"""block_cci - the house CCI rule's buy (page g612): fires on the bar the `n`-day CCI falls
through minus `level`. The CCI is the typical price less its `n`-day average, over 0.015 times
the mean of the last `n` days' gaps, each day's gap taken against that same day's own
average (not the textbook form, which measures every day against today's). No value before
2n - 1 bars, nor with no spread: neither reads as under. Exact fractions, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from fractions import Fraction

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot

_CONSTANT = Fraction(15, 1000)


class CciFallsUnder(Block):
    """Fires when the CCI is under minus `level` now and was not (or was unknown) the bar before."""

    def __init__(self, n: int, level: Decimal) -> None:
        self._prices: deque[Fraction] = deque(maxlen=n)
        self._gaps: deque[Fraction] = deque(maxlen=n)
        self._level = Fraction(level)
        self._was_under = False

    def _under(self, bar: Bar) -> bool:
        price = Fraction(bar.high + bar.low + bar.close) / 3
        self._prices.append(price)
        n = self._prices.maxlen or 0
        if len(self._prices) < n:
            return False
        gap = price - sum(self._prices, Fraction(0)) / n
        self._gaps.append(abs(gap))
        spread = sum(self._gaps, Fraction(0))
        if len(self._gaps) < n or not spread:
            return False
        return gap * n < -self._level * _CONSTANT * spread

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        was, self._was_under = self._was_under, self._under(bar)
        return self._was_under and not was


CCI_BLOCKS = {
    "cci_falls_under": Spot(
        Kind.ENTRY, CciFallsUnder, {"n": DAYS_RANGE, "level": Param(Decimal, 0, 300)}
    ),
}
