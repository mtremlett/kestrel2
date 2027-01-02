"""block_own_average_cross - Kaufman's crossings of two plain averages of closes (the Golden Cross,
and his two-average rule): a buy as the short one crosses over the long one, a sale as it crosses
under. Equal averages have not crossed, and one already over, or under, when both are first known
is no crossing. Exact decimals, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class AverageCross(Block):
    """Fires on the bar the short average crosses over the long one, or, `under`, under it."""

    def __init__(self, short: int, long: int, under: bool = False) -> None:
        self._closes: deque[Decimal] = deque(maxlen=long)
        self._short, self._side = short, -1 if under else 1
        self._last: int | None = None  #: the side last strictly on, 0 never yet, None not known

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        long = self._closes.maxlen or 0
        if len(self._closes) < long:
            return False
        closes = list(self._closes)
        #: the two means cross-multiplied, so that nothing is divided
        gap = sum(closes[-self._short :]) * long - sum(closes) * self._short
        side = (gap > 0) - (gap < 0)
        crossed = self._last is not None and side == self._side != self._last
        self._last = side or self._last or 0
        return crossed


AVERAGE_CROSS_BLOCKS = {
    name: Spot(kind, make, {"short": DAYS_RANGE, "long": DAYS_RANGE})
    for name, kind, make in (
        ("short_average_crosses_over", Kind.ENTRY, AverageCross),
        ("short_average_crosses_under", Kind.EXIT, partial(AverageCross, under=True)),
    )
}
