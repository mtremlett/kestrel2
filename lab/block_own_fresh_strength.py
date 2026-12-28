"""block_own_fresh_strength - the old house code's fresh strength (g446), and its sale on a close
under the exponential average begun on the first close."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Kind, Param, Spot
from lab.block_cards import HouseEma
from lab.block_oscillators import RsiReader


class FreshStrength(RsiReader):
    """Fires on the first bar Wilder's `n`-bar RSI is at or over `pct`, 50 while no close has
    fallen, with the close over its `days`-bar plain average; worked out from the first bar."""

    def __init__(self, n: int, pct: int, days: int) -> None:
        super().__init__(n)
        self._pct, self._was, self._closes = pct, False, deque[Decimal](maxlen=days)

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        del holding
        rsi, closes = self.rsi.read(bar), self._closes
        closes.append(bar.close)
        over = len(closes) == closes.maxlen and bar.close * len(closes) > sum(closes)
        strong = over and rsi is not None and bool(rsi.loss) and rsi.side(self._pct) >= 0
        fresh, self._was = strong and not self._was, strong
        return fresh


class UnderHouseEma(HouseEma):
    """Fires on a close under its `n`-bar exponential average, begun on the first close."""

    def fires(self, bar: Bar) -> bool:
        """Whether the block fires on this bar, taken in."""
        return not super().fires(bar) and bar.close != self._ema


_DAYS = {"n": DAYS_RANGE, "days": DAYS_RANGE}
FRESH_STRENGTH_BLOCKS = {  #: a pct of 51 or more, so an RSI of 50 with no fall is never strong
    "house_fresh_strength": Spot(Kind.ENTRY, FreshStrength, {**_DAYS, "pct": Param(int, 51, 99)}),
    "close_under_house_ema": Spot(Kind.EXIT, UnderHouseEma, {"n": DAYS_RANGE}),
}
