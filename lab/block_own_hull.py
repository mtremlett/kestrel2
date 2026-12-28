"""block_own_hull - Alan Hull's average, its turns the signals (g1355): each weighted average gives
today its full length as weight and the oldest day one; twice the n // 2-day one less the n-day
one, on closes, then the isqrt(n)-day one of that. Its direction is up when it rose today, down
when it fell, else as before, none until it has moved; a buy on a turn up from down, a sell on a
turn down from up. Exact fractions throughout, never rounded."""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from fractions import Fraction
from math import isqrt

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


def _weighted(values: Sequence[Fraction], k: int) -> Fraction:
    """The k-day weighted average of the last k values: today weighed k, the oldest 1."""
    tail = list(values)[-k:]
    return sum((w * v for w, v in enumerate(tail, 1)), Fraction(0)) / (k * (k + 1) // 2)


class HullTurn(Block):
    """Fires on the day the `n`-day Hull average turns up (a buy) or turns down (a sell)."""

    def __init__(self, n: int, up: bool) -> None:
        self._closes: deque[Fraction] = deque(maxlen=n)
        self._raws: deque[Fraction] = deque(maxlen=isqrt(n))
        self._n, self._up = n, up
        self._hull: Fraction | None = None
        self._rising: bool | None = None

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(Fraction(bar.close))
        if len(self._closes) < self._n:
            return False
        half, whole = _weighted(self._closes, self._n // 2), _weighted(self._closes, self._n)
        self._raws.append(2 * half - whole)
        if len(self._raws) < isqrt(self._n):
            return False
        last, self._hull = self._hull, _weighted(self._raws, isqrt(self._n))
        if last is None or self._hull == last:
            return False
        was, self._rising = self._rising, self._hull > last
        return was is not None and was != self._rising and self._rising == self._up


HULL_BLOCKS = {
    "hull_turns_up": Spot(Kind.ENTRY, lambda n: HullTurn(n, up=True), {"n": DAYS_RANGE}),
    "hull_turns_down": Spot(Kind.EXIT, lambda n: HullTurn(n, up=False), {"n": DAYS_RANGE}),
}
