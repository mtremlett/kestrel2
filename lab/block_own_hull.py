"""block_own_hull - our 20-day form of the Hull average's turning points (g1355, Alan Hull's page).
WMA is the linearly weighted average, today weighted `n` down to 1. Raw is twice the WMA of half
`n`, whole part, less the WMA of `n`, from bar `n`; the average is the WMA of the last root-of-`n`
raws, whole part. Its direction is up when today's is over yesterday's, down when under, else as
before, none till it has moved once. A turn up is up today after down yesterday, a turn down the
reverse: the first is bar `n` + root `n`, at the soonest. Exact fractions, so a level stretch is
level."""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from fractions import Fraction
from functools import partial
from math import isqrt

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


def _wma(values: Sequence[Fraction]) -> Fraction:
    """The linearly weighted average of these, oldest first, the newest weighted most."""
    weights = range(1, len(values) + 1)
    return sum((w * v for w, v in zip(weights, values, strict=True)), Fraction(0)) / sum(weights)


class HullTurn(Block):
    """Fires on the day the average of the closes turns up, or (`down`) turns down."""

    def __init__(self, n: int, down: bool = False) -> None:
        self._half, self._down = n // 2, down
        self._closes: deque[Fraction] = deque(maxlen=n)
        self._raws: deque[Fraction] = deque(maxlen=isqrt(n))
        self._average: Fraction | None = None  #: yesterday's average
        self._up: bool | None = None  #: the direction; none till the average has moved once

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the average turns the way this block waits for."""
        self._closes.append(Fraction(bar.close))
        if len(self._closes) < (self._closes.maxlen or 0):
            return False
        window = list(self._closes)
        self._raws.append(2 * _wma(window[-self._half :]) - _wma(window))
        if len(self._raws) < (self._raws.maxlen or 0):
            return False
        average, before, was = _wma(list(self._raws)), self._average, self._up
        self._average = average
        if before is not None and average != before:
            self._up = average > before
        return was is not None and self._up is not was and self._up is not self._down


_N = {"n": DAYS_RANGE}
HULL_BLOCKS = {
    "hull_average_turns_up": Spot(Kind.ENTRY, HullTurn, _N),
    "hull_average_turns_down": Spot(Kind.EXIT, partial(HullTurn, down=True), _N),
}
