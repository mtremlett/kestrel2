"""block_own_slope - the slope of the least squares line through the last n closes, as Kaufman
trades it: a buy while it is over nought, a sale while under. A state, not a crossing: a level
line does neither. Only the sign is asked, so each close is weighed by its place from the middle
day in whole numbers and added; nothing is divided, and a level line stays exactly level."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class LineSlope(Block):
    """Fires while the line through the last `days` closes slopes up, or, `down`, down."""

    def __init__(self, days: int, down: bool = False) -> None:
        self._closes: deque[Decimal] = deque(maxlen=days)
        self._side = -1 if down else 1

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        days = len(self._closes)
        if days != self._closes.maxlen:
            return False
        #: each place twice its distance from the middle day, whole for an even count too
        slope = sum((2 * n - days + 1) * close for n, close in enumerate(self._closes))
        return slope * self._side > 0


SLOPE_BLOCKS = {
    name: Spot(kind, make, {"days": DAYS_RANGE})
    for name, kind, make in (
        ("line_slopes_up", Kind.ENTRY, LineSlope),
        ("line_slopes_down", Kind.EXIT, partial(LineSlope, down=True)),
    )
}
