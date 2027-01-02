"""block_own_qstick - Chande's Qstick as Kaufman prints it: the plain average of the last `days`
bodies (close less open), against its own average over the last `signal` days, today in both. A buy
as Qstick crosses over that average, a sale as it crosses under. Equal has not crossed, and one
already over, or under, when both are first known is no crossing. Exact decimals, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class QstickCross(Block):
    """Fires on the bar Qstick crosses over its average, or, `under`, under it."""

    def __init__(self, days: int, signal: int, under: bool = False) -> None:
        self._bodies: deque[Decimal] = deque(maxlen=days)
        self._sums: deque[Decimal] = deque(maxlen=signal)  #: Qstick times its days, each day
        self._side = -1 if under else 1
        self._last: int | None = None  #: the side last strictly on, 0 never yet, None not known

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._bodies.append(bar.close - bar.open)
        if len(self._bodies) != self._bodies.maxlen:
            return False
        self._sums.append(sum(self._bodies, Decimal(0)))
        if len(self._sums) != self._sums.maxlen:
            return False
        #: today's sum times the count of sums against their total, so that nothing is divided
        gap = self._sums[-1] * len(self._sums) - sum(self._sums)
        side = (gap > 0) - (gap < 0)
        crossed = self._last is not None and side == self._side != self._last
        self._last = side or self._last or 0
        return crossed


QSTICK_BLOCKS = {
    name: Spot(kind, make, {"days": DAYS_RANGE, "signal": DAYS_RANGE})
    for name, kind, make in (
        ("qstick_crosses_over_average", Kind.ENTRY, QstickCross),
        ("qstick_crosses_under_average", Kind.EXIT, partial(QstickCross, under=True)),
    )
}
