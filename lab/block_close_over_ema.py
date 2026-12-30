"""block_close_over_ema - a close over its exponential average, or over a band above it, in a file
of its own: a row naming it is frozen under this file, not under the whole trend family and the
block files that family takes (`lab.card_freeze`)."""

from __future__ import annotations

from decimal import Decimal

from desk.store import Bar
from desk.strategy import ZERO, _Exponential, _Wilder
from lab.block_base import Block


class _TrueRange:
    """Wilder's `n`-bar average of the true range: each bar's high less its low, or further
    from the close before; None until its first `n` bars are seen."""

    def __init__(self, n: int) -> None:
        self._range = _Wilder(n)
        self._last: Decimal | None = None

    def add(self, bar: Bar) -> Decimal | None:
        """Takes in the bar; the average true range, this bar's included."""
        spread = bar.high - bar.low
        if self._last is not None:
            spread = max(spread, abs(bar.high - self._last), abs(bar.low - self._last))
        self._last = bar.close
        return self._range.add(spread)


class CloseOverEma(Block):
    """Fires on a close over its `n`-bar exponential average plus `mult` of Wilder's `atr`-bar
    average true range, this bar's included, not before both are seeded: Keltner's upper band
    as it is drawn today; at `mult` 0, the average itself. A close on the band is not over."""

    def __init__(self, n: int, atr: int = 1, mult: Decimal = ZERO) -> None:
        self._ema, self._range, self._mult = _Exponential(n), _TrueRange(atr), mult

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        ema, width = self._ema.add(bar.close), self._range.add(bar)
        return ema is not None and width is not None and bar.close > ema + self._mult * width
