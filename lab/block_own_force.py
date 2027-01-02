"""block_own_force - Elder's Force Index as Kaufman prints it: a day's force is its close less
yesterday's, times its volume, smoothed by two over `days` plus one. It begins as the plain average
of the first `days` forces. A buy as it crosses over zero, a sale as it crosses under. Exactly zero
has not crossed, and one already over, or under, when first known is no crossing."""

from __future__ import annotations

from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class ForceCross(Block):
    """Fires on the bar the smoothed force crosses over zero, or, `under`, under it."""

    def __init__(self, days: int, under: bool = False) -> None:
        self._days = days
        self._close: Decimal | None = None  #: yesterday's
        self._first: list[Decimal] = []  #: the forces its plain average begins from
        self._value: Decimal | None = None
        self._side = -1 if under else 1
        self._last: int | None = None  #: the side last strictly on, 0 never yet, None not known

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        before, self._close = self._close, bar.close
        if before is None:
            return False
        force = (bar.close - before) * bar.volume
        if self._value is None:
            self._first.append(force)
            if len(self._first) < self._days:
                return False
            self._value = sum(self._first, Decimal(0)) / self._days
        else:
            self._value += 2 * (force - self._value) / (self._days + 1)
        side = (self._value > 0) - (self._value < 0)
        crossed = self._last is not None and side == self._side != self._last
        self._last = side or self._last or 0
        return crossed


FORCE_BLOCKS = {
    name: Spot(kind, make, {"days": DAYS_RANGE})
    for name, kind, make in (
        ("force_crosses_over_zero", Kind.ENTRY, ForceCross),
        ("force_crosses_under_zero", Kind.EXIT, partial(ForceCross, under=True)),
    )
}
