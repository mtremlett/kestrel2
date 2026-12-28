"""block_own_near_high - the old house code's switch on the year's high (g723): H is the highest
high of the last `n` bars, today's in. The buy fires on a close at or over 100 - `pct` hundredths
of H; the sell on a close under 100 - `pct` hundredths of it. Both are silent until `n` bars are
seen. Exact decimals, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class CloseNearHigh(Block):
    """Fires on a close within `pct` per cent of the `n`-bar high (a buy) or further under it."""

    def __init__(self, n: int, pct: int, under: bool) -> None:
        self._highs: deque[Decimal] = deque(maxlen=n)
        self._share, self._under = Decimal(100 - pct) / 100, under

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._highs.append(bar.high)
        if len(self._highs) < (self._highs.maxlen or 0):
            return False
        near = bar.close >= self._share * max(self._highs)
        return near != self._under


_NEAR = {"n": DAYS_RANGE, "pct": Param(int, 1, 50)}  #: both switches' settings
NEAR_HIGH_BLOCKS = {
    "close_near_year_high": Spot(Kind.ENTRY, partial(CloseNearHigh, under=False), _NEAR),
    "close_far_under_year_high": Spot(Kind.EXIT, partial(CloseNearHigh, under=True), _NEAR),
}
