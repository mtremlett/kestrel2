"""block_own_candle_bodies - Chande and Kroll's body momentum as Kaufman prints it: of the last
`days` bodies (close less open), the rising ones' share of all their sizes, times 100. A buy as it
crosses over `level`, a sale while it is under `level`. Exactly the level is neither over nor
under, and one already over when first known is no crossing. Days with no body at all give no
reading, and the last reading stands. Whole sums are compared, never a divided one."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class CandleBodies(Block):
    """Fires on the bar the measure crosses over `level`, or, `under`, on each bar under it."""

    def __init__(self, days: int, level: Decimal, under: bool = False) -> None:
        self._bodies: deque[Decimal] = deque(maxlen=days)
        self._level = level
        self._under = under
        self._was_over: bool | None = None  #: at the last reading, None before the first

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._bodies.append(bar.close - bar.open)
        sizes = sum((abs(body) for body in self._bodies), Decimal(0))
        if len(self._bodies) != self._bodies.maxlen or not sizes:
            return False
        rising = sum((body for body in self._bodies if body > 0), Decimal(0))
        gap = rising * 100 - self._level * sizes
        if self._under:
            return gap < 0
        crossed = self._was_over is False and gap > 0
        self._was_over = gap > 0
        return crossed


_BODY_PARAMS = {"days": DAYS_RANGE, "level": Param(Decimal, 0, 100)}
CANDLE_BODIES_BLOCKS = {
    "body_momentum_crosses_over": Spot(Kind.ENTRY, CandleBodies, _BODY_PARAMS),
    "body_momentum_under": Spot(Kind.EXIT, partial(CandleBodies, under=True), _BODY_PARAMS),
}
