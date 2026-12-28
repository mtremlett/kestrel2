"""block_own_weekly_band - the weekly 200 and 38 day rule of g1968's page (odin on ProRealCode,
17 April 2018) as two parts for weekly bars: a buy while the plain mean of the last `short` closes
is over the mean of the last `long` ones by more than `pct` per cent of it, and a sell while it is
under it by more than as much. On either line is not across it. Both are silent until `long` bars
are seen. Exact decimals, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class AverageClearOfAverage(Block):
    """Fires while the short average is clear over the long one (a buy) or clear under it."""

    def __init__(self, short: int, long: int, pct: int, under: bool = False) -> None:
        self._closes: deque[Decimal] = deque(maxlen=long)
        self._short, self._side = short, -1 if under else 1
        self._line = 100 + self._side * pct

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        long = self._closes.maxlen or 0
        if len(self._closes) < long:
            return False
        closes = list(self._closes)
        #: the two means cross-multiplied, so that nothing is divided
        gap = sum(closes[-self._short :]) * long * 100 - sum(closes) * self._short * self._line
        return gap * self._side > 0


_WEEKS_AND_BAND = {"short": DAYS_RANGE, "long": DAYS_RANGE, "pct": Param(int, 1, 50)}
WEEKLY_BAND_BLOCKS = {
    "average_clear_over_average": Spot(Kind.ENTRY, AverageClearOfAverage, _WEEKS_AND_BAND),
    "average_clear_under_average": Spot(
        Kind.EXIT, partial(AverageClearOfAverage, under=True), _WEEKS_AND_BAND
    ),
}
