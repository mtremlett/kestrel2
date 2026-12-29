"""block_own_percent_r - g594's house rule on where a close stands in its n-day range: how far up
from the lowest low to the highest high of the last n days, today's in. A buy or a sale on the day
it climbs over its level from at or under it. No reading before n days or where high and low are
alike. Exact decimals, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class RangePlaceClimbs(Block):
    """Fires on the day the close's place in its `n`-day range is first over `pct` per cent."""

    def __init__(self, n: int, pct: int) -> None:
        self._highs: deque[Decimal] = deque(maxlen=n)
        self._lows: deque[Decimal] = deque(maxlen=n)
        self._pct = pct
        self._was: bool | None = None  #: whether over `pct` the day before; None with no reading

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._highs.append(bar.high)
        self._lows.append(bar.low)
        was, self._was = self._was, None
        low, high = min(self._lows), max(self._highs)
        if len(self._highs) < (self._highs.maxlen or 0) or high == low:
            return False
        self._was = 100 * (bar.close - low) > self._pct * (high - low)
        return was is False and self._was


_SETTINGS = {"n": DAYS_RANGE, "pct": Param(int, 1, 99)}
PERCENT_R_BLOCKS = {
    "close_climbs_off_range_foot": Spot(Kind.ENTRY, RangePlaceClimbs, _SETTINGS),
    "close_climbs_into_range_top": Spot(Kind.EXIT, RangePlaceClimbs, _SETTINGS),
}
