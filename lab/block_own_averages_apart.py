"""block_own_averages_apart - RP109's page as two parts for weekly bars: a buy while the plain
mean of the last `short` closes is under that of the last `long`, a sale once it is level or over.
Both are silent until `long` bars are seen. Exact decimals, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class AveragesApart(Block):
    """Fires while the short average is under the long one, or, `back`, while it is not."""

    def __init__(self, short: int, long: int, back: bool = False) -> None:
        self._closes: deque[Decimal] = deque(maxlen=long)
        self._short, self._back = short, back

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        long = self._closes.maxlen or 0
        if len(self._closes) < long:
            return False
        closes = list(self._closes)
        #: the two means cross-multiplied, so that nothing is divided
        under = sum(closes[-self._short :]) * long < sum(closes) * self._short
        return under != self._back


_TWO_LENGTHS = {"short": DAYS_RANGE, "long": DAYS_RANGE}
AVERAGES_APART_BLOCKS = {
    "short_average_under_long": Spot(Kind.ENTRY, AveragesApart, _TWO_LENGTHS),
    "short_average_back_to_long": Spot(Kind.EXIT, partial(AveragesApart, back=True), _TWO_LENGTHS),
}
