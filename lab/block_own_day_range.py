"""block_own_day_range - the old house code's rule on where in its range a day closed (g625): the
close less the low, as a part of the high less the low. A day with no range counts as the middle.
Exact decimals, never rounded."""

from __future__ import annotations

from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot

_FIFTH = Decimal("0.2")  #: the bottom fifth buys, the top fifth sells, each edge itself neither


class CloseInBottomFifth(Block):
    """Fires on a close under a fifth of the day's range."""

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        return bar.close - bar.low < _FIFTH * (bar.high - bar.low)


class CloseInTopFifthOrDaysHeld(Block):
    """Fires on a close over four fifths of the day's range, or on the `n`th close seen held."""

    def __init__(self, n: int) -> None:
        self._n = n
        self._held = 0  #: the closes seen held in a row; a flat close starts the count again

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether either sale fires."""
        self._held = self._held + 1 if holding else 0
        return self._held >= self._n or bar.high - bar.close < _FIFTH * (bar.high - bar.low)


DAY_RANGE_BLOCKS = {
    "close_in_bottom_fifth": Spot(Kind.ENTRY, CloseInBottomFifth, {}),
    "close_in_top_fifth_or_days_held": Spot(
        Kind.EXIT, CloseInTopFifthOrDaysHeld, {"n": DAYS_RANGE}
    ),
}
