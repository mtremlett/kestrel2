"""block_pnf - the spec book's block for point-and-figure's double top breakout: the chart's
rising and falling columns kept from the closes, firing on the close that first takes a rising
column over the top of the rising column before it."""

from __future__ import annotations

from decimal import Decimal

from desk.store import Bar
from lab.block_base import Block, Kind, Param, Spot


class DoubleTopBreakout(Block):
    """Closes are put in boxes of `box` in price. A column goes on while closes reach a new box
    its way, and turns only when a close is `reversal` boxes back from its end; a smaller move
    starts no column. Fires on the one close that takes a rising column over the top of the
    rising column before it; a first rising column has none before it, so never fires."""

    def __init__(self, box: Decimal, reversal: int) -> None:
        self._box, self._reversal = box, reversal
        self._rising: bool | None = None  #: None until the first move of a box or more
        self._end = 0  #: the box at the column's far end: its top if rising, else its bottom
        self._last_top: int | None = None  #: the top of the last rising column that ended
        self._fired = False
        self._seen = False

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next close: whether it breaks the last rising column's top."""
        del holding  # the chart is read the same held or not
        at = int(bar.close // self._box)
        if not self._seen:
            self._seen, self._end = True, at
            return False
        if self._rising is None:
            if at != self._end:
                self._rising, self._end = at > self._end, at
            return False
        if self._rising:
            return self._rise(at)
        return self._fall(at)

    def _rise(self, at: int) -> bool:
        """Takes a close into a rising column: whether it breaks the last column's top."""
        if at > self._end:
            self._end = at
            fires = self._last_top is not None and at > self._last_top and not self._fired
            self._fired = self._fired or fires
            return fires
        if at <= self._end - self._reversal:
            self._last_top, self._rising, self._end = self._end, False, at
        return False

    def _fall(self, at: int) -> bool:
        """Takes a close into a falling column: lower goes on, a reversal starts a rising one
        (whose first close may itself break the last top)."""
        if at < self._end:
            self._end = at
        elif at >= self._end + self._reversal:
            self._rising, self._fired = True, False
            return self._rise(at)
        return False


SPOTS = {
    "pnf_double_top": Spot(
        Kind.ENTRY,
        DoubleTopBreakout,
        {"box": Param(Decimal, Decimal("0.01"), 1000), "reversal": Param(int, 1, 10)},
    )
}
