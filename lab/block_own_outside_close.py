"""block_own_outside_close - Arnold's outside day as Kaufman tells it: a buy at the close of a day
with a higher high and a lower low than the day before whose close is over that day's high, and an
exit after n days held. Exact decimals, never rounded."""

from __future__ import annotations

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class OutsideDayCloseOverHigh(Block):
    """Fires on an outside day closing over the day before's high; silent on the first bar."""

    def __init__(self) -> None:
        self._before: Bar | None = None

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        before, self._before = self._before, bar
        return before is not None and bar.low < before.low and bar.close > before.high


class DaysHeld(Block):
    """Fires on the `n`th close the position is seen held, the buy's own close not one of them."""

    def __init__(self, n: int) -> None:
        self._left, self._n = n, n

    def see(self, _bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._left = self._left - 1 if holding else self._n
        return self._left <= 0


OUTSIDE_CLOSE_BLOCKS = {
    "outside_day_close_over_high": Spot(Kind.ENTRY, OutsideDayCloseOverHigh, {}),
    "days_held": Spot(Kind.EXIT, DaysHeld, {"n": DAYS_RANGE}),
}
