"""block_own_ahead_of_crowd - Kaufman's trend difference, in a file of its own: a buy while the
short average of closes less the long one is over the average of that difference on the days before,
a sale while it is under. A state, not a crossing: equal does neither. Whole sums, never divided."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class TrendDifference(Block):
    """Fires while today's difference is over its average to yesterday, or, `under`, under it."""

    def __init__(self, short: int, long: int, signal: int, under: bool = False) -> None:
        self._closes: deque[Decimal] = deque(maxlen=long)
        self._before: deque[Decimal] = deque(maxlen=signal)  #: earlier differences, scaled
        self._short, self._side = short, -1 if under else 1

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        long = self._closes.maxlen or 0
        if len(self._closes) < long:
            return False
        closes = list(self._closes)
        #: the difference of the two averages times both lengths
        today = sum(closes[-self._short :], Decimal(0)) * long - sum(closes) * self._short
        fires = False
        if len(self._before) == self._before.maxlen:
            gap = today * len(self._before) - sum(self._before)
            fires = gap * self._side > 0
        self._before.append(today)
        return fires


AHEAD_OF_CROWD_BLOCKS = {
    name: Spot(kind, make, {"short": DAYS_RANGE, "long": DAYS_RANGE, "signal": DAYS_RANGE})
    for name, kind, make in (
        ("trend_difference_over_average", Kind.ENTRY, TrendDifference),
        ("trend_difference_under_average", Kind.EXIT, partial(TrendDifference, under=True)),
    )
}
