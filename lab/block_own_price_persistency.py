"""block_own_price_persistency - Gordon Gustafson's runs of closes (Price Persistency, TASC,
January 2002), as Kaufman's chapter 22 writes them: a close under the one before adds to the down
count and any other puts it to nothing; the up count the same for a higher close. The buy fires on
the bar the down count is exactly `n`, so a longer fall buys once; the sale while the up count is
`n` or more. Both count every bar shown, held or not."""

from __future__ import annotations

from decimal import Decimal
from functools import partial
from operator import gt, lt

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class ClosesRun(Block):
    """Fires on the `n`th lower close in a row, or, `up`, from the `n`th higher one on."""

    def __init__(self, n: int, up: bool = False) -> None:
        self._n, self._up = n, up
        self._last: Decimal | None = None  #: the close before this bar's
        self._run = 0

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        last, self._last = self._last, bar.close
        moved = last is not None and (gt if self._up else lt)(bar.close, last)
        self._run = self._run + 1 if moved else 0
        return self._run >= self._n if self._up else self._run == self._n


PRICE_PERSISTENCY_BLOCKS = {
    "down_closes_reach": Spot(Kind.ENTRY, ClosesRun, {"n": DAYS_RANGE}),
    "up_closes_in_a_row": Spot(Kind.EXIT, partial(ClosesRun, up=True), {"n": DAYS_RANGE}),
}
