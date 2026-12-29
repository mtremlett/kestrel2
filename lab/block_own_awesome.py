"""block_own_awesome - g3323's awesome oscillator: the plain average of the last `short` days'
middles (half way from low to high) against that of the last `long`. A buy while it is over, a
sell while it is under, level neither; silent till `long` days are seen. Exact decimals."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class MiddlesCross(Block):
    """Fires while the short average is over the long one (the buy), or, `sell`, under it."""

    def __init__(self, short: int, long: int, sell: bool) -> None:
        self._short, self._side = short, -1 if sell else 1
        self._sums: deque[Decimal] = deque(maxlen=long)  #: high plus low, twice each middle

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        sums = self._sums
        sums.append(bar.high + bar.low)
        if len(sums) != sums.maxlen:
            return False
        # each sum times the other's count, so no average is ever divided out and rounded
        lead = sum(list(sums)[-self._short :]) * len(sums) - sum(sums) * self._short
        return self._side * lead > 0


_SHORT_AND_LONG = {"short": DAYS_RANGE, "long": DAYS_RANGE}
AWESOME_BLOCKS = {
    "short_middles_over_long": Spot(Kind.ENTRY, partial(MiddlesCross, sell=False), _SHORT_AND_LONG),
    "short_middles_under_long": Spot(Kind.EXIT, partial(MiddlesCross, sell=True), _SHORT_AND_LONG),
}
