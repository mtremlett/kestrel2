"""block_own_vigor - Ehlers' Relative Vigor Index as Kaufman prints it: each day's close less
open, and its high less low, weighted over four days as 1, 2, 2, 1 (today first); the index is the
sum of the first over `days` days over that of the second; its signal is the index weighted over
four days the same way. A buy as the index crosses over its signal, a sale as it crosses under.
Equal has not crossed, and one already over, or under, when both are first known is no crossing.
`days` days with no range give no reading. Exact fractions, never rounded."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from fractions import Fraction
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

WEIGHTS = (1, 2, 2, 1)  #: over four days, the same read from either end


def _weighted(values: Iterable[Fraction]) -> Fraction:
    return sum((w * v for w, v in zip(WEIGHTS, values, strict=True)), Fraction(0)) / sum(WEIGHTS)


class VigorCross(Block):
    """Fires on the bar the index crosses over its signal, or, `under`, under it."""

    def __init__(self, days: int, under: bool = False) -> None:
        self._days: deque[tuple[Fraction, Fraction]] = deque(maxlen=len(WEIGHTS))
        self._bodies: deque[Fraction] = deque(maxlen=days)
        self._ranges: deque[Fraction] = deque(maxlen=days)
        self._indexes: deque[Fraction] = deque(maxlen=len(WEIGHTS))
        self._side = -1 if under else 1
        self._last: int | None = None  #: the side last strictly on, 0 never yet, None not known

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        body = Fraction(bar.close) - Fraction(bar.open)
        self._days.append((body, Fraction(bar.high) - Fraction(bar.low)))
        if len(self._days) != self._days.maxlen:
            return False
        bodies, ranges = zip(*self._days, strict=True)
        self._bodies.append(_weighted(bodies))
        self._ranges.append(_weighted(ranges))
        if len(self._bodies) != self._bodies.maxlen:
            return False
        total = sum(self._ranges)
        if not total:
            self._indexes.clear()  #: no reading: the signal needs four readings in a row
            return False
        self._indexes.append(sum(self._bodies, Fraction(0)) / total)
        if len(self._indexes) != self._indexes.maxlen:
            return False
        gap = self._indexes[-1] - _weighted(self._indexes)
        side = (gap > 0) - (gap < 0)
        crossed = self._last is not None and side == self._side != self._last
        self._last = side or self._last or 0
        return crossed


VIGOR_BLOCKS = {
    name: Spot(kind, make, {"days": DAYS_RANGE})
    for name, kind, make in (
        ("vigor_crosses_over_signal", Kind.ENTRY, VigorCross),
        ("vigor_crosses_under_signal", Kind.EXIT, partial(VigorCross, under=True)),
    )
}
