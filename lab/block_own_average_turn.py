"""block_own_average_turn - Kaufman's single trend, by the direction of its trendline: a buy while
the plain average of the last `days` closes, today's in, is over yesterday's, a sale while it is
under. The two averages share all but two closes, so it rises exactly when today's close is over
that of `days` days ago: nothing is divided. There is no yesterday's average till `days` + 1
closes are seen, and an average that stands still fires neither."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class AverageTurns(Block):
    """Fires on each bar the average of `days` closes rose, or, `falling`, fell."""

    def __init__(self, days: int, falling: bool = False) -> None:
        self._closes: deque[Decimal] = deque(maxlen=days + 1)
        self._side = -1 if falling else 1

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        if len(self._closes) != self._closes.maxlen:
            return False
        return self._side * (self._closes[-1] - self._closes[0]) > 0


AVERAGE_TURN_BLOCKS = {
    name: Spot(kind, make, {"days": DAYS_RANGE})
    for name, kind, make in (
        ("average_rises", Kind.ENTRY, AverageTurns),
        ("average_falls", Kind.EXIT, partial(AverageTurns, falling=True)),
    )
}
